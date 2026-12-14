"""Offline public-artifact differential: immutable data, real loaders, collectors and comparators."""
from contextlib import chdir, redirect_stdout, redirect_stderr, ExitStack
from io import StringIO
import json
import os
from pathlib import Path
import shutil
from subprocess import CompletedProcess
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch
import warnings
import sys
import tarfile

from bundle import DATA,HERE,RAW,load,records,sha

sys.path.insert(0,str(HERE/".score-deps"))
from openpyxl import load_workbook
import pandas
import openpyxl


def sha_file(path):
    return sha(path.read_bytes())


def portable(text):
    return text.replace("/app/spreadsheets/","spreadsheets/").replace("/app/output/","output/").strip()


def unpack(work,ids,rows):
    dataset=work/"data"/DATA
    dataset.mkdir(parents=True)
    (dataset/"dataset.json").write_text(json.dumps([rows[i] for i in ids]),encoding="utf8")
    with tarfile.open(RAW/"native/data"/(DATA+".tar.gz")) as arc:
        for item in arc:
            parts=item.name.split("/")
            if item.isfile() and len(parts)==4 and parts[:2]==[DATA,"spreadsheet"] and parts[2] in ids:
                dest=dataset.joinpath(*parts[1:]).resolve()
                assert dest.is_relative_to(dataset)
                dest.parent.mkdir(parents=True,exist_ok=True)
                dest.write_bytes(arc.extractfile(item).read())
    return dataset


def primary(single,work):
    run=work/"inference"
    (run/"log").mkdir(parents=True)
    (run/"outputs").mkdir()
    opt=SimpleNamespace(dataset=DATA,model="offline",code_exec_url="offline",conv_id="unused",row=5)
    single.opt=opt
    with patch.object(single,"get_llm_response",side_effect=AssertionError("Recording guard: no external model")) as calls:
        with chdir(run),redirect_stdout(StringIO()),redirect_stderr(StringIO()):
            single.gen_solution(opt)
        assert calls.call_count == 0
    return {str(r["id"]):r["conversation"] for r in
            [json.loads(line) for line in (run/"outputs/conv_single_offline.jsonl").read_text(encoding="utf8").splitlines()]}


def test_fork_collector(agent, rec, dataset, out, evaluation_side_gold, naming):
    out.mkdir()
    task=str(rec["id"])
    observation={}
    opt=SimpleNamespace(dataset=DATA,model="claude-haiku-4-5",max_turns=0,timeout=600)
    def controlled_process(command,**kwargs):
        folder=Path(kwargs["cwd"])
        observation["input_files"]=[p.relative_to(folder).as_posix() for p in folder.rglob("*") if p.is_file()]
        observation["initial_prompt"]=command[-1]
        observation["cli_options"]=command[1:-1]
        # Evaluator-side controlled artifact for an acceptance-set test. No model is used.
        # The sandbox enumerated above never receives a separate reference/answer file.
        output=f"output/1_{task}_output.xlsx" if naming=="canonical" else "output/result.xlsx"
        shutil.copyfile(evaluation_side_gold,folder/output)
        return CompletedProcess(command,0,"","")
    with patch.object(agent.subprocess,"run",side_effect=controlled_process):
        result=agent.run_agent_on_task(rec,str(dataset),str(out),opt)
    return observation,result


def port_grade(port_eval,port,folder,artifact,name):
    # The published verifier main uses container absolute paths. Bind those exact directories
    # under the temporary workspace and run its real aggregation/reward writer.
    output=folder/"app/output"
    output.mkdir(parents=True)
    shutil.copyfile(artifact,output/name)
    (folder/"tests").mkdir()
    shutil.copyfile(port/"tests/config.json",folder/"tests/config.json")
    paths={"/tests/config.json":folder/"tests/config.json","/app/output":output,
           "/logs/verifier":folder/"logs/verifier"}
    def bind(path):
        return paths.get(str(path),Path(path))
    with patch.object(port_eval,"Path",side_effect=bind),patch.dict(os.environ,{"ANSWER_DIR":str(port/"tests/answer_files")}):
        with redirect_stdout(StringIO()),redirect_stderr(StringIO()):
            try: port_eval.main()
            except SystemExit as e: assert e.code==0
    return json.loads((folder/"logs/verifier/report.json").read_bytes())


