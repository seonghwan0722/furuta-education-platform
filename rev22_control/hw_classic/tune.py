"""One-at-a-time hardware tuning of PID / LQR / LMPC with the campaign machinery (same resets, zero, safety, CSV).

  python tune.py PID_v0 --hw                     # one 15 s trial of a variant already in plan_classic.json
  python tune.py PID_v1 --hw --from PID_v0 --set kscale=0.9 capRate=3.5
                                                  # new variant = copy of PID_v0 with changed gates, then one trial
  python tune.py PID_v1 --hw --n 2 --cond hold60  # 60 s hold trial(s)
  python tune.py --list                           # every variant tried so far, gates and result
All variants and results stay in one out dir (runs/classic_tune): the sign/zero calibration is done once, at the first trial.
The plan actually used is saved as runs/classic_tune/plan_live.json (variants are never edited, only added)."""
import argparse, json, os, sys, copy
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
ap = argparse.ArgumentParser()
ap.add_argument("variant", nargs="?"); g = ap.add_mutually_exclusive_group()
g.add_argument("--hw", action="store_true"); g.add_argument("--sim", action="store_true")
ap.add_argument("--from", dest="src"); ap.add_argument("--set", nargs="*", default=[])
ap.add_argument("--n", type=int, default=1); ap.add_argument("--cond", default="L0_정상")
ap.add_argument("--out", default=None); ap.add_argument("--list", action="store_true"); ap.add_argument("--sim-truth", default="nominal")
a = ap.parse_args()
out = os.path.abspath(a.out or os.path.join(HERE, "runs", "classic_tune" if not a.sim else "classic_tune_sim"))
os.makedirs(out, exist_ok=True)
live = os.path.join(out, "plan_live.json")
P = json.load(open(live if os.path.exists(live) else os.path.join(HERE, "plan_classic.json"), encoding="utf-8"))
st_path = os.path.join(out, "campaign_state.json")
if a.list:
    S = json.load(open(st_path, encoding="utf-8")) if os.path.exists(st_path) else dict(trials=[])
    for name, spec in P["policies"].items():
        if spec["kind"] != "classic": continue
        tr = [t for t in S["trials"] if t["cell"].startswith(name + "|")]
        res = " ".join(f"#{t['id']}{'o' if t['passed'] else 'x'}(reach {t['reach_s'] if t['reach_s'] is None else round(t['reach_s'], 1)}, {t['interlock'] or ''}E15={t['team'].get('E15')})" for t in tr)
        print(f"{name:10s} {json.dumps(spec['gates'], ensure_ascii=False)}\n           {res or '-'}")
    sys.exit(0)
if not a.variant: ap.error("variant name needed")
def parse(v):
    try: return json.loads(v)
    except ValueError: return v
if a.src or a.set:
    if a.variant in P["policies"]:
        sys.exit(f"{a.variant} already exists: pick a new name (variants are never changed after a trial)")
    base = P["policies"][a.src or a.variant.rsplit("_", 1)[0] + "_v0"]
    spec = copy.deepcopy(base)
    for kv in a.set:
        k, v = kv.split("=", 1); spec["gates"][k] = parse(v)
    P["policies"][a.variant] = spec
if a.variant not in P["policies"]: sys.exit(f"unknown variant {a.variant}")
# this invocation: only the requested cell is undecided (n_fixed = trials already done + n)
S = json.load(open(st_path, encoding="utf-8")) if os.path.exists(st_path) else None
done = {}
if S:
    for t in S["trials"]:
        if t["valid"] and not t.get("sentinel"): done[t["cell"]] = done.get(t["cell"], 0) + 1
cell = f"{a.variant}|{a.cond}"
P["skip"] = {pol: [c for c in P["conditions"]] for pol in P["policies"]}
P["skip"][a.variant] = [c for c in P["conditions"] if c != a.cond]
P["conditions"][a.cond] = dict(P["conditions"][a.cond], n_fixed=done.get(cell, 0) + a.n)
# other cells already finished keep their counts: give every other (variant, cond) n_fixed <= done so they are decided
json.dump(P, open(live, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print(f"variant {a.variant}: {json.dumps(P['policies'][a.variant].get('gates'), ensure_ascii=False)}  cond {a.cond}  trials {a.n}", flush=True)
from campaign import Campaign
if a.hw:
    from backend_hw import HwBackend; be = HwBackend(P["hardware"])
else:
    from backend_sim import SimBackend; be = SimBackend(dict(P.get("sim", {}), truth=a.sim_truth))
camp = Campaign(live, be, out)
camp.state["pending"] = []; camp.state["status"] = "running"
camp.run()
S = json.load(open(st_path, encoding="utf-8"))
for t in [t for t in S["trials"] if t["cell"] == cell][-a.n:]:
    E = t["team"]
    print(f"RESULT #{t['id']} {cell}: {'PASS' if t['passed'] else 'FAIL'}  reach {t['reach_s']}  interlock {t['interlock']}  "
          f"E15 {E.get('E15')} E16 {E.get('E16')} stand {E.get('stand_s')}  max_arm {t['max_arm']:.1f}  sat {t['sat_pct']:.0f}%  "
          f"Irms {t['Irms']:.2f}  regen {t['regen_J']}  ctrl p99 {t['t_ctrl_ms_p99']:.2f} ms  file {t['file']}", flush=True)
