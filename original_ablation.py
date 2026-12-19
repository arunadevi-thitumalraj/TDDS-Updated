import os
os.environ['OPENBLAS_NUM_THREADS']='1';os.environ['OMP_NUM_THREADS']='1'
from src.optimizers import tdds
from src.benchmarks import CEC
from run_revision import ROOT,SUBSET
from concurrent.futures import ProcessPoolExecutor
import json
def job(t):
 y,f,seed=t;c=CEC(ROOT/'benchmarks',y,f)
 r=tdds(c,c.lower,c.upper,5000,seed)
 return {'raw':dict(phase='ablation',suite=y,function=f,dimension=c.dimension,population=40,budget=5000,seed=seed,algorithm='A9 original TDDS',error=abs(r['best']-c.optimum),best=r['best'],optimum=c.optimum,evaluations=r['evaluations'],seconds=r['seconds'],objective_seconds=r['objective_seconds'],recovery_events=len(r['events']),recovery_improved=sum(e['best_after']<e['best_before'] for e in r['events']))}
if __name__=='__main__':
 p=ROOT/'results/ablation/original.jsonl'
 done={(str(r['suite']),r['function'],r['seed']) for l in p.read_text().splitlines() for r in [json.loads(l)['raw']]} if p.exists() else set()
 with open(p,'a',buffering=1) as out,ProcessPoolExecutor(max_workers=1) as ex:
  for r in ex.map(job,[(y,f,s) for y,f in SUBSET for s in range(2001,2011) if (y,f,s) not in done]):out.write(json.dumps(r)+'\n')
