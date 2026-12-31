"""Score two independent dates using only the saved training plays."""

from pathlib import Path
import json

from engine import Creator, load, scores, evaluate


def main():
    model = Creator()
    for entry in json.loads(Path("output/improvement_log.json").read_bytes()):
        puzzle = json.loads(Path(f"output/round-{entry['round']}.json").read_bytes())
        model.update(
            entry["types"],
            puzzle["plays"],
            {w["id"]: w["answer"] for w in puzzle["words"]},
        )
    results = []
    for day in sorted(Path("audit").glob("*.json.gz")):
        news = load(day)
        result = dict(date=day.name[:10])
        for key, policy, fixed in [
            ("initial", Creator(), None),
            ("learned", model, None),
            ("five_headline_rule", Creator(), (5, 1, 1, 1)),
        ]:
            test, _ = policy.generate(news, "audit", fixed)
            evaluate(test, news)
            result[key] = scores(test)
        results.append(result)
        print(result)
    Path("audit/results.json").write_bytes(
        (json.dumps(results, indent=2) + "\n").encode()
    )


if __name__ == "__main__":
    main()
