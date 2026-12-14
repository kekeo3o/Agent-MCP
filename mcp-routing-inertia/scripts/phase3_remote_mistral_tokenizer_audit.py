"""Native template and grammar capability, before any second-family model outputs."""
import itertools
import json
import os
from pathlib import Path
root=Path.home()/'txk';phase=root/'projects/mcp-routing-inertia/phase3'
os.environ.update(HF_HOME=str(root/'cache/huggingface'),HF_HUB_DISABLE_IMPLICIT_TOKEN='1',HF_HUB_DISABLE_TELEMETRY='1')
from transformers import AutoTokenizer
from infer import RankingGrammar
tokenizer=AutoTokenizer.from_pretrained(root/'models/other-models/mistral7b-v03',local_files_only=True,trust_remote_code=False)
prompt=tokenizer.apply_chat_template([dict(role='system',content='SYSTEM_SENTINEL'),dict(role='user',content='USER_SENTINEL')],tokenize=False,add_generation_prompt=True)
assert 'SYSTEM_SENTINEL' in prompt and 'USER_SENTINEL' in prompt
class Sequence:
    def __init__(self,value):self.value=value
    def tolist(self):return self.value
allowed=['T001','T002','T003'];outputs=[]
for permutation in itertools.permutations(allowed):
    grammar=RankingGrammar(tokenizer,allowed,3,0);desired=list(grammar.intro)
    for i,name in enumerate(permutation):
        if i:desired+=grammar.sep
        desired+=grammar.options[name]
    desired+=grammar.end+[tokenizer.eos_token_id]
    prefix=[]
    for token in desired:
        assert token in grammar(0,Sequence(prefix));prefix.append(token)
    text=tokenizer.decode(prefix,skip_special_tokens=True);parsed=json.loads(text)
    assert parsed['ranked_tool_ids']==list(permutation);outputs.append(text)
result=dict(status='passed',model='mistralai/Mistral-7B-Instruct-v0.3',native_system_role_preserved=True,
    template_probe=prompt,grammar_permutations_tested=len(outputs),grammar_outputs=outputs,
    policy='Native model chat template; same fixed ranking protocol, no prompt tuning or reference labels')
(phase/'reports/mistral_tokenizer_audit.json').write_text(json.dumps(result,indent=2));print(json.dumps(result))
