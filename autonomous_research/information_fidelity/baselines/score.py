"""Rebuild blind-auditor scores with abstentions, truncations and excluded tasks retained."""
from collections import Counter
import json
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
BASE=HERE.parent
sys.path.insert(0,str(BASE.parent/"EXPERIMENTS/port_triage"))
from triage import as_tokens, normalize, occurs
from audit import hashed, read_cases


def read(path):
    return json.loads(path.read_bytes())


def metrics(rows):
    c=Counter()
    for row in rows:
        gt,pred=row["cd_label"],row["prediction"]
        c["n"]+=1
        if pred not in ("yes","no"):
            c[pred]+=1
            continue
        c["classified"]+=1
        c[{(True,"yes"):"tp",(True,"no"):"fn",(False,"yes"):"fp",(False,"no"):"tn"}[gt,pred]]+=1
    positives=sum(row["cd_label"] for row in rows)
    negatives=len(rows)-positives
    def ratio(a,b):
        return round(a/b,4) if b else None
    return {**c,"n":len(rows),"classified":c["classified"],"positives":positives,"negatives":negatives,
            "tp":c["tp"],"fp":c["fp"],"tn":c["tn"],"fn":c["fn"],
            "coverage":ratio(c["classified"],c["n"]),"precision":ratio(c["tp"],c["tp"]+c["fp"]),
            "conditional_recall":ratio(c["tp"],c["tp"]+c["fn"]),"detection_over_all_positive":ratio(c["tp"],positives),
            "f1_classified":ratio(2*c["tp"],2*c["tp"]+c["fp"]+c["fn"]) if positives else None,
            "false_alarm_over_all_negative":ratio(c["fp"],negatives),
            "conditional_false_positive_rate":ratio(c["fp"],c["fp"]+c["tn"]),
            "conditional_false_negative_rate":ratio(c["fn"],c["fn"]+c["tp"]),
            "unclassified":len(rows)-c["classified"],
            "review_queue_alarm_or_unclassified":len(rows)-c["classified"]+c["tp"]+c["fp"]}


def responses(folder):
    pred={}
    http=[]
    for sent in sorted(folder.glob("*.sent.json")):
        packet=read(sent)["request"]
        cohort, *_, mode=sent.name.split(".")[0].split("-")
        ids=[i["id"] for i in json.loads(packet["messages"][1]["content"])]
        file=sent.with_name(sent.name.replace(".sent.",".result."))
        if not file.exists():
            raise RuntimeError("Pending request "+sent.name)
        row=read(file)
        raw=row.get("raw",{})
        finish=(raw.get("choices") or [{}])[0].get("finish_reason")
        usage=raw.get("usage") or {}
        http.append(dict(request=sent.name,cohort=cohort,mode=mode,status=row.get("status"),
                         error=row.get("error"),finish=finish,seconds=row["seconds"],usage=usage))
        items=row.get("predictions",[])
        for identifier in ids:
            valid=[i for i in items if isinstance(i,dict) and i.get("id")==identifier and i.get("cd") in ("yes","no","unknown")]
            if len(valid)==1:
                decision=valid[0]
            else:
                code="length" if finish=="length" else "transport_error" if not row.get("status")==200 else "invalid_output"
                decision={"cd":code}
            pred[(cohort,mode,identifier)]=decision
    return pred,http


