"""Download the five versioned public reading copies and print section locators."""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
from pathlib import Path
from urllib.request import urlopen
from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parent
FILES = {"intent": "2606.17698v3", "real": "2609.38974v1", "curation": "2602.12315v1",
         "bench": "2508.04266v4", "interfaces": "2511.23281v1"}


def retrieve(name):
    url = "https://arxiv.org/html/" + FILES[name]
    target = ROOT / "cache" / (name + ".html")
    if not target.exists():
        target.parent.mkdir(parents=True, exist_ok=True)
        with urlopen(url, timeout=35) as stream:
            target.write_bytes(stream.read())
    body = target.read_bytes()
    parsed = BeautifulSoup(body, "html.parser")
    return {"url":url, "sha256":sha256(body).hexdigest(),
            "headings":[h.get_text(" ", strip=True) for h in parsed.select("h1,h2,h3")]}


if __name__ == "__main__":
    with ThreadPoolExecutor(max_workers=3) as pool:
        results = dict(zip(FILES, pool.map(retrieve, FILES)))
    (ROOT / "papers.json").write_text(json.dumps(results, ensure_ascii=False, indent=2) + "\n", "utf8")
    for k, data in results.items():
        print(k, " | ".join(data["headings"])[:1050])
