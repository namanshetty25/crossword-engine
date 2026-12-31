"""Build a common, seeded set of boards without access to any player outcomes."""

import re
from collections import Counter
from dataclasses import dataclass
from random import Random

from .creator import KINDS, candidates
from .editor import catalogue
from .grid import LayoutError, construct, path
from .learning import Evidence
from .player import LIMITS


@dataclass
class Board:
    grid: list
    words: list
    types: dict
    versions: tuple
    rows: dict
    quality: float
    bridge: float

    @property
    def mix(self):
        return tuple(list(self.types.values()).count(k) for k in KINDS)

    def puzzle(self, pid):
        return dict(
            puzzle_id=pid,
            news_date=self.words[0]["source"]["published_date"],
            grid=self.grid,
            words=self.words,
        )


def intersections(words):
    occupied = {}
    edges = [{} for _ in words]
    for i, w in enumerate(words):
        for k, cell in enumerate(
            path((w["row"], w["col"]), int(w["direction"] == "down"), len(w["answer"]))
        ):
            if cell in occupied:
                j, z = occupied[cell]
                edges[i][j] = k
                edges[j][i] = z
            occupied[cell] = (i, k)
    return edges


def wordings(versions, baseline, links):
    """Pair identical layouts with different phrasing and degrees of support."""
    yield baseline
    for style in ("question", "compact", "indirect", "direct"):
        yield tuple(
            next((x for x in choices if x.style == style), default)
            for choices, default in zip(versions, baseline)
        )
    # Put harder variants on well-checked words and preserve entry points.
    yield tuple(
        max(v, key=lambda x: x.style in ("compact", "indirect")) if len(n) > 1 else v[0]
        for v, n in zip(versions, links)
    )


def decorate(layout, table, stats):
    grid, words, types = layout
    answers = {w["answer"] for w in words}
    links = intersections(words)
    choices = []
    original = []
    for w in words:
        options = table[w["source"]["url"], w["answer"]]
        clean = tuple(
            v
            for v in options
            if not answers.intersection(re.findall("[A-Z]+", v.text.upper()))
        )
        if not clean:
            return
        choices.append(clean)
        original.append(next((v for v in clean if v.text == w["clue"]), clean[0]))
    # One bridge is a letter shared between a headline and a deeper fact.
    bridge = sum(
        types[w["id"]] == "headline" and types[words[j]["id"]] != "headline"
        for i, w in enumerate(words)
        for j in links[i]
    )
    seen = set()
    cache = {}
    for versions in wordings(choices, tuple(original), links):
        if versions in seen:
            continue
        seen.add(versions)
        changed = [dict(w, clue=v.text) for w, v in zip(words, versions)]
        rows = {p: [] for p in LIMITS}
        for p in rows:
            for i, (w, v) in enumerate(zip(words, versions)):
                if (p, i, v) not in cache:
                    cache[p, i, v] = stats.describe(w, v, p, links[i])
                rows[p].append(cache[p, i, v])
        styles = Counter(v.style for v in versions)
        quality = (
            len(styles) * 0.4
            - 0.3 * max(0, styles["direct"] - 5)
            - sum(abs(len(v.text.split()) - 8) for v in versions) / 40
            - 0.5 * max(0, sum(v.rule == "initial" for v in versions) - 1)
        )
        yield Board(grid, changed, types, versions, rows, quality, bridge)


def menu(news, seed):
    rng = Random(f"{news[0]['published_date']}:{seed}")
    table = catalogue(news)
    stats = Evidence(news)
    pool = [
        (q + rng.uniform(-0.9, 0.9), t, a, w, c)
        for q, t, a, w, c in candidates(news)
        if (a.url, w) in table and any(v.text == c for v in table[a.url, w])
    ]
    available = Counter(t for _, t, *_ in pool)
    # Rotate the specialist with an extra detail to avoid a built-in audience preference.
    plans = [(2, 2, 2, 2), (5, 1, 1, 1), (4, 2, 1, 1), (4, 1, 2, 1), (4, 1, 1, 2)]
    for n in (3, 6, 7, 1):
        extra = [(8 - n) // 3] * 3
        for k in rng.sample(range(3), (8 - n) % 3):
            extra[k] += 1
        plans.append((n, *extra))
    boards = []
    for mix in plans:
        if any(available[k] < n for k, n in zip(KINDS, mix)):
            continue
        try:
            layout = construct(pool, dict(zip(KINDS, mix)), attempts=4, keep=2)
        except LayoutError:
            continue
        boards.extend(decorate(layout, table, stats))
    if not boards:
        raise LayoutError("No layout available on " + news[0]["published_date"])
    return boards


def by_mix(boards, mix):
    """Match a control's requested allocation or log the nearest feasible allocation."""
    return min(boards, key=lambda b: sum((x - y) ** 2 for x, y in zip(b.mix, mix)))
