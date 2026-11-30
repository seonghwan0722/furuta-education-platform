import sys; sys.path.insert(0,'/tmp/claude-0/pkg')
from hwid_eval import *
import classic_hw, time
K=None
G=dict(brakeMax=0.2,v1=8,v2=12)
cases={'lqr':('classic_lqr_hwid.npz',dict(G,mode='lqr')),'pid':('classic_lqr_hwid.npz',dict(G,mode='pid')),'lmpc':('classic_lmpc_hwid.npz',dict(G,mode='lmpc',slewBal=0.3,predExtra=5))}
X0=hangstarts(4)
for nm,(fn,g) in cases.items():
    D=design(HWID,Q=(10,10,1,1),qObs=(200,800)) if nm!='lmpc' else design(HWID,Q=(3,10,5,5),qObs=(50,200))
    gg=dict(g)
    if nm=='pid': Kk=-D['K'][0]; gg['pid']=[0.75*Kk[1],0.75*Kk[3],0.75*Kk[0],0.75*Kk[2],0.5]
    for j in range(4):
        x0=X0[:,j:j+1]
        ref=Controller(D,gg,1); new=classic_hw.Classic('/tmp/claude-0/pkg/policies/'+fn,{k:v for k,v in g.items()})
        pl=StictionPlant(HWID,coulTh=1e-4); env=BiasEnv(pl,cfg(HWID),delay=1,frac=0.5,regen_budget=None); env.reset(x0)
        mx=0; ts=[]
        for k in range(1500):
            o=env.observe(); ur=float(ref(o)[0]); t=time.perf_counter(); un=new([float(a[0]) for a in o]); ts.append(time.perf_counter()-t)
            mx=max(mx,abs(ur-un)); env.step(np.array([ur]))
        print(nm,j,'max|du|',mx,'bal',new.bal,'ms p99 %.2f'%(np.percentile(ts,99)*1e3),'qpfail',new.qp_fail)
