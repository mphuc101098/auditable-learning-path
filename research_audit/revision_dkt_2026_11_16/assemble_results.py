# Final assembly from saved predictions only; never invokes a trained model.
import ast,json,hashlib,time,datetime
from pathlib import Path
import numpy as np,pandas as pd
R=Path.cwd();O=R/'research_audit/revision_dkt_2026_11_16'
def read(n):return json.loads((O/n).read_text(encoding='utf-8-sig'))
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def write(n,v):(O/n).write_text(json.dumps(v,indent=2,ensure_ascii=False,allow_nan=False),encoding='utf-8')
f=pd.read_csv(O/'test_predictions.csv.gz')
for name in ['akt','gkt']:
 p=O/(name+'_test_predictions.csv')
 if p.exists():
  v=pd.read_csv(p);assert len(v)==len(f);f[name]=v[name]
f.to_csv(O/'all_test_predictions.csv.gz',index=False)
src=ast.parse((R/'research_plan/final_experiments/rq1_methods.py').read_text(encoding='utf-8'));ns={'np':np}
exec(compile(ast.Module(body=[n for n in src.body if isinstance(n,ast.FunctionDef) and n.name in ['auc_score','binary_metrics']],type_ignores=[]),'frozen_metric_source','exec'),ns);metric=ns['binary_metrics']
def aggregate(col):
 out={};a=metric(f.correct.to_numpy(),f[col].to_numpy());out['overall_interaction']=dict(n_interactions=len(f),group_count=1,defined_auc_groups=1,**a)
 for scope,key in [('macro_learner','student_id'),('macro_skill','skill_id')]:
  a=[metric(g.correct.to_numpy(),g[col].to_numpy()) for _,g in f.groupby(key,sort=True)]
  out[scope]=dict(n_interactions=len(f),group_count=len(a),defined_auc_groups=int(sum(np.isfinite(x['auc']) for x in a)),**{k:float(np.nanmean([x[k] for x in a])) for k in a[0]})
 return out
res=read('RESULTS.json');res['status']='complete';res['models']={c.upper():aggregate(c) for c in ['bkt','dkt','akt','gkt'] if c in f}
b=res['models']['BKT']['overall_interaction'];dec={}
for name,values in res['models'].items():
 if name=='BKT':continue
 m=values['overall_interaction'];a=m['auc']-b['auc'];l=b['log_loss']-m['log_loss'];dec[name]=dict(auc_gain=a,log_loss_gain=l,margin=.01,bkt_not_dominated=bool(a<.01 and abs(l)<.01),equivalence_test=False)
res['decisions']=dec;res.pop('decision',None);res['seed']=20260818;res['environment']=read('environment.json');res['hardware']=read('hardware.json');res['bootstrap']=read('paired_learner_bootstrap.json');res['qa']=read('FINAL_QA.json');res['extensions']={}
for name in ['akt','gkt']:
 p=O/(name+'_attempt.json')
 if p.exists():res['extensions'][name.upper()]=read(name+'_attempt.json')
 for suffix in ['selection','training_complete','runtime_projection','causality_qa']:
  p=O/(name+'_'+suffix+'.json')
  if p.exists():res[name+'_'+suffix]=read(name+'_'+suffix+'.json')
res['dkt_selection']=read('selection.json');res['dkt_training_complete']=read('training_complete.json');res['dkt_runtime_projection']=read('runtime_projection.json');res['source_provenance']=read('source_provenance.json')
res['training_logs']={'DKT':read('training_log.json')}
for name in ['akt','gkt']:
 if (O/(name+'_training_log.json')).exists():res['training_logs'][name.upper()]=read(name+'_training_log.json')
