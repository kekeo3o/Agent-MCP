"""Count original document tokens and BGE's 512-token truncation, offline."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import pandas as pd
from tokenizers import Tokenizer
from routing_inertia.common import RAW,PROCESSED,load,dump
from routing_inertia.retrieval import tool_text
tok=Tokenizer.from_file(str(RAW/'bge__tokenizer.json')); tok.no_truncation()
rows=[]; schemas=load(PROCESSED/'atlas_schemas.json')
for view in ['name','name_schema','name_description','full','normalized','original']:
    for name,schema in sorted(schemas.items()):
        text=tool_text(schema,view); n=len(tok.encode(text).ids)
        rows.append(dict(dataset='atlas_schema',tool_id=name,view=view,chars=len(text),tokens=n,truncated_at_512=n>512))
tools=pd.read_parquet(PROCESSED/'toolret_tools.parquet')
for start in range(0,len(tools),128):
    part=tools.iloc[start:start+128]
    lengths=[len(x.ids) for x in tok.encode_batch(part.documentation.tolist())]
    for r,n in zip(part.to_dict('records'),lengths): rows.append(dict(dataset='toolret',tool_id=r['id'],view='original',chars=len(r['documentation']),tokens=n,truncated_at_512=n>512))
f=pd.DataFrame(rows); f.to_csv(PROCESSED/'document_token_audit.csv',index=False)
print(f.groupby(['dataset','view']).agg(n=('tokens','size'),mean_tokens=('tokens','mean'),truncation_rate=('truncated_at_512','mean')).to_string())
