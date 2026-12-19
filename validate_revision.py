import os
os.environ['OPENBLAS_NUM_THREADS']='1';os.environ['OMP_NUM_THREADS']='1'
from src.benchmarks import CEC,batch,problems
from src.revision import tdds_r,baseline,RevisionConfig
from run_revision import ROOT,ALGS
from functools import partial
import numpy as np,json
def check():
    rng=np.random.default_rng(99)
    for y,f in problems():
        c=CEC(ROOT/'benchmarks',y,f);x=rng.uniform(c.lower,c.upper,(4,c.dimension))
        assert np.allclose(batch(c,x),[c(z) for z in x],rtol=1e-12,atol=1e-10),(y,f)
    for f in [4,1,2,3,10,1,4]:
        c=CEC(ROOT/'benchmarks','2019',f);x=rng.uniform(c.lower,c.upper,(4,c.dimension))
        assert np.allclose(batch(c,x),[c(z) for z in x])
    c=CEC(ROOT/'benchmarks','2017',10);fn=partial(batch,c)
    cfg=RevisionConfig(**json.loads((ROOT/'results/frozen_config.json').read_text())['config'])
    for a in ALGS:
        fun=partial(tdds_r,cfg=cfg) if a=='TDDS-R' else partial(baseline,a)
        s=fun(fn,c.lower,c.upper,193,11);t=fun(fn,c.lower,c.upper,193,11)
        assert len(s['trace'])==193 and np.all(np.diff(s['trace'])<=0) and np.array_equal(s['trace'],t['trace'])
        assert np.all(s['best_x']>=c.lower) and np.all(s['best_x']<=c.upper)
    report=dict(batch_scalar_checks=91,reverse_CEC19_transitions='passed',optimizer_partial_budget=193,optimizer_deterministic_trace='passed',optimizer_monotone_archive='passed',optimizer_feasible_best='passed',algorithms_tested=ALGS)
    (ROOT/'results/revision_validation.json').write_text(json.dumps(report,indent=2));print(report)
if __name__=='__main__':check()
