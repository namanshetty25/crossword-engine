"""Small-sample calibration and explicit state propagation over an eight-entry grid."""

import math
from collections import Counter
from dataclasses import dataclass
from itertools import product

from .editor import Editor
from .player import LIMITS, terms

BASE = (
    "intercept",
    "readable",
    "specialist",
    "headline",
    "other_title",
    "length",
    "prominence",
    "competition",
    "specificity",
    "direct",
    "indirect",
    "affinity",
    "degree",
)
CROSSING = ("any_letter", "fraction", "elimination", "multiple")


FEATURES = BASE + ("streak",) + CROSSING


def sigmoid(x):
    return 1 / (1 + math.exp(-max(-30, min(30, x))))


def dot(a, b):
    return sum(x * y for x, y in zip(a, b))


def solve_linear(a, b):
    """Eliminate a positive definite matrix (ridge makes each pivot positive)."""
    rows = [row[:] + [y] for row, y in zip(a, b)]
    n = len(rows)
    for i in range(n):
        for j in range(i + 1, n):
            k = rows[j][i] / rows[i][i]
            for t in range(i, n + 1):
                rows[j][t] -= k * rows[i][t]
    result = [0.0] * n
    for i in reversed(range(n)):
        result[i] = (rows[i][-1] - dot(rows[i][i + 1 : n], result[i + 1 :])) / rows[i][
            i
        ]
    return result


def fit(samples, ridge=0.65, prior=None):
    """Refit MAP logistic regression by regularized Newton updates."""
    center = prior or [0.0] * len(FEATURES)
    n = len(center)
    beta = center[:]
    for _ in range(12):
        gradient = [ridge * (c - x) for c, x in zip(center, beta)]
        hessian = [[ridge * int(i == j) for j in range(n)] for i in range(n)]
        for x, y in samples:
            p = sigmoid(dot(x, beta))
            for i, t in enumerate(x):
                if not t:
                    continue
                gradient[i] += (y - p) * t
                scale = p * (1 - p) * t
                for j, u in enumerate(x):
                    hessian[i][j] += scale * u
        step = solve_linear(hessian, gradient)
        beta = [x + y for x, y in zip(beta, step)]
        if max(map(abs, step)) < 1e-6:
            break
    return beta


class Evidence:
    """Creator-side text statistics. No call to the player or the referee."""

    def __init__(self, news):
        self.headlines = Counter()
        self.bodies = {p: Counter() for p in LIMITS}
        self.title_terms = {}
        for a in news:
            title = {t.upper() for t in a["reading"]["headline"] if t.isalpha()}
            self.headlines.update(title)
            self.title_terms[a["url"]] = title
            for line in a["reading"]["body"]:
                self.bodies[a["topic"] + "_fan"].update(
                    t.upper() for t in line if t.isalpha()
                )
        self.vocab = {p: self.headlines + self.bodies[p] for p in LIMITS}

    def describe(self, w, version, persona, links):
        target = w["answer"]
        own = w["topic"] + "_fan" == persona
        title = self.title_terms[w["source"]["url"]]
        query = {t.upper() for t in terms(version.text)}
        seen = self.vocab[persona]
        other = self.headlines[target] > int(target in title)
        available = target in title or own or other
        # Use the same spelling alternatives for every wording of this answer.
        rivals = [s for s in seen if len(s) == len(target) and s != target]
        base = (
            1,
            1 if available else -1,
            int(own),
            int(target in title),
            int(other),
            (len(target) - 6) / 3,
            min(1, math.log1p(seen[target]) / 3),
            math.log1p(len(rivals)) / 6,
            min(1, len(query) / 8),
            int(version.style == "direct"),
            int(version.style == "indirect"),
            len(query & title) / max(1, len(query)),
            (len(links) - 2) / 3,
        )
        return Estimate(base, target, links, rivals, available)


class Estimate:
    """Precompute how each subset of crossing neighbours narrows spelling choices."""

    def __init__(self, base, target, links, rivals, available):
        self.base = base
        self.available = available
        self.neighbours = sum(1 << j for j in links)
        self.bonus = {}
        for flags in product((0, 1), repeat=len(links)):
            active = [j for j, on in zip(links, flags) if on]
            mask = sum(1 << j for j in active)
            count = sum(
                all(s[links[j]] == target[links[j]] for j in active) for s in rivals
            )
            reduction = math.log((1 + len(rivals)) / (1 + count))
            self.bonus[mask] = (
                int(bool(active)),
                len(active) / len(target),
                min(1, reduction / 5),
                int(len(active) > 1),
            )

    def features(self, streak, visible=0, graph=True):
        base = self.base if graph else self.base[:-1] + (0,)
        return base + (min(1, streak / 3),) + self.bonus[visible if graph else 0]


