"""Turn articles into separate linguistic evidence and reader indexes."""

import argparse
import gzip
import json
import re
from collections import Counter
from pathlib import Path

import spacy
from spacy.tokens import DocBin

from crossword.player import reading


def clauses(article):
    # Avoid headlines with publisher boilerplate and dangling pull quotes.
    title = article["title"]
    pieces = re.split(r"[;:]\s+|\s+[–—]\s+", title)
    for text in pieces:
        if 4 <= len(text.split()) <= 22:
            yield True, text
    for line in re.split(r"(?<=[.!?])\s+", article["body"])[:50]:
        if 5 <= len(line.split()) <= 21:
            yield False, line


def parse(nlp, articles, path=None):
    texts = [s for a in articles for _, s in clauses(a)]
    if path and path.exists():
        docs = list(DocBin().from_disk(path).get_docs(nlp.vocab))
        if texts == [d.text for d in docs]:
            return iter(docs)
    docs = list(nlp.pipe(texts, batch_size=64))
    if path:
        DocBin(docs=docs).to_disk(path)
    return iter(docs)


def words(text):
    return re.findall(r"[a-zA-Z]+", text.lower())


DROP = set(
    """that those they their this there our them its your you after when before than meanwhile however today monday tuesday wednesday thursday friday saturday sunday january february march april may june july august september october november december last first next one two three most some other being then even which many despite although former while since now said also every only another during till earlier why how top watch more well here new day better later what where these but just year among time according last another third fourth here once several back such season game match test further huge over all both yesterday part following sunday big""".split()
)


def valid(text):
    return re.fullmatch("[A-Z][a-zA-Z]{2,8}", text) and text.lower() not in DROP


