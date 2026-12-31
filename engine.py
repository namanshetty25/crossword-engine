"""Daily puzzle generation and feedback-only adaptation."""

import argparse
import gzip
import json
from pathlib import Path

from check_puzzle import check
from crossword.creator import Creator, KINDS
from crossword.grid import LayoutError, path
from crossword.player import LIMITS, Slot, play, reader


def evaluate(puzzle, news):
    key = {w["id"]: w["answer"] for w in puzzle["words"]}
    slots = [
        Slot(
            w["id"],
            w["clue"],
            path((w["row"], w["col"]), int(w["direction"] == "down"), len(w["answer"])),
        )
        for w in puzzle["words"]
    ]
    puzzle["plays"] = [
        dict(
            persona=p,
            **play(
                slots, reader(news, p), limit, lambda wid, g: bool(g) and g == key[wid]
            ),
        )
        for p, limit in LIMITS.items()
    ]
    errors = check(puzzle)
    if errors:
        raise ValueError(errors)
    return key


def scores(puzzle):
    return {x["persona"]: x["words_solved"] for x in puzzle["plays"]}


def load(day):
    rows = json.loads(gzip.decompress(day.read_bytes()))
    if not rows or any(a["published_date"] != day.name[:10] for a in rows):
        raise ValueError(day)
    if len({a["url"] for a in rows}) != len(rows):
        raise ValueError("Duplicate source URL")
    return rows


def counts(types):
    return {k: list(types.values()).count(k) for k in KINDS}


def decision(creator, mix):
    return {k: round(v, 3) for k, v in creator.predict(mix).items()}


def run(snapshot, out):
    (out / "training").mkdir(exist_ok=True, parents=True)

    def save(name, data):
        (out / (name + ".json")).write_bytes(
            (json.dumps(data, indent=2, ensure_ascii=False) + "\n").encode()
        )

    days = sorted(snapshot.glob("????-??-??.json.gz"))
    if len(days) != 8:
        raise ValueError("Expected eight dated snapshot files")
    creator = Creator()
    log = []
    for i, day in enumerate(days[:5], 1):
        news = load(day)
        before = creator.plan()
        pid = f"round-{i}"
        puzzle, types = creator.generate(news, pid)
        key = evaluate(puzzle, news)
        save(f"training/{pid}", puzzle)
        print(day.name[:10], counts(types), scores(puzzle), flush=True)
        creator.update(types, puzzle["plays"], key)
        after = creator.plan()
        changes = [f"{k} {x} to {y}" for k, x, y in zip(KINDS, before, after) if x != y]
        log.append(
            dict(
                round=i,
                date=day.name[:10],
                solved=scores(puzzle),
                before=dict(zip(KINDS, before)),
                played=counts(types),
                after=dict(zip(KINDS, after)),
                change=", ".join(changes)
                or "Keep the mix and update the rate estimates",
                estimated_solves_for_previous_mix=decision(creator, before),
                estimated_solves_for_next_mix=decision(creator, after),
                types=types,
                cumulative_hits_over_attempts={
                    p: {k: f"{creator.hits[p,k]}/{creator.trials[p,k]}" for k in KINDS}
                    for p in LIMITS
                },
            )
        )
        save("improvement_log", log)

    # Produce all three layouts before seeing any final feedback.
    pending = []
    for i, day in enumerate(days[5:], 1):
        news = load(day)
        pending.append((news, *creator.generate(news, f"final-{i}")))
    comparison = []
    for news, puzzle, types in pending:
        evaluate(puzzle, news)
        save(puzzle["puzzle_id"], puzzle)
        print(puzzle["news_date"], counts(types), scores(puzzle), flush=True)
        baseline, old_types = Creator().generate(news, "baseline")
        evaluate(baseline, news)
        # A simple prior from the rules: five headlines plus one detail per topic.
        row = dict(
            date=puzzle["news_date"],
            initial=scores(baseline),
            initial_mix=counts(old_types),
            learned=scores(puzzle),
            learned_mix=counts(types),
        )
        try:
            heuristic, _ = Creator().generate(news, "heuristic", fixed=(5, 1, 1, 1))
        except LayoutError:
            row["five_headline_rule"] = None
        else:
            evaluate(heuristic, news)
            row["five_headline_rule"] = scores(heuristic)
        comparison.append(row)
    save("comparison", comparison)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--snapshot", type=Path, default=Path("data/snapshot"))
    parser.add_argument("--out", type=Path, default=Path("output"))
    args = parser.parse_args()
    run(args.snapshot, args.out)
