"""Full source intervention. The script enforces the assigned menu before dispatch."""
from importlib.metadata import version
from pathlib import Path
import argparse
import json
import traceback
from run import AppWorld, ALT, HERE, Simulator, read_json, spotify_probe, compare_library

FAMILIES = ("3ab5b8b", "692c77d", "82e2fac", "1150ed6")
SOURCES = ("playlist", "song", "album")
TOOLS = {s: f"spotify.show_{s}_library" for s in SOURCES}
OUTPUT = HERE / ("matrix013.json" if ALT else "matrix.json")


def run_cell(row, source):
    task = row["task"]
    published = set(row["retrieval_set"])
    assert len(published.intersection(TOOLS.values())) == 1
    menu = published.difference(TOOLS.values()) | {TOOLS[source]}
    assert len(menu) == len(published)
    result = {
        "task":task, "family":row["family"], "split":row["split"],
        "source":source, "published":sorted(published), "menu":sorted(menu),
        "gold_coverage":int(published <= menu), "dataset":"0.1.0",
        "python_distribution":version("appworld"),
    }
    try:
        with AppWorld(task_id=task,experiment_name="cross_" + source,add_login_shortcut=True,
                      random_seed=0,raise_on_failure=True,max_api_calls_per_interaction=1000) as world:
            instruction = world.task.instruction.lower()
            requested = [s for s in SOURCES if s + " library" in instruction or s + "s" in instruction and s=="playlist"]
            assert len(requested) == 1
            result.update(requested=requested[0], matched=requested[0]==source)
            sim = Simulator(world,menu)
            if row["family"] in ("3ab5b8b","692c77d"):
                trial = spotify_probe(sim,task,source)
            else:
                trial = compare_library(sim,task,source)
            assert trial["source"] == source and set(sim.calls) <= menu
            for name in ("evaluated","success","passed","failed","tests"):
                result[name] = trial.pop(name)
            result.update(selection=trial,calls=dict(sim.calls),errors=dict(sim.errors),
                          used_published_set=published <= set(sim.calls))
    except Exception as exc:
        result.update(exception=type(exc).__name__,where=[
            [Path(frame.filename).name,frame.name,frame.lineno]
            for frame in traceback.extract_tb(exc.__traceback__)])
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--repeat",action="store_true")
    args = parser.parse_args()
    data = read_json(HERE / ("alignment013.json" if ALT else "alignment.json"))["records"]
    aligned = {r["task"]:r for r in data}
    trials = read_json(OUTPUT) if OUTPUT.exists() and not args.repeat else []
    by_key = {(trial["task"],trial["source"]):trial for trial in trials}
    for family in FAMILIES:
        for i in range(1,4):
            row = aligned[f"{family}_{i}"]
            for source in SOURCES:
                key = (row["task"],source)
                if by_key.get(key,{}).get("evaluated"):
                    continue
                result = run_cell(row,source)
                by_key[key] = result
                tmp = OUTPUT.with_suffix(".tmp")
                tmp.write_text(json.dumps(list(by_key.values()),indent=2)+"\n",encoding="utf-8")
                tmp.replace(OUTPUT)
                print(*key, result.get("success"), result.get("exception"),flush=True)


if __name__ == "__main__":
    main()
