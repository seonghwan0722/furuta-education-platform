import numpy as np, glob, sys, math
from scipy.signal import savgol_filter
U='/mnt/user-data/uploads/Capstone1/rev22_campaign_runs/hw_practice_main/trials/'
files=sorted(glob.glob(U+'*/*.csv'))
def load(f):
    d=np.genfromtxt(f,delimiter=',',names=True)
    t=d['t']; a=np.radians(d['a92_deg']-d['a92_deg'][0])  # arm, arm_sign=+1
    raw=d['pend_raw']; z=d['pend_zero_raw']
    dc=((raw-z+2048)%4096)-2048
    p=np.unwrap(-dc*2*np.pi/4096)+np.pi   # pend_sign -1; from hanging -> +pi => upright 0? x = from upright: ph=wrap(-..+pi)
    ph=p- 2*np.pi*np.round(np.median(p)/(2*np.pi))  # keep continuous
    cur=d['iq']*0.01
    return t,a,ph,cur,d
win,po=int(sys.argv[1]) if len(sys.argv)>1 else 9,3
rows=[];rowsP=[]
for f in files:
    t,a,ph,cur,d=load(f)
    if len(t)<200: continue
    h=0.01
    A=[savgol_filter(a,win,po,deriv=k,delta=h) for k in (0,1,2)]
    P=[savgol_filter(ph,win,po,deriv=k,delta=h) for k in (0,1,2)]
    for sh in [int(sys.argv[2]) if len(sys.argv)>2 else 1]:
        tau=2.1*np.roll(cur,sh)
        s=np.sin(P[0]); c=np.cos(P[0]); v=A[1]; w=P[1]; aa=A[2]; pa=P[2]
        m=slice(20,len(t)-20)
        ok=(np.abs(v)<14)&(np.abs(w)<24)
        idx=np.arange(len(t))[m][ok[m]]
        # arm: alpha*aa + beta*(s^2 aa + 2 s c v w) + gam*(c pa - s w^2) + eta*v + C sign(v) = tau
        X=np.stack([aa, s*s*aa+2*s*c*v*w, c*pa-s*w*w, v, np.sign(v)*(np.abs(v)>0.05)],1)[idx]
        rows.append((X,tau[idx]))
        # pend: gam c aa + beta2 pa - beta s c v^2 + etat w - delta s = 0 -> normalize beta2=?: solve pa = ...
        Y=pa[idx]; Xp=np.stack([-c*aa, s*c*v*v, -w, s, -np.tanh(w/0.05)],1)[idx]  # pa = (gam*(-c aa) + beta s c v^2 - etat w + delta s - C sign)/beta2
        rowsP.append((Xp,Y))
X=np.concatenate([r[0] for r in rows]); y=np.concatenate([r[1] for r in rows])
th,res,_,_=np.linalg.lstsq(X,y,rcond=None)
print('arm: alpha %.4f beta %.3e gam %.3e eta %.3f C %.3f  R2 %.3f'%(*th,1-np.var(y-X@th)/np.var(y)))
X=np.concatenate([r[0] for r in rowsP]); y=np.concatenate([r[1] for r in rowsP])
tp,_,_,_=np.linalg.lstsq(X,y,rcond=None)
print('pend (/beta2): gam %.3f beta %.3f etat %.4f delta %.2f coulT %.3f  R2 %.3f'%(*tp,1-np.var(y-X@tp)/np.var(y)))
# CAD: beta2 3.404e-4 -> gam/beta2=0.660, delta/beta2=80.9, beta/beta2 0.997
print('CAD gam/b2 %.3f delta/b2 %.2f'%(2.247e-4/3.404e-4,0.02755/3.404e-4))
