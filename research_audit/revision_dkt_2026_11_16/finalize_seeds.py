import json,hashlib,datetime,sys
from pathlib import Path
import numpy as np,pandas as pd
from sklearn.metrics import roc_auc_score
O=Path(__file__).resolve().parent
keys=['student_id','skill_id','event_sequence_index','interaction_order','correct']
metrics=['auc','log_loss','brier','rmse','accuracy']
def read(p):return json.loads(p.read_text(encoding='utf-8-sig'))
def write(n,v):
 with (O/n).open('x',encoding='utf-8') as f:json.dump(v,f,indent=2,ensure_ascii=False,allow_nan=False)
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def metric(y,p):
 p=np.clip(np.asarray(p,dtype=float),1e-7,1-1e-7);y=np.asarray(y,dtype=float);b=float(np.mean((p-y)**2))
 return dict(auc=float(roc_auc_score(y,p)),log_loss=float(-np.mean(y*np.log(p)+(1-y)*np.log(1-p))),brier=b,rmse=b**.5,accuracy=float(np.mean((p>=.5)==y)))
runs=read(O/'seeds/orchestration_complete.json');base=pd.read_csv(O/'all_test_predictions.csv.gz');bkt=metric(base.correct,base.bkt)
for r in runs:
 d=O/'seeds'/f"{r['model']}_{r['seed']}";m=r['model']
 log=d/('training_log.json' if m=='dkt' else 'akt_training_log.json');sel=d/('selection.json' if m=='dkt' else 'akt_selection.json')
 r['epochs']=len(read(log)) if log.exists() else 0;r['selection']=read(sel) if sel.exists() else None
 if r['status']=='completed':
  lock=read(d/f'{m}_checkpoint_lock.json');assert lock['sha256']==sha(d/f'{m}_best.pt')
  assert lock['locked_at']<=read(d/f'{m}_test_evaluation_started.json')['started_at']
  p=pd.read_csv(d/f'{m}_test_predictions.csv.gz');assert p[keys].equals(base[keys]);assert len(p)==47921
  r['metrics']=metric(p.correct,p[m]);a=r['metrics']['auc']-bkt['auc'];l=bkt['log_loss']-r['metrics']['log_loss']
  r['bkt_not_dominated']=bool(a<.01 and abs(l)<.01)
summary={}
for m in ['dkt','akt']:
 rr=[r for r in runs if r['model']==m and 'metrics' in r]
 summary[m]=dict(n=len(rr),metrics={k:dict(mean=float(np.mean(v)),sample_std=float(np.std(v,ddof=1)) if len(v)>1 else None,minimum=float(min(v)),maximum=float(max(v))) for k in metrics if (v:=[r['metrics'][k] for r in rr])})
diffs=[]
for seed in range(20260819,20260824):
 rr={r['model']:r for r in runs if r['seed']==seed};d=dict(seed=seed)
 for m in ['dkt','akt']:
  if 'metrics' in rr[m]:d[f'{m}_minus_bkt']={k:rr[m]['metrics'][k]-bkt[k] for k in ['auc','log_loss']}
 if all('metrics' in rr[m] for m in rr):d['akt_minus_dkt']={k:rr['akt']['metrics'][k]-rr['dkt']['metrics'][k] for k in ['auc','log_loss']}
 diffs.append(d)
