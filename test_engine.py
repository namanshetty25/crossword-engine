import json
import re
import unittest
from pathlib import Path

from check_puzzle import check
from engine import Creator, evaluate
from player import LIMITS, Slot, play, reader


class Tests(unittest.TestCase):
    def test_access(self):
        news = [dict(topic=p[:-4], title="headline", body=p) for p in LIMITS]
        for p in LIMITS:
            texts = list(reader(news, p))
            self.assertEqual(texts.count("headline"), 3)
            self.assertEqual(set(texts), {"headline", p})

    def test_stop(self):
        for limit in LIMITS.values():
            slots = [
                Slot(str(i), "Find ___ here", ((i, 0), (i, 1), (i, 2)))
                for i in range(8)
            ]
            result = play(slots, [], limit, lambda w, g: False)
            self.assertTrue(result["gave_up"])
            self.assertEqual(len(result["attempts"]), limit)

    def test_feedback_changes_plan(self):
        c = Creator()
        before = c.plan()
        plays = [
            dict(
                persona=p,
                attempts=[dict(word="A", guess="WIN"), dict(word="B", guess="")],
            )
            for p in LIMITS
        ]
        c.update({"A": "headline", "B": "sports"}, plays, {"A": "WIN", "B": "LOSS"})
        self.assertNotEqual(before, c.plan())

    def test_puzzles(self):
        files = list(Path("output").glob("round-*.json")) + list(
            Path("output").glob("final-*.json")
        )
        self.assertEqual(len(files), 8)
        manifest = json.loads(Path("sources.json").read_text(encoding="utf8"))
        dates = set()
        for f in files:
            puzzle = json.loads(f.read_text(encoding="utf8"))
            self.assertEqual(check(puzzle), [])
            dates.add(puzzle["news_date"])
            answers = {w["answer"] for w in puzzle["words"]}
            cache = Path("cache", puzzle["news_date"] + ".json")
            if cache.exists():
                news = json.loads(cache.read_text(encoding="utf8"))
                expected = puzzle["plays"]
                evaluate(puzzle, news)
                self.assertEqual(expected, puzzle["plays"])
            for w in puzzle["words"]:
                self.assertFalse(answers & set(re.findall("[A-Z]+", w["clue"].upper())))
                self.assertTrue(
                    any(
                        all(a[k] == v for k, v in w["source"].items())
                        and a["topic"] == w["topic"]
                        for a in manifest
                    )
                )
                if cache.exists():
                    article = next(a for a in news if a["url"] == w["source"]["url"])

                    def clean(s):
                        return re.sub(r"\s+", "", s.replace("\u200b", "")).lower()

                    self.assertIn(
                        clean(w["clue"].replace("___", w["answer"])),
                        clean(article["title"] + " " + article["body"]),
                    )
        self.assertEqual(len(dates), 8)


if __name__ == "__main__":
    unittest.main()