if (O/'akt_adapter_provenance.json').exists():res['akt_adapter_provenance']=read('akt_adapter_provenance.json')
res['limitations']=['Historical BKT scores inadvertently exposed by initial count search before PREREG; no deep-model scores then.','Single fixed seed; no hyperparameter search; not equivalence testing.','AKT/GKT configuration detail fixed after DKT test result was known; neither extension used its test outcomes for selection.','BKT predictions recomputed from frozen fitted parameters, not refitted.','DKT uses averaged previous-event co-tag inputs and carries state across TBPTT chunks.','AKT is skill-only pyKT with audited event mask and finite context; not reproduction of a published AKT leaderboard configuration.','GKT event adapter benchmark projection is approximate and excludes validation.']
res['paper_bkt_rounded']={'auc':.700343,'log_loss':.592108,'brier':.202578,'rmse':.450087,'accuracy':.693203}
res['split_counts']={'train':{'interactions':237291,'learners':2914},'validation':{'interactions':52789,'learners':624},'test':{'interactions':47921,'learners':625}}
res['hashes'].update({str(p.relative_to(R)):sha(p) for p in [R/'research_protocol/rq1_protocol.md',R/'research_plan/final_experiments/rq1_methods.py',R/'research_plan/final_experiments/rq1_training.py',R/'research_plan/final_experiments/rq1_evaluation.py',R/'final_research/rq1/final_run/model_metrics.csv',R/'final_research/rq1/final_run/test_predictions.csv.gz',R/'outputs/ijcs_reviewer12_r3_2026_11_13/revised_manuscript.md']})
res['contradiction_to_broad_wording']='DKT improves all five pooled metrics over fitted BKT on the identical frozen split; broad adequacy/non-domination justification against deep tracers is unsupported. Historical claim best among four classical estimators remains scoped true. Manuscript unchanged.'
res['task_wall_seconds_since_first_artifact']=time.time()-O.stat().st_ctime;res['task_wall_measurement_note']='Windows directory creation time; excludes initial read-only discovery before folder creation.'
ak=res['extensions'].get('AKT',{})
if 'observed_at' in ak:
 res['runtime']['akt_observed_wall_seconds']=(datetime.datetime.fromisoformat(ak['observed_at'])-datetime.datetime.fromisoformat(ak['process_start'])).total_seconds()
 res['runtime']['akt_observed_cpu_seconds']=ak['process_cpu_seconds']
res['hashes'].update({str(p.relative_to(R)):sha(p) for p in O.iterdir() if p.is_file() and p.name not in ['RESULTS.json','REPORT_VI.md','HASHES.json']})
res['hashes']={k.replace('\\','/'):v for k,v in res['hashes'].items()}
write('RESULTS.json',res)
lines=['# Kết quả bổ sung DKT/AKT/GKT — RQ1 (16-11-2026)','',
'CSV đóng băng: `research_plan/assistments/derived/candidate_kt_dataset.csv`.',
'SHA-256 CSV: `'+res['hashes']['research_plan/assistments/derived/candidate_kt_dataset.csv']+'`.',
'Manifest split: `final_research/rq1/split_manifest.json`.',
'SHA-256 manifest: `'+res['hashes']['final_research/rq1/split_manifest.json']+'`.',
'Split giữ nguyên: 237.291/52.789/47.921 dòng; 2.914/624/625 learner; không tái tạo split.',
'Môi trường: Python 3.12.10; PyTorch 2.15.0+cpu; NumPy 2.5.4; pandas 3.1.1; scikit-learn 1.9.1; 2 CPU threads.',
'Venv: `artifacts/revision_dkt_2026_11_16/venv`; chạy -I -B; không GPU, dịch vụ trả phí hay API LLM.',
'PREREG ghi trước điểm test mô hình mới; tìm kiếm ban đầu vô tình lộ điểm BKT lịch sử, đã công khai trong PREREG.',
'Quy tắc: BKT “not dominated” nếu ΔAUC <0,01 và |Δlog loss| <0,01; Δlog loss = loss(BKT)−loss(deep).',
'Margin là quy tắc mô tả, không phải kiểm định tương đương; seed 20260818; early stopping chỉ dùng validation.',
'Điểm pooled (47.921 dòng, gồm cold start; accuracy tại ≥0,5):','',
'| Mô hình | AUC | Log loss | Brier | RMSE | Accuracy |',
'|---|---:|---:|---:|---:|---:|']
for name,v in res['models'].items():
 m=v['overall_interaction'];lines.append('| '+name+' | '+' | '.join(f'{m[k]:.6f}' for k in ['auc','log_loss','brier','rmse','accuracy'])+' |')
