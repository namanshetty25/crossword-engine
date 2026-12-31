"""Fixed reading and guessing policy. No import from the creator or grader."""

import re
from collections import defaultdict
from dataclasses import dataclass

LIMITS = {"sports_fan": 3, "entertainment_fan": 4, "current_affairs_fan": 6}


@dataclass(frozen=True)
class Slot:
    id: str
    clue: str
    cells: tuple


def tokens(text):
    return re.findall(r"[\w]+", text.lower())


def reader(articles, persona):
    for a in articles:
        yield a["title"]
        if persona == a["topic"] + "_fan":
            yield a["body"]


def play(slots, texts, limit, submit):
    """Index contexts on either side of every potential fill in today's reading."""
    index = defaultdict(list)
    vocabulary = set()
    for text in texts:
        seq = tokens(text)
        for i, word in enumerate(seq):
            if re.fullmatch("[a-z]{3,9}", word):
                vocabulary.add(word.upper())
                index[word.upper()].append(
                    (seq[max(0, i - 5) : i][::-1], seq[i + 1 : i + 6])
                )

    known = {}

    def propose(slot):
        left, right = slot.clue.split("___")
        before, after = tokens(left)[::-1][:5], tokens(right)[:5]
        mask = "".join(known.get(c, ".") for c in slot.cells)
        matches = sorted(w for w in vocabulary if re.fullmatch(mask, w))

        def prefix(a, b):
            for j, (x, y) in enumerate(zip(a, b)):
                if x != y:
                    return j
            return min(len(a), len(b))

        scores = [
            (max(prefix(before, l) + prefix(after, r) for l, r in index[w]), w)
            for w in matches
        ]
        scores.sort(reverse=True)
        if (
            scores
            and scores[0][0] >= 2
            and (len(scores) == 1 or scores[0][0] > scores[1][0])
        ):
            return scores[0]
        if len(matches) == 1 and len(mask) - mask.count(".") >= 2:
            return 1, matches[0]
        return 0, ""

    remaining = list(slots)
    attempts, streak, solved = [], 0, 0
    while remaining and streak < limit:
        options = [(propose(s), s) for s in remaining]
        (_, guess), slot = max(options, key=lambda x: x[0][0])
        remaining.remove(slot)
        attempts.append(dict(word=slot.id, guess=guess))
        if submit(slot.id, guess):
            known.update(zip(slot.cells, guess))
            streak = 0
            solved += 1
        else:
            streak += 1
    return dict(attempts=attempts, gave_up=streak >= limit, words_solved=solved)
