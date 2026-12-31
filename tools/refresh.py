"""Use the news immediately before submission for final 3, leaving the study intact."""

import argparse
import json
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from shutil import copyfile
from tempfile import TemporaryDirectory

from engine import run, save
from tools.build_preview import build as preview

IST = timezone(timedelta(hours=5, minutes=30))


def previous_day(submit_on, today, last_kept):
    day = submit_on - timedelta(days=1)
    if day >= today:
        raise ValueError(f"Wait until {submit_on} IST for the complete {day} news day.")
    if day <= last_kept:
        raise ValueError(f"Final 3 must follow final 2 ({last_kept}).")
    return day.isoformat()


def refresh(submit_on, target, articles=None):
    days = sorted(Path("data/snapshot").glob("????-??-??.json.gz"))
    if len(days) != 8:
        raise ValueError("Expected the eight original inputs.")
    kept = days[:7]
    day = previous_day(
        submit_on, datetime.now(IST).date(), date.fromisoformat(kept[-1].name[:10])
    )
    if target.exists():
        raise FileExistsError(f"{target} exists. Choose an unused --out directory.")
    # Only the date refresh needs the optional dependencies.
    from tools.collect import collect, fingerprint
    from tools.embed import Encoder, compile_day
    from tools.prepare import prepare
    from tools.report import build as report

    with TemporaryDirectory() as temp:
        raw = Path(temp) / "raw"
        raw.mkdir()
        source = raw / f"{day}.json"
        if articles is None:
            collect([day], raw)
        else:
            copyfile(articles, source)
        entries = json.loads(source.read_bytes())
        if len(entries) < 8 or any(a["published_date"] != day for a in entries):
            raise ValueError(f"Expected at least eight articles from {day}.")
        inputs = Path(temp) / "snapshot"
        prepare(raw, inputs)
        vectors = Path(temp) / "semantic"
        vectors.mkdir()
        compile_day(Encoder(Path("cache/model")), inputs / f"{day}.json.gz", vectors)
        for f in kept:
            copyfile(f, inputs / f.name)
            copyfile(Path("data/semantic") / f.name, vectors / f.name)
        dates = {d.name[:10] for d in kept}
        manifest = [
            a
            for a in json.loads(Path("data/sources.json").read_bytes())
            if a["published_date"] in dates
        ]
        manifest.extend(fingerprint(a) for a in entries)
        save(Path(temp), "sources", manifest)
        results = Path(temp) / "output"
        run(inputs, results, vectors)
        preview(results, Path(temp) / "Play.html")
        report(Path(temp) / "Crossword-Report.pdf", results)
        # Keep both raw articles and temporary NLP caches out of the exported edition.
        target.mkdir(parents=True, exist_ok=False)
        for path in Path(temp).rglob("*"):
            if path.is_file() and not path.is_relative_to(raw):
                dest = target / path.relative_to(temp)
                dest.parent.mkdir(parents=True, exist_ok=True)
                copyfile(path, dest)
    print(f"Validated editions for {submit_on} are in {target}.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--submit-on", type=date.fromisoformat, default=datetime.now(IST).date()
    )
    parser.add_argument("--out", type=Path)
    parser.add_argument(
        "--articles",
        type=Path,
        help="Reuse a daily JSON from tools.collect instead of downloading.",
    )
    args = parser.parse_args()
    try:
        refresh(
            args.submit_on,
            args.out or Path("dist") / args.submit_on.isoformat(),
            args.articles,
        )
    except (ValueError, FileExistsError) as error:
        parser.error(str(error))
