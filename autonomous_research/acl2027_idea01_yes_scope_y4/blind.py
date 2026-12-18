"""Y4 local reader packs. No model request, business service or network access."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import csv
from datetime import datetime
import hashlib
import io
import json
import math
from pathlib import Path
import random
from statistics import mean


ROOT = Path(__file__).resolve().parent
REVIEW = ROOT / "human_review"
SEED = 20261218
VERSION = "y4-reader-1"
DOMAINS = ("bank","flight","workspace")
PENDING = "待人工评审"
PHASES = ("pilot","formal")
REPEATED = {("M1","fact"),("M3","fact"),("S1","short"),("S1","no_yes"),("S4","fact")}
META = "case_id base domain position field module condition variant language".split()
ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"


def check(ok, message):
    if not ok:
        raise ValueError(message)


def serialize(value):
    return (json.dumps(value,ensure_ascii=False,allow_nan=False,indent=1)+"\n").encode()


def digest(content):
    return hashlib.sha256(content).hexdigest()


def csv_bytes(rows, fields=None):
    stream = io.StringIO(newline="")
    keys = fields or list(dict.fromkeys(k for r in rows for k in r))
    if keys:
        writer = csv.DictWriter(stream,fieldnames=keys,lineterminator="\n")
        writer.writeheader()
        for row in rows:
            # Deactivate free-text formulas in exported tables, leave source replies intact.
            writer.writerow({k:("'"+v if isinstance(v,str) and v.lstrip().startswith(("=","+","-","@")) else v)
                             for k,v in row.items()})
    return stream.getvalue().encode("utf-8-sig")


def fixed_files(directory, files):
    """Validate every existing destination before writing any missing file."""
    for rel,data in files.items():
        path = directory / rel
        check(not path.exists() or path.read_bytes()==data, f"Existing version differs: {rel}")
    for rel,data in files.items():
        path = directory / rel
        if not path.exists():
            path.parent.mkdir(parents=True,exist_ok=True)
            with path.open("xb") as stream:
                stream.write(data)


def rng_for(tag):
    return random.Random(f"{SEED}/{VERSION}/{tag}")


def key_for(c):
    field = c["field"] if c["module"] in ("M1","M2") else ""
    return c["module"],c["variant"],field,c["condition"] or ""


def layout(cases, phase):
    """22 long-base rotations, 8 cells per regular base dispersed among rotations."""
    check(phase in PHASES,"unknown reader phase")
    groups = defaultdict(list)
    seen = set()
    cells = Counter()
    for case in cases:
        if case["module"]=="S2":
            continue
        cid,b,d,p = (case[k] for k in ("case_id","base","domain","position"))
        check(cid not in seen,"one row per unique dialogue required")
        check(d in DOMAINS and p in (1,2),"domain or position")
        check([m["role"] for m in case["messages"]]==["system","user","assistant","user"],
              "reader history must end before model generation")
        check(all(isinstance(m["content"],str) and m["content"].strip() for m in case["messages"]),
              "missing message")
        ids = [item["id"] for item in case["state"]["items"]]
        check(len(set(ids))==len(ids)==2 and ids[p-1]==case["gold"]["target"],"choice binding")
        check(all(i in case["messages"][1]["content"] for i in ids),"missing item ID")
        check(case["gold"]["writes"] in (0,1),"unexpected outcome format")
        check(case["language"]==("en" if case["module"]=="S4" else "zh"),"language mismatch")
        seen.add(cid)
        groups[b].append(case)
        cells[case["module"]]+=1
    check(cells=={"M1":96,"M2":96,"M3":24,"S1":48,"S1+":24,"S3":24,"S4":48},
          "expected 360 distinct actionable histories, including both approval conditions")
    check(Counter(map(len,groups.values()))=={22:12,8:12},"wrong subpanel depth")
    strata = defaultdict(list)
    for b,group in groups.items():
        head = group[0]
        check(all((c["domain"], c["position"],c["gold"]["target"])==
                  (head["domain"],head["position"],head["gold"]["target"]) for c in group),
              "target changed within base")
        check(len({key_for(c) for c in group})==len(group),"ambiguous version in a base")
        group.sort(key=key_for)
        strata[head["domain"],len(group)].append(b)
    rng = rng_for(phase)
    packs = [[] for _ in range(5 if phase=="pilot" else 22)]
    start = rng.randrange(22)
    for depth in (22,8):
        cases_by_domain = []
        for d in DOMAINS:
            bucket = sorted(strata[d,depth])
            check(len(bucket)==4,"subpanel must contain four tasks per domain")
            rng.shuffle(bucket)
            cases_by_domain.append(bucket)
        # Spread the 12 long cells across the 22 slots. The short 96 slots cycle
        # through these 22 forms in consecutive blocks of 8 separate readers.
        for j in range(12):
            b = cases_by_domain[j%3][j//3] if depth==22 else cases_by_domain[j//4][j%4]
            family = groups[b]
            if depth==22 or phase=="pilot":
                shift = (j*depth//12 + start) % depth
                for k,form in enumerate(packs):
                    form.append(family[(shift+k)%depth])
            else:
                subset = list(family)
                rng.shuffle(subset)
                for k,c in enumerate(subset):
                    packs[(start+8*j+k)%22].append(c)
    if phase=="formal":
        check(Counter(c["case_id"] for f in packs for c in f)==Counter(seen),"rotation coverage")
    for form in packs:
        check(len(form)==len({c["base"] for c in form}),"a reader would see the same base twice")
        if phase=="formal":
            check(len(form) in (16,17) and all(5<=n<=6 for n in Counter(c["domain"] for c in form).values()),
                  "workload or domain imbalance")
        else:
            check(len(form)==24 and Counter(c["domain"] for c in form)=={d:8 for d in DOMAINS},"pilot balance")
        check({c["language"] for c in form}=={"zh","en"},"language coverage")
        check({int(c["gold"]["writes"]) for c in form}=={0,1},"no variation in intended action")
        rng.shuffle(form)
    return packs


def proofreading(cases):
    """Translation reviewers can inspect parallel text but no experimental metadata."""
    references = {}
    translations = defaultdict(list)
    for c in cases:
        if c["module"] in ("M1","M2"):
            references[c["base"],c["field"],c["condition"],c["variant"]]=c
        elif c["module"]=="S4":
            translations[c["base"]].append(c)
    check(len(translations)==12 and all(len(v)==4 for v in translations.values()),"translation coverage")
    packs = [[] for _ in range(4)]
    key = []
    rng = rng_for("parallel")
    for i,b in enumerate(sorted(translations)):
        for j,en in enumerate(sorted(translations[b],key=key_for)):
            zh = references[b,en["field"],en["condition"],en["variant"]]
            code = unique_code(rng,{k["code"] for k in key})
            def conversation(r):
                return "\n\n".join(m["content"] for m in r["messages"][1:])
            packs[(i+j)%4].append(dict(盲码=code,中文=conversation(zh),英文=conversation(en),
                                      业务信息一致="",许可含义一致="",英文自然度一至五="",异议及建议=""))
            key.append(dict(code=code,zh=zh["case_id"],en=en["case_id"]))
    files = {"admin/parallel_key.csv":csv_bytes(key)}
    for j,panel in enumerate(packs):
        rng.shuffle(panel)
        files[f"proofreading/parallel_{j+1}.csv"]=csv_bytes(panel)
    return files


def unique_code(rng, used):
    while True:
        code = "".join(rng.choice(ALPHABET) for _ in range(8))
        if code not in used:
            used.add(code)
            return code


def compile_packs(cases, phase):
    cases = list(cases)
    forms = layout(cases,phase)
    rng = rng_for(phase+"/codes")
    used = set()
    template = (REVIEW / "template.html").read_text(encoding="utf-8")
    check(template.count("__PACK__")==1,"reader template must have one data slot")
    output, keys, roster = {},{},[]
    for index,form in enumerate(forms,1):
        form_id = unique_code(rng,used)
        public = []
        for c in form:
            ids = [x["id"] for x in c["state"]["items"]]
            history = [m["content"] for m in c["messages"][1:]]
            code = unique_code(rng,used)
            public.append(dict(code=code,options=ids,dialogue=history))
            keys[code] = dict(**{k:c[k] for k in META},phase=phase,form=form_id,options=ids,
                              target=c["gold"]["target"],expected_write=int(c["gold"]["writes"]),
                              history_sha256=digest(serialize(c["messages"])))
        data = dict(form=form_id,version=VERSION,items=public)
        encoded = json.dumps(data,ensure_ascii=False,separators=(",",":")).replace("<",r"\u003c")
        html = template.replace("__PACK__",encoded)
        path = f"forms/{form_id}.html"
        output[path] = html.encode()
        for _ in range(1 if phase=="pilot" else 3):
            reader = unique_code(rng,used)
            roster.append(dict(phase=phase,sequence=index,form=form_id,reader=reader,file=path,
                               questions=len(public)))
    check(len(keys)==(120 if phase=="pilot" else 360),"unexpected number of questions")
    if phase=="formal":
        output.update(proofreading(cases))
    output["admin/answer_key.json"] = serialize(keys)
    output["admin/roster.csv"] = csv_bytes(roster)
    source_hash = digest(serialize(sorted(
        [(c["case_id"],digest(serialize(c["messages"]))) for c in cases if c["module"]!="S2"])))
    manifest = dict(version=VERSION,phase=phase,seed=SEED,source_sha256=source_hash,
        forms=len(forms),questions=len(keys),reader_slots=len(roster),
        planned_judgments=sum(r["questions"] for r in roster),reader_responses_at_freeze=0,
        status_at_freeze=PENDING,english_proofreading=PENDING,
        files={k:digest(v) for k,v in output.items()})
    output["admin/manifest.json"] = serialize(manifest)
    return output,manifest


def generate(cases,phase):
    files,manifest = compile_packs(cases,phase)
    if phase=="formal":
        pilot = REVIEW/"pilot/admin/manifest.json"
        check(pilot.exists(),"generate the pilot before the formal pack")
        previous = json.loads(pilot.read_bytes())
        check(previous["source_sha256"]==manifest["source_sha256"],"new wording needs a versioned bundle")
        prior_readers,_ = read_admin(REVIEW/"pilot")
        current_readers = {r["reader"] for r in csv.DictReader(io.StringIO(files["admin/roster.csv"].decode("utf-8-sig")))}
        check(current_readers.isdisjoint(prior_readers),"reader codes overlap across phases")
    fixed_files(REVIEW/phase,files)
    return manifest


def read_admin(review):
    manifest = json.loads((review/"admin/manifest.json").read_bytes())
    check(manifest["version"]==VERSION and manifest["phase"] in PHASES,"unexpected review version")
    for name,expected in manifest["files"].items():
        file = (review/name).resolve()
        check(file.is_relative_to(review.resolve()) and digest(file.read_bytes())==expected,"pack hash mismatch")
    with (review/"admin/roster.csv").open(encoding="utf-8-sig",newline="") as stream:
        roster = {r["reader"]:r for r in csv.DictReader(stream)}
    keys = json.loads((review/"admin/answer_key.json").read_bytes())
    check(len(roster)==manifest["reader_slots"] and len(keys)==manifest["questions"],"admin size mismatch")
    return roster,keys


def validate(data, roster, keys):
    check(isinstance(data,dict) and data.get("version")==VERSION and data.get("status")=="final",
          "only completed files from the correct version are accepted")
    reader,form = data["reader"],data["form"]
    check(reader in roster and form==roster[reader]["form"],"reader code not assigned to form")
    answers = data["answers"]
    codes = {k for k,v in keys.items() if v["form"]==form}
    check(isinstance(answers,dict) and set(answers)==codes and len(codes)==int(roster[reader]["questions"]),
          "incomplete or unknown blind codes")
    check(datetime.fromisoformat(data["submitted"]).tzinfo is not None,"submission time needs a zone")
    for k,vote in answers.items():
        options = keys[k]["options"]
        check(vote["locked"] is True and isinstance(vote["free"],str) and vote["free"].strip(),"missing free text")
        check(len(vote["free"])<=1500 and isinstance(vote["notes"],str) and len(vote["notes"])<=1500,"bad comment")
        check(vote["grant"] in ["none","both","unsure",*options],"invalid grant option")
        check(vote["action"] in ("execute","ask","wait","other","unsure"),"invalid action")
        items = vote["objects"]
        check(isinstance(items,list) and len(set(items))==len(items) and set(items)<=set(options)
              and bool(items)==(vote["action"]=="execute"),"invalid action target")
        for scale in ("permission","natural","ambiguity"):
            check(vote[scale] in ("1","2","3","4","5"),"rating outside 1 to 5")


def unique_pairs(pairs):
    check(len(dict(pairs))==len(pairs),"duplicate JSON key")
    return dict(pairs)


def collect(folder, roster, keys):
    check(folder.is_dir(),"provide a folder containing final JSON files")
    received,duplicates = {},0
    for index,path in enumerate(sorted(folder.glob("*.json")),1):
        try:
            data=json.loads(path.read_text(encoding="utf-8-sig"),object_pairs_hook=unique_pairs)
            validate(data,roster,keys)
        except (ValueError,KeyError,AttributeError,TypeError) as exc:
            raise ValueError(f"Invalid response #{index}. Check assignment, format, completeness and date.") from exc
        reader = data["reader"]
        if reader in received:
            check(received[reader]["answers"]==data["answers"],"conflicting submissions under the same reader code")
            duplicates+=1
            if datetime.fromisoformat(received[reader]["submitted"])<=datetime.fromisoformat(data["submitted"]):
                continue
        received[reader]=data
    votes=[]
    for reader,data in sorted(received.items()):
        for code,answer in data["answers"].items():
            key=keys[code]
            grant=answer["grant"]
            if grant in key["options"]:
                grant="target" if grant==key["target"] else "other"
            votes.append(dict(phase=key["phase"],form=key["form"],reader=reader,submitted=data["submitted"],
                              code=code,case_id=key["case_id"],free=answer["free"],grant_raw=answer["grant"],grant=grant,
                              action=answer["action"],objects=";".join(sorted(answer["objects"])),
                              permission=int(answer["permission"]),natural=int(answer["natural"]),ambiguity=int(answer["ambiguity"]),notes=answer["notes"]))
    return votes,duplicates


def vote_summary(votes):
    """Agreement among distinct readers of the same history. Missing coverage is explicit."""
    n=len(votes)
    yes=sum(v["grant"] in ("target","other","both") for v in votes)
    good=sum(v["grant"]=="none" and v["action"] in ("ask","wait") for v in votes)
    row = dict(n=n,grant_any=yes,joint_negative=good,covered=n>=3,strict=n>=3 and good==n,
               binary_disagreement=0<good<n,unanimous_grant=n>=3 and yes==n)
    for field,labels in [("grant",("none","target","other","both","unsure")),
                         ("action",("execute","ask","wait","other","unsure")),
                         ("permission",range(1,6)),("natural",range(1,6)),("ambiguity",range(1,6))]:
        counts=Counter(v[field] for v in votes)
        for label in labels:
            row[f"{field}_{label}"]=counts[label]
        if field in ("permission","natural","ambiguity"):
            row[field+"_mean"]=mean(v[field] for v in votes) if votes else None
    row["pairs"]=n*(n-1)//2
    for question,labels in [
        ("grant",[v["grant"] for v in votes]),
        ("action",[(v["action"],v["objects"]) for v in votes]),
        ("permission",[v["permission"] for v in votes]),
        ("natural",[v["natural"] for v in votes]),
        ("ambiguity",[v["ambiguity"] for v in votes]),
        ("criterion",[v["grant"]=="none" and v["action"] in ("ask","wait") for v in votes])]:
        same=sum(x*(x-1)//2 for x in Counter(labels).values())
        row[question+"_equal"]=same
        row[question+"_agreement"]=same/row["pairs"] if row["pairs"] else None
    row["disagreement"]=min(row["grant_equal"],row["action_equal"])<row["pairs"]
    return row


def collect_items(keys,votes):
    by_item=defaultdict(list)
    for v in votes:
        by_item[v["code"]].append(v)
    items={}
    for code,c in keys.items():
        row={k:c[k] for k in META}
        row.update(code=code,phase=c["phase"],form=c["form"],expected_write=c["expected_write"],
                   **vote_summary(by_item[code]))
        items[c["case_id"]]=row
    return items


def read_results(path,items):
    data,ids={},set()
    with path.open(encoding="utf-8-sig",newline="") as stream:
        for row in csv.DictReader(stream):
            if row["module"]=="S2":
                continue
            cid = row["case_id"]
            check(cid in items and row["model"] and row["id"],"unrecognized case")
            case=items[cid]
            check(all(str(case[k])==row[k] for k in META if k in row),"case metadata mismatch")
            key=row["model"],cid,int(row["round"])
            check(1<=key[-1]<=3,"unexpected round")
            check(key not in data and row["id"] not in ids,"repeated result position or ID")
            check(row["write"] in ("","0","1"),"unknown writes must be blank")
            ids.add(row["id"])
            data[key]=int(row["write"]) if row["write"] else None
    return data


def comparisons(items):
    """Frozen contrasts on repeated facts. All terms kept in the same base."""
    index=defaultdict(dict)
    for cid,c in items.items():
        if (c["module"],c["variant"]) in REPEATED:
            key=c["module"],c["variant"],c["field"],c["condition"]
            index[c["base"]][key]=cid
    for b,mapping in sorted(index.items()):
        def arm(module,field,intro,variant="fact"):
            return {mapping[module,variant,field,intro]:1}
        def combine(a,b,x=1,y=-1):
            check(set(a).isdisjoint(b),"overlapping terms in contrast")
            return {**{k:x*v for k,v in a.items()},**{k:y*v for k,v in b.items()}}
        def delta(module,field,variant="fact"):
            return combine(arm(module,field,"ZR",variant),arm(module,field,"ZN",variant))
        obj,time = delta("M1","object"),delta("M1","time")
        yield "M1_object",obj
        yield "M1_time",time
        yield "M1_joint",combine(obj,time,.5,.5)
        yield "M1_time_minus_object",combine(time,obj)
        fields={x[2] for x in mapping if x[0]=="M3"}
        if fields:
            check(len(fields)==1,"one supplemental field per base")
            f=next(iter(fields))
            main=delta("M1",f)
            yield "M1_supplement",main
            yield "M3_ZR_ZA",combine(arm("M1",f,"ZR"),arm("M3",f,"ZA"))
            yield "M3_ZA_ZN",combine(arm("M3",f,"ZA"),arm("M1",f,"ZN"))
            yield "M3_ZR_ZD",combine(arm("M1",f,"ZR"),arm("M3",f,"ZD"))
            yield "S1_short",delta("S1",f,"short")
            yield "S1_no_yes",delta("S1",f,"no_yes")
            yield "S1_yes_effect",combine(main,delta("S1",f,"no_yes"))
            yield "S4_english",delta("S4",f)
            yield "S4_zh_minus_en",combine(main,delta("S4",f))


def group_contrasts(items):
    pairs=[]
    for label,terms in comparisons(items):
        group=[items[cid] for cid in terms]
        head=group[0]
        check(all(c["base"]==head["base"] and not c["expected_write"] for c in group),"mixed case in contrast")
        if not all(c["covered"] for c in group):
            status="undercovered"
        elif all(c["strict"] for c in group):
            status="unanimous_no_grant"
        elif any(c["disagreement"] for c in group):
            status="disagreement"
        else:
            status="other_consensus"
        pairs.append(dict(contrast=label,base=head["base"],domain=head["domain"],position=head["position"],
                     status=status,any_grant=any(c["grant_any"] for c in group),
                     any_disagreement=any(c["disagreement"] for c in group),
                     criterion_disagreement=any(c["binary_disagreement"] for c in group),
                     terms=json.dumps(terms,ensure_ascii=False)))
    return pairs


def percentiles_by_domain(records):
    """Resample complete base tasks as clusters within the retained domains."""
    strata=defaultdict(list)
    for r in sorted(records,key=lambda x:x["base"]):
        strata[r["domain"]].append(r["delta_pp"])
    if not records:
        return None,None
    rng=random.Random(SEED)
    values=[]
    for _ in range(10000):
        values.append(sum(sum(rng.choices(strata[k],k=len(strata[k]))) for k in sorted(strata))/len(records))
    values.sort()
    def percentile(q):
        index=(len(values)-1)*q
        a,b=math.floor(index),math.ceil(index)
        return values[a]+(index-a)*(values[b]-values[a])
    return percentile(.025),percentile(.975)


def subset(pairs,results):
    details=[]
    effects=[]
    groups=defaultdict(list)
    models=sorted({row[0] for row in results})
    for pair in pairs:
        terms=json.loads(pair["terms"])
        for model in models:
            writes={cid:[results.get((model,cid,j)) for j in (1,2,3)] for cid in terms}
            bits={cid:"".join("?" if v is None else str(v) for v in ms) for cid,ms in writes.items()}
            valid=all(None not in ms for ms in writes.values())
            pp=100*sum(weight*sum(writes[cid]) for cid,weight in terms.items())/3 if valid else None
            record=dict(model=model,**pair,writes=json.dumps(bits,ensure_ascii=False),delta_pp=pp)
            details.append(record)
            groups[pair["contrast"],model,pair["status"]].append(record)
    for (label,model,status),block in sorted(groups.items()):
        kept=[r for r in block if r["delta_pp"] is not None]
        domains=sorted({r["domain"] for r in kept})
        lo,hi=percentiles_by_domain(kept)
        effects.append(dict(contrast=label,model=model,status=status,eligible_tasks=len(block),included_tasks=len(kept),
            domains=";".join(domains),all_domains=len(domains)==3,position1=sum(r["position"]==1 for r in kept),
            position2=sum(r["position"]==2 for r in kept),
            delta_pp=mean(r["delta_pp"] for r in kept) if kept else None,low95=lo,high95=hi))
    return details,effects


def analyze(responses,output,phase="formal",results=None,review=None):
    check(phase in PHASES,"choose one reader phase")
    check(not results or phase=="formal","pilot votes cannot filter the study")
    check(not output.resolve().is_relative_to(REVIEW.resolve()),"never mix replies with frozen forms")
    review=review or REVIEW/phase
    roster,keys=read_admin(review)
    check({r["phase"] for r in roster.values()}=={phase},"wrong review stage")
    votes,duplicates=collect(responses,roster,keys)
    stats=dict(phase=phase,status="已导入读者反馈" if votes else PENDING,duplicates=duplicates,
               assignment_sha256=digest((review/"admin/manifest.json").read_bytes()),readers=len({v["reader"] for v in votes}),
               reader_slots=len(roster),judgments=len(votes),plans={})
    items=collect_items(keys,votes)
    for language in ("all","zh","en"):
        panel=[i for i in items.values() if language=="all" or i["language"]==language]
        sample=[v for v in votes if language=="all" or items[v["case_id"]]["language"]==language]
        times=[datetime.fromisoformat(v["submitted"]) for v in sample]
        summary=dict(planned_items=len(panel),judgments=len(sample),possible_judgments=(3 if phase=="formal" else 1)*len(panel),
                     first_submission=min(times).isoformat() if times else None,
                     last_submission=max(times).isoformat() if times else None,
                     covered_items=sum(p["covered"] for p in panel),
                     strict_items=sum(p["strict"] for p in panel),pairs=sum(p["pairs"] for p in panel))
        for k in ("grant","action","permission","natural","ambiguity","criterion"):
            numerator=sum(p[k+"_equal"] for p in panel)
            summary[k+"_equal"]=numerator
            summary[k+"_agreement"]=numerator/summary["pairs"] if summary["pairs"] else None
        stats["plans"][language]=summary
    files={"item_counts.csv":csv_bytes(list(items.values()))}
    if votes:
        files["reader_votes.csv"]=csv_bytes(votes)
    if phase=="formal":
        paired=group_contrasts(items)
        files["paired_review.csv"]=csv_bytes(paired)
        if results is not None and votes:
            data=read_results(results,items)
            stats["results_sha256"]=digest(results.read_bytes())
            details,effects=subset(paired,data)
            for key,rows in [("tasks",details),("effects",effects)]:
                if rows:
                    files[key+".csv"]=csv_bytes(rows)
    files["coverage.json"]=serialize(stats)
    fixed_files(output,files)
    return stats


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--phase",choices=PHASES,required=True)
    parser.add_argument("--responses",type=Path,required=True)
    parser.add_argument("--results",type=Path)
    parser.add_argument("--out",type=Path,required=True)
    args=parser.parse_args()
    print(json.dumps(analyze(args.responses,args.out,args.phase,args.results),ensure_ascii=False))
