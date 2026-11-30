import numpy as np
d0=np.load('policies/cem_rev22c_design.npz'); D={k:d0[k] for k in d0.files}; b2=D['pv'][2]
def var(name,K=128,it=4,ne=12,v=None):
    d=dict(D); g=D['gv'].copy(); p=D['pv'].copy(); g[2],g[3],g[4]=K,it,ne
    p[0]=0.0240; p[3]=0.643*b2; p[5]=0.155; p[6]=0.122*b2; p[7]=0.30
    if v: g[42],g[43]=v
    d['gv']=g; d['pv']=p; np.savez(f'policies/cem_{name}.npz',**d)
var('hw'); var('hw_v10',v=(10,13)); var('k64hw_v10',64,3,8,v=(10,13)); var('k48hw_v10',48,3,6,v=(10,13)); var('k32hw_v10',32,3,5,v=(10,13))
