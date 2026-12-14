"""Metadata only until the manifest is persisted; fetch a single frozen official archive."""
import hashlib
import json
from freeze import ROOT,NATIVE,NATIVE_BASE,digest
from fetch import get

def main():
    api=f"https://api.github.com/repos/sierra-research/tau2-bench/git/trees/{NATIVE}?recursive=1"
    tree=json.loads(get(api))["tree"]
    groups={}
    for v in tree:
        p=v["path"]
        if v["type"]=="blob" and "retail" in p.rsplit("/",1)[-1] and p.endswith("trials.json") and (p.startswith("data/tau2/results/final/") or "/trajectories/" in p):
            groups.setdefault(v["sha"],[]).append(p)
    candidates=[]
    for sha,paths in groups.items():
        primary=min(paths) # prefer canonical data/* for duplicated leaderboard blobs
        candidates.append({"path":primary,"blob_sha1":sha,"aliases":sorted(paths),"rank":digest(("IF2-20261210|natural-retail|"+primary).encode())})
    candidates.sort(key=lambda x:x["rank"])
    frozen={"commit":NATIVE,"seed":"IF2-20261210|natural-retail|","selector":"One primary path per distinct git blob (lexicographically first alias). Ascending SHA256(prefix+primary). Four-trial Retail archives in canonical data/results/final and official leaderboard trajectory directory.","candidates":candidates,"selected":candidates[0],"study_ids":json.loads((ROOT/"freeze.json").read_text("utf8"))["selected"]}
    f=ROOT/"natural_freeze.json"
    s=json.dumps(frozen,indent=2)+"\n"
    if f.exists(): assert f.read_text("utf8")==s
    f.write_text(s,"utf8",newline="\n")
    print(len(groups),candidates[0]["path"],digest(f.read_bytes()),flush=True)
    file=ROOT/"cache/natural_run.json"
    b=file.read_bytes() if file.exists() else get(NATIVE_BASE+candidates[0]["path"])
    assert hashlib.sha1(f"blob {len(b)}\0".encode()+b).hexdigest()==candidates[0]["blob_sha1"]
    file.write_bytes(b)
    print("downloaded",len(b),digest(b))

if __name__=="__main__":
    main()
