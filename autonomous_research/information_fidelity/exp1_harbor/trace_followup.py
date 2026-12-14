"""Check published first-party parity trial receipts without executing trajectories or exposing workbook cells."""
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import re
import time
from collections import Counter
import httpx

HERE=Path(__file__).resolve().parent
REV="0234793d11b6c6d619b4d84ce5fe5e3b02ce9f2a"
BASE="https://huggingface.co/datasets/harborframework/parity-experiments/resolve/"+REV+"/"


def read(path):
    return json.loads((HERE/path).read_bytes())


def run():
    ids=set(read("freeze.json")["selected"])
    groups=read("trace_fork_directories.json")
    fork_counts=[]
    for group in groups:
        names=[r["path"].rsplit("/",1)[-1] for r in group]
        matches=[re.fullmatch(r"1_(.+)_output\.xlsx",n) for n in names]
        canonical={m.group(1) for m in matches if m}
        fork_counts.append({"run_dir":group[0]["path"].rsplit("/",1)[0],"files":len(group),
                            "canonical_output_names_after_collection":len(canonical),
                            "sample_after_collection":sorted(ids&canonical),
                            "event_logs_or_noncanonical_names":[n for n,m in zip(names,matches) if not m]})
    dirs=read("trace_host_dirs.json")
    cl=httpx.Client(timeout=45,follow_redirects=True)
    cache=HERE/"trace_receipts"
    cache.mkdir(exist_ok=True)
    def fetch(url):
        for attempt in range(5):
            try:
                r=cl.get(url)
                if r.status_code<500 and r.status_code!=429:
                    return r
            except httpx.TransportError:
                pass
            time.sleep(min(4,.5*(attempt+1)))
        return None
    def check(d):
        base=d["path"]
        cached=cache/(base.rsplit("/",1)[1]+".json")
        if cached.exists():
            saved=json.loads(cached.read_bytes())
            if len(saved["http_ok"])==3 and "case_reasons" in saved:
                return saved
        files={}
        for name in ("verifier/test-stdout.txt","verifier/report.json","artifacts/manifest.json"):
            url=BASE+base+"/"+name
            r=fetch(url)
            if r is not None and r.status_code==200:
                files[name]=r.content
        stdout=files.get("verifier/test-stdout.txt",b"").decode("utf8",errors="replace")
        rep=json.loads(files["verifier/report.json"]) if "verifier/report.json" in files else {}
        man=json.loads(files["artifacts/manifest.json"]) if "artifacts/manifest.json" in files else {}
        # Only examine evaluator-emitted case receipt lines; package installation output can
        # contain unrelated absence messages. Do not store arbitrary cells from stdout.
        case_lines=[s.strip() for s in stdout.splitlines() if re.match(r"^\s*Test case\s+\d+:",s)]
        absent=any("Output file not found" in s for s in case_lines)
        def reason(s):
            low=s.lower()
            if "pass" in low: return "pass"
            if "output file not found" in low: return "missing_output"
            if "value diff" in low: return "cell_value_mismatch"
            if "worksheet not found" in low: return "missing_worksheet"
            if "answer file missing" in low: return "missing_reference"
            return "unclassified_failure"
        result={"trial":base,"id":base.rsplit("/",1)[1].split("__")[0],
                "http_ok":sorted(files),"sha256":{k:hashlib.sha256(v).hexdigest() for k,v in files.items()},
                "case_receipts":len(case_lines),"case_reasons":[reason(s) for s in case_lines],"explicit_missing_output":absent,
                "passed":rep.get("hard_reward"),"report_cases":rep.get("test_case_results"),
                "manifest_keys":list(man) if isinstance(man,dict) else None,
                "manifest_lists_xlsx":".xlsx" in json.dumps(man).lower(),"provider_calls":0}
        if absent:
            r=fetch(BASE+base+"/agent/trajectory.json")
            result.update(trajectory_http=(r.status_code if r is not None else None))
            if r is not None and r.status_code==200:
                # Candidate path references alone cannot prove a valid published workbook.
                result["trajectory_sha256"]=hashlib.sha256(r.content).hexdigest()
                public_strings=r.text
                raw_paths=re.findall(r"/app/output/[A-Za-z0-9_.-]+\.xlsx",public_strings)
                result["canonical_path_mentioned"]=any(x.endswith("/1_"+result["id"]+"_output.xlsx") for x in raw_paths)
                result["other_xlsx_path_string_count"]=len({x for x in raw_paths if not x.endswith("/1_"+result["id"]+"_output.xlsx")})
        cached.write_text(json.dumps(result,indent=2)+"\n",encoding="utf8")
        return result
    with ThreadPoolExecutor(max_workers=4) as pool:
        host=list(pool.map(check,dirs))
    cov={"fork_trials_scheduled":1200,"fork_canonical_collected_total":sum(r["canonical_output_names_after_collection"] for r in fork_counts),
         "fork_frozen_collected":sum(len(r["sample_after_collection"]) for r in fork_counts),
         "fork_precopy_filename_trial_events_observable":sum(len(r["event_logs_or_noncanonical_names"]) for r in fork_counts),
         "harbor_sample_trials":len(host),"harbor_sample_receipt_coverage":sum(bool(r["case_receipts"]) for r in host),
         "harbor_explicit_missing_output":sum(r["explicit_missing_output"] for r in host),
         "harbor_manifest_lists_xlsx":sum(r["manifest_lists_xlsx"] for r in host),
         "harbor_pass":sum(r["passed"]==1 for r in host),"harbor_fail":sum(r["passed"]==0 for r in host),
         "harbor_receipt_reasons":dict(Counter(reason for r in host for reason in r["case_reasons"]))}
    (HERE/"natural_trace_audit.json").write_text(json.dumps({"revision":REV,"counts":cov,"fork":fork_counts,"harbor":host},
          indent=2,ensure_ascii=False)+"\n",encoding="utf8")
    print(json.dumps(cov))


if __name__=="__main__":
    run()
