"""Export rev22 classic-controller designs (model fitted to the 11-28 hardware logs) to npz for hw_campaign/classic_hw.py."""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from hwid_eval import HWID, design, np
out = sys.argv[1]
def save(fn, D):
    p = D['p']
    np.savez(os.path.join(out, fn), K=D['K'], L=D['L'], H=D['H'], Fq=D['Fq'], Gv=D['Gv'], Fv=D['Fv'], vmax=D['vmax'],
             **{'p_' + k: float(p[k]) for k in ('alpha', 'beta', 'beta2', 'gam', 'delta', 'eta_phi', 'eta_theta', 'coulomb', 'tau_max')})
save('classic_lqr_hwid.npz', design(HWID, Q=(10, 10, 1, 1), qObs=(200, 800)))
save('classic_lmpc_hwid.npz', design(HWID, Q=(3, 10, 5, 5), qObs=(50, 200)))
print('K', design(HWID, Q=(10, 10, 1, 1), qObs=(200, 800))['K'])