def run():
    ids=json.loads((HERE/"freeze.json").read_bytes())["selected"]
    rows=records()
    bundles={b["id"]:b for b in map(json.loads,(HERE/"bundle.jsonl").read_text(encoding="utf8").splitlines())}
    ports=json.loads((HERE/"port_tree.json").read_bytes())
    for item in ports:
        data=(RAW/"port"/item["path"]).read_bytes()
        import hashlib
        git_sha=hashlib.sha1(b"blob "+str(len(data)).encode()+b"\0"+data).hexdigest()
        assert git_sha == item["sha"], item["path"]
    sys.path.insert(0,str(RAW/"native/inference"))
    single=load("primary_legacy",RAW/"native/inference/inference_single.py")
    fork=load("native_fork_agent",RAW/"parity_fork/inference/inference_agent.py")
    fork_single=load("fixed_single",RAW/"parity_fork/inference/inference_single.py")
    src_eval=load("fork_verifier",RAW/"parity_fork/evaluation/evaluation.py")
    legacy_eval=load("legacy_verifier",RAW/"native/evaluation/evaluation.py")
    adapter=load("official_adapter",next((RAW/"adapter").rglob("adapter.py")))
    host_inputs=json.loads((HERE/"host_loader.json").read_bytes())
    output=[]
    with TemporaryDirectory(prefix="spreadsheetbench-replay-") as tmp:
        work=Path(tmp).resolve()
        dataset=unpack(work,ids,rows)
        primary_states=primary(single,work)
        rebuilt=work/"rebuilt"
        adapter.SpreadsheetBenchVerifiedAdapter(rebuilt,task_ids=ids,benchmark_dir=work).run()
        for task in ids:
            row=rows[task]; b=bundles[task]; port=RAW/"port"/task
            cfg=json.loads((port/"tests/config.json").read_bytes())
            port_eval=load("port_evaluate_"+task.replace("-","_"),port/"tests/evaluate.py")
            native_dir=dataset/row["spreadsheet_path"]
            orig_input=native_dir/fork.get_input_filename(task,DATA)
            orig_gold=native_dir/src_eval.get_answer_filename(row["id"],1,DATA)
            port_input=port/"environment/spreadsheets"/f"1_{task}_input.xlsx"
            port_gold=port/"tests/answer_files"/f"1_{task}_answer.xlsx"
            assert all(f.is_file() for f in [orig_input,orig_gold,port_input,port_gold])
            bundle_text=b["ported_prompt"]
            staged1,r1=test_fork_collector(fork,row,dataset,work/(task+"-canonical"),orig_gold,"canonical")
            staged2,r2=test_fork_collector(fork,row,dataset,work/(task+"-alternate"),orig_gold,"alternate")
            assert staged1==staged2 and staged1["initial_prompt"]==b["source_prompt"]
            named=f"1_{task}_output.xlsx"
            correct_out=work/(task+"-canonical")/named
            alternate_out=work/(task+"-alternate")/named
            def test(which, file):
                with redirect_stdout(StringIO()),redirect_stderr(StringIO()):
                    if which=="port":
                        return bool(port_eval.compare_workbooks(port_gold,file,cfg["answer_position"])[0])
                    mod=src_eval if which=="source" else legacy_eval
                    try:
                        return bool(mod.compare_workbooks(orig_gold,file,row["instruction_type"],row["answer_position"])[0])
                    except (ValueError,KeyError,TypeError) as exc:
                        return type(exc).__name__
            # Initial-state and correct-output controls. Misplaced-output fixture: fork collection
            # renames it. The released Harbor scorer calls compare_workbooks on canonical path.
            port_cases={label:port_grade(port_eval,port,work/f"{task}_host_{label}",file,name)
                        for label,file,name in [("canonical_correct",orig_gold,named),
                                                ("same_bytes_alternate_name",orig_gold,"result.xlsx"),
                                                ("unchanged_input",orig_input,named)]}
            checks={"canonical_correct":{"fork":test("source",correct_out),"harbor":bool(port_cases["canonical_correct"]["hard_reward"])},
                    "same_bytes_alternate_name":{"fork":test("source",alternate_out),"harbor":bool(port_cases["same_bytes_alternate_name"]["hard_reward"])},
                    "unchanged_input":{"fork":test("source",orig_input),"harbor":bool(port_cases["unchanged_input"]["hard_reward"])},
                    "legacy_core_on_correct_artifact":test("legacy",correct_out)}
            # Native preview code leaves the ExcelFile open. Close it deterministically on
            # Windows without changing any worksheet values or model-visible string.
            real_excel_file=pandas.ExcelFile
            with ExitStack() as opened:
                with patch.object(fork_single.pd,"ExcelFile",side_effect=lambda *a,**kw:
                                  opened.enter_context(real_excel_file(*a,**kw))):
                    preview=fork_single.gen_file_content(orig_input,5)
            # This sensitivity record contains hashes and length only: do not divulge public
            # workbook raw rows to a provider. The main fork on the other hand gets no preview.
            samefiles={f.relative_to(port).as_posix(): (sha_file(f)==sha_file(rebuilt/task/f.relative_to(port)))
                       for f in port.rglob("*") if f.is_file() and "__pycache__" not in f.parts}
            normalized_files={}
            for relative,exact in samefiles.items():
                a=port/relative
                b_file=rebuilt/task/relative
                if a.suffix==".xlsx": equivalent=exact
                elif a.suffix==".json": equivalent=json.loads(a.read_bytes())==json.loads(b_file.read_bytes())
                else: equivalent=a.read_text(encoding="utf8").strip()==b_file.read_text(encoding="utf8").strip()
                normalized_files[relative]=equivalent
            io_equal=(sha_file(orig_input)==sha_file(port_input) and sha_file(orig_gold)==sha_file(port_gold))
            compared=portable(staged1["initial_prompt"])==portable(bundle_text)
            primary_missing=not (native_dir/f"1_{task}_input.xlsx").exists()
            assert primary_missing and primary_states[task]=="" and io_equal and compared
            workbook=load_workbook(port_input,read_only=True,data_only=True,keep_links=False)
            sheet_count=len(workbook.sheetnames)
            workbook.close()
            rowout=dict(id=task, task_id=task,
                primary={"endpoint":"frozen author single-round driver","status":"FileNotFoundError before first model message",
                         "required_input_filename":f"1_{task}_input.xlsx","available_input_filename":orig_input.name,
                         "actual_model_messages":0,"legacy_source_labels":["H"],"endpoint_comparison_outcome":"indeterminate"},
                parity={"source":"documented agent parity fork","labels":["B","F"],
                        "C":False,"D":False,"C_D_scope":"explicit task facts and reviewed input resources only",
                        "B":"Same instruction, type, answer range and binary workbook; paths re-rooted.",
                        "F":"Artifact collection accepts different output filenames. Disagreement is borne out with same correct workbook bytes.",
                        "H":"Agent-provider internal system prompt and dynamically advertised built-in tool schemas not observed over wire.",
                        "E":"File paths and process/container runtime differ; no extra or missing task-specific fact shown.",
                        "G":"Harbor declares its conversion to a file-based agent protocol. A matching parity-source agent was added by the adapter contributor.",
                        "prompt_equal_after_path_normalization":compared,"source_prompt_sha256":sha(staged1["initial_prompt"].encode()),
                        "host_loader_sha256":host_inputs[task],"host_matches_published":host_inputs[task]==sha(bundle_text.encode()),
                        "fork_cli_arguments":staged1["cli_options"],
                        "source_visible_files":staged1["input_files"],"host_environment_files":[p.name for p in (port/"environment/spreadsheets").glob("*")],
                        "source_input_sha256":sha_file(orig_input),"host_input_sha256":sha_file(port_input),
                        "source_gold_sha256":sha_file(orig_gold),"host_gold_sha256":sha_file(port_gold),"sheet_count":sheet_count,
                        "config_source_values_agree":all(cfg[k]==row[k] for k in ["instruction","instruction_type","answer_position"]),
                        "n_tests":cfg["num_test_cases"],"acceptance":checks,"host_official_reward_files":port_cases,
                        "collector_status":{"canonical":r1["status"],"alternate":r2["status"]},
                        "published_files_match_regenerated":samefiles,
                        "published_files_match_regenerated_text_normalized":normalized_files,
                        "answer_position_contains_nbsp":"\u00a0" in cfg["answer_position"]},
                sensitivity={"fork_single_round_preview_sha256":sha(preview.encode()),"preview_chars":len(preview),
                             "native_legacy_default_test_slots":3,"published_harbor_test_slots":cfg["num_test_cases"]},
                external_safe=b["external_safe"])
            output.append(rowout)
    (HERE/"audit.json").write_text(json.dumps({"tasks":output,"n":len(output),"unit":"18 distinct frozen task IDs, one adapter and shared filename rule",
        "versions":{"openpyxl":openpyxl.__version__,"pandas":pandas.__version__},"model_http_requests":0},indent=2,ensure_ascii=False)+"\n",encoding="utf8")
    print("retained",len(output),"primary unavailable",sum(x["primary"]["actual_model_messages"]==0 for x in output))
    for k in ["canonical_correct","same_bytes_alternate_name","unchanged_input"]:
        from collections import Counter
        print(k,dict(Counter((r["parity"]["acceptance"][k]["fork"],r["parity"]["acceptance"][k]["harbor"]) for r in output)))
    print("rebuilt files",sum(sum(r["parity"]["published_files_match_regenerated"].values()) for r in output),
          "of",sum(len(r["parity"]["published_files_match_regenerated"]) for r in output))


if __name__=="__main__":
    with warnings.catch_warnings():
        warnings.simplefilter("ignore",UserWarning)
        run()
