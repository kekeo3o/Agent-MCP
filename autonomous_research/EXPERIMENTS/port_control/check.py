"""Compare published issue statements to two version-pinned adapter inputs."""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
from pathlib import Path
from textwrap import dedent
from urllib.request import Request, urlopen
import pyarrow.parquet as pq

HERE = Path(__file__).resolve().parent
CACHE = HERE / "cache"
HF = "78f471bf655a3137b2e8a75af1501690ec009ec3"
HARBOR = "c8fa3b9484c7497b030bbde44b03721c87549c4c"
TASKS = "86723674f04e4209ac479d0fb75d9d9f44b4377e"
INSPECT = "463b5bd38e1b2c537a9ba771770912e248cc5882"
RAW = "https://raw.githubusercontent.com"
ADAPTER = f"{RAW}/harbor-framework/harbor/{HARBOR}/adapters/swebench/src/swebench_adapter"
HF_URL = f"https://huggingface.co/datasets/SWE-bench/SWE-bench_Verified/resolve/{HF}/data/test-00000-of-00001.parquet?download=true"


def fetch(name, url):
    path = CACHE / name
    if not path.is_file():
        with urlopen(Request(url, headers={"User-Agent": "research-port-comparison/1"}), timeout=45) as response:
            data = response.read()
        path.write_bytes(data)
    return path


def digest(s):
    return sha256(s.encode("utf-8")).hexdigest()


def compare(source, target):
    return dict(exact=source == target, trim_dedent=dedent(source).strip() == dedent(target).strip(),
                collapse_ws=source.split() == target.split())


def main():
    CACHE.mkdir(exist_ok=True)
    sources = {"dataset.parquet": HF_URL, "harbor_adapter.txt": f"{ADAPTER}/adapter.py",
               "harbor_utils.txt": f"{ADAPTER}/utils.py",
               "harbor_template.txt": f"{ADAPTER}/task-template/instruction.md",
               "inspect_source.txt": f"{RAW}/UKGovernmentBEIS/inspect_evals/{INSPECT}/src/inspect_evals/swe_bench/swe_bench.py"}
    paths = {name: fetch(name, url) for name, url in sources.items()}
    template = paths["harbor_template.txt"].read_text("utf-8")
    inspect = paths["inspect_source.txt"].read_text("utf-8")
    adapter = paths["harbor_adapter.txt"].read_text("utf-8")
    assert template.strip() == "{problem_statement}" and "dedent(rec.problem_statement).strip()" in adapter
    assert 'input="problem_statement"' in inspect and 'sample.input = input_prompt.format(issue_text=sample.input)' in inspect
    prefix = "Please solve the following coding issue:\n\n"
    assert prefix.replace("\n", "\\n") + '{issue_text}' in inspect
    rows = pq.read_table(paths["dataset.parquet"], columns=["instance_id", "repo", "version", "base_commit", "problem_statement"]).to_pylist()
    totals = {"inspect_after_prefix": Counter(), "harbor_render": Counter(), "harbor_published": Counter()}
    by_id = {}
    for row in rows:
        issue = row["problem_statement"]
        rendered = template.replace("{problem_statement}", dedent(issue).strip())
        for name in ("repo", "version", "base_commit", "instance_id"):
            rendered = rendered.replace("{" + name + "}", row[name])
        if not rendered.endswith("\n"):
            rendered += "\n"
        totals["harbor_render"].update(compare(issue, rendered))
        totals["inspect_after_prefix"].update(compare(issue, (prefix + issue)[len(prefix):]))
        by_id[row["instance_id"]] = (issue, rendered)
    chosen = sorted(by_id, key=digest)[:24]

    def actual(instance):
        issue, rendered = by_id[instance]
        url = f"{RAW}/laude-institute/harbor-datasets/{TASKS}/datasets/swebench-verified/{instance}/instruction.md"
        raw = fetch(instance + ".txt", url).read_bytes().decode("utf-8")
        return dict(instance=instance, source_sha256=digest(issue), released_sha256=digest(raw),
                    matches_reconstructed_bytes=(raw == rendered), **compare(issue, raw), url=url)

    with ThreadPoolExecutor(max_workers=3) as pool:
        released = list(pool.map(actual, chosen))
    for entry in released:
        totals["harbor_published"].update({key: entry[key] for key in ("exact", "trim_dedent", "collapse_ws")})
    result = {"population": len(rows), "release_sample": len(released), "counts": totals,
              "published_matches_reconstructed": sum(r["matches_reconstructed_bytes"] for r in released),
              "sources": {k: {"url": sources[k], "sha256": sha256(p.read_bytes()).hexdigest()} for k, p in paths.items()},
              "released_sample": released}
    (HERE / "results.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(len(rows), len(released), totals, result["published_matches_reconstructed"])


if __name__ == "__main__":
    main()
