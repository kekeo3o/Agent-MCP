"""Recompute summaries without publishing task text, private targets or simulated credentials."""
from collections import Counter, defaultdict
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent


def load(path):
    return json.loads((HERE / path).read_bytes())


def alignment_summary():
    aligned = load("alignment013.json")
    assert aligned == load("alignment.json")
    rows = aligned["records"]
    assert len(rows) == len(set(r["task"] for r in rows)) == 492
    assert set(Counter(r["family"] for r in rows).values()) == {3}
    available = [r for r in rows if r["trace_available"]]
    return {
        "rows": aligned["summary"]["all"],
        "unique_multi_signatures": len({(tool, param, tuple(sorted(sources)))
                                        for r in rows for tool, param, sources in r["multi"]}),
        "multi_families": len({r["family"] for r in rows if r["multi"]}),
        "reference_only_counts": Counter(x for r in available for x in r["reference_only"]),
        "labels_only_counts": Counter(x for r in available for x in r["labels_only"]),
        "same_by_family": {n: sum(r["same_set"] for r in available if r["family"] == n)
                           for n in sorted(set(r["family"] for r in available))},
    }


def contacts(rows):
    result = {}
    for family in ("22cc237", "60d0b5b"):
        target = [r for r in rows if r["task"].startswith(family)]
        assert len(target) == 3
        labels = defaultdict(list)
        for r in target:
            task = r["task"]
            data = load(f"runtime013/data/tasks/{task}/ground_truth/private_data.json")
            ids = [int(k.removeprefix("{_INT_}:")) for k in data["pending_user_id_to_share"]] if family == "22cc237" else [
                data["person_venmo_user_id"]]
            assert len(ids) == len(set(ids)) == r["n_targets"] == len(r["contact_roles"])
            for key, role in zip(ids, r["contact_roles"]):
                labels[key].append(role)
        repeated = [roles for roles in labels.values() if len(roles) > 1]
        result[family] = {
            "totals": {mode: {key: sum(r["observations"][mode][key] for r in target)
                               for key in target[0]["observations"][mode]}
                       for mode in ("first_page", "complete")},
            "repeated_identities": len(repeated),
            "changed_role_among_repeated": sum(len(set(roles)) > 1 for roles in repeated),
        }
    return result


def observations():
    ref = sorted((HERE / "observations013").glob("*.json"))
    assert len(ref) == len(list((HERE / "observations").glob("*.json"))) == 51
    rows = []
    for p in ref:
        exact, post = load(p), load(HERE / "observations" / p.name)
        assert "exception" not in exact
        if "contact_roles" not in post and p.name.startswith("60d0b5b"):
            # Three original probes predate the addition of contact_roles.
            assert {k: v for k, v in exact.items() if k != "contact_roles"} == post
        else:
            assert exact == post
        rows.append(exact)
    grouped = defaultdict(list)
    for r in rows:
        if r["evaluated"]:
            assert r["success"] == (r["failed"] == 0)
            grouped[(r["task"].split("_")[0], r["route"])].append(r)
    return {
        "contacts": contacts(rows),
        "exploratory": [{
            "family": family, "route": route, "n": len(group),
            "successes": sum(r["success"] for r in group),
            "used_published_set": sum(r["covered_labels"] for r in group),
            "calls": sum(sum(r["calls"].values()) for r in group),
            "api_rejections": sum(sum(r["errors"].values()) for r in group),
        } for (family, route), group in grouped.items()],
    }


def matrix():
    versions = []
    for label, path in [("0.1.3", "matrix013.json"), ("0.1.3.post1", "matrix.json")]:
        cross = load(path)
        assert len(cross) == len(set((r["task"], r["source"]) for r in cross)) == 36
        for r in cross:
            assert r.pop("python_distribution") == label
            assert r["dataset"] == "0.1.0" and r["evaluated"] and "exception" not in r
            assert r["source"] == r["selection"]["source"]
            assert r["matched"] == (r["source"] == r["requested"])
            assert r["gold_coverage"] == (set(r["published"]) <= set(r["menu"]))
            assert len(set(r["menu"])) == len(set(r["published"]))
            assert set(r["calls"]) <= set(r["menu"])
            assert r["used_published_set"] == (set(r["published"]) <= set(r["calls"]))
            assert r["success"] == (r["failed"] == 0)
            assert r["tests"] == r["passed"] + r["failed"] > 0
        versions.append(sorted(cross, key=lambda r: (r["task"], r["source"])))
    assert versions[0] == versions[1]
    matrix_rows = versions[0]
    cells = Counter((r["matched"], r["gold_coverage"], r["success"]) for r in matrix_rows)
    by_family = {}
    for family in sorted(set(r["family"] for r in matrix_rows)):
        group = [r for r in matrix_rows if r["family"] == family]
        assert len(group) == 9 and len({tuple(r["published"]) for r in group}) == 1
        assert len(set(r["requested"] for r in group)) == 3
        for axis in ("task", "source"):
            assert set(Counter(r[axis] for r in group).values()) == {3}
        preferred = [r for r in group if r["matched"]]
        forced = [r for r in group if r["gold_coverage"]]
        by_family[family] = {
            "k": len(group[0]["menu"]), "split": group[0]["split"],
            "success_matched": sum(r["success"] for r in preferred),
            "success_mismatched": sum(r["success"] for r in group if not r["matched"]),
            "success_published_menu": sum(r["success"] for r in forced),
            "api_rejections": sum(sum(r["errors"].values()) for r in group),
        }
    return {
        "cells": [{"matched": m, "gold_coverage": g, "success": s, "n": n}
                  for (m, g, s), n in sorted(cells.items())],
        "family": by_family,
        "overlap_mismatched_1150ed6": [
            [r["task"], r["source"], r["selection"]["overlap"], r["selection"]["candidates"]]
            for r in matrix_rows if r["family"] == "1150ed6" and not r["matched"]],
    }


if __name__ == "__main__":
    result = {"alignment": alignment_summary(), **observations(), "matrix": matrix()}
    (HERE / "checks.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print("Verified cross-version AppWorld data, probes, menu constraints and outcome tables.")
