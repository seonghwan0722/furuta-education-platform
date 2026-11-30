"""Export rev22 CAD rigid-body dynamics into the classroom six-observation runtime.
Requires numpy and mujoco. Does not access hardware or retrain policies.
"""
from pathlib import Path
import hashlib,json,math
import numpy as np
import mujoco
ROOT=Path(__file__).resolve().parents[2]
APP=ROOT/'pendulum_studio'
SRC=ROOT/'rev22_control/model/furuta_rev22_inertial.xml'
C=json.loads((APP/'tools/rev11-runtime-reference.json').read_text(encoding='utf-8'))
m=mujoco.MjModel.from_xml_path(str(SRC));d=mujoco.MjData(m)
angles=np.linspace(-math.pi,math.pi,721)
values=[]
for a in angles:
 d.qpos[:]=[0,a];d.qvel[:]=0;mujoco.mj_forward(m,d)
 M=np.zeros((2,2));mujoco.mj_fullM(m,d,M)
 values.append([M[0,0],M[0,1],M[1,1],d.qfrc_bias[1]])
y=np.array(values)
A=np.array([np.ones_like(angles),np.cos(angles),np.sin(angles),np.cos(2*angles),np.sin(2*angles)]).T
B=A[:,:3]
c00=np.linalg.lstsq(A,y[:,0],rcond=None)[0];c01=np.linalg.lstsq(B,y[:,1],rcond=None)[0];g=np.linalg.lstsq(B,y[:,3],rcond=None)[0]
C.update(name='rev22',made_by='pendulum_studio/tools/export_rev22_model.py',m00=c00.tolist(),m00_k=[0]*5,m01=[0]*3,m01_k=c01.tolist(),m11=float(y[:,2].mean()),g1=g.tolist())
C['nominal'].update(J=.0250,k=1.0)
C['gate']['conds']=[dict(name=x['name'],over=dict(x['over'],k=1.1) if x['name']=='k_hi' else x['over']) for x in C['gate']['conds']]
C['fit_err']={'m00':float(abs(A@c00-y[:,0]).max()),'m01':float(abs(B@c01-y[:,1]).max()),'m11':float(abs(y[:,2]-C['m11']).max()),'g1':float(abs(B@g-y[:,3]).max())}
assert max(C['fit_err'].values())<1e-10
C['provenance']={'rigid_body_source':str(SRC.relative_to(ROOT)).replace('\\','/'),'sha256':hashlib.sha256(SRC.read_bytes()).hexdigest(),'geometry':'rev22 CAD density assumptions, not measured mass','armature_source':'rev22_control/code/evalrun.py ARMATURE_1123 = 0.0250','calibration':'friction, pendulum drag, torque efficiency, sensor quantization and latency inherited from earlier classroom calibration; not newly identified for rev22','contract':'6 observations, 50 Hz, 1.2 A; not the 5-observation 100 Hz research policy contract','coupling':'k scales M01; nominal 1.0 is the unmodified rev22 CAD tensor','hardware_validated':False}
assets=APP/'src/assets'
(assets/'model.json').write_text(json.dumps(C,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
(assets/'model.js').write_text('window.PS = window.PS || {};\nPS.MODEL = '+json.dumps(C,ensure_ascii=False,separators=(',',':'))+';\n',encoding='utf-8')
# Independent MuJoCo oracle: full mass matrix and bias forces, no Fourier equations.
m.dof_armature[0]=C['nominal']['J']
rng=np.random.default_rng(220);samples=[]
p=C['nominal']
for i in range(120):
 q=rng.uniform(-math.pi,math.pi,2);v=rng.uniform(-8,8,2);tau=float(rng.uniform(-2.52,2.52))
 d.qpos[:]=q;d.qvel[:]=v;mujoco.mj_forward(m,d)
 M=np.zeros((2,2));mujoco.mj_fullM(m,d,M)
 f=np.array([tau-(p['Fp'] if v[0]>0 else p['Fm'])*math.tanh(v[0]/C['arm_fric_eps'])-p['b']*v[0],-C['pend_c2']*v[1]*abs(v[1])-C['pend_damping']*v[1]-C['pend_fl']*p['pend_fl']*math.tanh(v[1]/C['pend_fl_eps'])])
 acc=np.linalg.solve(M,f-d.qfrc_bias);nv=v+C['timestep']*acc;nq=q+C['timestep']*nv
 samples.append({'state':[float(q[0]),float(q[1]),float(v[0]),float(v[1])],'tau':tau,'next':[float(nq[0]),float(nq[1]),float(nv[0]),float(nv[1])]})
(APP/'tests/rev22-mujoco-reference.json').write_text(json.dumps({'source_sha256':C['provenance']['sha256'],'mujoco':mujoco.__version__,'samples':samples},separators=(',',':')),encoding='utf-8')
print('rev22 exported; fit errors',C['fit_err'])
