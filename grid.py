"""Connected placement by backtracking in a movable 9 by 9 bounding box."""

import re
from collections import Counter


def path(start, axis, size):
    r, c = start
    return tuple((r + axis * i, c + (1 - axis) * i) for i in range(size))


def construct(pool, target):
    # Each pool entry is (quality, type, source, answer, clue).
    budget = 5000
    visible = {item: set(re.findall("[A-Z]+", item[-1].upper())) for item in pool}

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
                        + 4 * crosses
                        - 2 * topics[source.topic]
                        + need[kind] * 0.3
                    )
                    options.append((score, item, cells, a))
        for _, item, cells, a in sorted(options, reverse=True):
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

    result = search({}, {}, [], Counter(target), set(), set(), Counter())
    if not result:
        raise ValueError(f"No connected layout within search budget for {target}")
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
