from hwid_eval import *
import hwid_eval
def evalspec2(sp):
    out={}
    for nm,c in CONDS.items():
        pl=StictionPlant(c['p'],stic=c.get('stic',0.0),coulTh=1e-4)
        M,_=run(sp,pl,X,frac=c['frac'],T=15.0,bias_deg=c.get('bias',0.0),c=cfg(c['p']))
        s=summarize(M); out[nm]=(s['passed'],round(s['reach_mean'],2),round(s['rms_bal'],2),round(s['peak_arm'],1),round(s['peak_pend'],1))
    return out
G=dict(predExtra=5,brakeMax=0.2,v1=8,v2=12)
D=design(HWID,Q=(10,10,1,1),qObs=(200,800)); K=-D["K"][0]; 0 and print('K_hw',np.round(-K,3))
V={'LQR_hw':dict(D=D,g=dict(G,mode='lqr')),
   'PID_hw':dict(D=D,g=dict(G,mode='pid',pid=[0.75*K[1],0.75*K[3],0.75*K[0],0.75*K[2],0.5])),
   'LMPC_hw':dict(D=design(HWID,Q=(3,10,5,5),qObs=(50,200)),g=dict(G,mode='lmpc',slewBal=0.3))}
if __name__=="__main__":
 for k,sp in V.items(): print(k,evalspec2(sp),flush=True)