def questions(doc, headline):
    """Each proposed clue has a supporting span and the grammatical rule that made it."""
    text = doc.text.strip().rstrip(".")
    if (
        not text
        or not text[0].isupper()
        or re.search(
            r'[“”"…;|?!]|\b(?:soon|then|he|she|they|him|them|their|we|it|i|this|these|here|there|you|our|also|meanwhile|according|however|earlier|watch|then|that|another|definitely|reportedly|former teammate|aka|her|his|congratulations)\b',
            text,
            re.I,
        )
        or re.search(r"\.\s+[A-Z]|,\s+(?:chose|said|says|adds|added|told)\b", text)
        or text.count("‘") > text.count("’")
        or "(" in text
        or ")" in text
        or len(text) > 120
        or not 5 <= len(text.split()) <= 18
    ):
        return
    root = doc[:].root
    # Turn a leading subject into a question, preserving the factual predicate.
    for ent in doc.ents:
        if ent.start != 0 or ent.end >= len(doc) - 1:
            continue
        if ent.root.dep_ not in ("nsubj", "nsubjpass") or ent.root.head != root:
            continue
        tail = text[ent.end_char :].strip()
        if not re.match(r"[a-z]", tail) or len(tail.split()) < 4:
            continue
        if re.match(r"(?:to|and|or|but|at|in|on|for|of|as|from|with|by) ", tail):
            continue
        if not any(t.pos_ == "PROPN" or t.like_num for t in doc[ent.end :]):
            continue
        if ent[0].text in (
            "Sri",
            "Indian",
            "South",
            "West",
            "North",
            "East",
            "New",
            "Prime",
            "Team",
            "Royal",
            "Chief",
            "President",
            "Minister",
            "State",
            "Mumbai",
            "San",
            "United",
            "Air",
            "The",
            "Reserve",
            "National",
        ):
            continue
        if ent.label_ == "PERSON" and 1 <= len(ent) <= 2 and valid(ent[-1].text):
            if len(ent) == 2 and ent[0].is_title:
                yield (
                    ent[-1].text,
                    f"Surname of {ent[0].text}, who {tail}",
                    "surname",
                    5.2,
                )
                if valid(ent[0].text):
                    yield (
                        ent[0].text,
                        f"First name of {ent[1].text}, who {tail}",
                        "first",
                        4.3,
                    )
            elif len(ent) == 1 and any(
                t.ent_type_ in ("ORG", "GPE", "PERSON") for t in doc[ent.end :]
            ):
                yield ent.text, f"Who {tail}?", "who", 4.9
        if (
            len(ent) == 1
            and valid(ent.text)
            and ent.label_ in ("ORG", "PRODUCT")
            and root.tag_ in ("VBZ", "VBD")
            and not re.search(r"\b(his|her|himself|herself)\b", tail)
        ):
            yield ent.text, f"What {tail}?", "subject", 4.1

    # Invert a simple active sentence ending in a place.
    for ent in doc.ents:
        if (
            root.lemma_
            not in {
                "visit",
                "meet",
                "open",
                "host",
                "arrive",
                "win",
                "launch",
                "hold",
                "build",
            }
            or ent.label_ not in ("GPE", "LOC")
            or len(ent) != 1
            or not valid(ent.text)
        ):
            continue
        if (
            ent.end_char != len(text)
            or ent.start < 4
            or doc[ent.start - 1].text not in ("in", "at")
        ):
            continue
        if (
            root.tag_ not in ("VBD", "VBP", "VBZ")
            or root.i >= ent.start - 1
            or root.i == 0
        ):
            continue
        if any(t.dep_.startswith("aux") for t in root.children) or root.lemma_ == "be":
            continue
        aux = {"VBD": "did", "VBP": "do", "VBZ": "does"}[root.tag_]
        before = doc[: root.i].text
        if before.startswith("The "):
            before = "the " + before[4:]
        rest = doc[root.i + 1 : ent.start - 1].text
        if (
            "," not in text
            and len(rest) > 2
            and any(c.dep_ == "nsubj" for c in root.children)
        ):
            yield ent.text, f"Where {aux} {before} {root.lemma_} {rest}?", "where", 5.4

    # Complete short, contextual phrases as a fallback when inversion is unsafe.
    if re.search(
        r"\b(box office day|early report|know more|who is|who was|what is|news live)\b",
        text,
        re.I,
    ):
        return
    if len(text.split()) > 15 or text.endswith(
        ("DR", "Mr", "Ms", "Mrs", "vs", "etc", "No", "Prof")
    ):
        return
    for tok in doc:
        w = tok.text
        if not valid(w) or tok.pos_ != "PROPN":
            continue
        if tok.i and doc[tok.i - 1].text in ("-", "/"):
            continue
        if tok.i + 1 < len(doc) and doc[tok.i + 1].text in ("-", "/"):
            continue
        if not headline and sum(t.pos_ == "PROPN" for t in doc) < 2:
            continue
        if tok.i == 0 and doc[1].pos_ != "PROPN":
            continue
        quality = (
            2.5 + 0.5 * (tok.ent_type_ in ("PERSON", "GPE", "ORG")) + 0.3 * tok.is_upper
        )
        yield w, text[: tok.idx] + "___" + text[tok.idx + len(w) :], "phrase", quality


def roles(text):
    # Appositive and descriptor phrases, such as "India captain Rohit Sharma".
    job = r"(?:captain|skipper|opener|coach|batter|spinner|bowler|goalkeeper|star|actor|actress|singer|director|filmmaker|producer|founder|chairman|chief|CEO|president|President|Prime Minister|Chief Minister|minister|leader|MP)"
    pattern = rf"\b((?:[A-Z][a-zA-Z]+ ){{1,2}}{job}) ([A-Z][a-z]+) ([A-Z][a-z]+)\b"
    for m in re.finditer(pattern, text):
        role, first, last = m.groups()
        if role.split()[0] in (
            "Housing",
            "The",
            "And",
            "Earlier",
            "As",
            "After",
            "On",
            "For",
            "At",
            "In",
            "By",
            "With",
            "When",
            "From",
            "Former",
            "While",
            "Meanwhile",
            "His",
            "This",
            "But",
            "Not",
            "Her",
            "That",
            "It",
            "Of",
            "An",
        ):
            continue
        if not valid(first) or not valid(last):
            continue
        if text[m.end() :].startswith("-"):
            continue
        if (
            text[m.end() :].startswith(" ")
            and text[m.end() + 1 : m.end() + 2].isupper()
        ):
            continue
        prefix = re.search(
            r"\b(?:former|ex|then|acting|interim|outgoing|incoming) $",
            text[: m.start()],
            re.I,
        )
        suffix = re.match(r" (?:da|de|dos|van|von|del|di) [A-Z][a-z]+", text[m.end() :])
        start = prefix.start() if prefix else m.start()
        end = m.end() + (suffix.end() if suffix else 0)
        clue = text[start : m.start(3)] + "___" + text[m.end() : end]
        yield last, clue[0].upper() + clue[1:], text[start:end]


