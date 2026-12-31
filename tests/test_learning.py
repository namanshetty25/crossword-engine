"""Analytic checks independent of the recorded scores."""

import json
import math
import re
from datetime import date
from itertools import product
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch

from crossword.editor import Editor, catalogue, variants
from crossword.learning import BASE, FEATURES, Estimate, Policy, fit, forecast
from crossword.planner import menu
from crossword.player import LIMITS, Slot, index_text, play, reader
from engine import Trial, evaluate, load
from tools.audit import ARMS, paired, summarize
from tools.refresh import previous_day


class ModelTests(TestCase):
    def test_feedback_changes_future_choices(self):
        # Same news, layout seed, attempt order and amount of training. Only
        # which clues were solved changes in these synthetic reader histories.
        first, *later = sorted(Path("data/snapshot").glob("*.json.gz"))[:5]
        today = menu(load(first), 0)[0]
        menus = [menu(load(day), 0) for day in later]
        titles = [w for w in today.words if today.types[w["id"]] == "headline"]
        facts = [w for w in today.words if today.types[w["id"]] != "headline"]
        order = [
            facts[0],
            titles[0],
            facts[1],
            facts[2],
            facts[3],
            titles[1],
            facts[4],
            titles[2],
        ]
        choices = []
        weights = []
        for title_success in (True, False):
            policy = Policy()
            plays = []
            # Hold the score at five by exchanging three headline successes
            # for three article details. No early stopping in either history.
            successes = [facts[0], facts[2]]
            successes.extend(
                titles if title_success else [facts[1], facts[3], facts[4]]
            )
            for reader_id, limit in LIMITS.items():
                events = []
                streak = 0
                for w in order:
                    hit = w in successes
                    guess = w["answer"] if hit else ""
                    events.append(dict(word=w["id"], guess=guess))
                    streak = 0 if hit else streak + 1
                    if streak >= limit:
                        break
                self.assertEqual(sum(bool(e["guess"]) for e in events), 5)
                plays.append(dict(persona=reader_id, attempts=events))
            policy.update(today, plays)
            self.assertEqual(len(policy.samples), 24)
            weights.append(policy.state()["coefficients"]["headline"])
            choices.append([policy.select(pool).words for pool in menus])
        self.assertGreater(weights[0], weights[1])
        self.assertNotEqual(*choices)

    def test_enumeration_matches_exhaustive_fair_coin(self):
        # Count each of 256 full histories, truncating after the first miss limit.
        rows = [Estimate((0,) * len(BASE), "ABC", {}, [], False)] * 8
        for limit in (3, 4, 6, 9):
            in_range = stopped = hits = unused = 0
            for bits in product((0, 1), repeat=8):
                streak = solved = 0
                for i, hit in enumerate(bits):
                    solved += hit
                    streak = 0 if hit else streak + 1
                    if streak == limit:
                        stopped += 1
                        unused += 7 - i
                        break
                in_range += int(5 <= solved <= 6)
                hits += solved
            result = forecast(rows, [0.0] * len(FEATURES), limit)
            self.assertEqual(
                (result.target, result.stop, result.mean, result.lost),
                tuple(v / 256 for v in (in_range, stopped, hits, unused)),
            )

    def test_only_success_unlocks_letters(self):
        rows = [
            Estimate((0,) * len(BASE), "TEA", {1: 0}, [], True),
            Estimate((0,) * len(BASE), "TIN", {0: 0}, [], True),
        ]
        w = [0.0] * len(FEATURES)
        w[FEATURES.index("any_letter")] = math.log(3)
        self.assertAlmostEqual(forecast(rows, w, 3, False).mean, 1)
        self.assertAlmostEqual(forecast(rows, w, 3, True).mean, 1.125)

    def test_reduction_depends_on_which_letter(self):
        row = Estimate((), "CAT", {0: 0, 1: 1}, ["CAR", "COT", "CUT"], True)
        self.assertGreater(row.bonus[2][2], row.bonus[1][2])

    def test_shrinkage_and_feedback_direction(self):
        sample = (1,) + (0,) * (len(FEATURES) - 1)
        successes = fit([(sample, 1)] * 50)
        failures = fit([(sample, 0)] * 50)
        self.assertTrue(all(math.isfinite(x) for x in successes))
        self.assertGreater(successes[0], 0)
        self.assertAlmostEqual(successes[0], -failures[0])
        self.assertLess(fit([(sample, 1)], ridge=10)[0], successes[0])
        self.assertEqual(fit([]), [0.0] * len(FEATURES))

    def test_editor_treats_blanks_by_access(self):
        editor = Editor()
        editor.observe("compact", "blank", False)
        self.assertEqual(editor.report(), {})
        editor.observe("direct", "hit", True)
        editor.observe("compact", "wrong", False)
        self.assertGreater(editor.penalty("compact"), editor.penalty("direct"))

    def test_unattempted_entries_are_not_negatives(self):
        d = Path("data/snapshot/2026-12-14.json.gz")
        board = menu(load(d), 1)[0]
        model = Policy()
        event = dict(word=board.words[0]["id"], guess="")
        model.update(board, [dict(persona="sports_fan", attempts=[event])])
        self.assertEqual(len(model.samples), 1)
        self.assertEqual(model.samples[0][0][-4:], (0, 0, 0, 0))

    def test_black_box_crossings(self):
        board = menu(load(Path("data/snapshot/2026-12-14.json.gz")), 0)[0]
        row = board.rows["sports_fan"][0]
        j = next(i for i in range(8) if row.neighbours & (1 << i))
        for success in (True, False):
            model = Policy()
            attempts = [
                dict(
                    word=board.words[j]["id"],
                    guess=board.words[j]["answer"] if success else "BAD",
                ),
                dict(word=board.words[0]["id"], guess=""),
            ]
            model.update(board, [dict(persona="sports_fan", attempts=attempts)])
            x = model.samples[-1][0]
            self.assertEqual(x[FEATURES.index("any_letter")], int(success))
            self.assertAlmostEqual(x[FEATURES.index("streak")], 0 if success else 1 / 3)

    def test_editor_rejects_shortcuts(self):
        for rule, answer, clue in [
            ("initial", "KAUN", "The K in KBC"),
            ("role", "HEAD", "Australia opener Travis ___"),
            ("phrase", "MACRON", "French President Emmanuel ___"),
            ("phrase", "KURTZ", "CrowdStrike CEO George ___"),
        ]:
            span = clue.replace("___", answer.title())
            self.assertFalse(
                list(
                    variants(
                        dict(answer=answer, rule=rule, clue=clue, evidence=span), span
                    )
                )
            )

    def test_concise_action(self):
        span = "Produced by North Films, Metro has been directed by Maya Verma."
        item = dict(
            rule="phrase",
            answer="VERMA",
            evidence=span,
            clue=span.replace("Verma", "___"),
        )
        options = list(variants(item, span))
        self.assertIn("Metro was directed by Maya ___", [v.text for v in options])
        self.assertTrue(
            all(v.evidence == span and "VERMA" not in v.text.upper() for v in options)
        )


