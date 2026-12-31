"""Daily puzzle generation and feedback-only adaptation."""

import itertools
import json
import re
from collections import Counter, namedtuple
from pathlib import Path
from check_puzzle import check
from grid import construct, path
from player import LIMITS, Slot, play, reader

Source = namedtuple("Source", "topic title url date")
KINDS = ("headline", "sports", "entertainment", "current_affairs")
IGNORE = set(
    """the and but for his her them they she who how why this that these those what after with where when from into over new has was are have been more will can about than said one their its out all first last before under not two had off some there could would should which most just also only now other still then year day years our next time against being another says were like may many very while his here down back once even made both between every much each too never any despite since among three people during without going did does get got ahead around through take takes look make just world best review big top man you your today week christmas monday tuesday wednesday thursday friday saturday sunday december january guardian later then however meanwhile read related sign skip newsletter share""".split()
)


def candidates(news):
    pool = []
    for a in news:
        source = Source(a["topic"], a["title"], a["url"], a["published_date"])
        sentences = re.split(r"(?<=[.!?])\s+|\n", a["body"])
        for i, line in enumerate([a["title"]] + sentences[:35]):
            line = " ".join(line.replace("\u200b", "").split())
            line = re.sub(r" +([.,?!])", r"\1", line).strip()
            if not 6 <= len(line.split()) <= 20 or len(line) > 126 or "___" in line:
                continue
            if i and (
                not line.endswith((".", "?", "!"))
                or re.match(
                    r"^(I |It |He |She |They |We |This |That |But |And |There |“|The Guardian)",
                    line,
                )
            ):
                continue
            if i and (
                re.search(
                    r'[“”"…]|\b(he|she|they|him|her|his|their|we|our|I|my)\b',
                    line,
                    re.I,
                )
                or len(re.findall(r"\b[A-Z][a-z]+", line[1:])) < 2
            ):
                continue
            for m in re.finditer(r"(?<![\w-])[A-Za-z]{3,9}(?![\w-])", line):
                w = m.group()
                if w.lower() in IGNORE or (i and w.lower() in a["title"].lower()):
                    continue
                clue = line[: m.start()] + "___" + line[m.end() :]
                if w.lower() in re.sub("[^a-z]", "", clue.lower()):
                    continue
                proper = w[0].isupper() and m.start() > 0
                if i and not proper:
                    continue
                quality = (
                    3 * proper
                    - abs(len(w) - 5) * 0.65
                    - abs(len(line) - 76) / 55
                    - i / 20
                )
                pool.append(
                    (quality, a["topic"] if i else "headline", source, w.upper(), clue)
                )
    return pool


class Creator:
    def __init__(self):
        self.hits, self.trials = Counter(), Counter()

    def plan(self):
        if not self.trials:
            return (2, 2, 2, 2)

        def loss(mix):
            error = 0
            for p in LIMITS:
                expected = sum(
                    n * (self.hits[p, k] + 0.5) / (self.trials[p, k] + 1)
                    for n, k in zip(mix, KINDS)
                )
                error += (expected - 5.5) ** 2
            return error

        return min(
            (m for m in itertools.product(range(1, 6), repeat=4) if sum(m) == 8),
            key=loss,
        )

    def update(self, types, plays, key):
        for run in plays:
            for attempt in run["attempts"]:
                wid = attempt["word"]
                pair = run["persona"], types[wid]
                self.trials[pair] += 1
                self.hits[pair] += int(attempt["guess"] == key[wid])

    def generate(self, news, pid):
        grid, words, types = construct(candidates(news), dict(zip(KINDS, self.plan())))
        return (
            dict(
                puzzle_id=pid,
                news_date=news[0]["published_date"],
                grid=grid,
                words=words,
            ),
            types,
        )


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


def save(name, data):
    Path("output", name + ".json").write_text(
        json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf8"
    )


def scores(puzzle):
    return {x["persona"]: x["words_solved"] for x in puzzle["plays"]}


def main():
    Path("output").mkdir(exist_ok=True)
    creator, log, comparison = Creator(), [], []
    days = sorted(Path("cache").glob("*.json"))
    if len(days) != 8:
        raise ValueError("Run python collect.py to populate eight days of news")
    for i, day in enumerate(days):
        news = json.loads(day.read_text(encoding="utf8"))
        if not news or any(a["published_date"] != day.stem for a in news):
            raise ValueError(day)
        pid = f"round-{i+1}" if i < 5 else f"final-{i-4}"
        mix = creator.plan()
        puzzle, types = creator.generate(news, pid)
        key = evaluate(puzzle, news)
        save(pid, puzzle)
        print(day.stem, mix, scores(puzzle), flush=True)
        if i < 5:
            creator.update(types, puzzle["plays"], key)
            log.append(
                dict(
                    round=i + 1,
                    date=day.stem,
                    solved=scores(puzzle),
                    types=types,
                    before=dict(zip(KINDS, mix)),
                    after=dict(zip(KINDS, creator.plan())),
                    cumulative_hits_over_attempts={
                        p: {
                            k: f"{creator.hits[p,k]}/{creator.trials[p,k]}"
                            for k in KINDS
                        }
                        for p in LIMITS
                    },
                )
            )
            save("improvement_log", log)
        else:
            baseline, _ = Creator().generate(news, "baseline")
            evaluate(baseline, news)
            comparison.append(
                dict(date=day.stem, initial=scores(baseline), learned=scores(puzzle))
            )
    save("comparison", comparison)


if __name__ == "__main__":
    main()