def component_runs(folder):
    """Summarize the published protocol and the single-case comparison without imputing labels."""
    records=[]
    for marker in sorted(folder.glob("*.sent.json")):
        stem=marker.name.removesuffix(".sent.json")
        raw=read(folder/(stem+".result.json"))
        parsed=read(folder/(stem+".parsed.json"))
        choice=(raw.get("raw",{}).get("choices") or [{}])[0]
        content=choice.get("message",{}).get("content") or ""
        method=parsed.get("method","published")
        outcome={"id":parsed["id"],"cohort":parsed["cohort"],"method":method,
                 "http_status":raw.get("status"),"finish":choice.get("finish_reason"),
                 "answer_characters":len(content),"parsed":stem+".parsed.json"}
        if raw.get("status")!=200:
            outcome["output_status"]="transport_error"
        elif not content.strip():
            outcome["output_status"]="empty_answer"
        elif method=="published":
            # Only recorded findings are positive evidence that this parser produced a finding.
            outcome["output_status"]="findings" if parsed.get("findings") else "inspect_empty_finding_list"
        else:
            expected_id=hashed("blind-phase2/"+parsed["id"])[:12]
            answers=[p for p in parsed.get("predictions",[]) if p.get("id")==expected_id]
            if len(answers)==1 and answers[0].get("cd") in ("yes","no","unknown"):
                outcome.update(output_status="parsed_label",prediction=answers[0]["cd"],
                               direction=answers[0].get("direction"),other=answers[0].get("other",[]))
            else:
                outcome["output_status"]="invalid_output"
        records.append(outcome)
    return records


def main():
    labels={r["id"]:r for r in (json.loads(l) for l in (HERE/"calibration_labels.jsonl").read_text("utf-8").splitlines())}
    primary,http=responses(HERE/"wire")
    extra,http_extra=responses(HERE/"sensitivity_wire")
    records=[]
    for cohort in ("calibration","exp1_harbor","exp1_inspect"):
        for row in read_cases(cohort):
            task=row["id"]
            label=labels[task]["cd"] if cohort=="calibration" else False
            b,a=(as_tokens(str(row[k])) for k in ("source_prompt","ported_prompt"))
            literals=[str(v).lower().strip() for v in row.get("verifier_constants",[])]
            hits=[v for v in literals if v and occurs(v,a) and not occurs(v,b)]
            header=dict(id=task,cohort=cohort,cd_label=label,
                        endpoint={"exp1_harbor":"supplementary parity fork; primary H",
                                  "exp1_inspect":"observed interface of frozen endpoints",
                                  "calibration":"previously reviewed development tasks"}[cohort],
                        reference_tier=labels[task]["strength"] if cohort=="calibration" else "reviewed_channels_no_observed_cd")
            for method,alarm in (("diff",normalize(row["source_prompt"])!=normalize(row["ported_prompt"])),("constants",bool(hits))):
                records.append({**header,"method":method,"prediction":"yes" if alarm else "no",
                                "matched_count":len(hits) if method=="constants" else None})
            for mode in ("single","paired"):
                key=(cohort,mode,hashed("blind-phase2/"+task)[:12])
                reason="withheld" if not row.get("llm_send_allowed",True) else "missing"
                reply=primary.get(key,{"cd":reason})
                records.append({**header,"method":mode,"prediction":reply["cd"],"direction":reply.get("direction"),
                                "other":reply.get("other",[]),"evidence":reply.get("evidence")})
                if key in extra:
                    v=extra[key]
                    records.append({**header,"method":mode+"_high","prediction":v["cd"],"direction":v.get("direction"),
                                    "other":v.get("other",[]),"evidence":v.get("evidence")})
    groups={}
    for cohort in ("calibration","exp1_harbor","exp1_inspect"):
        groups[cohort]={method:metrics([r for r in records if r["cohort"]==cohort and r["method"]==method])
                        for method in ("diff","constants","single","paired","single_high","paired_high")}
    executable_calibration={method:metrics([r for r in records if r["cohort"]=="calibration" and r["method"]==method
                                            and r["reference_tier"]=="executable"])
                            for method in ("diff","constants","single","paired")}
    component={folder:component_runs(HERE/folder) for folder in ("published_wire","recovery_wire")}
    (HERE/"scores.json").write_text(json.dumps({"groups":groups,"executable_calibration":executable_calibration,"component_runs":component,
                                               "requests":http+http_extra,"predictions":records},
                                              ensure_ascii=False,indent=2),encoding="utf-8")
    print(json.dumps({k:{m:[v["n"],v.get("classified",0),v["tp"],v["fp"]] for m,v in g.items()} for k,g in groups.items()}))


if __name__=="__main__":
    main()
