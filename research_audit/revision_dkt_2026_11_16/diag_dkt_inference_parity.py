# Diagnostic only (written after the 1e-5 training gate failed; does not replace or relax it).
# Question: does the CUDA forward pass reproduce the CPU forward pass for the SAME frozen
# CPU-trained DKT weights? Eval mode, no dropout, no random numbers, validation split only.
# No test rows are loaded. No AKT/GKT code is run.
import json, hashlib
from pathlib import Path
import numpy as np, pandas as pd, torch
from torch import nn

R = Path.cwd(); O = R / 'research_audit/revision_dkt_2026_11_16'
DATA = R / 'research_plan/assistments/derived/candidate_kt_dataset.csv'
assert hashlib.sha256(DATA.read_bytes()).hexdigest() == '0f5314ef183a7fe480f9d6f577c6a1261c48f7215827ba6388b2b0fcdb944502'

def load(split):
    f = pd.concat([c[c.learner_split == split] for c in pd.read_csv(DATA, chunksize=50000)], ignore_index=True)
    return f.sort_values(['student_id', 'event_sequence_index', 'interaction_order'], kind='stable').reset_index(drop=True)

train = load('train'); val = load('validation')
assert (len(train), len(val)) == (237291, 52789)
sm = {int(s): i for i, s in enumerate(sorted(train.skill_id.unique()))}; K = len(sm) + 1

def sequences(f):  # same construction as run_dkt.py / check_dkt_gpu.py
    seq = []
    for _, g in f.groupby('student_id', sort=True):
        es = list(g.groupby('event_sequence_index', sort=True)); n = len(es)
        x = np.zeros((n, 2 * K), np.float32); targets = []; prev = np.zeros(2 * K, np.float32)
        for t, (_, e) in enumerate(es):
            x[t] = prev; prev = np.zeros(2 * K, np.float32)
            for row in e.itertuples():
                k = sm.get(int(row.skill_id), K - 1); prev[k + int(row.correct) * K] += 1 / len(e)
                targets.append((t, k, int(row.correct), row.Index))
        seq.append((x, targets))
    return seq

class DKT(nn.Module):
    def __init__(self):
        super().__init__(); self.lstm = nn.LSTM(2 * K, 128, batch_first=True); self.drop = nn.Dropout(.2); self.head = nn.Linear(128, K)
    def forward(self, x, h):
        z, h = self.lstm(x, h); return self.head(self.drop(z)), h

def predict(seq, device):
    model = DKT(); model.load_state_dict(torch.load(O / 'dkt_best.pt', map_location='cpu', weights_only=True))
    model.to(device).eval(); probs = {}
    with torch.no_grad():
        for start in range(0, len(seq), 32):
            batch = seq[start:start + 32]; length = max(len(a[0]) for a in batch); h = None
            for off in range(0, length, 100):
                width = min(100, length - off); x = np.zeros((len(batch), width, 2 * K), np.float32); bi = []; ti = []; ki = []; rows = []
                for b, (xx, tar) in enumerate(batch):
                    n = max(0, min(width, len(xx) - off))
                    if n: x[b, :n] = xx[off:off + n]
                    for t, k, y, row in tar:
                        if off <= t < off + width: bi.append(b); ti.append(t - off); ki.append(k); rows.append(row)
                z, h = model(torch.from_numpy(x).to(device), h)
                if rows: probs.update(zip(rows, torch.sigmoid(z[bi, ti, ki]).double().cpu().numpy()))
    return np.array([probs[i] for i in range(len(probs))])

def log_loss(y, p):
    p = np.clip(p, 1e-7, 1 - 1e-7); return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))

va = sequences(val); y = val.correct.to_numpy(float)
pc = predict(va, 'cpu'); pg = predict(va, 'cuda')
assert len(pc) == len(pg) == len(y)
ref = json.loads((O / 'selection.json').read_text())['validation_log_loss']  # from the original CPU venv
out = dict(purpose='diagnostic: inference parity of frozen CPU-trained DKT weights, validation only',
           torch_version=torch.__version__, n_validation_rows=len(y),
           validation_log_loss_original_cpu_run=ref,
           validation_log_loss_cpu_this_env=log_loss(y, pc), validation_log_loss_cuda=log_loss(y, pg),
           max_abs_probability_difference_cpu_vs_cuda=float(np.max(np.abs(pc - pg))),
           mean_abs_probability_difference_cpu_vs_cuda=float(np.mean(np.abs(pc - pg))),
           test_evaluations=0, registered_gate_status_unchanged='FAIL at 1e-5 (see dkt_gpu_parity.json)')
(O / 'diag_dkt_inference_parity.json').write_text(json.dumps(out, indent=2), encoding='utf-8')
print(json.dumps(out, indent=2))
