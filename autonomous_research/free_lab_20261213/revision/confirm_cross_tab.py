"""Reconstruct joint counts, keeping the source authors' labels intact."""
from collections import Counter, defaultdict
from hashlib import sha256
import json
from urllib.request import urlopen

from extract import ROOT

COMMIT = "5c9ec3df5a1fa17d88bdf91450e5c15a2809edea"
SOURCE = f"https://raw.githubusercontent.com/fbj2333/tool-calling-calibration/{COMMIT}/data/tau2_confirm_judgments.jsonl"


def summarize(items):
    groups = defaultdict(list)
    for row in items:
        groups[(row["model"], row["domain"], row["sim_id"])].append(row)
    assert all(len({r["passed"] for r in group}) == 1 for group in groups.values())
    counts = Counter((row["confirmed"],row["passed"]) for row in items if row["confirmed"] is not None)
    expected = sum(counts.values())
    assert all(isinstance(v, bool) for pair in counts for v in pair)
    out = {"n_raw":len(items), "unjudged":len(items)-expected, "n_writes":expected,
           "C_P":counts[True,True], "C_F":counts[True,False],
           "U_P":counts[False,True], "U_F":counts[False,False],
           "n_write_trajectories":len(groups), "passed_write_trajectories":0,
           "passed_with_any_U":0, "passed_with_mixed_C_U":0}
    for rows in groups.values():
        if rows[0]["passed"]:
            accepted = {r["confirmed"] for r in rows}
            out["passed_write_trajectories"] += 1
            out["passed_with_any_U"] += False in accepted
            out["passed_with_mixed_C_U"] += True in accepted and False in accepted
    return out


if __name__ == "__main__":
    with urlopen(SOURCE, timeout=30) as response:
        data = response.read()
    raw = [json.loads(row) for row in data.splitlines()]
    groups = defaultdict(list)
    for row in raw:
        groups[(row["model"],row["domain"])].append(row)
    summaries = [{"model":model, "domain":domain, **summarize(rows)}
                 for (model,domain),rows in sorted(groups.items())]
    report = {"source":SOURCE, "sha256":sha256(data).hexdigest(), "all":summarize(raw), "groups":summaries}
    (ROOT / "confirm_cross_tab.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(report["all"])
    for group in summaries:
        print(group["model"],group["domain"],group["n_writes"],group["U_P"],group["C_F"],group["passed_with_any_U"])
