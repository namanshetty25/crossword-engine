"""Fetch public Indian Express articles, either from a pinned manifest or new dates."""

import argparse
import hashlib
import json
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from html import unescape
from pathlib import Path

import requests
from bs4 import BeautifulSoup

ROOT = "https://indianexpress.com/"
SECTIONS = {
    "sports": "sports",
    "entertainment": "entertainment",
    "technology": "current_affairs",
    "business": "current_affairs",
    "political-pulse": "current_affairs",
    "world": "current_affairs",
}


def page(url):
    for attempt in range(3):
        try:
            response = requests.get(url, timeout=18)
            if response.status_code in (403, 404):
                return None
            response.raise_for_status()
            return BeautifulSoup(response.content, "html.parser")
        except requests.RequestException:
            time.sleep(1 + attempt)
    return None


def links(day):
    archive = ROOT + "archive/" + day.replace("-", "/") + "/"
    found = {}
    for n in range(1, 6):
        soup = page(archive + (f"page/{n}/" if n > 1 else ""))
        if not soup:
            continue
        for a in soup.select("a[href]"):
            url = a["href"]
            if not url.startswith(ROOT + "article/") or "-live-" in url:
                continue
            topic = SECTIONS.get(url.split("/")[4])
            if topic:
                found[url] = topic
        count = Counter(found.values())
        if all(count[t] >= 14 for t in set(SECTIONS.values())):
            break
    return found


def article(task):
    day, url, topic = task
    soup = page(url)
    if not soup:
        return
    for tag in soup.select('script[type="application/ld+json"]'):
        try:
            item = json.loads(tag.string or "")
        except ValueError:
            continue
        if not isinstance(item, dict) or item.get("@type") != "NewsArticle":
            continue
        if str(item.get("isAccessibleForFree")).lower() != "true":
            continue
        if item.get("datePublished", "")[:10] != day:
            continue
        title = " ".join(unescape(item["headline"]).split())
        body = " ".join(unescape(item.get("articleBody") or "").split())
        if len(body.split()) < 100 or "live updates" in title.lower():
            continue
        return dict(title=title, url=url, topic=topic, published_date=day, body=body)


def fingerprint(row):
    return dict(
        url=row["url"],
        topic=row["topic"],
        published_date=row["published_date"],
        sha256=hashlib.sha256((row["title"] + "\n" + row["body"]).encode()).hexdigest(),
    )


def collect(days, root, limit=10):
    root.mkdir(exist_ok=True, parents=True)
    manifest = root / "sources.json" if days else Path("data/sources.json")
    pinned = [] if days else json.loads(manifest.read_text(encoding="utf8"))
    if not days:
        days = sorted({e["published_date"] for e in pinned})
    records = []
    with ThreadPoolExecutor(4) as pool:
        for day in sorted(days):
            date.fromisoformat(day)
            expected = [e for e in pinned if e["published_date"] == day]
            if pinned:
                tasks = [(day, a["url"], a["topic"]) for a in expected]
            else:
                counts = Counter()
                tasks = []
                for url, topic in links(day).items():
                    if counts[topic] < limit + 3:
                        tasks.append((day, url, topic))
                        counts[topic] += 1
            rows = []
            counts = Counter()
            for a in pool.map(article, tasks):
                if a and (pinned or counts[a["topic"]] < limit):
                    counts[a["topic"]] += 1
                    rows.append(a)
            entries = list(map(fingerprint, rows))
            print(day, len(rows), counts, flush=True)
            if pinned and entries != expected:
                raise ValueError(
                    f"Changed or missing articles on {day}. Use the bundled snapshot."
                )
            if len(rows) < 8:
                raise ValueError(f"Insufficient sources on {day}")
            records.extend(entries)
            (root / (day + ".json")).write_text(json.dumps(rows), encoding="utf8")
    if not pinned:
        manifest.write_text(json.dumps(records, indent=2) + "\n", encoding="utf8")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("dates", nargs="*", help="YYYY-MM-DD. Omit to replay the manifest.")
    p.add_argument("--root", type=Path, default=Path("cache/news"))
    args = p.parse_args()
    collect(args.dates, args.root)
