"""Run the five-round experiment and evaluate the frozen policies on three dates."""

import argparse
import gzip
import json
from collections import Counter
from pathlib import Path
from random import Random

from check_puzzle import check
from crossword.creator import Creator
from crossword.grid import path
from crossword.learning import Policy
from crossword.planner import by_mix, intersections, menu
from crossword.player import LIMITS, Slot, play, reader


def load(day):
    rows = json.loads(gzip.decompress(day.read_bytes()))
    if not rows or any(a["published_date"] != day.name[:10] for a in rows):
        raise ValueError(day)
    if len({a["url"] for a in rows}) != len(rows):
        raise ValueError("Duplicate source URL")
    return rows


def evaluate(puzzle, news, *, trace=None, crossings=True):
    """Referee: expose only unfilled slots, permitted reading and a single-bit grader."""
    answers = {w["id"]: w["answer"] for w in puzzle["words"]}
    slots = [
        Slot(
            w["id"],
            w["clue"],
            path((w["row"], w["col"]), int(w["direction"] == "down"), len(w["answer"])),
        )
        for w in puzzle["words"]
    ]
    puzzle["plays"] = []
    for persona, limit in LIMITS.items():
        lines = list(reader(news, persona))
        events = []
        result = play(
            slots,
            lines,
            limit,
            lambda wid, g: bool(g) and answers[wid] == g,
            trace=events,
            crossings=crossings,
        )
        puzzle["plays"].append(dict(persona=persona, **result))
        if trace is not None:
            trace[persona] = events
    errors = check(puzzle)
    if errors:
        raise ValueError(errors)
    return answers


def scores(puzzle):
    return {x["persona"]: x["words_solved"] for x in puzzle["plays"]}


def save(out, name, data):
    dest = out / (name + ".json")
    dest.parent.mkdir(exist_ok=True, parents=True)
    dest.write_bytes((json.dumps(data, indent=2, ensure_ascii=False) + "\n").encode())


def prediction(policy, board):
    return {
        p: {k: round(value, 5) for k, value in vars(f).items()}
        for p, f in policy.predict(board).items()
    }


def evidence(board):
    links = intersections(board.words)
    return {
        w["id"]: dict(
            style=v.style,
            rule=v.rule,
            span=v.evidence,
            category=board.types[w["id"]],
            crosses=[board.words[j]["id"] for j in links[i]],
        )
        for i, (w, v) in enumerate(zip(board.words, board.versions))
    }