lines.append('')
for name,d in dec.items():lines.append(f"{name}: ΔAUC={d['auc_gain']:+.6f}; Δlog loss={d['log_loss_gain']:+.6f}; BKT đạt quy tắc: {'CÓ' if d['bkt_not_dominated'] else 'KHÔNG'}.")
lines+=['BKT tính lại từ tham số fit đóng băng, không fit lại; xác suất khớp chính xác run cũ (sai khác tối đa 0).',
'DKT: 16 epoch, chọn epoch 11; huấn luyện 374,48 giây wall / 736,83 giây CPU.',
'DKT: LSTM 128; input trung bình nhãn đồng thời của sự kiện trước; giữ hidden state qua chunk 100 sự kiện.']
if 'AKT' in res['models']:
 t=res['akt_training_complete'];s=res['akt_selection'];lines.append(f"AKT: {t['epochs']} epoch, chọn epoch {s['epoch']}; {t['wall_seconds']:.2f} giây wall / {t['cpu_seconds']:.2f} giây CPU.")
else:
 a=res['extensions'].get('AKT',{});proj=a.get('projected_max30_cpu_seconds')
 detail=f"; cận dưới dự phóng 30 epoch {proj:.2f} giây CPU ({proj/3600:.2f} giờ), epoch đầu chưa xong" if proj else ''
 logs=res['training_logs'].get('AKT',[])
 if logs:detail+=f"; epoch đầu {logs[0]['wall_seconds']:.2f} giây wall/{logs[0]['cpu_seconds']:.2f} giây CPU"
 lines.append('AKT dừng vì dự phóng vượt 3 giờ CPU, không chấm test'+detail+'.')
lines+=['AKT skill-only, 128 chiều/1 block/8 head; ≤128 dòng ngữ cảnh + chunk ≤128 dòng, không cắt giữa sự kiện.',
'Mask AKT theo sự kiện, không dùng nhãn đồng thời; kiểm tra đảo nhãn hiện tại/tương lai trên train: PASS.',
'GKT dừng sau benchmark 7.383 dòng train: dự phóng 66.635,65 giây CPU (~18,51 giờ), chưa tính validation.',
'GKT không huấn luyện đầy đủ, không chấm test, không có kết luận về hiệu năng; không chuyển sang GPU.',
f"Thực đo: AKT {res['runtime'].get('akt_observed_wall_seconds',0):.2f} giây wall/{res['runtime'].get('akt_observed_cpu_seconds',0):.2f} giây CPU; GKT benchmark 35,33 giây wall/69,11 giây CPU.",
f"Tổng wall từ lúc tạo thư mục: {res['task_wall_seconds_since_first_artifact']/60:.1f} phút (không gồm bước tìm kiếm ban đầu), dưới 8 giờ.",
'JSON kèm toàn bộ macro learner/skill và số nhóm AUC hợp lệ: 529/625 learner, 117/122 skill.',
'DKT bootstrap 1.000 lần theo learner: ΔAUC CI95% [0,030731;0,042556]; Δloss [0,020432;0,029056].',
'Đối chiếu code RQ1: công thức pooled/macro, clipping [1e−7;1−1e−7] và BKT đều PASS.',
'DKT tốt hơn BKT ở cả năm metric pooled; không thể dùng kết quả cũ để biện hộ BKT không bị deep tracer vượt.',
'Câu “tốt nhất trong bốn mô hình cổ điển” vẫn đúng trong phạm vi bốn mô hình đó; cần bổ sung đối chứng DKT.',
'Giới hạn: một seed, một split, không tìm siêu tham số; AKT có cửa sổ hữu hạn và adapter, không phải tái lập leaderboard.',
'Cấu hình extension cố định sau khi biết DKT test; không chọn/tinh chỉnh bằng test của extension.',
'Không sửa bản thảo/run đóng băng, không commit/push. Hash mã, checkpoint và dự đoán nằm trong RESULTS.json/HASHES.json.']
assert len(lines)<=40,len(lines)
(O/'REPORT_VI.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
write('HASHES.json',{p.name:sha(p) for p in O.iterdir() if p.is_file() and p.name!='HASHES.json'})
print(json.dumps(dict(status='complete',report_lines=len(lines),decisions=dec),ensure_ascii=False))
