"""Learn a clue mix from attempts and construct a daily puzzle."""

import itertools
from collections import Counter, namedtuple

from .grid import LayoutError, construct
from .player import LIMITS

Source = namedtuple("Source", "topic title url date")
KINDS = ("headline", "sports", "entertainment", "current_affairs")


def candidates(news):
    for a in news:
        source = Source(a["topic"], a["title"], a["url"], a["published_date"])
        for c in a["options"]:
            kind = "headline" if c["headline"] else source.topic
            yield c["quality"], kind, source, c["answer"], c["clue"]


class Creator:
    def __init__(self):
        self.hits, self.trials = Counter(), Counter()

    def predict(self, mix):
        """Posterior means with a Beta(1/2,1/2) prior for each reader and clue family."""
        return {
            p: sum(
                n * (self.hits[p, k] + 0.5) / (self.trials[p, k] + 1)
                for n, k in zip(mix, KINDS)
            )
            for p in LIMITS
        }

    def plans(self):
        def loss(mix):
            if not self.trials:
                return sum((n - 2) ** 2 for n in mix)
            return sum((v - 5.5) ** 2 for v in self.predict(mix).values())

        return sorted(
            (m for m in itertools.product(range(1, 6), repeat=4) if sum(m) == 8),
            key=loss,
        )

    def plan(self):
        return self.plans()[0]

    def update(self, types, plays, key):
        for run in plays:
            for attempt in run["attempts"]:
                wid = attempt["word"]
                pair = run["persona"], types[wid]
                self.trials[pair] += 1
                self.hits[pair] += int(attempt["guess"] == key[wid])

    def generate(self, news, pid, fixed=None):
        # Only construction constraints can trigger a fallback. Never retry after play.
        pool = list(candidates(news))
        for mix in ([fixed] if fixed else self.plans()):
            if any(
                len({a for _, t, a, _, _ in pool if t == k}) < n
                for k, n in zip(KINDS, mix)
            ):
                continue
            try:
                grid, words, types = construct(pool, dict(zip(KINDS, mix)))
                break
            except LayoutError:
                continue
        else:
            raise LayoutError(f"No feasible layout for {pid}")
        return (
            dict(
                puzzle_id=pid,
                news_date=news[0]["published_date"],
                grid=grid,
                words=words,
            ),
            types,
        )