class Trial:
    def __init__(self, seed):
        self.seed = seed
        # Each adaptive arm trains only on its own five selected boards.
        self.models = {
            "learned": Policy(),
            "no_editor": Policy(editor=False),
            "no_graph": Policy(graph=False),
            "features_only": Policy(editor=False, graph=False),
        }
        self.bucket = Creator()
        self.log = []

    def train(self, day, out=None):
        news = load(day)
        boards = menu(news, self.seed)
        chosen = {name: m.select(boards) for name, m in self.models.items()}
        chosen["bucket"] = by_mix(boards, self.bucket.plan())
        round_id = len(self.log) + 1
        training_scores = {}
        for name, board in chosen.items():
            puzzle = board.puzzle(f"round-{round_id}")
            trace = {}
            answers = evaluate(puzzle, news, trace=trace)
            training_scores[name] = scores(puzzle)
            if name == "bucket":
                self.bucket.update(board.types, puzzle["plays"], answers)
                continue
            policy = self.models[name]
            before = policy.state()
            predicted = prediction(policy, board)
            policy.update(board, puzzle["plays"])
            if name != "learned":
                continue
            after = policy.state()
            shifts = {
                k: round(w - before["coefficients"][k], 4)
                for k, w in after["coefficients"].items()
            }
            important = sorted(shifts, key=lambda k: -abs(shifts[k]))[:4]
            # A counterfactual decision on the same menu isolates the policy update.
            # This board is never played, graded or counted as an outcome.
            alternative = policy.select(boards)
            entry = dict(
                round=round_id,
                date=day.name[:10],
                solved=scores(puzzle),
                mix=board.mix,
                forecasts=predicted,
                styles=dict(Counter(v.style for v in board.versions)),
                changes={k: shifts[k] for k in important},
                after=after,
                same_day_replan=dict(
                    mix=alternative.mix,
                    styles=dict(Counter(v.style for v in alternative.versions)),
                    changed_clues=sum(
                        x.text not in {v.text for v in board.versions}
                        for x in alternative.versions
                    ),
                ),
                forecasts_after=prediction(policy, board),
                types=board.types,
            )
            entry["decision"] = describe(entry, before)
            if out:
                save(out, f"training/round-{round_id}", puzzle)
                save(
                    out,
                    f"traces/round-{round_id}",
                    dict(evidence=evidence(board), attempts=trace),
                )
        entry["training_controls"] = training_scores
        self.log.append(entry)
        if out:
            save(out, "improvement_log", self.log)
            print(
                day.name[:10],
                "training",
                list(entry["solved"].values()),
                entry["decision"],
                flush=True,
            )

    def plan(self, day):
        news = load(day)
        boards = menu(news, self.seed)
        chosen = {name: m.select(boards) for name, m in self.models.items()}
        fixed = min(
            boards,
            key=lambda b: (abs(b.mix[0] - 5), sum((v - 1) ** 2 for v in b.mix[1:])),
        )
        chosen.update(
            initial=boards[0],
            fixed=fixed,
            bucket=by_mix(boards, self.bucket.plan()),
            random=Random(f"{day.name}:{self.seed}").choice(boards),
        )
        return day, news, chosen

    def test(self, planned, i, out=None):
        day, news, chosen = planned
        row = dict(date=day.name[:10], seed=self.seed)
        mixes = {}
        for arm, b in list(chosen.items()) + [
            ("no_letters", chosen["learned"]),
        ]:
            puzzle = b.puzzle(f"final-{i}")
            trace = {}
            evaluate(
                puzzle,
                news,
                trace=trace,
                crossings=arm != "no_letters",
            )
            row[arm] = scores(puzzle)
            mixes[arm] = b.mix
            if arm == "learned":
                row["prediction"] = prediction(self.models["learned"], b)
                row["rescues"] = sum(
                    a["outcome"] == "hit" and a["unassisted"] != a["guess"]
                    for events in trace.values()
                    for a in events
                )
                row["outcomes"] = dict(
                    Counter(a["outcome"] for events in trace.values() for a in events)
                )
                if out:
                    save(out, puzzle["puzzle_id"], puzzle)
                    save(
                        out,
                        "traces/" + puzzle["puzzle_id"],
                        dict(evidence=evidence(b), attempts=trace),
                    )
                    print(row["date"], "frozen", list(row[arm].values()), flush=True)
        row["mixes"] = mixes
        return row


def describe(entry, before):
    changes = entry["changes"]
    feature = next(iter(changes))
    replanned = entry["same_day_replan"]
    prior = before["editorial_risk"]
    risks = entry["after"]["editorial_risk"]
    style = max(
        risks, key=lambda k: abs(risks[k]["risk"] - prior.get(k, {}).get("risk", 0.2))
    )
    return (
        f"Largest coefficient change was {feature} ({changes[feature]:+.2f}). "
        f"Estimated {style} clue risk moved from {prior.get(style, {}).get('risk', 0.2):.0%} "
        f"to {risks[style]['risk']:.0%}. Replanning would replace "
        f"{replanned['changed_clues']} of eight clues."
    )


def run(snapshot, out, seed=0):
    days = sorted(snapshot.glob("????-??-??.json.gz"))
    if len(days) != 8:
        raise ValueError("Expected eight dated snapshot files")
    trial = Trial(seed)
    for day in days[:5]:
        trial.train(day, out)
    pending = [trial.plan(day) for day in days[5:]]
    results = [trial.test(plan, i, out) for i, plan in enumerate(pending, 1)]
    save(out, "comparison", results)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--snapshot", type=Path, default=Path("data/snapshot"))
    parser.add_argument("--out", type=Path, default=Path("output"))
    parser.add_argument("--seed", type=int, default=0)
    args = parser.parse_args()
    run(args.snapshot, args.out, args.seed)