@dataclass(frozen=True)
class Forecast:
    target: float
    mean: float
    stop: float
    lost: float


def forecast(rows, weights, limit, graph=True):
    """Enumerate hit/miss paths. Pick the next estimated easiest remaining word.
    A state's probability depends on verified neighbours, order and consecutive misses.
    """
    n = len(rows)
    scores = []
    for r in rows:
        options = {
            mask: [
                sigmoid(dot(r.features(misses, mask, graph), weights))
                for misses in range(limit)
            ]
            for mask in r.bonus
        }
        scores.append(options)
    target = mean = stop = lost = 0.0
    # Unmerged histories keep different unattempted words separate. At most 255
    # non-terminal states, much smaller than simulating thousands of games.
    stack = [(0, 0, tuple(range(n)), 0, 1.0)]
    while stack:
        solved, hits, remaining, streak, mass = stack.pop()
        if not remaining or streak == limit:
            target += mass * (5 <= hits <= 6)
            stop += mass * (streak == limit)
            mean += mass * hits
            lost += mass * len(remaining)
            continue
        idx = max(
            remaining, key=lambda j: scores[j][solved & rows[j].neighbours][streak]
        )
        p = scores[idx][solved & rows[idx].neighbours][streak]
        rest = tuple(j for j in remaining if j != idx)
        stack.append((solved | 1 << idx, hits + 1, rest, 0, mass * p))
        stack.append((solved, hits, rest, streak + 1, mass * (1 - p)))
    return Forecast(target, mean, stop, lost)


class Policy:
    def __init__(self, editor=True, graph=True):
        self.editor = Editor() if editor else None
        self.graph = graph
        self.weights = [0.0] * len(FEATURES)
        self.samples = []
        self.with_letters = Counter()
        self.surprises = Counter()

    def predict(self, board):
        return {
            p: forecast(board.rows[p], self.weights, limit, self.graph)
            for p, limit in LIMITS.items()
        }

    def score(self, board):
        forecasts = self.predict(board)
        reach = [f.target for f in forecasts.values()]
        # Balance the weakest reader with average reach. Give a small preference
        # to keeping words in play and layouts with usable crossings.
        score = (
            0.7 * sum(reach) / 3
            + 0.3 * min(reach)
            - 0.018 * sum(f.lost for f in forecasts.values()) / 3
        )
        if self.graph:
            score += 0.008 * board.bridge
        if self.editor:
            risk = sum(self.editor.penalty(v.style) for v in board.versions) / 8
            score -= 0.12 * risk
        return score + 0.009 * board.quality

    def select(self, boards):
        if not self.samples:
            return boards[0]  # balanced exploration before feedback
        return max(boards, key=self.score)

    def update(self, board, plays):
        """Reconstruct every training signal from the grid and submitted guesses."""
        index = {w["id"]: i for i, w in enumerate(board.words)}
        for play in plays:
            p = play["persona"]
            solved = streak = 0
            for a in play["attempts"]:
                j = index[a["word"]]
                row = board.rows[p][j]
                visible = solved & row.neighbours
                guess = a["guess"]
                hit = guess == board.words[j]["answer"]
                self.samples.append(
                    (row.features(streak, visible, self.graph), int(hit))
                )
                if visible:
                    self.with_letters[p] += 1
                if self.editor:
                    outcome = "hit" if hit else "wrong" if guess else "blank"
                    self.editor.observe(board.versions[j].style, outcome, row.available)
                if hit:
                    solved |= 1 << j
                    streak = 0
                else:
                    streak += 1
                    if row.available:
                        self.surprises[p] += 1
        self.weights = fit(self.samples)

    def state(self):
        return dict(
            observations=len(self.samples),
            coefficients={k: round(w, 5) for k, w in zip(FEATURES, self.weights)},
            editorial_risk=self.editor.report() if self.editor else {},
            attempts_with_letters=dict(self.with_letters),
            missed_despite_access=dict(self.surprises),
        )
