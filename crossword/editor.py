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
    # Reject syndicated foreign-language passages in this English edition.
    if (
        len(
            re.findall(
                r"\b(?:el|la|los|las|de|del|desde|una|que|para|en|con|les|des|et|le|aux)\b",
                span,
                re.I,
            )
        )
        >= 2
    ):
        return
    if rule in {"initial", "role"}:
        return
    if re.search(
        r"[\[\]{}|]|\d+ and [A-Z]\w+ [A-Z]\w+ \d+ off|\b(?:later|then|meanwhile|earlier),",
        span,
        re.IGNORECASE,
    ):
        return
    if answer in {
        "ACTOR",
        "ACTRESS",
        "FORMER",
        "UNION",
        "MINISTER",
        "GROUP",
        "OFFICIAL",
        "FILM",
        "FILMS",
        "LEADER",
        "DIRECTOR",
        "NEW",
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
    names = re.findall(r"\b[A-Z][a-z]{4,}\b", span)
    if re.search(
        r"\b(?:not unprecedented|on the other hand|my life|the first buyer|from various quarters|for quite some now)\b",
        span,
        re.I,
    ):
        return
    if len(names) != len(set(names)) or re.search(
        r"\b(?:studied|married|graduated|born)\b", span, re.I
    ):
        return
    seen = set()

    def valid(text):
        return (
            text
            and text not in seen
            and len(text) <= 86
            and text.count("‘") == len(re.findall(r"’(?!\w)", text))
            and not re.search(
                r"\b(?:new version|various quarters|the film|the house|the bill|the ban|the episode|the trust|the company|such a move|the meeting|the league|the next|the interaction|the email|the first season)\b",
                text,
                re.I,
            )
            and not re.search(r"\b(?:and|or) [A-Z]{2,} \d+.*%", text)
            and not re.search(r"\b(?:a|an|the|his|her) ___$", text, re.I)
            and 5 <= len(text.split()) <= 14
            and not re.fullmatch(r"The [A-Z] in [A-Z]+", text)
            and not re.search(
                r"\b(?:in 20(?:0\d|1\d|2[0-5])|on the work front|my|his|her|our|the incident)\b",
                text,
                re.I,
            )
            and not re.search(r"\b\w+\s+[A-Z]\.$", text)
            and (
                "___" not in text
                or re.search(
                    r"\b[a-z]{3,}(?:ed|ing|es|s)\b|\b(?:will|has|had|have|was|were|is|are|won|got|hit|led|put|made|took|left|lost|set|saw|held|told|said|met|cut|bid|win|draw|to|ban|push|launch|polls|attack|exit|return|award|vote|trial|deal|plot|clash|final)\b|\d",
                    text,
                )
            )
            and not re.fullmatch(
                r"(?:[A-Z]\S* )*(?:[Cc]aptain|[Oo]pener|[Pp]resident|[Cc]oach|[Dd]irector|[Mm]inister|CEO|[Aa]ctor|[Ss]inger|[Ll]eader) [A-Z]\w+ ___",
                text,
            )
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
        if valid(text) and not (
            len(text) > 76
            and any(v.count("___") == 1 and len(v) + 15 < len(text) for v in seen)
            and "___" in text
        ):
            seen.add(text)
            yield Version(text, style, source, rule)

    # Restore the source's syntax where the extractor replaced a subject.
    masked = re.sub(
        r"\b" + answer + r"\b", "___", span.rstrip("."), flags=re.IGNORECASE
    )
    # Prefer the action to a generic framing phrase or a trailing aside.
    core = re.sub(
        r"^(?:How |Why |On the work front, |Taking to [A-Za-z]+, )(?=[A-Z_])",
        "",
        masked,
    )
    core = re.sub(
        r", (?:led by|alongside|respectively|ahead of|after|according to)\b.*$",
        "",
        core,
    )
    core = re.sub(r"\b(?:hard-fought |the upcoming )", "", core)
    core = core.replace("the ongoing ", "the ")
    # Resolve generic references only with an explicit matching headline phrase.
    for noun in (
        "incident",
        "auction",
        "series",
        "tournament",
        "election",
        "match",
        "concert",
        "festival",
    ):
        label = re.search(r"\b([A-Z][a-zA-Z]+) " + noun + r"\b", title)
        if label and label[1] not in ("The", "This", "In", "After"):
            core = core.replace("the " + noun, "the " + label[0])
    # Preserve the named subject and agent when shortening a passive credit.
    credit = re.fullmatch(
        r"Produced by [^,]+, (.+?) has been (helmed|directed|written) by (.+)", core
    )
    if credit:
        core = f"{credit[1]} was {credit[2]} by {credit[3]}"
    core = core.replace("appeared in the latest episode of ", "appeared on ")
    if core != masked and core.count("___") == 1:
        yield from add(core, "compact")
    if masked.count("___") == 1:
        yield from add(masked, "direct")
    yield from add(clue, "direct" if "___" in clue else "question")
    if rule in ("first", "surname"):
        tail = clue.partition(", who ")[2]
        if (
            len(terms(tail)) >= 4
            and len(tail.split()) >= 5
            and re.search(r"\b[A-Z][a-z]+\b", tail)
        ):
            label = "first name" if rule == "first" else "surname"
            yield from add(f"Who {tail}? ({label})", "indirect")
    # An independent mention in the full headline can give more context.
    full = re.sub(r"\b" + answer + r"\b", "___", title, flags=re.IGNORECASE)
    if full.count("___") == 1 and not re.search(r"[;:|]|[?].+", full):
        yield from add(full, "direct", title)
    if "___" not in masked:
        return
    # Keep a complete opening clause, never a detached name or trailing aside.
    first = masked.split(", ")[0]
    if (
        first != masked
        and "___" in first
        and not first.startswith(
            ("As ", "While ", "After ", "With ", "When ", "In ", "On ")
        )
    ):
        if len(first.split()) >= 6 and not re.search(
            r"\b(?:said|including|between|from|as|such|like|named|called)$", first
        ):
            yield from add(first, "compact")
    # Remove an introductory date or place only when the remaining clause stands alone.
    match = re.match(r"^(?:On|In|At) [^,]{2,24}, ([A-Z].+)$", masked)
    if match and "___" in match[1]:
        yield from add(match[1], "compact")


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