def wins(ds,key):return sum(key in d and d[key]['auc']>0 and d[key]['log_loss']<0 for d in ds)
rules={m+'_above_bkt':dict(winning_seeds=wins(diffs,m+'_minus_bkt'),required=5,seed_stable=wins(diffs,m+'_minus_bkt')==5) for m in ['dkt','akt']}
rules['akt_above_dkt']=dict(winning_seeds=wins(diffs,'akt_minus_dkt'),required=4,seed_stable=wins(diffs,'akt_minus_dkt')>=4)
old=read(O/'RESULTS_GPU_2.json');reference={m:old['models'][m]['overall_interaction'] for m in ['BKT','DKT','AKT']}
result=dict(protocol='PREREG_SEEDS.md',post_hoc=True,budget=read(O/'gpu_budget_seeds.json'),runs=runs,bkt=bkt,summary=summary,seed_20260818=reference,differences=diffs,descriptive_rules=rules,significance_test=False,ensemble=False)
write('RESULTS_SEEDS.json',result)
lines=['Kiểm tra độ bền theo seed là phân tích hậu nghiệm trên cùng tập chia, không phải kiểm định xác nhận.','DKT và AKT dùng GPU GTX 1060; DKT seed 20260818 dùng CPU và không được thay thế.','BKT lấy từ dự đoán đã lưu, không khớp lại tham số.','Bảng ghi AUC, log loss, Brier, RMSE và accuracy theo thứ tự; SD là độ lệch chuẩn mẫu.','| Mô hình, seed hoặc tóm tắt | Epoch / chọn | Val LL | AUC | Log loss | Brier | RMSE | Accuracy | BKT không bị trội |','|---|---|---|---|---|---|---|---|---|']
def row(label,values,ep='—',vl='—',rule='—'):
 return '| '+label+' | '+ep+' | '+vl+' | '+' | '.join(f'{values[k]:.6f}' for k in metrics)+' | '+rule+' |'
for r in runs:
 if 'metrics' in r:lines.append(row(f"{r['model'].upper()} {r['seed']}",r['metrics'],f"{r['epochs']} / {r['selection']['epoch']}",f"{r['selection']['validation_log_loss']:.6f}",'Có' if r['bkt_not_dominated'] else 'Không'))
 else:lines.append(f"| {r['model'].upper()} {r['seed']}: {r['status']} | {r['epochs']} | — | — | — | — | — | — | — |")
for m in ['dkt','akt']:
 for stat,label in [('mean','trung bình'),('sample_std','SD mẫu'),('minimum','nhỏ nhất'),('maximum','lớn nhất')]:
  if summary[m]['n']>=2:lines.append(row(m.upper()+' '+label,{k:summary[m]['metrics'][k][stat] for k in metrics}))
 lines.append(row(m.upper()+' 20260818',reference[m.upper()]))
lines.append(row('BKT cố định',bkt))
for k,v in rules.items():lines.append(f"Quy tắc {k}: {v['winning_seeds']}/5 seed cùng có AUC cao hơn và log loss thấp hơn; {'ổn định' if v['seed_stable'] else 'không ổn định'} theo ngưỡng {v['required']}/5.")
fail=[f"{r['model']} {r['seed']}: {r['status']}, {len(r['attempts'])} lần chạy" for r in runs if r['status']!='completed' or len(r['attempts'])>1]
lines.append('Lỗi hoặc chưa chạy: '+('; '.join(fail) if fail else 'không có.'))
lines.append('Không kiểm định ý nghĩa thống kê, không gộp dự đoán giữa các seed; chênh lệch có dấu từng seed nằm trong RESULTS_SEEDS.json.')
assert len(lines)<=35
with (O/'REPORT_SEEDS_VI.md').open('x',encoding='utf-8') as f:f.write('\n'.join(lines)+'\n')
files=list((O/'seeds').rglob('*'))+[O/n for n in ['gpu_budget_seeds.json','run_dkt_gpu_seed.py','run_akt_gpu_seed.py','orchestrate_seeds.py','finalize_seeds.py','RESULTS_SEEDS.json','REPORT_SEEDS_VI.md','PREREG_SEEDS.md','PREREG.md','run_dkt.py','run_akt_gpu.py','all_test_predictions.csv.gz','RESULTS.json','RESULTS_GPU_2.json']]
write('HASHES_SEEDS.json',{str(p.relative_to(O)):sha(p) for p in files if p.is_file()})
print(json.dumps(rules),flush=True)