def suspicious(word, counts):
    """Drop isolated transpositions of common spellings, without guessing a correction."""
    w = word.lower()
    if counts[w] > 1 or len(w) < 4:
        return False
    return any(
        counts[w[:i] + w[i : i + 2][::-1] + w[i + 2 :]] >= 2 for i in range(len(w) - 1)
    )


def extract(article, docs):
    options = {}
    for n, (headline, span) in enumerate(clauses(article)):
        doc = next(docs)
        for word, clue, rule, base in questions(doc, headline):
            if word.lower() in "".join(words(clue)) or (
                not headline and word.lower() in article["title"].lower()
            ):
                continue
            if len(clue) > 105 or len(set(words(clue)) - DROP) < 4:
                continue
            score = round(
                base
                - 0.25 * abs(len(word) - 5)
                - 0.09 * abs(len(clue.split()) - 10)
                - 0.012 * n,
                3,
            )
            item = dict(
                answer=word.upper(),
                clue=clue,
                headline=headline,
                rule=rule,
                quality=score,
                evidence=span,
            )
            key = headline, word.upper()
            if key not in options or score > options[key]["quality"]:
                options[key] = item
    for headline, text in ((True, article["title"]), (False, article["body"])):
        for word, clue, span in roles(text):
            if word.lower() in "".join(words(clue)) or (
                not headline and word.lower() in article["title"].lower()
            ):
                continue
            options.setdefault(
                (headline, word.upper()),
                dict(
                    answer=word.upper(),
                    clue=clue,
                    headline=headline,
                    rule="role",
                    quality=round(4.6 - 0.25 * abs(len(word) - 5), 2),
                    evidence=span,
                ),
            )
    # A news acronym can yield a short clue independent of headline syntax.
    for m in re.finditer(
        r"\b((?:[A-Z][A-Za-z-]+ (?:of |for |and |in )?){3,6})\(([A-Z]{3,6})\)",
        article["body"],
    ):
        key = m[2]
        parts = [w for w in m[1].split() if w[0].isupper()][-len(key) :]
        if "".join(w[0] for w in parts) != key:
            continue
        for word in parts:
            if (
                word in ("India", "Indian")
                or not valid(word)
                or key.count(word[0]) > 1
                or word.lower() in article["title"].lower()
            ):
                continue
            clue = f"The {word[0]} in {key}"
            if word.lower() in "".join(words(clue)):
                continue
            options[False, word.upper()] = dict(
                answer=word.upper(),
                clue=clue,
                headline=False,
                rule="initial",
                quality=round(4.8 - 0.2 * abs(len(word) - 5), 2),
                evidence=m[0],
            )
    counts = Counter(words(article["title"] + " " + article["body"]))
    best = sorted(
        (o for o in options.values() if not suspicious(o["answer"], counts)),
        key=lambda a: -a["quality"],
    )
    return [
        c
        for flag in (True, False)
        for c in [x for x in best if x["headline"] == flag][:5]
    ]


def prepare(root, target, training=False):
    nlp = spacy.load("en_core_web_sm")
    target.mkdir(exist_ok=True, parents=True)
    paths = sorted(root.glob("????-??-??.json"))
    for path in paths[:5] if training else paths:
        rows = json.loads(path.read_text(encoding="utf8"))
        docs = parse(nlp, rows, path.with_suffix(".spacy"))
        packed = []
        for a in rows:
            if a["published_date"] != path.stem:
                raise ValueError(path)
            packed.append(
                dict(
                    title=a["title"],
                    topic=a["topic"],
                    url=a["url"],
                    published_date=path.stem,
                    options=extract(a, docs),
                    reading=reading(a),
                )
            )
        data = json.dumps(
            packed, ensure_ascii=False, sort_keys=True, separators=(",", ":")
        ).encode()
        (target / (path.stem + ".json.gz")).write_bytes(gzip.compress(data, mtime=0))
        print(path.stem, len(rows), sum(len(a["options"]) for a in packed), flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", type=Path, default=Path("cache/news"))
    p.add_argument("--out", type=Path, default=Path("data/snapshot"))
    p.add_argument("--training", action="store_true")
    args = p.parse_args()
    prepare(args.root, args.out, args.training)
