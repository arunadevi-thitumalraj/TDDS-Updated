import os
os.environ['OPENBLAS_NUM_THREADS']='1';os.environ['OMP_NUM_THREADS']='1'
import numpy as np, pandas as pd, json, pathlib, argparse, time, platform, sys, resource, concurrent.futures as cf
from dataclasses import asdict,replace
from functools import partial
from src.revision import RevisionConfig,tdds_r,baseline
from src.benchmarks import CEC,batch,problems
ROOT=pathlib.Path(__file__).resolve().parent
ALGS=['TDDS-R','PSA','HOPSO-ref','DOA','CMA-ES-ref','L-SHADE-ref','GRACE-PSO-ref']
SUBSET=[('2014',1),('2014',9),('2017',10),('2017',21),('2019',4),('2020',5),('2022',1),('2022',8)]
# Fixed before CEC experiment, synthetic calibration only
CANDIDATES=[RevisionConfig(h=h,kmax=k,excitation=e) for h,k,e in [(.55,.03,.10),(.85,.08,.18),(1.15,.03,.10),(1.4,.12,.18),(1.15,.08,.03)]]
def calibration():
    rows=[]
    for ci,cfg in enumerate(CANDIDATES):
        for kind in ['sphere','ellipsoid','rastrigin','rosenbrock']:
            for seed in range(701,706):
                rng=np.random.default_rng(42);shift=rng.uniform(.2,.8,10);Q,_=np.linalg.qr(rng.normal(size=(10,10)))
                def fn(x):
                    y=(x-shift)@Q*10
                    if kind=='sphere':return (y*y).sum(1)
                    if kind=='ellipsoid':return (y*y*10**np.linspace(0,4,10)).sum(1)
                    if kind=='rastrigin':return (y*y-10*np.cos(2*np.pi*y)+10).sum(1)
                    return (100*(y[:,1:]-y[:,:-1]**2)**2+(y[:,:-1]-1)**2).sum(1)
                r=tdds_r(fn,np.zeros(10),np.ones(10),2500,seed,40,cfg)
                rows.append(dict(candidate=ci,problem=kind,seed=seed,error=r['best'],**asdict(cfg)))
    df=pd.DataFrame(rows);df.to_csv(ROOT/'results/calibration.csv',index=False)
    ranks=df.groupby(['problem','candidate']).error.median().unstack().rank(axis=1).mean()
    best=int(ranks.idxmin())
    (ROOT/'results/frozen_config.json').write_text(json.dumps({'selected':best,'ranks':ranks.to_dict(),'config':asdict(CANDIDATES[best]),'selection':'lowest mean rank of per-problem median synthetic calibration error; first index breaks ties'},indent=2))
    print('Calibration',ranks.to_dict(),'selected',best,flush=True)
    return CANDIDATES[best]
def job(t):
    phase,y,f,d,N,B,seed,a,cfg=t
    c=CEC(ROOT/'benchmarks',y,f,d)
    d=c.dimension
    fn=partial(batch,c)
    t0=time.perf_counter()
    if a.startswith('TDDS-R') or phase in ['ablation','sensitivity','scalability','timing']:
        r=tdds_r(fn,c.lower,c.upper,B,seed,N,cfg)
    else:r=baseline(a,fn,c.lower,c.upper,B,seed,N)
    trace=np.maximum(0,r['trace']-c.optimum)
    checkpoints=np.unique(np.r_[np.arange(1,B+1,100),B])-1
    res=dict(phase=phase,suite=y,function=f,dimension=d,population=N,budget=B,seed=seed,algorithm=a,error=max(0,r['best']-c.optimum),signed_error=r['best']-c.optimum,best=r['best'],optimum=c.optimum,evaluations=len(trace),seconds=r['seconds'],objective_seconds=r['objective_seconds'],recovery_events=len(r['events']),recovery_improved=sum(e[4]<e[3] for e in r['events']),rss_mb=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1024,**r['component_times'])
    # Store checkpoints for every run; full diagnostics and traces for one designated case per suite or special phase.
    details={'x':r['best_x'].tolist(),'trace_eval':(checkpoints+1).tolist(),'trace_error':trace[checkpoints].tolist()}
    if a=='TDDS-R' and (f=={'2014':1,'2017':10,'2019':4,'2020':5,'2022':1}[y] and seed==1001) and phase=='main':
        details.update(full_trace=trace.tolist(),diagnostics=r['diagnostics'],events=r['events'])
    return res,details