class SeparationTests(TestCase):
    def test_reader_sees_only_permitted_readings(self):
        p = json.loads(Path("output/final-1.json").read_bytes())
        d = p["news_date"] + ".json.gz"
        news = load(Path("data/snapshot", d))
        with patch("engine.play", wraps=play) as spy:
            evaluate(p, news)
        for call, run in zip(spy.call_args_list, p["plays"], strict=True):
            slots, lines, limit, _ = call.args
            allowed = list(reader(news, run["persona"]))
            self.assertEqual(lines, allowed)
            self.assertTrue(all(set(vars(s)) == {"id", "clue", "cells"} for s in slots))

    def test_no_letters_is_real_intervention(self):
        slots = [
            Slot("1", "Red fruit", (0, 1, 2, 3)),
            Slot("2", "River bank", (1, 4, 5, 6)),
        ]
        words = [index_text("Red fruit Plum"), index_text("River bank Lake Ford")]

        def grade(i, s):
            return s == {"1": "PLUM", "2": "LAKE"}[i]

        self.assertEqual(
            play(slots, words, 3, grade, crossings=False)["words_solved"], 1
        )
        log = []
        self.assertEqual(play(slots, words, 3, grade, trace=log)["words_solved"], 2)
        self.assertEqual((log[-1]["mask"], log[-1]["unassisted"]), ("L...", ""))

    def test_no_test_feedback_mutates_state(self):
        trial = Trial(0)
        day = Path("data/snapshot/2026-12-28.json.gz")
        state = [v.state() for v in trial.models.values()]
        with patch.object(
            Policy, "update", side_effect=AssertionError("Test-time learning")
        ):
            trial.test(trial.plan(day), 1)
        self.assertEqual(state, [v.state() for v in trial.models.values()])


