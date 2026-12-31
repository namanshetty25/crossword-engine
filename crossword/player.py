"""A fixed retrieval player. The grading callback returns a single bit."""

import re
from collections import Counter, defaultdict
from dataclasses import dataclass
from math import log

LIMITS = {"sports_fan": 3, "entertainment_fan": 4, "current_affairs_fan": 6}


@dataclass(frozen=True)
class Slot:
    id: str
    clue: str
    cells: tuple


STOP = set(
    [
        "the",
        "for",
        "and",
        "are",
        "his",
        "her",
        "was",
        "has",
        "had",
        "were",
        "have",
        "that",
        "their",
        "from",
        "this",
        "they",
        "with",
        "its",
        "said",
        "into",
        "but",
        "not",
        "who",
        "how",
        "she",
        "out",
        "why",
        "about",
        "which",
        "what",
        "where",
        "did",
        "does",
        "when",
        "over",
        "than",
        "will",
        "after",
        "before",
        "some",
        "also",
        "you",
        "your",
        "him",
        "whose",
        "name",
        "first",
        "last",
        "surname",
        "which",
        "initials",
        "place",
        "city",
        "country",
        "company",
        "team",
        "organisation",
        "group",
        "this",
        "during",
        "more",
        "only",
        "one",
        "been",
        "those",
        "other",
        "says",
        "just",
        "could",
        "would",
        "should",
        "these",
        "there",
        "while",
        "then",
        "year",
        "now",
        "most",
        "very",
        "like",
        "them",
        "can",
        "new",
        "all",
        "our",
        "two",
    ]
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
    """A fresh sparse BM25 index over the permitted passages for one play."""

    def __init__(self, contexts, vectors=None):
        from .semantic import key, passage

        self.lines = []
        self.index = defaultdict(list)
        self.names = Counter()
        self.lexicon = defaultdict(set)
        for line in contexts:
            bag = {w.lower() for w in line if "~" not in w}
            if not bag:
                continue
            for w in bag:
                self.index[w].append(len(self.lines))
            for w in line:
                if w.isalpha() and w.istitle():
                    self.names[w.upper()] += 1
                    if self.names[w.upper()] > 1 or any(
                        w in t.split("~") for t in line if "~" in t
                    ):
                        self.lexicon[len(w)].add(w.upper())
            self.lines.append(
                (line, bag, vectors.get(key(passage(line))) if vectors else None)
            )
        self.avg = sum(len(b) for _, b, _ in self.lines) / max(1, len(self.lines))

    def rank(self, slot, qvec=None):
        from .semantic import similarity

        initial = re.fullmatch(r"The ([A-Z]) in ([A-Z]+)", slot.clue)
        query = sorted({w.lower() for w in terms(slot.clue)})
        weights = {
            w: log(
                1
                + (len(self.lines) - len(self.index[w]) + 0.5)
                / (len(self.index[w]) + 0.5)
            )
            for w in query
        }
        total = sum(weights.values()) or 1
        candidates = {i for w in query for i in self.index[w]}
        # Semantic retrieval may find evidence with no exact term overlap.
        if qvec is not None and not initial:
            candidates.update(
                i
                for i, (_, _, v) in enumerate(self.lines)
                if similarity(qvec, v) > 0.51
            )
        votes = defaultdict(list)
        for i in sorted(candidates):
            line, bag, vec = self.lines[i]
            common = [w for w in query if w in bag]
            coverage = sum(weights[w] for w in common) / total
            # TF=1 because the offline reader stores sets, not raw token counts.
            norm = 2.2 / (1 + 1.2 * (0.25 + 0.75 * len(bag) / self.avg))
            semantic = max(0, similarity(qvec, vec))
            support = 0.56 * coverage + 0.20 * min(1, coverage * norm) + 0.24 * semantic
            if not initial and support < 0.16:
                continue
            pairs = [item.split("~") for item in line if "~" in item]
            for w in line:
                if len(w) != len(slot.cells) or not w.isalpha() or w.lower() in weights:
                    continue
                if initial:
                    if not w.startswith(initial[1]):
                        continue
                    score = 0.46 + 0.05 * norm + 0.12 * semantic
                else:
                    linked = any(
                        w in pair and any(t.lower() in weights for t in pair)
                        for pair in pairs
                    )
                    score = support * (1 if w[0].isupper() else 0.64) + 0.17 * linked
                votes[w.upper()].append(score)
        return sorted(
            ((max(v) + min(0.08, 0.025 * (len(v) - 1)), w) for w, v in votes.items()),
            reverse=True,
        )


def play(slots, contexts, limit, submit, *, vectors=None, trace=None, crossings=True):
    """Return exactly the assignment's play schema. Diagnostics go to a separate list."""
    from .semantic import key, question

    memory = Memory(contexts, vectors)
    ranks = {
        s.id: memory.rank(s, vectors.get(key(question(s.clue))) if vectors else None)
        for s in slots
    }
    known = {}

    def propose(slot):
        mask = "".join(known.get(c, ".") for c in slot.cells)
        letters = len(mask) - mask.count(".")

        def fits(w):
            return all(a == "." or a == b for a, b in zip(mask, w))

        options = [(score, w) for score, w in ranks[slot.id] if fits(w)]
        if not options:
            if letters >= 2:
                possible = [
                    w
                    for w in memory.lexicon[len(mask)]
                    if fits(w) and w.lower() not in slot.clue.lower()
                ]
                if len(possible) == 1:
                    return 0.4, possible[0], mask, 1
            return 0, "", mask, 0
        score, word = options[0]
        gap = score - options[1][0] if len(options) > 1 else score
        # Abstain on ties; crossing evidence can resolve equal support or a weak match.
        confidence = score + 0.12 * min(gap, 0.5) + 0.08 * min(letters, 3)
        guess = word if gap >= 0.018 and confidence >= 0.46 else ""
        return confidence if guess else 0, guess, mask, len(options)

    cold = {s.id: propose(s)[1] for s in slots}
    remaining = list(slots)
    attempts = []
    streak = solved = 0
    while remaining and streak < limit:
        (confidence, guess, mask, n), slot = max(
            ((propose(s), s) for s in remaining), key=lambda x: x[0][0]
        )
        remaining.remove(slot)
        attempts.append(dict(word=slot.id, guess=guess))
        correct = bool(submit(slot.id, guess))
        if trace is not None:
            trace.append(
                dict(
                    word=slot.id,
                    guess=guess,
                    mask=mask,
                    confidence=round(confidence, 4),
                    unassisted=cold[slot.id],
                    candidates=n,
                    prior_misses=streak,
                    outcome="hit" if correct else "wrong" if guess else "blank",
                )
            )
        if correct:
            if crossings:
                known.update(zip(slot.cells, guess))
            solved += 1
            streak = 0
        else:
            streak += 1
    return dict(attempts=attempts, gave_up=streak >= limit, words_solved=solved)
