import sys, json, platform
import torch, numpy, pandas, sklearn
from pathlib import Path
out=Path(r'./research_audit/revision_dkt_2026_11_16')
x={'python':sys.version,'executable':sys.executable,'platform':platform.platform(),'torch':torch.__version__,'numpy':numpy.__version__,'pandas':pandas.__version__,'sklearn':sklearn.__version__,'cuda_available':torch.cuda.is_available()}
assert '+cpu' in torch.__version__ and not torch.cuda.is_available()
(out/'environment.json').write_text(json.dumps(x,indent=2))
print(json.dumps(x))
