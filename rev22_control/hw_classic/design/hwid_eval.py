import sys, os, json; os.environ['FURUTA_HANDOFF']='/tmp/claude-0/hp/handoff_python_20261124'
from specs import *
J11, J22 = C['rev11']['J_body'], C['rev22']['J_body']
b2=REV22['beta2']
HWID = dict(REV22, alpha=0.0240, gam=0.643*b2, eta_phi=0.155, coulomb=0.30, eta_theta=0.122*b2)
IDENT09 = dict(REV22, alpha=0.022 - J11 + J22, coulomb=0.40, eta_phi=0.12, gam=0.9 * REV22['gam'])
def S():
    s={}
    D=design(REV22,Q=(10,10,1,1),qObs=(200,800)); K=-D['K'][0]
    s['LQR']=dict(D=D,g=dict(mode='lqr'))
    s['PID']=dict(D=D,g=dict(mode='pid',pid=[0.75*K[1],0.75*K[3],0.75*K[0],0.75*K[2],0.5]))
    s['LMPC22']=dict(D=design(REV22,Q=(3,10,5,5),qObs=(50,200)),g=dict(mode='lmpc',slewBal=0.3))
    s['LMPC22b']=dict(D=design(IDENT09,Q=(3,10,5,5),qObs=(50,200)),g=dict(mode='lmpc',slewBal=0.3,predExtra=5,brakeMax=0.2,v1=8,v2=12))
    return s
def hangstarts(n=24,seed=7):
    rs=np.random.RandomState(seed)
    return np.stack([np.zeros(n), math.pi+np.radians(rs.uniform(-1.5,1.5,n)), np.zeros(n), np.zeros(n)])
X=hangstarts()
CONDS={'hw_d15':dict(p=HWID,frac=0.5),'hw_d20':dict(p=HWID,frac=1.0),
 'hw_stic_d15':dict(p=HWID,frac=0.5,stic=0.5),'hw_bias+1':dict(p=HWID,frac=0.5,stic=0.5,bias=1.0),'hw_bias-1':dict(p=HWID,frac=0.5,stic=0.5,bias=-1.0),
 'hw_gam09':dict(p=dict(HWID,gam=0.9*HWID['gam']),frac=0.5),'hw_coul2':dict(p=dict(HWID,coulomb=0.6),frac=0.5,stic=0.5)}
def evalspec(sp,names=None,T=15.0):
    out={}
    for nm,c in CONDS.items():
        if names and nm not in names: continue
        pl=StictionPlant(c['p'],stic=c.get('stic',0.0),coulTh=1e-4) if c.get('stic') else StictionPlant(c['p'],coulTh=1e-4)
        M,_=run(sp,pl,X,frac=c['frac'],T=T,bias_deg=c.get('bias',0.0),c=cfg(c['p']))
        s=summarize(M); out[nm]=(s['passed'],s['n'],round(s['reach_mean'],2),round(s['rms_bal'],2),round(s['peak_arm'],1))
    return out
if __name__=='__main__':
    for k,sp in S().items(): print(k,evalspec(sp),flush=True)