class AuditTests(TestCase):
    def test_editor_across_all_dates(self):
        for folder in ("data/snapshot", "data/audit"):
            for day in Path(folder).glob("*.json.gz"):
                options = catalogue(load(day))
                self.assertTrue(options)
                for (_, answer), versions in options.items():
                    for version in versions:
                        self.assertNotIn(version.rule, {"initial", "role"})
                        self.assertNotRegex(version.text, r"^The [A-Z] in [A-Z]+$")
                        self.assertNotIn(
                            answer, re.sub("[^A-Z]", "", version.text.upper())
                        )
                        self.assertLessEqual(len(version.text.split()), 14)

    def test_one_miss_breaks_whole_puzzle_target(self):
        r = {
            "date": "A",
            "learned": {"a": 5, "b": 5, "c": 6},
            "other": {"a": 5, "b": 5, "c": 7},
        }
        self.assertAlmostEqual(paired([r], "other", repeats=10)[0], 1 / 3, places=5)
        self.assertEqual(paired([r], "other", repeats=10, whole_puzzle=True), [1, 1, 1])

    def test_day_before_submission(self):
        today = date(2027, 1, 3)
        second = date(2026, 12, 29)
        self.assertEqual(previous_day(today, today, second), "2027-01-02")
        self.assertEqual(previous_day(date(2027, 1, 1), today, second), "2026-12-31")
        with self.assertRaises(ValueError):
            previous_day(date(2027, 1, 4), today, second)
        with self.assertRaises(ValueError):
            previous_day(date(2026, 12, 30), today, second)

    def test_repeated_seed_not_independent_date(self):
        row = {"date": "A", "learned": {"s": 6}, "fixed": {"s": 8}}
        other = {"date": "B", "learned": {"s": 7}, "fixed": {"s": 6}}
        self.assertEqual(paired([row] * 10 + [other], "fixed")[0], 0)

    def test_published_benchmark(self):
        rows = json.loads(Path("output/benchmark.json").read_bytes())
        self.assertEqual(len(rows), 120)
        self.assertEqual(len({(r["seed"], r["date"]) for r in rows}), 120)
        for r in rows:
            for arm in ARMS:
                self.assertEqual(len(r[arm]), 3)
                self.assertTrue(all(0 <= v <= 8 for v in r[arm].values()))
            self.assertEqual(sum(r["mixes"]["fixed"]), 8)
        self.assertEqual(
            summarize(rows), json.loads(Path("output/audit.json").read_bytes())
        )
        self.assertEqual(
            rows[9:12], json.loads(Path("output/comparison.json").read_bytes())
        )

    def test_data_partition_and_fingerprints(self):
        names = set()
        for folder, index in [
            ("data/snapshot", "data/sources.json"),
            ("data/audit", "data/audit/sources.json"),
        ]:
            manifest = json.loads(Path(index).read_bytes())
            for d in sorted(Path(folder).glob("*.json.gz")):
                self.assertNotIn(d.name, names)
                names.add(d.name)
                self.assertEqual(
                    [a["url"] for a in load(d)],
                    [a["url"] for a in manifest if a["published_date"] == d.name[:10]],
                )
        self.assertEqual(len(names), 17)
