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
        )
        yield Board(grid, changed, types, versions, rows, quality, bridge)


def menu(news, seed):
    rng = Random(f"{news[0]['published_date']}:{seed}")
    table = catalogue(news)
    stats = Evidence(news)
    pool = [
        (
            q + rng.uniform(-0.9, 0.9) - 0.09 * max(0, len(v.text.split()) - 9),
            t,
            a,
            w,
            v.text,
        )
        for q, t, a, w, c in candidates(news)
        if (a.url, w) in table
        for v in [
            min(
                table[a.url, w],
                key=lambda v: (
                    len(v.text.split()) > 11,
                    v.style != "compact",
                    v.text != c,
                    len(v.text),
                ),
            )
        ]
    ]
    available = {k: len({a.url for _, t, a, _, _ in pool if t == k}) for k in KINDS}
    # Rotate the specialist with an extra detail to avoid a built-in audience preference.
    plans = [(2, 2, 2, 2), (5, 1, 1, 1), (4, 2, 1, 1), (4, 1, 2, 1), (4, 1, 1, 2)]
    for n in (3, 6, 7, 1):
        extra = [(8 - n) // 3] * 3
        for k in rng.sample(range(3), (8 - n) % 3):
            extra[k] += 1
        plans.append((n, *extra))
    # Fill missing headline counts with the most balanced feasible allocation.
    # Score feasibility before play. A shortage never relaxes the editorial rules.
    fallbacks = sorted(
        (
            (n, a, b, 8 - n - a - b)
            for n in (2, 3, 4, 5, 6, 7, 8)
            for a in range(9 - n)
            for b in range(9 - n - a)
        ),
        key=lambda m: sum(x * x for x in m[1:]),
    )
    boards = []
    tried = set()
    filled = set()
    for mix in plans + fallbacks:
        if mix in tried or (mix not in plans and mix[0] in filled):
            continue
        tried.add(mix)
        if any(available[k] < n for k, n in zip(KINDS, mix)):
            continue
        try:
            layout = construct(pool, dict(zip(KINDS, mix)), attempts=4, keep=2)
        except LayoutError:
            continue
        choices = list(decorate(layout, table, stats))
        if choices:
            filled.add(mix[0])
            boards.extend(choices)
    if not boards:
        raise LayoutError("No layout available on " + news[0]["published_date"])
    return sorted(boards, key=lambda b: sum((v - 2) ** 2 for v in b.mix))


def by_mix(boards, mix):
    """Match a control's requested allocation or log the nearest feasible allocation."""
    return min(boards, key=lambda b: sum((x - y) ** 2 for x, y in zip(b.mix, mix)))
