import torch,json,time,platform
from pathlib import Path
O=Path('./research_audit/revision_dkt_2026_11_16')
r={'python':platform.python_version(),'torch':torch.__version__,'cuda_runtime':torch.version.cuda,'cuda_available':torch.cuda.is_available(),'arch_list':torch.cuda.get_arch_list(),'official_index':'https://download.pytorch.org/whl/cu118'}
if r['cuda_available']:
 r.update(device=torch.cuda.get_device_name(),capability=list(torch.cuda.get_device_capability()))
 x=torch.arange(32,device='cuda',dtype=torch.float32);r['kernel_sum']=float((x*x).sum());torch.cuda.synchronize()
r['status']='PASS' if r['cuda_available'] and 'sm_61' in r['arch_list'] and r.get('kernel_sum')==10416 else 'FAIL'
(O/'gpu_environment.json').write_text(json.dumps(r,indent=2))
print(json.dumps(r))
