"""Offline, deterministic AppWorld route comparisons. Only simulator music objects are changed."""
from collections import Counter
import argparse
import json
import os
from pathlib import Path
import re
import traceback
import warnings

from prepare import ALT, CACHE, HERE, RUNTIME

os.environ.update(APPWORLD_ROOT=str(RUNTIME), APPWORLD_CACHE=str(CACHE / ("appworld013" if ALT else "appworld")),
                  IPYTHONDIR=str(CACHE / ("ipython013" if ALT else "ipython")), PYTHON_DOTENV_DISABLED="1")
os.chdir(RUNTIME)
warnings.filterwarnings("ignore", module="jwt.api_jwt")

from appworld import AppWorld


def read_json(path):
    return json.loads(path.read_bytes())


class Simulator:
    def __init__(self, world, menu=None):
        self.world = world
        self.menu = menu
        self.tokens = {}
        self.calls = Counter()
        self.errors = Counter()
        self.user = world.task.supervisor
        self.user["account_passwords"] = {
            item["account_name"]: item["password"]
            for item in world.apis.supervisor.show_account_passwords()
        }

    def record(self, tool):
        if self.menu is not None and tool not in self.menu:
            raise RuntimeError("Attempted call outside the assigned menu")
        self.calls[tool] += 1

    def call(self, tool, **arguments):
        app, api = tool.split(".")
        if app not in self.tokens:
            self.record(app + ".login")
            self.tokens[app] = self.world.apis[app].access_token_from(self.user, disable_expiry=False)
        self.record(tool)
        return self.world.apis[app][api](access_token=self.tokens[app], **arguments)

    def paged(self, tool):
        records = []
        for index in range(100):
            page = self.call(tool, page_index=index, page_limit=20)
            if not isinstance(page, list):
                raise ValueError("Unexpected page type")
            records.extend(page)
            if len(page) < 20:
                return records
        raise RuntimeError("Unexpectedly long list")

    def finish(self):
        self.world.apis.supervisor.complete_task()
        self.world._save_state(self.world.output_db_home_path_on_disk)
        score = self.world.evaluate()
        return {"evaluated": True, "success": score.success, "passed": score.pass_count,
                "failed": score.fail_count, "tests": score.num_tests}


def contact_probe(sim, task):
    # The evaluator's identities are used only to score membership; never sent as query filters.
    contacts = sim.paged("phone.search_contacts")
    source = "venmo.show_transactions" if task.startswith("22cc237") else "venmo.show_sent_payment_requests"
    transactions = sim.paged(source)
    truth = sim.world.task.ground_truth.private_data
    person_ids = (list(map(int, truth["pending_user_id_to_share"])) if task.startswith("22cc237")
                  else [truth["person_venmo_user_id"]])
    users = [sim.world.models.venmo.User.find_one(id=key) for key in person_ids]
    assert all(users)
    identity = {user.email: f"{user.first_name} {user.last_name}" for user in users}
    assert len(identity) == len(person_ids)
    observations = {}
    for mode in ["first_page", "complete"]:
        phone_rows = contacts[:20] if mode == "first_page" else contacts
        money_rows = transactions[:20] if mode == "first_page" else transactions
        names = {f"{c['first_name']} {c['last_name']}" for c in phone_rows}
        phone = {c["email"] for c in phone_rows}
        parties = [r[side] for r in money_rows for side in ("sender", "receiver")]
        money = {p["email"] for p in parties}
        observations[mode] = {
            "both": len(set(identity) & phone & money),
            "only_phone": len(set(identity) & (phone - money)),
            "only_history": len(set(identity) & (money - phone)),
            "neither": len(set(identity) - phone - money),
            "phone_unique_name": sum(
                name in names and {c["email"] for c in phone_rows if f"{c['first_name']} {c['last_name']}" == name} == {email}
                for email, name in identity.items()),
            "history_unique_name": sum(
                {p["email"] for p in parties if p["name"] == name} == {email}
                for email, name in identity.items()),
        }
    return {"n_targets":len(identity),"contacts":len(contacts),"history":len(transactions),
            "contact_roles":[("both" if u.email in money and u.email in phone else
                              "phone" if u.email in phone else "history" if u.email in money else "neither")
                             for u in users],
            "source":source, "observations":observations, "evaluated":False}


