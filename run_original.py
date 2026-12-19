"""Run all 91 selected official CEC functions with process-isolated workers.

The default is a COMPUTE-BOUNDED STUDY, not the official competition protocol.
Run settings and every individual outcome are stored before aggregation.
"""
import os
os.environ.setdefault('OPENBLAS_NUM_THREADS','1');os.environ.setdefault('OMP_NUM_THREADS','1')
import argparse,concurrent.futures,dataclasses,json,pathlib,platform,sys,time
import numpy as np
sys.path.insert(0,str(pathlib.Path(__file__).parent/'src'))
from benchmarks import CEC,problems
from optimizers import Config,tdds,pso,de

def worker(task):
    root,out,year,f,algorithm,run,budget,dimension,changes=task
    c=CEC(root,year,f,dimension);seed=1001+run
    key=f'CEC{year}_F{f:02d}_D{c.dimension}_{algorithm}_R{run:02d}'
    existing=pathlib.Path(out)/'runs'/f'{key}.json'
    if existing.exists():
        row=json.loads(existing.read_text())['outcome']
        if row['budget']!=budget:raise ValueError('Existing run has a different budget; use a new output folder')
        return row
    cfg=Config(**changes)
    method={'TDDS':tdds,'PSO':pso,'DE':de}.get(algorithm,tdds)
    args=(c,c.lower,c.upper,budget,seed)
    result=method(*args,config=cfg) if method is tdds else method(*args)
    out=pathlib.Path(out);(out/'runs').mkdir(parents=True,exist_ok=True)
    trace=result.pop('trace');diagnostics=result.pop('diagnostics');events=result.pop('events')
    best_x=result.pop('best_x').tolist()
    row={'suite':year,'function':f,'dimension':c.dimension,'algorithm':algorithm,'run':run,'seed':seed,
         'budget':budget,'optimum':c.optimum,'error':abs(result['best']-c.optimum),
         'best_x':best_x,**result,'recovery_events':len(events)}
    np.savez_compressed(out/'runs'/f'{key}.npz',trace=trace)
    (out/'runs'/f'{key}.json').write_text(json.dumps({'outcome':row,'diagnostics':diagnostics,'events':events},indent=2))
    return row

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--benchmarks',required=True);p.add_argument('--output',default='results')
    p.add_argument('--runs',type=int,default=10);p.add_argument('--budget',type=int,default=5000)
    p.add_argument('--dimension',type=int,default=10);p.add_argument('--workers',type=int,default=2)
    p.add_argument('--ablation',action='store_true');p.add_argument('--sensitivity',action='store_true');a=p.parse_args()
    root=str(pathlib.Path(a.benchmarks).resolve());out=pathlib.Path(a.output).resolve();out.mkdir(parents=True,exist_ok=True)
    variants={'TDDS':{},'PSO':{},'DE':{}}
    selected=problems();runs=a.runs
    if a.ablation:
        selected=[('2014',1),('2014',9),('2017',10),('2017',20),('2019',4),('2020',5),('2022',1),('2022',8)]
        variants={'TDDS':{},'NoAdaptiveDamping':{'adaptive_damping':False},'NoCoupling':{'coupling':False},
           'NoExcitation':{'excitation':False},'NoRecovery':{'recovery':False},
           'NoDampingAdaptOrCoupling':{'adaptive_damping':False,'coupling':False}}
    if a.sensitivity:
        selected=[('2014',9),('2017',10),('2020',5),('2022',8)]
        variants={'TDDS':{},'h0.1':{'h':.1},'h0.4':{'h':.4},
            'coupling0.1':{'coupling_max':.1},'coupling1.0':{'coupling_max':1.},
            'uniform0.05':{'uniform_probability':.05},'uniform0.5':{'uniform_probability':.5}}
    settings={'protocol':'compute-bounded exploratory study; not official competition budgets',
       'root':root,'runs':runs,'budget':a.budget,'dimension':a.dimension,'workers':a.workers,
       'variants':variants,'problems':selected,'default_config':dataclasses.asdict(Config()),
       'python':sys.version,'numpy':np.__version__,'platform':platform.platform(),
       'cpu':platform.processor(),'seed_rule':'1001 + zero-based run; shared starts for base algorithms',
       'recovery_mask':'exact ceil(mask_fraction * D) coordinates, minimum one',
       'graph_guard':'positive floating-point floor on existing edges only'}
    previous_path=out/'settings.json'
    previous=json.loads(previous_path.read_text()) if previous_path.exists() else None
    if previous:
        for key in ['budget','dimension','variants','default_config']:
            if previous[key]!=settings[key]:raise ValueError('Resume settings mismatch: '+key)
    settings['worker_history']=list(dict.fromkeys((previous or {}).get('worker_history',[(previous or {}).get('workers',a.workers)])+[a.workers]))
    previous_path.write_text(json.dumps(settings,indent=2))
    tasks=[(root,str(out),y,f,name,r,a.budget,a.dimension,changes)
           for y,f in selected for name,changes in variants.items() for r in range(runs)]
    start=time.perf_counter();rows=[]
    with concurrent.futures.ProcessPoolExecutor(max_workers=a.workers) as pool:
        for k,row in enumerate(pool.map(worker,tasks),1):
            rows.append(row)
            if k%30==0:print(f'{k}/{len(tasks)} completed; {time.perf_counter()-start:.1f}s',flush=True)
    import pandas as pd
    pd.DataFrame(rows).drop(columns='best_x').to_csv(out/'raw_runs.csv',index=False)
    (out/'execution.json').write_text(json.dumps({'wall_seconds':time.perf_counter()-start,'completed_runs':len(rows),'total_evaluations':sum(r['evaluations'] for r in rows)},indent=2))
    print('FINISHED',len(rows),'runs',flush=True)
