"""Synthetic-only end-to-end validation of automated analysis before production."""
import json,tempfile
from pathlib import Path
from . import runner as x
from .analysis import analyze
from .producer import POLICIES,Cell,Profile

def main():
    original=x.ROOT
    with tempfile.TemporaryDirectory(prefix='analysis_synthetic_',dir=original) as tmp:
        root=Path(tmp); x.ROOT=root; run=root/'raw'; cid='SYNTHETIC'; folder=run/'cells'/cid; folder.mkdir(parents=True)
        traces=[]
        for learner in range(20):
            traces.append(dict(policies={pol:dict(record=dict(primary=None if learner==0 else .01*index)) for index,pol in enumerate(POLICIES)}))
        hashes={}
        for g in range(1,21):
            for r in range(1,5):
                path=folder/f'g{g:02}-r{r:02}.json'; x.save(path,dict(traces=traces)); hashes[path.name]=x.sha(path)
        x.save(root/'SOURCE_FREEZE.json',dict(synthetic=True)); x.save(run/'RUN_COMPLETE.json',dict(synthetic=True))
        analyze(run,[dict(id=cid,cell=Cell(cid,'A0','NONE',5),profile=Profile('SYNTHETIC'))],{cid:dict(checkpoints=hashes)})
        import csv
        rows=list(csv.DictReader((root/'CELL_RESULTS.csv').open()))
        assert len(rows)==9 and all(int(r['available'])==1520 and int(r['missing'])==80 for r in rows)
        row=next(r for r in rows if r['contrast']=='ORACLE-PLAN minus G-M')
        assert abs(float(row['learner_weighted_mean'])-.03)<1e-12
        shares=list(csv.DictReader((root/'SHARE_RESULTS.csv').open()))
        assert len(shares)==4 and all(r['status']=='estimable' for r in shares)
        assert (run/'ANALYSIS_COMPLETE.json').exists()
        x.ROOT=original
    x.save(original/'ANALYSIS_TEST.json',dict(synthetic_only=True,passed=True,contrasts=9,shares=4,draws=4000,available=1520,missing=80))
    print('Synthetic analysis validation passed')
if __name__=='__main__': main()
