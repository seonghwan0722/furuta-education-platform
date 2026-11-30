import sys; sys.path.insert(0,'/tmp/claude-0/pkg')
import numpy as np, quadprog, classic_hw, time
c=classic_hw.Classic('/tmp/claude-0/pkg/policies/classic_lmpc_hwid.npz',dict(mode='lmpc'))
for scale,lab in ((np.array([0.1,0.35,2,4.5]),'capture-size'),(np.array([0.4,0.3,6,6]),'large')):
  rs=np.random.RandomState(0); mx=0; ts=[]; skip=0
  for i in range(2000):
    z=rs.uniform(-1,1,4)*scale; f=c.Fq@z; fv=c.Fv@z; b=np.concatenate([np.ones(2*c.N),c.vmax-fv,c.vmax+fv])
    t=time.perf_counter(); U,ok=classic_hw.solve_qp(c.H,c.Hi,f,c.Afull,b); ts.append(time.perf_counter()-t)
    if not ok: skip+=1; continue
    R=quadprog.solve_qp(c.H,-f,-c.Afull.T,-b,0)[0]; mx=max(mx,abs(U[0]-R[0]))
  print(lab,'maxdiff %.1e'%mx,'notok',skip,'median %.2f p99 %.2f max %.2f ms'%(np.median(ts)*1e3,np.percentile(ts,99)*1e3,max(ts)*1e3))