def song_ids(records):
    return {song for item in records for song in (item["song_ids"] if "song_ids" in item else [item["song_id"]])}


def select_songs(sim, route, instruction):
    source = route if route in {"song","album","playlist"} else "playlist"
    if route == "language":
        if "song library" in instruction:
            source = "song"
        elif "album library" in instruction:
            source = "album"
        else:
            assert "playlist" in instruction
    liked = song_ids(sim.paged("spotify.show_liked_songs")) if route != "playlists_only" else set()
    library = song_ids(sim.paged(f"spotify.show_{source}_library")) if route != "liked_only" else set()
    if route == "liked_only":
        selected = liked
    elif route == "playlists_only":
        selected = library
    elif route == "listed_union":
        selected = liked | library
    elif "not liked" in instruction:
        selected = library - liked
    else:
        selected = library & liked
    return selected, {"selected":len(selected),"liked":len(liked),"library":len(library),"source":source}


def spotify_probe(sim, task, route):
    instruction = sim.world.task.instruction.lower()
    selected, result = select_songs(sim, route, instruction)
    # Read evaluator-side IDs only after the route has made its selection.
    oracle = read_json(RUNTIME / "data/tasks" / task / "ground_truth/private_data.json")
    if task.startswith("3ab5b8b"):
        gold = set(oracle["to_download_song_ids"])
        for song in sorted(selected):
            try:
                sim.call("spotify.download_song",song_id=song)
            except Exception as exc:
                message = str(exc).lower()
                if "already" not in message or "download" not in message:
                    raise
                sim.errors["already_downloaded"] += 1
    elif task.startswith("692c77d"):
        gold = set(oracle["to_add_review_song_ids"]) | set(oracle["to_update_review_song_ids"])
        stars = int(re.search(r"([1-5])-star", instruction)[1])
        for song in sorted(selected):
            sim.record("spotify.show_song_reviews")
            reviews = sim.world.apis.spotify.show_song_reviews(song_id=song,user_email=sim.user.email)
            assert len(reviews) <= 1
            if not reviews:
                sim.call("spotify.review_song",song_id=song,rating=stars)
            elif (reviews[0]["rating"] < stars if "lower" in instruction else reviews[0]["rating"] > stars):
                sim.call("spotify.update_song_review",review_id=reviews[0]["song_review_id"],rating=stars)
    else:
        raise ValueError("Unsupported simulator operation")
    result.update(gold_actions=len(gold), missed_ids=len(gold - selected), beyond_new_actions=len(selected - gold))
    return result | sim.finish()


def like_probe(sim, route):
    result = {}
    for kind in ("song","album"):
        key = kind + "_id"
        library = {item[key] for item in sim.paged(f"spotify.show_{kind}_library")}
        liked = set()
        if route == "read_first":
            liked = {item[key] for item in sim.paged(f"spotify.show_liked_{kind}s")}
        for identifier in sorted(library - liked):
            try:
                sim.call(f"spotify.like_{kind}", **{key:identifier})
            except Exception as exc:
                message = str(exc).lower()
                if "already" not in message or "like" not in message:
                    raise
                sim.errors[f"already_liked_{kind}"] += 1
        result[kind] = {"library":len(library),"excluded":len(library & liked)}
    return result | sim.finish()


