"""Controlled numerical check of Eq. 40, NOT a proof for adaptive TDDS."""
import json,pathlib
import numpy as np
def run(out):
    out=pathlib.Path(out);out.mkdir(parents=True,exist_ok=True)
    rng=np.random.default_rng(73);n=8;d=4;h=.2
    adj=np.zeros((n,n))
    for i in range(n):adj[i,(i+1)%n]=adj[(i+1)%n,i]=1
    lap=(np.diag(adj.sum(1))-adj)/2
    k=np.eye(n)+.4*lap;c=np.diag(np.linspace(.05,1.5,n))
    attract=rng.random((n,d));eq=np.linalg.solve(k,attract)
    z=rng.normal(size=(n,d));v=rng.normal(size=(n,d));rows=[];residual=[]
    def energy(z,v):
        e=z-eq;return .5*np.sum(v*v)+.5*np.sum(e*(k@e))
    for t in range(201):
        old=energy(z,v);rows.append((t,old,float(np.linalg.norm(v))))
        nv=np.linalg.solve(np.eye(n)+h*c+h*h*k,v-h*k@z+h*attract)
        nz=z+h*nv;delta=energy(nz,nv)-old
        predicted=-h*np.sum(nv*(c@nv))-.5*np.sum((nv-v)**2)-.5*np.sum((nz-z)*(k@(nz-z)))
        residual.append(abs(delta-predicted));z,v=nz,nv
    values=np.array(rows)
    assert np.all(np.diff(values[:,1])<=1e-12)
    assert max(residual)<1e-10
    np.savetxt(out/'frozen_energy.csv',values,delimiter=',',header='step,energy,velocity_norm',comments='')
    (out/'frozen_check.json').write_text(json.dumps({'scope':'fixed graph, fixed attractor, no excitation, no capping, no boundary handling, no recovery',
      'seed':73,'max_energy_identity_residual':max(residual),'monotone_energy':True,'steps':201},indent=2))
if __name__=='__main__':run(pathlib.Path(__file__).parent/'results'/'diagnostics')
