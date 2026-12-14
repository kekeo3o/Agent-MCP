"""Load each released task with the real Harbor 0.23 project Task constructor. No agent run."""
from hashlib import sha256
import json
from pathlib import Path
from harbor.models.task.task import Task

root=Path(__file__).resolve().parent
ids=json.loads((root/"freeze.json").read_bytes())["selected"]
out={}
for task_id in ids:
    task=Task(root/"raw/port"/task_id)
    assert not task.has_steps
    out[task_id]=sha256(task.instruction.encode("utf8")).hexdigest()
(root/"host_loader.json").write_text(json.dumps(out,indent=2)+"\n",encoding="utf8")
print("Real Harbor Task instances loaded:",len(out))
