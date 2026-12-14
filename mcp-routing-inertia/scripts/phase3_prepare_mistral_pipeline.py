"""Prepare separate second-family runtime configuration and immutable launchers."""
import json
from pathlib import Path
root=Path(__file__).resolve().parents[1]
cfg=json.loads((root/'configs/phase3_qwen8b.json').read_text());cfg.update(model_id='mistralai/Mistral-7B-Instruct-v0.3',physical_gpu=6)
(root/'configs/phase3_mistral7b.json').write_text(json.dumps(cfg,indent=2))
source=(root/'scripts/phase3_remote_parallel_infer.py').read_text()
source=source.replace("default='qwen3_8b'","default='mistral7b_v03'")
source=source.replace("default='/home/pcl/txk/models/qwen/qwen3-8b'","default='/home/pcl/txk/models/other-models/mistral7b-v03'")
source=source.replace("phase3/configs/qwen8b.json'","phase3/configs/mistral7b.json'")
source=source.replace("project/'environments/phase3/bin/python'","project/'environments/phase3-mistral/bin/python'")
(root/'scripts/phase3_remote_parallel_mistral.py').write_text(source)
source=(root/'scripts/phase3_remote_collect_formal.py').read_text().replace('qwen3_8b','mistral7b_v03')
(root/'scripts/phase3_remote_collect_mistral.py').write_text(source)
