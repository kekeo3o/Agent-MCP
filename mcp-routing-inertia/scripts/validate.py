"""Run offline tests in both isolated environments, preserving exact output."""
import json
import os
import pathlib
import subprocess
import sys
root=pathlib.Path(__file__).resolve().parents[1]; parent=root.parent
dest=root/'reports'; dest.mkdir(exist_ok=True)
env=dict(os.environ,PYTHONIOENCODING='utf-8',MPLCONFIGDIR=str(root/'.cache/matplotlib'),HF_HOME=str(root/'.cache/huggingface'),HF_HUB_DISABLE_TELEMETRY='1')
tmp=root/'.cache/tmp'; tmp.mkdir(parents=True,exist_ok=True)
env.update(TEMP=str(tmp),TMP=str(tmp))
checks=[]
for tag,cwd in [('parent',parent),('research',root)]:
    exe=cwd/'.venv/Scripts/python.exe'; base=root/'.cache'/('pytest-tmp-'+tag)
    assert base.resolve().is_relative_to(root.resolve())
    cmd=[str(exe),'-m','pytest','-q','-o','cache_dir='+str(root/'.cache'/('pytest-'+tag)),'--basetemp',str(base)]
    p=subprocess.run(cmd,cwd=cwd,env=env,capture_output=True,text=True,encoding='utf-8',errors='replace')
    (dest/f'pytest_{tag}.log').write_text(p.stdout+p.stderr,encoding='utf-8')
    checks.append(dict(name=tag,command=cmd,cwd=str(cwd),returncode=p.returncode,output=p.stdout+p.stderr))
(dest/'validation_results.json').write_text(json.dumps(checks,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(checks,ensure_ascii=True,indent=2))
raise SystemExit(any(c['returncode'] for c in checks))
