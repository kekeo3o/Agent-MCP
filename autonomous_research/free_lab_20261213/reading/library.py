"""Fetch versioned author PDFs, retain citable metadata, and index text by page."""
import argparse
from hashlib import sha256
from html.parser import HTMLParser
import json
from pathlib import Path
import re
import sys
import time
from urllib.request import Request, urlopen

HERE = Path(__file__).resolve().parent
CACHE = HERE.parent / ".cache"
sys.path.insert(0, str(CACHE / "reader"))
import pymupdf


class Fields(HTMLParser):
    def __init__(self):
        super().__init__()
        self.meta = {}

    def handle_starttag(self, tag, attrs):
        attributes = dict(attrs)
        if tag == "meta" and "name" in attributes:
            self.meta.setdefault(attributes["name"], []).append(attributes.get("content"))


def fetch(url, path):
    if not path.is_file():
        with urlopen(Request(url, headers={"User-Agent": "Mozilla/5.0 (academic literature review)"}), timeout=45) as f:
            data = f.read(38_000_000)
        if path.suffix == ".pdf" and not data.startswith(b"%PDF"):
            raise ValueError("non-PDF response")
        path.write_bytes(data)
        time.sleep(3.2)
    return path.read_bytes()


def paper(code):
    base = CACHE / "papers"
    base.mkdir(parents=True, exist_ok=True)
    is_arxiv = code[:4].isdigit() and re.fullmatch(r"\d{4}\.\d{4,5}", code)
    url = f"https://arxiv.org/abs/{code}" if is_arxiv else f"https://aclanthology.org/{code}/"
    page = fetch(url, base / f"{code}.html").decode("utf8")
    fields = Fields()
    fields.feed(page)
    values = fields.meta
    version = max(map(int, re.findall(r"\[v(\d+)\]", page)), default=1)
    pdf = f"https://arxiv.org/pdf/{code}v{version}" if is_arxiv else url.rstrip("/") + ".pdf"
    data = fetch(pdf, base / f"{code}.pdf")
    with pymupdf.open(stream=data, filetype="pdf") as document:
        pages = [p.get_text(sort=True) for p in document]
    (base / f"{code}.txt").write_text("\f".join(pages), encoding="utf8")
    return dict(title=values["citation_title"][0], authors=values["citation_author"],
                date=values.get("citation_date", values.get("citation_publication_date", [])),
                source=url, pdf=pdf, pages=len(pages), sha256=sha256(data).hexdigest())


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("codes", nargs="+")
    args = parser.parse_args()
    index = HERE / "manifest.json"
    rows = json.loads(index.read_bytes()) if index.exists() else {}
    for identifier in args.codes:
        try:
            entry = paper(identifier)
        except Exception as error:
            print(identifier, type(error).__name__, str(error)[:100], flush=True)
            continue
        rows[identifier] = entry
        index.write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf8")
        print(identifier, entry["pages"], entry["title"], flush=True)
