from hashlib import sha256
import json
from pathlib import Path
import re
import unicodedata

HERE = Path(__file__).resolve().parent
UP = HERE.parents[2] / "mcp-universe-lab/upstream"


def normalized(s):
    s = unicodedata.normalize("NFKC", s).translate(str.maketrans({"’": "'", "‘": "'", "“": '"', "”": '"'}))
    s = re.sub(r"^\s*Please use [^\n:]{1,40} tools to finish the following task:\s*", "", s, flags=re.I)
    return " ".join(s.split())


def sh(s):
    return sha256(s.encode("utf-8")).hexdigest()


rows, census = [], {}
for domain in ("postgres", "notion"):
    old = UP / "third_party/mcpmark/tasks" / domain / "standard"
    new = UP / "mcpuniverse/benchmark/configs/mcpmark/configs" / domain
    source = {p.parent.relative_to(old).as_posix():p for p in old.rglob("description.md")}
    port = {p.relative_to(new).with_suffix("").as_posix():p for p in new.rglob("*.json")}
    pairs = []
    for k in sorted(source.keys() & port.keys()):
        a = source[k].read_text("utf-8")
        b = json.loads(port[k].read_bytes())["question"]
        pairs.append(dict(id=domain + "/" + k, original=a, ported=b, equal=normalized(a)==normalized(b),
                          original_sha256=sh(a), ported_sha256=sh(b)))
    census[domain] = {"source":len(source), "ported":len(port), "matched":len(pairs),
                      "equal":sum(r["equal"] for r in pairs),
                      "exact_text":sum(r["original"] == r["ported"] for r in pairs)}
    for equal, limit in ((False, 6), (True, 2)):
        rows.extend(sorted((r for r in pairs if r["equal"] == equal), key=lambda r:sh(r["id"]))[:limit])
rows.sort(key=lambda r:sh("review/" + r["id"]))
(HERE/"pairs.json").write_text(json.dumps(rows,ensure_ascii=False,indent=2),encoding="utf-8")
(HERE/"census.json").write_text(json.dumps(census,indent=2),encoding="utf-8")
print(census, len(rows))
