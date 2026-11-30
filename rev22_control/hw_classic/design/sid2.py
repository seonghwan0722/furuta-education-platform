import numpy as np, glob, sys
from scipy.signal import savgol_filter
exec(open('sid.py').read().split('win,po')[0])
b2=3.404e-4; gam=0.643*b2; beta=3.393e-4
for win in (7,11):
 for sh in (1.0,1.5,2.0,2.5,3.0):
  Xs=[];ys=[]
  for f in files:
    t,a,ph,cur,d=load(f); h=0.01
    A=[savgol_filter(a,win,3,deriv=k,delta=h) for k in (0,1,2)]
    P=[savgol_filter(ph,win,3,deriv=k,delta=h) for k in (0,1,2)]
    i0=int(sh); fr=sh-i0
    tau=2.1*((1-fr)*np.roll(cur,i0)+fr*np.roll(cur,i0+1))
    s=np.sin(P[0]); c=np.cos(P[0]); v=A[1]; w=P[1]
    lhs=tau-beta*(s*s*A[2]+2*s*c*v*w)-gam*(c*P[2]-s*w*w)
    idx=np.arange(20,len(t)-20)
    Xs.append(np.stack([A[2],v,np.sign(v)*(np.abs(v)>0.05)],1)[idx]); ys.append(lhs[idx])
  X=np.concatenate(Xs);y=np.concatenate(ys)
  th=np.linalg.lstsq(X,y,rcond=None)[0]
  print(win,sh,'alpha %.4f eta %.3f C %.3f R2 %.4f'%(*th,1-np.var(y-X@th)/np.var(y)))
