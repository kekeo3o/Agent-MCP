"""Offline inventory and verified recovery of two published benchmark-audit archives."""
from __future__ import annotations

import argparse
import ast
from collections import Counter
import hashlib
from importlib import metadata
import json
import os
from pathlib import Path, PurePosixPath, PureWindowsPath
import re
import shutil
import stat
import tempfile
import tomllib
from urllib.request import Request, urlopen
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
CACHE = HERE / "cache"
ZENODO_API = "https://zenodo.org/api/records/18005835"
ZENODO_METADATA_SHA = "a96532b01167d8bc46e8599f7bf81ac72a40cf412cd484162800cf681753010e"
SWE = "f40434bd41067a16edb97e073470eba02c922462a1cfaa7bad71102d584575cd"
BG_COMMIT = "ffcbcc54166119daab558e29957f8a7a67031cfd"
BG_ROOT = "BenchGuard-" + BG_COMMIT
BG = "93c6c49972bcde007f2c4b49a9c7777f9cae461d4f862d530165d2bf1be5a377"
BG_URL = f"https://codeload.github.com/XinmingTu/BenchGuard/zip/{BG_COMMIT}"
SWE_ROOT = "SWE-bench-Plus-tests/"
FIND = {
    "explicit leakage vocabulary":r"\b(?:leakage|leak(?:s|ed|ing)?|spoilers?|contaminat(?:e|ion|ed))\b",
    "issue and patch fields":r"\b(?:problem_statement|gold_patch|test_patch|model_patch)\b",
    "paired migration terms":r"\b(?:port(?:ed|ing)|migration|cross[-_ ]framework|information fidelity)\b",
    "test generation or coverage":r"test.?generat|path.?coverage|uncovered.?path|mutat(?:ion|e)",
}


def file_digest(path, algorithm="sha256"):
    with path.open("rb") as f:
        return hashlib.file_digest(f, algorithm).hexdigest()


def obtain(path, url, expected, download):
    if path.exists():
        if path.is_symlink() or file_digest(path) != expected:
            raise ValueError(f"Existing cache entry failed integrity check: {path.name}")
        return path
    if not download:
        raise FileNotFoundError(f"Missing {path.name}. Use --download to retrieve the pinned public file.")
    path.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=path.parent) as tmp:
        draft=Path(tmp)/"download"
        with urlopen(Request(url,headers={"User-Agent":"public-research-replication"}),timeout=90) as response, draft.open("xb") as f:
            shutil.copyfileobj(response,f)
        if file_digest(draft)!=expected:
            raise ValueError(f"Downloaded bytes differ from pinned {path.name}; cache was not changed.")
        os.link(draft,path)
    return path


def inventory(cache, download):
    # Zenodo record statistics can change while the experiment file remains fixed.
    # Prefer the byte-exact archived publisher response distributed with the audit.
    meta_path = HERE / "zenodo_18005835_record.json"
    if file_digest(meta_path) != ZENODO_METADATA_SHA:
        raise ValueError("The frozen Zenodo record failed its SHA-256 check")
    meta = json.loads(meta_path.read_bytes())
    published = next(x for x in meta["files"] if x["key"]=="SWE-bench-Plus-tests .zip")
    archive = obtain(cache/"sweplus.zip",published["links"]["self"],SWE,download)
    md5 = file_digest(archive,"md5")
    if published["checksum"]!="md5:"+md5 or published["size"]!=archive.stat().st_size:
        raise ValueError("Archive does not match the publisher's filename record")
    modules, counts, hits, enhancer = [], Counter(), {k:[] for k in FIND}, {}
    methods = []
    with ZipFile(archive) as z:
        files=[i for i in z.infolist() if not i.is_dir()]
        members=len(z.infolist())
        for item in files:
            assert item.filename.startswith(SWE_ROOT)
            path=item.filename[len(SWE_ROOT):]
            part=PurePosixPath(path)
            counts[part.parts[0]]+=1
            if part.parts[0]=="logs" or part.suffix.lower() not in {".py",".md",".toml",".yaml",".yml",".sh"}:
                continue
            data=z.read(item)
            text=data.decode("utf8",errors="replace")
            if part.suffix==".py":
                modules.append(path)
            for label,term in FIND.items():
                lines=[n for n,line in enumerate(text.splitlines(),1) if re.search(term,line,re.I)]
                if lines:
                    hits[label].append({"path":path,"lines":lines})
            if part.parts[:2]==("swebench","test_enhancer") and part.suffix==".py":
                tree=ast.parse(text)
                defs=[node.name for node in tree.body if isinstance(node,(ast.FunctionDef,ast.AsyncFunctionDef,ast.ClassDef))]
                enhancer[path]={"sha256":hashlib.sha256(data).hexdigest(),"top_level_functions_or_classes":defs}
            methods.append(path)
        project=tomllib.loads(z.read(SWE_ROOT+"pyproject.toml").decode())
        extensions=Counter(PurePosixPath(i.filename).suffix.lower() or "(none)" for i in files)
    return {"record":ZENODO_API,"record_doi":meta["doi"],"metadata_sha256":ZENODO_METADATA_SHA,
            "published_filename":published["key"],"download_url":published["links"]["self"],
            "publisher_checksum":published["checksum"],"verified_md5":md5,"verified_sha256":SWE,
            "compressed_archive_bytes":archive.stat().st_size,"uncompressed_file_bytes":sum(i.file_size for i in files),
            "zip_members":members,"regular_file_entries":len(files),"directories":members-len(files),
            "top_level_file_counts":dict(sorted(counts.items())),"file_extension_counts":dict(extensions.most_common()),
            "program_python_files_outside_logs":len(modules),
            "python_parent_directories":dict(sorted(Counter(str(PurePosixPath(n).parent) for n in modules).items())),
            "python_files_outside_logs":sorted(modules),"test_enhancer":enhancer,
            "declared_project_scripts":project.get("project",{}).get("scripts",{}),
            "text_search":{"scope":"UTF-8 (replacement on decode errors), case-insensitive regex on individual lines; non-directory .py/.md/.toml/.yaml/.yml/.sh outside top-level logs/. No user or model via network.",
                           "files_examined":len(methods),"paths":sorted(methods),"regex":FIND,"hits":hits},
            "interpretation":"This fixed release contains an executable test-enhancement implementation (including path selection, generation, predictions and evaluation); the scan found no identified drop-in source/port information-fidelity classifier. Keyword hits are retrieval evidence, not semantic labels.",
            "limitations":["Only this Zenodo record and this file/line protocol were inspected. Excluded generated logs, nontext files, patches and snapshots can contain repeated code.",
                           "Absence of an identified paired-task classifier is not a claim that no related code or method exists elsewhere. No scripts from the archive, live model or generated tests were run."]}


