"""Execute IBM's fixed Python DefUse selector on one public geospatial plotting task."""
from __future__ import annotations
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from urllib.request import urlopen


HERE=Path(__file__).resolve().parent
CACHE=HERE.parent/"cache/ibm_control_public"
IBM="6347ab8ff346689c849e7574902c0c6286f5822c"
BASE="babdfb5d56099ec124c978154cff29c010ce5517"
ID="genericmappingtools__pygmt-4463"
PATCH="https://patch-diff.githubusercontent.com/raw/GenericMappingTools/pygmt/pull/4463.diff"
FILES={
    "src/identifier_usage.py":"abbf4a5bcf74156e95c42850149b7b3ec3fe5ec49d53c48c389d79d049e5b28a",
    "src/identifier_extractor.py":"2b06edc679d9aceae9c0a9c02fbe0e5e82c6edc062e7d5629df4ece4340125e7",
    "src/identifier_information.py":"5ff1ecc523f91f3bd517e6c7de3a0c132369598ca36d342c3d2c9a6d321c8f3d",
    "identity_projection/project_enriched.py":"73dbff948295a566050d042c8c62c41476135ce7c3cdb371ffd489284d699aae",
    "hints_to_release/rendered/declaration/swerebench.jsonl":"df85c88fe83a1c69ae49bb28707c8203fc03270c2f42e2a0788fbf5d78ea1a1c",
    "hints_to_release/rendered/nameonly/swerebench.jsonl":"46ba36cd1609eadad5edfc1722c245e7cde20453a226b4c606786a5de917595c",
    "hints_to_release/rendered/swe_pro/swerebench.jsonl":"9a3343daeb7d9bfe93e5297c7a5bccf23c27ca5607ce53d5ad888b77105c555d",
    "pygmt-4463.diff":"f34f71cdf1a8ff35b1be6a3a8387a87381d59a6d5dd6453dd431b447a33c138e",
}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def materialize():
    for name,expected in FILES.items():
        target=CACHE/name
        if not target.is_file():
            url=PATCH if name.endswith(".diff") else f"https://raw.githubusercontent.com/IBM/swe-hints/{IBM}/{name}"
            with urlopen(url,timeout=40) as resp:
                data=resp.read()
            if sha(data)!=expected:
                raise ValueError(f"Source mismatch: {name}")
            target.parent.mkdir(parents=True,exist_ok=True)
            target.write_bytes(data)
        if sha(target.read_bytes())!=expected:
            raise ValueError(f"Unexpected cached bytes: {name}")


def main():
    materialize()
    deps=HERE.parent/"cache/ibm_defuse_deps"
    sys.path[:0]=[str(CACHE),str(deps)]
    from unidiff import PatchSet
    from src.identifier_usage import IdentifierUsage
    from identity_projection.project_enriched import project_record, PROJECTIONS
    git=os.getenv("IF_GIT_EXECUTABLE") or shutil.which("git")
    if not git:
        raise RuntimeError("Install Git or set IF_GIT_EXECUTABLE")
    os.environ["PATH"]=str(Path(git).resolve().parent)+os.pathsep+os.environ["PATH"]
    os.environ["GIT_TERMINAL_PROMPT"]="0"
    releases={}
    for projection in ("nameonly","declaration","swe_pro"):
        rows=[json.loads(line) for line in (CACHE/f"hints_to_release/rendered/{projection}/swerebench.jsonl").read_text("utf8").splitlines()]
        releases[projection]=next(x for x in rows if x["instance_id"]==ID)
    orig=releases["declaration"]
    assert orig["base_commit"]==BASE and all(row["problem_statement"]==orig["problem_statement"] for row in releases.values())
    diff=PatchSet((CACHE/"pygmt-4463.diff").read_text("utf8"))
    assert len(diff)==5
    impl="".join(str(f) for f in diff if not f.path.startswith("pygmt/tests/"))
    tests="".join(str(f) for f in diff if f.path.startswith("pygmt/tests/"))
    instance={**orig,"patch":impl,"test_patch":tests}
    with tempfile.TemporaryDirectory(prefix="if2-ibm-") as tmp:
        root=Path(tmp).resolve()
        repo=root/"GenericMappingTools__pygmt"
        assert repo.resolve().parent==root and not repo.exists()
        subprocess.run([git,"init","-q",str(repo)],check=True)
        source=os.getenv("IF_IBM_GIT_SOURCE","https://github.com/GenericMappingTools/pygmt.git")
        subprocess.run([git,"-C",str(repo),"-c","credential.helper=","fetch","--quiet","--no-tags","--depth=1",source,BASE],check=True)
        subprocess.run([git,"-C",str(repo),"-c","advice.detachedHead=false","checkout","-q",BASE],check=True)
        revision=subprocess.check_output([git,"-C",str(repo),"rev-parse","HEAD"],text=True).strip()
        assert revision==BASE
        usage=IdentifierUsage.from_instance(instance,root)
        names=usage.get_with("communication")
        # The author's actual selection CLI handles visibility filtering and fallback metadata.
        usage_file=root/"usage.jsonl"
        dataset_file=root/"task.jsonl"
        output=root/"selected.jsonl"
        usage_file.write_text(json.dumps({"instance_id":ID,**usage.model_dump()})+"\n",encoding="utf8")
        dataset_file.write_text(json.dumps(instance)+"\n",encoding="utf8")
        env={**os.environ,"PYTHONPATH":os.pathsep.join([str(CACHE),str(deps)]),"PYTHONUTF8":"1"}
        subprocess.run([sys.executable,"-m","src.identifier_information","--usage",str(usage_file),
                        "--operator","communication","--level","All","--dataset",str(dataset_file),
                        "--output",str(output)],check=True,cwd=CACHE,env=env)
        selected=json.loads(output.read_bytes())
        declaration=project_record(selected,PROJECTIONS["declaration"])
        assert names==["pygmt/src/grdmask.py"]
        assert len(declaration["identifiers"])==1
        entry=declaration["identifiers"][0]
        rendered=f"### `{entry['name']}` ({entry['entity_type']})"
        assert rendered.strip()==orig["hints"].strip()
    report={"instance":ID,"benchmark":"SWE-rebench, released IBM hint sample",
        "implementation_revision":IBM,"upstream_base":revision,"original_pr":PATCH,
        "input_hashes":FILES,"patch_paths":[f.path for f in diff],
        "issue_already_mentions_grdmask":"grdmask" in orig["problem_statement"],
        "raw_code_write_after_visibility_filter":usage.code_write,
        "raw_test_read_after_visibility_filter":usage.test_read,
        "communication":names,"ordinary_forward_intersection":sorted(set(usage.code_write)&set(usage.test_read)),
        "ordinary_backward_intersection":sorted(set(usage.code_read)&set(usage.test_write)),
        "projected_declaration":declaration,"matches_published_declaration_after_outer_strip":True,
        "released_hint_chars":{k:len(r["hints"]) for k,r in releases.items()},
        "released_hint_sha256":{k:sha(r["hints"].encode()) for k,r in releases.items()},
        "coding_agent_runs":0,"model_http":0}
    (HERE/"results.json").write_text(json.dumps(report,indent=2)+"\n",encoding="utf8")
    print(json.dumps({k:report[k] for k in ("instance","communication","released_hint_chars")}))


if __name__=="__main__":
    main()
