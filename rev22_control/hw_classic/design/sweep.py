from hw_variants import evalspec2, HWID, design, np
import copy, sys, hwid_eval
hwid_eval.X = hwid_eval.hangstarts(12)
import hw_variants; hw_variants.X = hwid_eval.X
mode=sys.argv[1]
G=dict(brakeMax=0.2,v1=8,v2=12)
D0=design(HWID,Q=(10,10,1,1),qObs=(200,800)) if mode!='lmpc' else design(HWID,Q=(3,10,5,5),qObs=(50,200))
def spec(ks=1.0,**g):
    D=dict(D0); D['K']=D0['K']*ks; K=-D0['K'][0]*ks
    gg=dict(G,mode=mode,**g)
    if mode=='pid': gg['pid']=[0.75*K[1],0.75*K[3],0.75*K[0],0.75*K[2],0.5*ks]
    if mode=='lmpc': gg.setdefault('slewBal',0.3); gg.setdefault('predExtra',5)
    return dict(D=D,g=gg)
V=[('base',{}),('ks0.7',dict(ks=0.7)),('ks0.85',dict(ks=0.85)),('ks1.2',dict(ks=1.2)),('ks1.4',dict(ks=1.4)),
   ('capRate3',dict(capRate=3.0)),('capAng12',dict(capAng=np.radians(12))),('kE400',dict(kE=400)),('kE900',dict(kE=900)),('v7-10',dict(v1=7,v2=10)),('armClamp0.3',dict(armClamp=0.3))]
if mode=='lmpc': V=[v for v in V if not v[0].startswith('ks')]
for nm,kw in V:
    r=evalspec2(spec(**kw)); tot=sum(v[0] for v in r.values())
    print(mode,nm,'total %d/84'%tot,{k:v[0] for k,v in r.items()},'maxarm',max(v[3] for v in r.values()),'rms',round(np.nanmean([v[2] for v in r.values()]),2),flush=True)
