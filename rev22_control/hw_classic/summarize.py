"""Summarise a campaign folder (runs/hw or runs/sim): cell table (pass/n, Wilson 95% CI, SPRT decision),
push recovery per level, sentinel trend, timing/thermal.  Writes summary.md + summary.json + fig_cells.png.
    python summarize.py plan_rev22.json runs/hw
Cells that never ran stay "미측정"; nothing is estimated."""
import json, math, os, sys, statistics
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from campaign import Campaign


def wilson(k, n, z=1.96):
    if n == 0: return None
    p = k / n; d = 1 + z * z / n; c = (p + z * z / (2 * n)) / d; h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return max(0.0, c - h), min(1.0, c + h)


def med(v):
    v = [x for x in v if x is not None]; return statistics.median(v) if v else None


def fmt(x, f="{:.2f}"):
    return "미측정" if x is None else f.format(x)


def main(plan_path, outdir):
    camp = Campaign(os.path.abspath(plan_path), type("B", (), {"realtime": True})(), os.path.abspath(outdir))
    S, P = camp.state, camp.plan
    T = [t for t in S["trials"] if t["valid"] and not t.get("sentinel")]
    pols, conds = list(P["policies"]), list(P["conditions"])
    cells = {}
    for pol in pols:
        for cond in conds:
            c = f"{pol}|{cond}"; tr = [t for t in T if t["cell"] == c]
            skip = S["skipped"].get(c) or (cond in P.get("skip", {}).get(pol, []) and "계획에서 제외")
            k = sum(t["passed"] for t in tr); n = len(tr)
            d = camp.decision(c)[0] if n else None
            cells[c] = dict(n=n, k=k, ci=wilson(k, n), decision=d or ("미측정" if n == 0 else "진행 중"), skip=skip,
                            reach_med=med([t["reach_s"] for t in tr]), regen_med=med([t["regen_J"] for t in tr]),
                            irms_med=med([t["Irms"] for t in tr]), no_start=sum(bool(t.get("no_start")) for t in tr),
                            interlocks=sum(t["interlock"] is not None for t in tr),
                            tctl_p99=max([t["t_ctrl_ms_p99"] for t in tr if t.get("t_ctrl_ms_p99") is not None], default=None),
                            late_p99=max([t["late_ms_p99"] for t in tr if t.get("late_ms_p99") is not None], default=None))
    L = [f"# rev22 실물 캠페인 요약 ({os.path.basename(os.path.abspath(outdir))})", "",
         f"상태: {S['status']} · 블록 {S['block']} · 유효 시험 {len(T)}회 · 센티넬 {sum(1 for t in S['trials'] if t.get('sentinel') and t['valid'])}회 · "
         f"무효 {sum(1 for t in S['trials'] if not t['valid'])}회", "",
         "판정 기준: SPRT (p0 {p0} 대 p1 {p1}, α={alpha}, β={beta}), 기준 조건 {anchor_n_min}회, 나머지 최대 {n_max}회. ".format(**P["decision"]) +
         ("통과 = 팀 기준 E15(마지막 2 s 중 90% 이상 |φ|<10°)·E16(세우는 시간 ≤5 s) + 엄격 기준(±5°·±0.5 rad/s 5 s 유지), 60초 칸은 E17 + 엄격, 인터록 없음. "
          "L1~L4와 요소 분해 칸은 E16 없이 E15 + 엄격. " if P.get("criterion") == "team" else
          "통과 = 20 s 안에 ±5°·±0.5 rad/s를 5 s 유지, 인터록 없음. ") + "괄호 = Wilson 95% 신뢰구간.".format(**P["decision"]), "",
         "## 1. 조건별 판정 (통과/시행)", "", "| 조건 | " + " | ".join(pols) + " |", "|---|" + "---|" * len(pols)]
    for cond in conds:
        row = [cond]
        for pol in pols:
            c = cells[f"{pol}|{cond}"]
            if c["skip"]: row.append(f"제외 ({c['skip']})"); continue
            if c["n"] == 0:
                d0 = camp.decision(f"{pol}|{cond}")[0]
                row.append("생략 (아래 단계 실패)" if d0 == "생략" else "미측정"); continue
            lo, hi = c["ci"]
            row.append(f"{c['decision']} {c['k']}/{c['n']} ({lo * 100:.0f}–{hi * 100:.0f}%)" + (f", 출발 못함 {c['no_start']}" if c["no_start"] else ""))
        L.append("| " + " | ".join(row) + " |")
    dec = [c for c in camp.cells() if "~" in c]
    if dec:
        L += ["", "## 1b. 실패한 단계의 요소별 분해 (그 요소 하나만 넣었을 때)", "", "| 정책 | 단계 | 요소 | 값 | 판정 |", "|---|---|---|---|---|"]
        for c in dec:
            pol, cond = c.split("|"); rung, fac = cond.split("~"); tr = [t for t in T if t["cell"] == c]
            k = sum(t["passed"] for t in tr); d = camp.decision(c)[0]
            L.append(f"| {pol} | {rung} | {fac} | {P['conditions'][rung][fac]} | {(d or '진행 중') + f' {k}/{len(tr)}' if tr else '미측정'} |")
    L += ["", "## 2. 기준 조건(base) 지표 중앙값", "", "| 정책 | 도달 s | 회생 J | Irms A | 제어 계산 p99 ms | 주기 지연 p99 ms | 인터록 |", "|---|---|---|---|---|---|---|"]
    for pol in pols:
        c = cells[f"{pol}|{P['anchor']}"]
        L.append(f"| {pol} | {fmt(c['reach_med'])} | {fmt(c['regen_med'], '{:.3f}')} | {fmt(c['irms_med'])} | {fmt(c['tctl_p99'])} | {fmt(c['late_p99'])} | {c['interlocks']} |")
    if P.get("criterion") == "team":
        A = P["team"]["accept"]; anc = P["anchor"]
        L += ["", f"## 2b. 팀 판정 기준 (7장) — 합격선: {anc} {A['n']}회 중 E15 ≥ {A['E15_min']}, E16 ≥ {A['E16_min']}, 엄격 ≥ {A.get('strict_min', 0)}, 60초 {A['hold60_n']}회 모두", "",
              "| 정책 | E15 직립 성공 | E16 세우는 시간 ≤5 s | 엄격 기준 | 60초 유지 E17 | 합격 | 세우는 시간 중앙값 s | 넘어짐 합 | 흔들림 RMS ° | 팔 회전 바퀴/분 | 평균 iq 절댓값 A | iq_mean_turns A | 마지막 온도 °C | 받침 IMU 최대 ° |",
              "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
        for pol in pols:
            tr = [t for t in T if t["cell"] == f"{pol}|{anc}" and t.get("team")][:A["n"]]
            h60 = [t for t in T if t["cell"] == f"{pol}|hold60" and t.get("team")]
            if not tr: L.append(f"| {pol} | 미측정 |" + " |" * 13); continue
            e15 = sum(t["team"]["E15"] for t in tr); e16 = sum(t["team"]["E16"] for t in tr); e17 = sum(bool(t["team"]["E17"]) and t.get("strict_pass", True) for t in h60); est = sum(bool(t.get("strict_pass")) for t in tr)
            ok = len(tr) >= A["n"] and e15 >= A["E15_min"] and e16 >= A["E16_min"] and est >= A.get("strict_min", 0) and len(h60) >= A["hold60_n"] and e17 == len(h60)
            done = len(tr) >= A["n"] and len(h60) >= A["hold60_n"]
            g = lambda k: med([t["team"][k] for t in tr])
            L.append(f"| {pol} | {e15}/{len(tr)} | {e16}/{len(tr)} | {est}/{len(tr)} | {e17}/{len(h60) if h60 else '미측정'} | {('합격' if ok else '불합격') if done else '진행 중'} | "
                     f"{fmt(g('stand_s'))} | {sum(t['team']['falls'] for t in tr)} | {fmt(g('sway_rms_deg'))} | {fmt(g('arm_rev_per_min'))} | {fmt(g('iq_mean'), '{:.3f}')} | "
                     f"{fmt(g('iq_mean_turns'), '{:.3f}')} | {fmt(g('temp_last'), '{:.0f}')} | {fmt(max([t["team"].get("imu_max") for t in tr if t["team"].get("imu_max") is not None], default=None))} |")
        L += ["", "칸별 판정(1장)도 같은 기준(팀 기준 + 엄격 기준)으로 냈습니다. 시험마다 E15·E16·E17·strict_pass가 따로 남아 있어 기준별로 다시 셀 수 있습니다."]
    # push recovery
    L += ["", "## 3. 밀기 복구 (팔 토크 펄스 {:.1f} s)".format(P["push"]["pulse_s"]), "",
          "| 정책 | " + " | ".join(f"{x:+.1f} N·m" for x in P["push"]["levels_nm"]) + " |", "|---|" + "---|" * len(P["push"]["levels_nm"])]
    pushres = {}
    for pol in pols:
        tr = [t for t in T if t["cell"] == f"{pol}|push"]; row = [pol]
        for lv in P["push"]["levels_nm"]:
            ps = [p for t in tr for p in t.get("pushes", []) if p["level"] == lv]
            if not ps: row.append("미측정"); continue
            rec = [p for p in ps if p["rec_s"] is not None]; inp = sum(p["in_place"] for p in rec)
            pushres[f"{pol}|{lv}"] = dict(n=len(ps), rec=len(rec), in_place=inp, rec_med=med([p["rec_s"] for p in rec]))
            row.append(f"{len(rec)}/{len(ps)} 복구, 제자리 {inp}, {fmt(med([p['rec_s'] for p in rec]))} s")
        L.append("| " + " | ".join(row) + " |")
    # sentinel / drift
    sen = [t for t in S["trials"] if t.get("sentinel") and t["valid"]]
    L += ["", "## 4. 센티넬(기준 시험) 추이 — 장비 변화 감시", ""]
    if sen:
        L += ["| # | 시각 | 결과 | 도달 s | 모터 °C | 정지 위치 편차 ° |", "|---|---|---|---|---|---|"]
        for t in sen:
            L.append(f"| {t['id']} | {t['end']} | {'통과' if t['passed'] else '실패'} | {fmt(t['reach_s'])} | {fmt(t['pre'].get('temp'), '{:.0f}')} | {fmt(t['pre'].get('rest_dev_deg'))} |")
    else:
        L.append("미측정")
    allv = [t for t in S["trials"] if t["valid"]]
    if allv:
        temps = [t["pre"]["temp"] for t in allv if t["pre"].get("temp") is not None]
        L += ["", f"시험 시작 온도 {min(temps):.0f}–{max(temps):.0f} °C, 냉각 대기 총 {sum(t['pre'].get('cool_s', 0) for t in allv) / 60:.0f} 분."]
    inv = [t for t in S["trials"] if not t["valid"]]
    if inv:
        L += ["", "## 5. 무효 시험 (집계 제외)", ""] + [f"- {t['end']} {t['cell']}: {t['error']}" for t in inv]
    if S.get("calib"):
        cb = S["calib"]; L += ["", f"부호 보정: arm_sign {cb['arm_sign']}, pend_sign {cb['pend_sign']}, 진자 영점 {cb['hang_raw']:.1f} counts ({cb['time']})."]
    open(os.path.join(outdir, "summary.md"), "w", encoding="utf-8").write("\n".join(L) + "\n")
    json.dump(dict(cells=cells, push=pushres, status=S["status"]), open(os.path.join(outdir, "summary.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    try:
        fig_cells(cells, pols, conds, outdir)
    except Exception as e:
        print("figure skipped:", e)
    print("\n".join(L))


def fig_cells(cells, pols, conds, outdir):
    import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt; import numpy as np
    for f in ("NanumGothic", "Malgun Gothic", "WenQuanYi Zen Hei", "AppleGothic"):
        if any(f in x.name for x in matplotlib.font_manager.fontManager.ttflist): plt.rcParams["font.family"] = f; break
    M = np.full((len(conds), len(pols)), np.nan); txt = [[""] * len(pols) for _ in conds]
    for i, cond in enumerate(conds):
        for j, pol in enumerate(pols):
            c = cells[f"{pol}|{cond}"]
            if c["n"]: M[i, j] = c["k"] / c["n"]; txt[i][j] = f"{c['k']}/{c['n']}"
            else: txt[i][j] = "미측정"
    fig, ax = plt.subplots(figsize=(1.8 * len(pols) + 2, 0.42 * len(conds) + 1.2))
    ax.imshow(M, cmap="RdYlGn", vmin=0, vmax=1, aspect="auto")
    for i in range(len(conds)):
        for j in range(len(pols)): ax.text(j, i, txt[i][j], ha="center", va="center", fontsize=9)
    ax.set_xticks(range(len(pols)), pols); ax.set_yticks(range(len(conds)), conds); ax.set_title("조건별 통과/시행 (실물 캠페인)")
    fig.tight_layout(); fig.savefig(os.path.join(outdir, "fig_cells.png"), dpi=150); plt.close(fig)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
