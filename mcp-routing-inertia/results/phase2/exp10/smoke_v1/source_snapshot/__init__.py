"""Phase II controlled, offline mechanism research."""
import os
from ..common import ROOT
TMP=ROOT/'.cache/tmp'; TMP.mkdir(parents=True,exist_ok=True)
os.environ.update(TEMP=str(TMP),TMP=str(TMP))
