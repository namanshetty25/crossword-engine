"""Compile independent, binary MiniLM signatures for passages and public questions."""

import argparse
import gzip
import hashlib
import json
from pathlib import Path

import numpy as np
import onnxruntime as ort
import requests
from tokenizers import Tokenizer

from crossword.editor import catalogue
from crossword.semantic import key, passage, question

REVISION = "1110a243fdf4706b3f48f1d95db1a4f5529b4d41"
FILES = {
    "tokenizer.json": "be50c3628f2bf5bb5e3a7f17b1f74611b2561a3a27eeab05e5aa30f411572037",
    "onnx/model.onnx": "6fd5d72fe4589f189f8ebc006442dbb529bb7ce38f8082112682524616046452",
}


def model_files(root):
    root.mkdir(parents=True, exist_ok=True)
    for name, expected in FILES.items():
        path = root / Path(name).name
        if not path.exists():
            url = f"https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2/resolve/{REVISION}/{name}"
            response = requests.get(url, timeout=120)
            response.raise_for_status()
            if hashlib.sha256(response.content).hexdigest() != expected:
                raise ValueError(name)
            path.write_bytes(response.content)
        if hashlib.sha256(path.read_bytes()).hexdigest() != expected:
            raise ValueError(name)


class Encoder:
    def __init__(self, root):
        model_files(root)
        self.tokenizer = Tokenizer.from_file(str(root / "tokenizer.json"))
        self.tokenizer.enable_truncation(max_length=96)
        self.tokenizer.enable_padding()
        options = ort.SessionOptions()
        options.intra_op_num_threads = 4
        self.model = ort.InferenceSession(
            str(root / "model.onnx"), options, providers=["CPUExecutionProvider"]
        )

    def compile(self, news):
        texts = {
            passage(line)
            for a in news
            for line in [a["reading"]["headline"], *a["reading"]["body"]]
            if line
        }
        texts.update(question(v.text) for vs in catalogue(news).values() for v in vs)
        texts.update(question(o["clue"]) for a in news for o in a["options"])
        texts = sorted(texts, key=lambda x: (len(x), x))
        vectors = {}
        for i in range(0, len(texts), 32):
            batch = texts[i : i + 32]
            seq = self.tokenizer.encode_batch(batch)
            ids = np.array([s.ids for s in seq], dtype=np.int64)
            mask = np.array([s.attention_mask for s in seq], dtype=np.int64)
            encoded = self.model.run(
                None,
                dict(
                    input_ids=ids,
                    attention_mask=mask,
                    token_type_ids=np.zeros_like(ids),
                ),
            )[0]
            pooled = (encoded * mask[:, :, None]).sum(axis=1)
            for text, bits in zip(batch, np.packbits(pooled > 0, axis=1)):
                vectors[key(text)] = bits.tobytes().hex()
        return vectors


def compile_day(encoder, file, out):
    data = encoder.compile(json.loads(gzip.decompress(file.read_bytes())))
    raw = json.dumps(data, sort_keys=True, separators=(",", ":")).encode()
    (out / file.name).write_bytes(gzip.compress(raw, mtime=0))
    print(file.name, len(data), flush=True)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument(
        "folders",
        type=Path,
        nargs="*",
        default=[Path("data/snapshot"), Path("data/audit")],
    )
    p.add_argument("--out", type=Path, default=Path("data/semantic"))
    args = p.parse_args()
    args.out.mkdir(exist_ok=True, parents=True)
    encoder = Encoder(Path("cache/model"))
    for root in args.folders:
        for file in sorted(root.glob("????-??-??.json.gz")):
            compile_day(encoder, file, args.out)


if __name__ == "__main__":
    main()
