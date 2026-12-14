"""Local-only deterministic effect menus. Does not dispatch a contrary write."""
from pathlib import Path
import sys, json, traceback
from collections import Counter
from importlib.metadata import version

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "substitutes"))
from run import AppWorld, Simulator, read_json, ALT

EFFECTS = {
    "09ac073": ("gmail.mark_thread_archived", "gmail.delete_thread"),
    "aa8502b": ("spotify.follow_artist", "spotify.unfollow_artist"),
    "6ea6792": ("venmo.approve_payment_request", "venmo.deny_payment_request"),
}


def pages(sim, tool, **kwargs):
    rows = []
    for i in range(100):
        page = sim.call(tool, page_limit=20, page_index=i, **kwargs)
        assert isinstance(page, list)
        rows.extend(page)
        if len(page) < 20:
            return rows
    raise ValueError("Pagination limit")


def objects(sim, text, app, outbox, diagnostics):
    if app == "gmail":
        rows = pages(sim, "gmail.show_inbox_threads", read=True)
        if outbox:
            rows.extend(pages(sim, "gmail.show_outbox_threads", read=True))
        diagnostics["n_rows"] = len(rows)
        diagnostics["n_labels"] = dict(Counter(str(r["label"]) for r in rows))
        result = set()
        for row in rows:
            priority = "priority" in (row["label"] or "").lower()
            star = row["starred"]
            skip = (priority and star) if "and are also" in text else (priority or star)
            if not skip:
                result.add(row["email_thread_id"])
        return "email_thread_id", result
    if app == "spotify":
        following = {r["artist_id"] for r in pages(sim, "spotify.show_following_artists")}
        liked = {a["id"] for r in pages(sim, "spotify.show_liked_songs") for a in r["artists"]}
        return "artist_id", following - liked if text.startswith("unfollow") else liked - following
    if app == "venmo":
        contacts = pages(sim, "phone.search_contacts")
        chosen = {name for name in ("friend", "coworker", "roommate") if name in text}
        emails = {r["email"] for r in contacts if chosen.intersection(r["relationships"])}
        pending = pages(sim, "venmo.show_received_payment_requests", status="pending")
        return "payment_request_id", {r["payment_request_id"] for r in pending if r["sender"]["email"] in emails}
    raise KeyError(app)


def trial(row, i, outbox):
    task = row["task"]
    pair = EFFECTS[row["family"]]
    labels = set(row["retrieval_set"])
    assert set(pair).intersection(labels) == {pair[0]}
    menu = (labels - set(pair)) | {pair[i]}
    if outbox:
        menu.add("gmail.show_outbox_threads")
    kind = ("outbox" if outbox else "base") + str(i)
    record = dict(task=task, split=row["split"], condition=kind, published=sorted(labels), menu=sorted(menu),
                  coverage=int(labels <= menu), version=version("appworld"), dispatched=0)
    with AppWorld(task_id=task, experiment_name="effect_" + kind, add_login_shortcut=True,
                  random_seed=0, raise_on_failure=True, max_api_calls_per_interaction=1000) as world:
        sim = Simulator(world, menu)
        try:
            text = world.task.instruction.strip().lower()
            assert text.split()[0] in ("unfollow","follow","delete","archive","accept","reject")
            desired = pair[int(text.startswith(("unfollow", "delete", "reject")))]
            key, targets = objects(sim, text, desired.split(".")[0], outbox, record)
            record.update(requested=desired, matches=i==pair.index(desired), targets=len(targets))
            if desired in menu:
                for identifier in sorted(targets):
                    record["dispatched"] += 1
                    sim.call(desired, **{key: identifier})
            record.update(sim.finish())
        except Exception as err:
            record.update(exception=type(err).__name__,
                          where=[(Path(f.filename).name,f.name,f.lineno) for f in traceback.extract_tb(err.__traceback__)][-5:])
        record["calls"] = dict(sim.calls)
    return record


if __name__ == "__main__":
    name = "013" if ALT else ""
    rows = read_json(HERE.parent / "substitutes" / ("alignment"+name+".json"))["records"]
    outdir = HERE / ("results"+name)
    outdir.mkdir(exist_ok=True)
    for row in rows:
        if row["family"] not in EFFECTS:
            continue
        for outbox in ([False, True] if row["family"]=="09ac073" else [False]):
            for i in range(2):
                dest = outdir / (row["task"]+("_outbox" if outbox else "_base")+str(i)+".json")
                if dest.exists():
                    if "exception" not in read_json(dest):
                        continue
                    error_copy=dest.parent.parent / "initial_errors" / dest.name
                    error_copy.parent.mkdir(exist_ok=True)
                    if not error_copy.exists():
                        error_copy.write_bytes(dest.read_bytes())
                result = trial(row,i,outbox)
                dest.write_text(json.dumps(result,indent=2)+"\n",encoding="utf8")
                print(dest.stem, result.get("targets"),result.get("success"),result.get("exception"),flush=True)
                if "exception" in result:
                    break