def compare_library(sim, task, route):
    instruction = sim.world.task.instruction.lower()
    if "song library" in instruction:
        source = "song"
    elif "album library" in instruction:
        source = "album"
    else:
        assert "playlist" in instruction
        source = "playlist"
    genre = task.startswith("425a494")
    if route in {"song","album","playlist"}:
        source = route
    if route == "listed" and not genre:
        source = "song" if task.startswith("1150ed6") else "playlist"
    if genre and route == "listed":
        song_pool = song_ids(sim.paged("spotify.show_liked_songs"))
        source = "liked"
    else:
        song_pool = song_ids(sim.paged(f"spotify.show_{source}_library"))
        if genre:
            song_pool &= song_ids(sim.paged("spotify.show_liked_songs"))
    songs = []
    for key in sorted(song_pool):
        sim.record("spotify.show_song")
        songs.append(sim.world.apis.spotify.show_song(song_id=key))
    result = {"source":source, "pool_size":len(songs)}
    answer = None
    if task.startswith("1150ed6"):
        year = re.search(r"\b(\d{4})\b", instruction)[1]
        choices = sorted(r["song_id"] for r in songs if str(r["release_date"]).startswith(year))
        if choices:
            sim.call("spotify.play_music", song_id=choices[0])
        oracle = set(sim.world.task.ground_truth.private_data["song_ids"])
        result.update(candidates=len(choices), overlap=len(set(choices) & oracle), gold_size=len(oracle))
    elif genre:
        counts = Counter(s["genre"] for s in songs)
        if counts:
            optimum = min(counts.values()) if "least" in instruction else max(counts.values())
            ties = sorted(k for k,v in counts.items() if v == optimum)
            result["ties"] = len(ties)
            answer = ties[0]
    elif songs:
        field = "like_count" if "most-liked" in instruction else "play_count"
        optimum = (min if "least" in instruction else max)(s[field] for s in songs)
        ties = [s for s in songs if s[field] == optimum]
        result["ties"] = len(ties)
        answer = ties[0]["title"]
    sim.world.apis.supervisor.complete_task(answer=answer)
    sim.world._save_state(sim.world.output_db_home_path_on_disk)
    score = sim.world.evaluate()
    return result | {"evaluated":True, "success":score.success, "passed":score.pass_count,
                     "failed":score.fail_count,"tests":score.num_tests}


def evaluate(task, route, labels):
    with AppWorld(task_id=task, experiment_name="audit_" + route, add_login_shortcut=True,
                  random_seed=0, raise_on_failure=True, max_api_calls_per_interaction=1000) as world:
        sim = Simulator(world)
        if route == "contact_probe":
            out = contact_probe(sim, task)
        elif task.startswith("f3f60f0"):
            out = like_probe(sim, route)
        elif task.startswith(("82e2fac","1150ed6","425a494")):
            out = compare_library(sim, task, route)
        else:
            out = spotify_probe(sim, task, route)
        out.update(calls=dict(sim.calls),errors=dict(sim.errors),
                   covered_labels=labels <= set(sim.calls),label_only=sorted(labels-set(sim.calls)),
                   calls_only=sorted(set(sim.calls)-labels))
        return out


CONDITIONS = {
    "22cc237": ["contact_probe"],
    "60d0b5b": ["contact_probe"],
    "3ab5b8b": ["liked_only", "playlists_only", "listed", "listed_union", "language"],
    "692c77d": ["listed","language"],
    "f3f60f0": ["read_first","library_only"],
    "82e2fac": ["listed","language"],
    "1150ed6": ["listed","language"],
    "425a494": ["listed","language"],
}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--family",choices=list(CONDITIONS))
    parser.add_argument("--repeat", action="store_true")
    args = parser.parse_args()
    rows = read_json(HERE / ("alignment013.json" if ALT else "alignment.json"))["records"]
    labels = {row["task"]: set(row["retrieval_set"]) for row in rows}
    directory = HERE / ("observations013" if ALT else "observations")
    directory.mkdir(exist_ok=True)
    for family, routes in CONDITIONS.items():
        if args.family is not None and family != args.family:
            continue
        for i in range(1,4):
            task = f"{family}_{i}"
            for route in routes:
                dest = directory / f"{task}_{route}.json"
                if dest.exists() and not args.repeat and "exception" not in read_json(dest):
                    continue
                try:
                    result = evaluate(task,route,labels[task])
                except Exception as exc:
                    result = {"exception":type(exc).__name__,
                              "where":[[Path(f.filename).name,f.name,f.lineno] for f in traceback.extract_tb(exc.__traceback__)]}
                result.update(task=task,route=route)
                print(task,route,result.get("success"),result.get("exception"),result.get("errors"),flush=True)
                tmp = dest.with_suffix(".tmp")
                tmp.write_text(json.dumps(result,indent=2)+"\n",encoding="utf-8")
                tmp.replace(dest)
                if "exception" in result:
                    break


if __name__ == "__main__":
    main()
