import hashlib
import concurrent.futures as cf, requests, bs4, json, re, pathlib, time

base = "https://www.theguardian.com/"


def soup(url):
    for i in range(2):
        try:
            r = requests.get(url, timeout=14)
            if r.ok:
                return bs4.BeautifulSoup(r.content, "html.parser")
        except requests.RequestException:
            pass
        time.sleep(1)
    return bs4.BeautifulSoup("", "html.parser")


def fetch(task):
    d, t, url = task
    b = soup(url)
    meta = b.select_one('meta[property="article:published_time"]')
    title = b.select_one("h1")
    paras = [
        p.get_text(" ", strip=True)
        for p in b.select("#maincontent p, .article-body-commercial-selector p")
    ]
    date = d
    if not (meta and meta["content"][:10] == date and title and len(paras) >= 3):
        return
    return dict(
        topic=t,
        title=title.get_text(" ", strip=True),
        url=url,
        published_date=date,
        body="\n".join(paras),
    )


def main():
    manifest = json.loads(pathlib.Path("sources.json").read_text(encoding="utf8"))
    target = pathlib.Path("cache")
    target.mkdir(exist_ok=True)
    with cf.ThreadPoolExecutor(5) as pool:
        for day in sorted({a["published_date"] for a in manifest}):
            sources = [a for a in manifest if a["published_date"] == day]
            tasks = [(day, a["topic"], a["url"]) for a in sources]
            rows = list(pool.map(fetch, tasks))
            for expected, row in zip(sources, rows):
                if not row or row["title"] != expected["title"]:
                    raise RuntimeError("Missing or changed article: " + expected["url"])
                if (
                    hashlib.sha256(row["body"].encode()).hexdigest()
                    != expected["sha256"]
                ):
                    print("Warning: body changed", expected["url"])
            (target / (day + ".json")).write_text(json.dumps(rows), encoding="utf8")
            print(day, len(rows), flush=True)


if __name__ == "__main__":
    main()
