"""An offline, text-only index. No article IDs, solutions or persona metadata."""

import gzip
import json
from hashlib import sha256


def passage(line):
    return (
        " ".join(t.replace("~", " ") for t in line if "~" in t)
        + " | "
        + " ".join(t for t in line if "~" not in t)
    )


def question(clue):
    return clue.replace("___", "[MASK]")


def key(text):
    return sha256(text.encode()).hexdigest()[:24]


def signatures(path):
    if not path.is_file():
        raise FileNotFoundError(
            f"Missing {path}. Compile the text features with python -m tools.embed."
        )
    return {
        k: int(v, 16) for k, v in json.loads(gzip.decompress(path.read_bytes())).items()
    }


def similarity(a, b):
    # Dot product of 384 unit-length sign vectors.
    return 1 - 2 * (a ^ b).bit_count() / 384 if a is not None and b is not None else 0