def safe_relative(name):
    if "\\" in name or "\x00" in name:
        raise ValueError("Invalid archive member name")
    parts=name.rstrip("/").split("/")
    for part in parts:
        win=PureWindowsPath(part)
        if part in {"",".",".."} or ":" in part or win.drive or win.is_reserved() or part.endswith(("."," ")):
            raise ValueError("Unsafe archive path component")
    if parts[0] != BG_ROOT:
        raise ValueError("Unexpected archive root")
    return parts[1:]


def check_tree(root,target):
    if not target.resolve().is_relative_to(root.resolve()):
        raise ValueError("Target leaves verified checkout")
    paths = [root, *(root / parent for parent in reversed(target.relative_to(root).parents)), target]
    for path in paths:
        if path.is_symlink() or (path.exists() and getattr(path.stat(follow_symlinks=False),"st_file_attributes",0)&0x400):
            raise ValueError("Unexpected filesystem link or reparse point")


def prepare_benchguard(cache, download):
    archive=obtain(cache/"benchguard.zip",BG_URL,BG,download)
    dest=cache/"benchguard-src"
    check_tree(cache,dest)
    content={}
    seen_names = set()
    with ZipFile(archive) as z:
        for item in z.infolist():
            parts=safe_relative(item.filename)
            if item.is_dir() or parts[:2] != ["src","benchguard"]:
                continue
            mode=stat.S_IFMT(item.external_attr>>16)
            if mode not in {0,stat.S_IFREG} or item.flag_bits&1:
                raise ValueError("Nonregular or encrypted archive entry")
            rel=Path(*parts)
            name = rel.as_posix().casefold()
            if name in seen_names:
                raise ValueError("Duplicate archive output")
            seen_names.add(name)
            content[rel]=z.read(item)
    if len(content) != 56 or Path("src/benchguard/agent/runner.py") not in content:
        raise ValueError("Archive did not match the recorded BenchGuard package layout")
    missing=[]
    for rel,data in content.items():
        path=dest/rel
        check_tree(dest,path)
        if not path.exists():
            missing.append(rel)
        elif not path.is_file() or path.read_bytes()!=data:
            raise ValueError(f"Existing source differs: {rel.as_posix()}")
    # Stage all missing members before publishing. Hard links prevent accidental overwrites
    # if another process creates the destination. Interrupted runs can resume.
    with tempfile.TemporaryDirectory(dir=cache) as tmp:
        for rel in missing:
            stage=Path(tmp)/rel
            stage.parent.mkdir(parents=True,exist_ok=True)
            stage.write_bytes(content[rel])
        for rel in missing:
            path=dest/rel
            check_tree(dest,path)
            path.parent.mkdir(parents=True,exist_ok=True)
            try:
                os.link(Path(tmp)/rel,path)
            except FileExistsError:
                if path.read_bytes()!=content[rel]:
                    raise
    return {"repo":"https://github.com/XinmingTu/BenchGuard","commit":BG_COMMIT,"source_url":BG_URL,"zip_sha256":BG,
            "extraction_scope":"Regular files beneath src/benchguard only; includes published instructions and parsing code. Other archive subtrees are not needed by the audited protocol component.",
            "verified_files":{p.as_posix():hashlib.sha256(data).hexdigest() for p,data in sorted(content.items())}}


def verify_locks(cache):
    result={}
    for folder,slug in [("benchguard-deps","benchguard"),("ibm_defuse_deps","ibm-defuse")]:
        lock=HERE/f"requirements-{slug}-win-py311.lock"
        expected={line for line in lock.read_text(encoding="utf8").splitlines() if line and not line.startswith("#")}
        current={f'{d.metadata["Name"]}=={d.version}' for d in metadata.distributions(path=[str(cache/folder)])}
        if expected!=current:
            raise ValueError(f"Dependency target differs from {lock.name}: missing {len(expected-current)}, extra {len(current-expected)}")
        result[slug]={"environment":"Windows x86-64 CPython 3.11.14 target overlay", "packages":len(current),"lock_sha256":file_digest(lock)}
    return result


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action",choices=["sweplus","benchguard","locks"])
    parser.add_argument("--download",action="store_true",help="Retrieve missing, hash-pinned public archives")
    args=parser.parse_args()
    if args.action=="sweplus": result=inventory(CACHE,args.download)
    elif args.action=="benchguard": result=prepare_benchguard(CACHE,args.download)
    else: result=verify_locks(CACHE)
    output=HERE/f"{args.action}_inventory.json"
    output.write_text(json.dumps(result,ensure_ascii=False,indent=2)+"\n",encoding="utf8")
    print(f"{args.action}: verified; wrote {output.name}")


if __name__=="__main__":
    main()
