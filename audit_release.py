from pathlib import Path
import sys,json,pandas as pd, numpy as np,zipfile
R=Path(__file__).resolve().parent/'results';root=R.parent
expected={'main':19110,'ablation':640,'sensitivity':2000,'scalability':960,'timing':120}
counts={};evaluations=0
for phase,n in expected.items():
 path=R/phase/'runs.jsonl';records=[json.loads(l) for l in path.read_text().splitlines()]
 d=pd.DataFrame([r['raw'] for r in records]);assert len(d)==n,(phase,len(d),n)
 assert d.evaluations.eq(d.budget).all() and np.isfinite(d.error).all() and (d.error>=0).all()
 assert not d.duplicated(['suite','function','dimension','population','budget','seed','algorithm']).any()
 for x in records:
  e=np.array(x['details']['trace_error']);assert np.isfinite(e).all() and (np.diff(e)<=1e-9*np.maximum(1,np.abs(e[:-1]))).all()
  assert len(x['details']['trace_eval'])==len(e) and x['details']['trace_eval'][-1]==x['raw']['budget']
 counts[phase]=len(d);evaluations+=int(d.evaluations.sum());d.to_csv(R/phase/'raw_runs.csv',index=False)
origab=pd.DataFrame([json.loads(l)['raw'] for l in (R/'ablation/original.jsonl').read_text().splitlines()])
assert len(origab)==80 and origab.evaluations.eq(5000).all()
counts['original_ablation_recomputed']=80;evaluations+=int(origab.evaluations.sum())
cal=pd.read_csv(R/'calibration.csv');assert len(cal)==100
counts['calibration']=100;evaluations+=100*2500
orig=pd.read_csv(R/'original/main_raw_runs.csv');assert len(orig)==8190 and orig.evaluations.eq(5000).all()
new_runs=sum(counts.values());archived_calls=int(orig.evaluations.sum())
audit={'new_run_counts_by_phase':counts,'new_total_runs':new_runs,'new_objective_evaluations_including_calibration':evaluations,'historical_main_runs':len(orig),'historical_main_evaluations':archived_calls,'new_plus_historical_runs':new_runs+len(orig),'new_plus_historical_calls':evaluations+archived_calls,'verified':'unique keys, finite nonnegative error, exact budgets, trace monotonicity, final checkpoint for all newly generated run-level records'}
(R/'release_audit.json').write_text(json.dumps(audit,indent=2));print(json.dumps(audit,indent=2))
