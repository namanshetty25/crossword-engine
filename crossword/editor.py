"""Make source-preserving alternatives. The editor is never given a reader index."""

import re
from collections import Counter
from dataclasses import dataclass

from .player import terms


@dataclass(frozen=True)
class Version:
    text: str
    style: str
    evidence: str
    rule: str


def variants(option, title):
    """Use only spans and transformations supported by the same story."""
    answer, clue, span = (option[k] for k in ("answer", "clue", "evidence"))
    rule = option["rule"]
    if re.search(
        r"[\[\]{}|]|\d+ and [A-Z]\w+ [A-Z]\w+ \d+ off|\b(?:later|then|meanwhile|earlier),",
        span,
        re.IGNORECASE,
    ):
        return
    if answer in {
        "INSIDE",
        "DESPITE",
        "AFTER",
        "BEFORE",
        "HERE",
        "WHY",
        "SINCE",
        "EVEN",
        "DURING",
        "WITHOUT",
        "BEHIND",
        "AMONG",
        "SCENE",
        "ABOUT",
        "ABOVE",
        "AGAINST",
        "ACROSS",
        "AMID",
        "UNDER",
        "WITHIN",
        "UNTIL",
        "THOUGH",
        "PLUS",
        "THROUGH",
        "BEYOND",
        "OVER",
        "MORE",
        "AMIDST",
    }:
        return
    seen = set()

    def valid(text):
        return (
            text
            and text not in seen
            and len(text) <= 113
            and answer not in re.sub("[^A-Z]", "", text.upper())
            and not re.search(
                r"\b(?:Rs|Dr|Mrs|Mr|Ms|Prof|St|vs|No|and|the|a|to|of|for|with|is|in|on|at|from|by|or)[.?]?$",
                text,
            )
            and not re.search(
                r"\b(?:aka|click here|read also|also read|live updates|watch online)\b",
                text,
                re.IGNORECASE,
            )
        )

    def add(text, style, source=span):
        if valid(text):
            seen.add(text)
            yield Version(text, style, source, rule)

    if rule == "initial":
        m = re.search(r"\(([A-Z]+)\)", span)
        if not m:
            return
        key = m[1]
        start = list(re.finditer(r"\b[A-Z][A-Za-z-]*\b", span[: m.start()]))[-len(key)]
        phrase = span[start.start() : m.start()].strip()
        blank = re.sub(r"\b" + answer + r"\b", "___", phrase, flags=re.IGNORECASE)
        if "___" in blank:
            yield from add(f"{blank} ({key})", "direct")
            yield from add(f"{blank}", "compact")
        yield from add(clue, "indirect")
        return
    # Restore the source's syntax where the extractor replaced a subject.
    masked = re.sub(
        r"\b" + answer + r"\b", "___", span.rstrip("."), flags=re.IGNORECASE
    )
    if masked.count("___") == 1:
        yield from add(masked, "direct")
    yield from add(clue, "direct" if "___" in clue else "question")
    if rule in ("first", "surname"):
        tail = clue.partition(", who ")[2]
        if len(terms(tail)) >= 4 and len(tail.split()) >= 5:
            label = "first name" if rule == "first" else "surname"
            yield from add(f"Who {tail}? ({label})", "indirect")
    # An independent mention in the full headline can give more context.
    full = re.sub(r"\b" + answer + r"\b", "___", title, flags=re.IGNORECASE)
    if full.count("___") == 1 and not re.search(r"[;:|]|[?].+", full):
        yield from add(full, "direct", title)
    if "___" not in masked:
        return
    # Preserve a short noun phrase around the blank. Keep complete name pairs,
    # including titles and proper names, without inventing an occupation.
    for part in re.split(r", | — | – |; |: ", masked):
        if "___" not in part or part == masked or len(terms(part)) < 3:
            continue
        if re.search(
            r"\b(and|as|of|to|the|in|for|his|her|after)$", part, re.IGNORECASE
        ):
            continue
        if not part[0].islower():
            yield from add(part, "compact")
    m = re.search(r"(?:\b[A-Z][\w-]* +){0,3}___(?: +[A-Z][\w-]*){0,3}", masked)
    if (
        m
        and len(terms(m[0])) >= 2
        and len(m[0].split()) >= 4
        and not re.match(r"^(The|When|For|But|While|How|Why|And|In|From) ", m[0])
    ):
        yield from add(m[0], "compact")


def catalogue(news):
    table = {}
    for article in news:
        for opt in article["options"]:
            versions = tuple(variants(opt, article["title"]))
            if versions:
                table[article["url"], opt["answer"]] = versions
    return table


class Editor:
    """Estimate the risk of an unhelpful style, with shrinkage toward neutrality."""

    def __init__(self):
        self.n = Counter()
        self.failures = Counter()

    def observe(self, style, outcome, accessible):
        # Unread facts are expected to be hard. Penalise misleading wording
        # across all readers, and abstentions when the fact was accessible.
        if not accessible and outcome != "wrong":
            return
        self.n[style] += 1
        self.failures[style] += int(outcome != "hit")

    def penalty(self, style):
        return (self.failures[style] + 1) / (self.n[style] + 5)

    def report(self):
        return {
            s: dict(
                evidence=self.n[s],
                failures=self.failures[s],
                risk=round(self.penalty(s), 4),
            )
            for s in sorted(self.n)
        }
