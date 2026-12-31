"""Paired evaluation. Re-train once per seed and resample whole dates, not individual plays."""

import argparse
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from random import Random
from statistics import mean

from engine import Trial, save

ARMS = (
    "initial",
    "random",
    "fixed",
    "bucket",
    "features_only",
    "no_editor",
    "no_graph",
    "learned",
    "no_letters",
    "lexical",
)


def replicate(seed):
    main = sorted(Path("data/snapshot").glob("*.json.gz"))
    days = sorted(Path("data/audit").glob("*.json.gz")) + main[5:]
    if len(main) != 8 or len({p.name for p in main[:5] + days}) != 5 + len(days):
        raise ValueError("Dates must be disjoint")
    trial = Trial(seed, Path("data/semantic"))
    for day in main[:5]:
        trial.train(day)
    state = trial.models["learned"].state()
    results = [trial.test(trial.plan(day), i) for i, day in enumerate(days, 1)]
    if trial.models["learned"].state() != state:
        raise AssertionError("Evaluation changed the policy")
    return results


def all_in_range(scores):
    return all(5 <= score <= 6 for score in scores.values())


def paired(rows, other, repeats=4000, *, whole_puzzle=False):
    groups = defaultdict(list)
    for r in rows:
        if whole_puzzle:
            groups[r["date"]].append(
                int(all_in_range(r["learned"])) - int(all_in_range(r[other]))
            )
            continue
        for persona, score in r["learned"].items():
            groups[r["date"]].append(
                int(5 <= score <= 6) - int(5 <= r[other][persona] <= 6)
            )
    differences = [mean(g) for g in groups.values()]
    rng = Random(42)
    draws = sorted(
        sum(rng.choices(differences, k=len(groups))) / len(groups)
        for _ in range(repeats)
    )
    return [
        round(x, 5)
        for x in (
            mean(differences),
            draws[int(0.025 * repeats)],
            draws[int(0.975 * repeats)],
        )
    ]


def summarize(rows):
    result = {}
    for arm in ARMS:
        scores = [s for r in rows for s in r[arm].values()]
        hits = sum(5 <= s <= 6 for s in scores)
        result[arm] = dict(
            in_range=hits,
            total=len(scores),
            rate=round(hits / len(scores), 5),
            mean_gap=round(mean(max(0, 5 - x, x - 6) for x in scores), 5),
            learned_minus_arm_and_95pct_interval=paired(rows, arm),
            all_three_in_range=sum(all_in_range(r[arm]) for r in rows),
            puzzles=len(rows),
            all_three_difference_and_95pct_interval=paired(
                rows, arm, whole_puzzle=True
            ),
        )
    errors = [
        (r["prediction"][p]["target"] - int(5 <= s <= 6)) ** 2
        for r in rows
        for p, s in r["learned"].items()
    ]
    return dict(
        dates=len({r["date"] for r in rows}),
        seeds=len({r["seed"] for r in rows}),
        target_brier=round(mean(errors), 5),
        recoveries=sum(r["rescues"] for r in rows),
        policies=result,
    )


def main():
    arg = argparse.ArgumentParser(description=__doc__)
    arg.add_argument("--seeds", type=int, default=10)
    arg.add_argument("--workers", type=int, default=2)
    arg.add_argument("--out", type=Path, default=Path("output"))
    args = arg.parse_args()
    if args.seeds < 1:
        arg.error("Expected a positive seed count")
    rows = []
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        for seed, results in enumerate(pool.map(replicate, range(args.seeds))):
            print("Scored seed", seed, flush=True)
            rows.extend(results)
    report = summarize(rows)
    print(report)
    save(args.out, "audit", report)
    save(args.out, "benchmark", rows)


if __name__ == "__main__":
    main()
