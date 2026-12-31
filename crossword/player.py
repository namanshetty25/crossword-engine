"""A fixed retrieval player. The grading callback returns a single bit."""

from collections import Counter, defaultdict
from dataclasses import dataclass
from math import log
import re

LIMITS = {"sports_fan": 3, "entertainment_fan": 4, "current_affairs_fan": 6}


@dataclass(frozen=True)
class Slot:
    id: str
    clue: str
    cells: tuple


STOP = set(
    """the for and are his her was has had were have that their from this they with its said into but not who how she out why about which what where did does when over than will after before some also you your him whose name first last surname which initials place city country company team organisation group this during more only one been those other says just could would should these there while then year now most very like them can new all our two""".split()
)


def terms(text):
    return {
        w
        for w in re.findall(r"[a-zA-Z0-9]+", text)
        if len(w) > 2 and w.lower() not in STOP
    }


def index_text(text):
    """Store unordered terms, dropping word order and function words."""
    # Preserve adjacent name pairs. "Jack Black" is stronger evidence than
    # the word "Black" somewhere in a story about Jack.
    pairs = {
        x + "~" + y
        for x, y in re.findall(
            r"(?=\b([A-Z][a-zA-Z]{2,})\s+([A-Z][a-zA-Z]{2,})\b)", text
        )
    }
    return sorted(terms(text) | pairs, key=lambda w: (w.lower(), w))


def reading(article):
    return dict(
        headline=index_text(article["title"]),
        body=[
            index_text(s)
            for s in re.split(r"(?<=[.!?])\s+|\n", article["body"])
            if len(s) > 5
        ],
    )


def reader(articles, persona):
    for a in articles:
        yield a["reading"]["headline"]
        if persona == a["topic"] + "_fan":
            yield from a["reading"]["body"]


class Memory:
    def __init__(self, contexts):
        self.lines = []
        self.df = Counter()
        self.index = defaultdict(list)
        for line in contexts:
            bag = {w.lower() for w in line if "~" not in w}
            self.df.update(bag)
            for w in bag:
                self.index[w].append(len(self.lines))
            self.lines.append((line, bag))

    def rank(self, slot):
        initial = re.fullmatch(r"The ([A-Z]) in ([A-Z]+)", slot.clue)
        if initial:
            votes = Counter()
            for i in self.index[initial[2].lower()]:
                for word in self.lines[i][0]:
                    if (
                        word.startswith(initial[1])
                        and len(word) == len(slot.cells)
                        and word.isalpha()
                        and word != initial[2]
                    ):
                        votes[word.upper()] += 1
            return sorted(
                ((0.58 + 0.05 * min(5, n), w) for w, n in votes.items()), reverse=True
            )
        query = {w.lower() for w in terms(slot.clue)}
        weights = {
            w: 1 + log((1 + len(self.lines)) / (1 + self.df[w])) for w in sorted(query)
        }
        total = sum(weights.values()) or 1
        votes = defaultdict(list)
        for i in sorted({n for w in query for n in self.index[w]}):
            line, bag = self.lines[i]
            common = bag & query
            if len(common) < 2:
                continue
            coverage = sum(weights[w] for w in sorted(common)) / total
            if coverage < 0.38:
                continue
            # A short passage explaining many rare clue terms is strongest.
            strength = coverage * (0.78 + 0.22 * len(common) / len(bag))
            for word in line:
                if (
                    len(word) == len(slot.cells)
                    and word.isalpha()
                    and word.lower() not in query
                ):
                    linked = any(
                        word in pair.split("~")
                        and any(t.lower() in query for t in pair.split("~"))
                        for pair in line
                        if "~" in pair
                    )
                    votes[word.upper()].append(
                        strength * (1 if word[0].isupper() else 0.68) + 0.16 * linked
                    )
        return sorted(
            ((max(v) + min(0.08, 0.025 * (len(v) - 1)), w) for w, v in votes.items()),
            reverse=True,
        )


def play(slots, contexts, limit, submit):
    memory = Memory(contexts)
    rankings = {s.id: memory.rank(s) for s in slots}
    known = {}

    def propose(slot):
        options = [
            (score, w)
            for score, w in rankings[slot.id]
            if all(
                c not in known or known[c] == letter for c, letter in zip(slot.cells, w)
            )
        ]
        if not options:
            return 0, ""
        score, word = options[0]
        margin = score - options[1][0] if len(options) > 1 else score
        if score < 0.46 or margin < 0.012:
            return 0, ""
        return score + 0.12 * margin, word

    remaining = list(slots)
    attempts = []
    streak = solved = 0
    while remaining and streak < limit:
        (_, guess), slot = max(
            ((propose(s), s) for s in remaining), key=lambda x: x[0][0]
        )
        remaining.remove(slot)
        attempts.append(dict(word=slot.id, guess=guess))
        if submit(slot.id, guess):
            known.update(zip(slot.cells, guess))
            streak = 0
            solved += 1
        else:
            streak += 1
    return dict(attempts=attempts, gave_up=streak >= limit, words_solved=solved)
