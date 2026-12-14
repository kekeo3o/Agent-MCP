"""Read actual PhaseIV status without rerunning immutable experiments."""
import argparse,json
from .common import REPORT,load
p=argparse.ArgumentParser();p.add_argument('command',choices=['status','verify-exp19']);a=p.parse_args()
if a.command=='status':print(json.dumps(load(REPORT/'PHASE4_STATUS.json'),ensure_ascii=False,indent=2))
else:
 from .verify_exp19 import main
 main()
