import hashlib
import json
import re
import unittest
from pathlib import Path

from check_puzzle import check
from crossword.creator import KINDS, Creator
from crossword.editor import catalogue
from crossword.learning import Policy
from crossword.planner import menu
from crossword.player import LIMITS, Slot, index_text, play, reader, reading
from crossword.semantic import signatures
from engine import evaluate, evidence, load, prediction, scores


def read(path):
    return json.loads(Path(path).read_bytes())


class PlayerTests(unittest.TestCase):
    def test_access(self):
        articles = [
            dict(
                topic=p[:-4],
                reading=dict(headline=["title"], body=[[p]]),
                options="hidden",
            )
            for p in LIMITS
        ]
        for p in LIMITS:
            texts = list(reader(articles, p))
            self.assertEqual(texts.count(["title"]), 3)
            self.assertEqual([x for x in texts if x != ["title"]], [[p]])
        self.assertEqual(set(Slot.__dataclass_fields__), {"id", "clue", "cells"})

    def test_consecutive_misses(self):
        slots = [
            Slot(str(i), "Find the unknown", ((i, 0), (i, 1), (i, 2))) for i in range(8)
        ]
        for limit in LIMITS.values():
            result = play(slots, [], limit, lambda w, g: False)
            self.assertTrue(result["gave_up"])
            self.assertEqual(len(result["attempts"]), limit)

    def test_crossing_and_reset(self):
        a = Slot("1A", "Red fruit", ((0, 0), (0, 1), (0, 2), (0, 3)))
        b = Slot("2D", "River bank", ((0, 1), (1, 1), (2, 1), (3, 1)))
        contexts = [index_text(s) for s in ["River bank Lake Ford", "Red fruit Plum"]]
        # LAKE and FORD tie until PLUM confirms the L.
        first = play([b, a], contexts, 3, lambda w, g: g in {"LAKE", "PLUM"})
        self.assertEqual([r["guess"] for r in first["attempts"]], ["PLUM", "LAKE"])
        second = play([b], contexts, 3, lambda w, g: False)
        self.assertEqual(second["attempts"][0]["guess"], "")

    def test_reject_unconfirmed_crossing(self):
        slots = [
            Slot("A", "River bank", tuple(range(4))),
            Slot("B", "Red fruit", tuple(range(4))),
        ]
        answers = play(
            slots,
            [index_text("River bank Lake Ford"), index_text("Red fruit Plum")],
            3,
            lambda w, g: False,
        )
        self.assertEqual(answers["attempts"][-1]["guess"], "")


class ExperimentTests(unittest.TestCase):
    def test_sensitivity(self):
        plans = []
        for winner in ("headline", "sports"):
            learner = Creator()
            plays = [
                dict(
                    persona=p,
                    attempts=[
                        dict(word=k, guess="OK" if k == winner else "") for k in KINDS
                    ],
                )
                for p in LIMITS
            ]
            learner.update({k: k for k in KINDS}, plays, {k: "OK" for k in KINDS})
            plans.append(learner.plan())
        self.assertGreater(plans[0][0], plans[1][0])
        self.assertGreater(plans[1][1], plans[0][1])

    def test_outputs(self):
        manifest = {a["url"]: a for a in read("data/sources.json")}
        days = sorted(Path("data/snapshot").glob("*.json.gz"))
        self.assertEqual(len(days), 8)
        creator = Policy()
        log = read("output/improvement_log.json")
        comparison = read("output/comparison.json")
        self.assertEqual((len(log), len(comparison)), (5, 3))
        used = set()
        for i, day in enumerate(days):
            news = load(day)
            for a in news:
                self.assertEqual(manifest[a["url"]]["published_date"], day.name[:10])
                self.assertEqual(manifest[a["url"]]["topic"], a["topic"])
                self.assertNotIn(a["url"], used)
                used.add(a["url"])
            pid = f"round-{i + 1}" if i < 5 else f"final-{i - 4}"
            directory = "output/training" if i < 5 else "output"
            puzzle = read(f"{directory}/{pid}.json")
            self.assertEqual(check(puzzle), [])
            self.assertEqual(puzzle["puzzle_id"], pid)
            self.assertEqual(puzzle["news_date"], day.name[:10])
            answers = {w["answer"] for w in puzzle["words"]}
            self.assertEqual(len({w["source"]["url"] for w in puzzle["words"]}), 8)
            self.assertEqual(len({a.rstrip("S") for a in answers}), 8)
            types = {}
            options = catalogue(news)
            vectors = signatures(Path("data/semantic", day.name))
            candidates = menu(news, 0)
            selected = creator.select(candidates)
            self.assertEqual(selected.words, puzzle["words"])
            self.assertEqual(selected.grid, puzzle["grid"])
            record = read(f"output/traces/{pid}.json")
            self.assertEqual(record["evidence"], evidence(selected))
            for w in puzzle["words"]:
                self.assertFalse(answers & set(re.findall("[A-Z]+", w["clue"].upper())))
                row = next(a for a in news if a["url"] == w["source"]["url"])
                self.assertEqual(w["source"], {k: row[k] for k in w["source"]})
                self.assertEqual(w["topic"], row["topic"])
                opt = next(o for o in row["options"] if o["answer"] == w["answer"])
                self.assertIn(w["answer"], opt["evidence"].upper())
                self.assertIn(
                    w["clue"], [x.text for x in options[row["url"], w["answer"]]]
                )
                types[w["id"]] = "headline" if opt["headline"] else w["topic"]
            expected = puzzle["plays"]
            trace = {}
            evaluate(puzzle, news, vectors, trace=trace)
            self.assertEqual(record["attempts"], trace)
            self.assertEqual(expected, puzzle["plays"])
            if i < 5:
                self.assertEqual(log[i]["forecasts"], prediction(creator, selected))
                self.assertEqual(log[i]["solved"], scores(puzzle))
                self.assertEqual(log[i]["types"], types)
                creator.update(selected, trace)
                self.assertEqual(log[i]["after"], creator.state())
            else:
                self.assertEqual(comparison[i - 5]["learned"], scores(puzzle))
        self.assertEqual(used, set(manifest))

    @unittest.skipUnless(
        all(
            Path("cache/news", d.stem).exists()
            for d in Path("data/snapshot").glob("*.json.gz")
        ),
        "Optional publisher downloads absent",
    )
    def test_original_evidence(self):
        manifest = {a["url"]: a for a in read("data/sources.json")}
        for day in sorted(Path("data/snapshot").glob("*.json.gz")):
            original = read(Path("cache/news", day.stem))
            for a, source in zip(load(day), original, strict=True):
                self.assertEqual(a["url"], source["url"])
                raw = source["title"] + "\n" + source["body"]
                self.assertEqual(
                    hashlib.sha256(raw.encode()).hexdigest(),
                    manifest[a["url"]]["sha256"],
                )
                self.assertEqual(a["reading"], reading(source))
                for opt in a["options"]:
                    self.assertIn(
                        opt["evidence"], source["title" if opt["headline"] else "body"]
                    )


if __name__ == "__main__":
    unittest.main()
