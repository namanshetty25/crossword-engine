"""Connected placement by backtracking in a movable 9 by 9 bounding box."""

import re
from collections import Counter


class LayoutError(ValueError):
    """A mix cannot be laid out within the bounded search."""


def path(start, axis, size):
    r, c = start
    return tuple((r + axis * i, c + (1 - axis) * i) for i in range(size))


def construct(pool, target, *, attempts=14, keep=6):
    # Each pool entry is (quality, type, source, answer, clue).
    budget = 0
    availability = Counter(item[1] for item in pool)
    visible = {item: set(re.findall("[A-Z]+", item[-1].upper())) for item in pool}

    def style(item):
        clue = item[-1]
        if "___" in clue:
            return "phrase"
        return clue.split()[0]

    def search(board, axes, placed, need, used, answers, topics):
        nonlocal budget
        budget -= 1
        if budget < 0:
            return
        if len(placed) == 8:
            return placed
        options = []
        for item in pool:
            quality, kind, source, word, _ = item
            if not need[kind] or source in used or word in answers:
                continue
            # A clue must not give away another entry.
            if answers & visible[item] or any(
                word in visible[prev] for prev, _, _ in placed
            ):
                continue
            if any(
                word.rstrip("S") == a.rstrip("S")
                or (min(len(a), len(word)) >= 4 and (word in a or a in word))
                for a in answers
            ):
                continue
            repeated = sum(style(prev) == style(item) for prev, _, _ in placed)

            starts = set()
            if not board:
                starts.add((0, 0, 0))
            for (r, c), ch in board.items():
                if axes[r, c] == 2:
                    continue
                axis = 1 - axes[r, c]
                for i, letter in enumerate(word):
                    if letter == ch:
                        starts.add((r - axis * i, c - (1 - axis) * i, axis))
            for r, c, a in sorted(starts):
                cells = path((r, c), a, len(word))
                if (r - a, c - 1 + a) in board or (
                    r + a * len(word),
                    c + (1 - a) * len(word),
                ) in board:
                    continue
                rows, cols = zip(*board, *cells)
                if max(rows) - min(rows) > 8 or max(cols) - min(cols) > 8:
                    continue
                crosses = 0
                for (y, x), ch in zip(cells, word):
                    if (y, x) in board:
                        if board[y, x] != ch or axes[y, x] != 1 - a:
                            break
                        crosses += 1
                    elif (y + 1 - a, x + a) in board or (y - 1 + a, x - a) in board:
                        break
                else:
                    score = (
                        quality
                        + 5 * crosses
                        - (0.4 if style(item) == "phrase" else 2.4) * repeated
                        - 2 * topics[source.topic]
                        + 14 * need[kind] / availability[kind]
                    )
                    options.append((score, item, cells, a))
        ordered = sorted(options, reverse=True)
        if not placed:
            ordered = ordered[anchor : anchor + 1]
        for _, item, cells, a in ordered:
            if budget < 0:
                break
            _, kind, source, word, _ = item
            result = search(
                board | dict(zip(cells, word)),
                axes | {p: 2 if p in board else a for p in cells},
                placed + [(item, cells, a)],
                need - Counter([kind]),
                used | {source},
                answers | {word},
                topics + Counter([source.topic]),
            )
            if result:
                return result

    def merit(layout):
        counts = Counter(p for _, cells, _ in layout for p in cells)
        # Reward multiple crossing letters per word and even topic coverage.
        checks = [sum(counts[p] > 1 for p in cells) for _, cells, _ in layout]
        styles = Counter(style(item) for item, _, _ in layout)
        topics = Counter(item[2].topic for item, _, _ in layout)
        return (
            sum(item[0] for item, _, _ in layout)
            + sum(min(n, 3) for n in checks)
            - checks.count(1)
            - 2 * max(0, max(topics.values()) - 3)
            - 3 * max(0, styles["The"] - 1)
            + len(styles)
        )

    layouts = []
    for anchor in range(min(attempts, len(pool))):
        budget = 75
        found = search({}, {}, [], Counter(target), set(), set(), Counter())
        if found:
            layouts.append(found)
        if len(layouts) == keep:
            break
    result = max(layouts, key=merit, default=None)
    if not result:
        raise LayoutError(f"No connected layout within search budget for {target}")
    rows, cols = zip(*(p for _, cells, _ in result for p in cells))
    dy = (8 - max(rows) - min(rows)) // 2
    dx = (8 - max(cols) - min(cols)) // 2
    grid = [list("#" * 9) for _ in range(9)]
    numbers, words, types = {}, [], {}
    for item, cells, a in sorted(result, key=lambda x: (x[1][0], x[2])):
        _, kind, source, answer, clue = item
        for (y, x), ch in zip(cells, answer):
            grid[y + dy][x + dx] = ch
        r, c = cells[0]
        key = str(numbers.setdefault((r, c), len(numbers) + 1)) + "AD"[a]
        types[key] = kind
        words.append(
            dict(
                id=key,
                direction=("across", "down")[a],
                row=r + dy + 1,
                col=c + dx + 1,
                answer=answer,
                clue=clue,
                topic=source.topic,
                source=dict(
                    title=source.title, url=source.url, published_date=source.date
                ),
            )
        )
    return ["".join(row) for row in grid], words, types