def tasks(phase,cfg,runs):
    if phase=='main':
        return [(phase,y,f,10,40,5000,s,a,cfg) for s in range(1001,1001+runs) for y,f in problems() for a in ALGS]
    if phase=='ablation':
        variants={'A1 full':cfg,'A2 fixed damping':replace(cfg,adaptive_damping=False),'A3 no coupling':replace(cfg,coupling=False),'A4 both disabled':replace(cfg,adaptive_damping=False,coupling=False),'A5 no excitation':replace(cfg,excitation_on=False),'A6 no recovery':replace(cfg,recovery=False),'A7 fixed step':replace(cfg,adaptive_step=False),'A8 global elite':replace(cfg,elite=False)}
        return [(phase,y,f,10,40,5000,s,a,c) for s in range(2001,2001+runs) for y,f in SUBSET for a,c in variants.items()]
    if phase=='sensitivity':
        configs={'default':cfg}
        for param,vals in {'h':[.4,.8,1.2,1.6],'kmax':[0.,.04,.16,.32],'cmin':[.02,.15],'cmax':[.5,1.5],'excitation':[.03,.10,.30],'diversity':[.06,.2],'recovery_fraction':[.05,.25],'q':[1,5,8],'uniform_probability':[.05,.3]}.items():
            for v in vals:configs[f'{param}={v}']=replace(cfg,**{param:v})
        return [(phase,y,f,10,40,5000,s,a,c) for s in range(3001,3001+runs) for y,f in SUBSET for a,c in configs.items()]
    if phase=='scalability':
        # CEC17 supports D10,30,50,100; test two fixed representative functions, varying N and B independently.
        return [(phase,'2017',f,d,n,b,s,'TDDS-R',cfg) for s in range(4001,4001+runs) for f in (1,10) for d in (10,30,50,100) for n,b in [(20,5000),(40,5000),(80,5000),(40,10000)]]
    if phase=='timing':
        return [(phase,'2017',f,d,n,5000,s,'TDDS-R',cfg) for s in range(5001,5001+runs) for f in (1,10) for d in (10,30,50,100) for n in (20,40,80)]
    raise ValueError(phase)
def run_phase(phase,cfg,runs,workers):
    folder=ROOT/'results'/phase;folder.mkdir(exist_ok=True)
    jobs=tasks(phase,cfg,runs);print(phase,'intended',len(jobs),flush=True)
    file=folder/'runs.jsonl';done=set()
    key=lambda r:(str(r['suite']),r['function'],r['dimension'],r['population'],r['budget'],r['seed'],r['algorithm'])
    # Resume exact frozen config only.
    if file.exists():
        with file.open() as fh:
            for line in fh:
                r=json.loads(line)['raw'];done.add(key(r))
    def tk(t):
        _,y,f,d,n,b,s,a,_=t;d={1:9,2:16,3:18}.get(f,10) if y=='2019' else d
        return (y,f,d,n,b,s,a)
    jobs=[t for t in jobs if tk(t) not in done]
    with file.open('a',buffering=1) as fh,cf.ProcessPoolExecutor(max_workers=workers) as ex:
        for i,(r,det) in enumerate(ex.map(job,jobs,chunksize=1)):
            fh.write(json.dumps({'raw':r,'details':det},separators=(',',':'))+'\n')
            if i%250==0:print(phase,len(done)+i+1,'/',len(done)+len(jobs),flush=True)
    print(phase,'complete',len(done)+len(jobs),flush=True)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--phase',choices=['calibration','main','ablation','sensitivity','scalability','timing'],required=True);p.add_argument('--runs',type=int,default=30);p.add_argument('--workers',type=int,default=8);a=p.parse_args()
    if a.phase=='calibration':calibration()
    else:
        cfg=RevisionConfig(**json.loads((ROOT/'results/frozen_config.json').read_text())['config'])
        run_phase(a.phase,cfg,a.runs,a.workers)
