"""Meaningful implementation checks, executed before benchmark experiments."""
import argparse,json,pathlib,sys
import numpy as np
sys.path.insert(0,str(pathlib.Path(__file__).parent/'src'))
from benchmarks import CEC,problems
from optimizers import tdds,pso,de,Config

def validate(root):
    checks=[]
    for year,f in problems():
        c=CEC(root,year,f)
        zero=c(np.zeros(c.dimension))
        if not np.isfinite(zero):raise AssertionError((year,f,'nonfinite'))
        if year=='2019' and f<4:continue
        mapped=f
        if year=='2020':mapped=[1,2,3,7,4,16,6,22,24,25][f-1]
        shiftfile=c.cwd/'input_data'/f'shift_data_{mapped}.txt'
        shift=np.fromstring(shiftfile.read_text(),sep=' ')[:c.dimension]
        # CEC2017 F9 uses Levy's uncentred transformed optimum z=1,
        # so the raw shift is NOT its minimiser. Solve M(x-shift)=1.
        if year=='2017' and f==9:
            matrix=np.loadtxt(c.cwd/'input_data'/f'M_{f}_D{c.dimension}.txt').reshape(c.dimension,c.dimension)
            shift=shift+np.linalg.solve(matrix,np.ones(c.dimension))
        value=c(shift);error=abs(value-c.optimum)
        checks.append({'suite':year,'function':f,'shift_value':value,'expected':c.optimum,'error':error})
        if error>1e-5:raise AssertionError((year,f,value,c.optimum))
    # Exact non-multiple budgets; sphere objective; finite feasible evaluations;
    # monotonic archives; deterministic reruns; exercised recovery branch.
    for method in [tdds,pso,de]:
        a=method(lambda x:float(x@x),[-5.]*6,[5.]*6,203,19)
        b=method(lambda x:float(x@x),[-5.]*6,[5.]*6,203,19)
        assert a['evaluations']==203 and len(a['trace'])==203
        assert np.all(np.diff(a['trace'])<=0)
        assert np.array_equal(a['trace'],b['trace'])
    flat=tdds(lambda x:1.,[-1.]*4,[1.]*4,1200,2,Config(window_min=2,window_max=2,uniform_probability=1.))
    assert len(flat['events'])>0
    assert all(e['kind']=='uniform' for e in flat['events'])
    assert flat['evaluations']==1200
    return {'native_shift_checks':checks,'optimizer_checks':'passed','recovery_branch':'passed'}
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('root');p.add_argument('--output',default='validation.json');a=p.parse_args()
    result=validate(a.root);pathlib.Path(a.output).write_text(json.dumps(result,indent=2));print('VALIDATION PASSED',len(result['native_shift_checks']),'native shift checks')
