const pptxgen = require("pptxgenjs");
const { applyTheme } = require("C:/Users/Lsh/AppData/Local/Claude-Data/claude_pzs8sxrjxfjjc/local-agent-mode-sessions/skills-plugin/ba98e561-b2f8-4540-a659-98faa30237b3/efc3cc28-2180-4f37-88a5-fd5d6188e666/skills/pptx/scripts/apply_theme.js");
const OUT = "C:/Capstone1/rev22_campaign_runs/rev22_실물정책비교_2장.pptx";
const THEME = { name: "rev22 Furuta", headFontFace: "Malgun Gothic", bodyFontFace: "Malgun Gothic",
  colors: { dk1: "1B2430", lt1: "FFFFFF", dk2: "2E3B4E", lt2: "EEF2F6", accent1: "E9A23B", accent2: "2A9D8F", accent3: "E76F51", accent4: "5B7DB1", accent5: "8E9AAF", accent6: "6A4C93", hlink: "2A9D8F", folHlink: "6A4C93" } };
const HX = THEME.colors;
const pres = new pptxgen(); pres.layout = "LAYOUT_WIDE";
pres.theme = { headFontFace: THEME.headFontFace, bodyFontFace: THEME.bodyFontFace }; pres.title = "rev22 실물 정책 비교 (요약)";
const C = pres.SchemeColor;
pres.defineSlideMaster({ title: "CONTENT", background: { color: C.background1 },
  objects: [{ placeholder: { options: { name: "title", type: "title", x: 0.5, y: 0.3, w: 12.3, h: 0.8, fontSize: 28, bold: true, color: C.text1, valign: "middle", align: "left" }, text: "" } }],
  slideNumber: { x: 12.4, y: 7.05, w: 0.6, h: 0.3, fontSize: 10, color: C.accent5 } });
const T = (s, text, o) => s.addText(text, Object.assign({ isTextBox: true, fontSize: 14, color: C.text1, margin: 0.05, valign: "top" }, o));
const card = (s, x, y, w, h, fill, name) => s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y, w, h, rectRadius: 0.1, fill: { color: fill }, line: { color: fill }, objectName: name });
const cell = (t, k, b) => ({ text: t, options: { fill: { color: k === "p" ? "D7EFEB" : k === "f" ? "FBE1D9" : k === "h" ? HX.dk2 : k === "g" ? "F4F6F9" : "FFFFFF" },
  color: k === "h" ? "FFFFFF" : HX.dk1, bold: !!b || k === "h", fontSize: 13, valign: "middle", align: "center" } });

// ---------- slide 1: what we tested and what happened
let s = pres.addSlide({ masterName: "CONTENT" });
s.addText("같은 실기·같은 조건 비교: 정상은 모두 세우고, 강건성은 PPO_ML", { placeholder: "title" });
T(s, "전류 ±1.5 A · 팔 15 rad/s 안전 정지 · 48 °C 이하 · L1~L4 = 영점·노이즈·지연·누락·외란을 단계적으로 주입, 4연속 통과 / 2연속 실패로 판정",
  { x: 0.5, y: 1.1, w: 12.3, h: 0.6, fontSize: 13, color: C.text2 });
const H = ["", "CEM-MPC", "PPO_ML", "SAC_Py", "팀원 정책 (20 ms)"].map(t => cell(t, "h"));
const R = [
  ["L0 정상 (5회)", ["ooooo", "p"], ["ooooo", "p"], ["ooxooooo", "p"], ["oooooo (기준 회차)", "p"]],
  ["처음 선 시각 / 흔들림", ["1.09 s / 0.75°", "g"], ["1.29 s / 0.45°", "g"], ["1.33 s / 0.52°", "g"], ["1.42 s / 0.32°", "g"]],
  ["L1 미세", ["통과", "p"], ["통과", "p"], ["실패 (모터 50 °C+)", "f"], ["–", ""]],
  ["L2 준준극한", ["실패 (요인 합쳐질 때)", "f"], ["통과", "p"], ["생략", ""], ["실패 원인 = 노이즈", "f"]],
  ["L3 준극한", ["생략", ""], ["불확정 8/10", ""], ["생략", ""], ["–", ""]],
  ["L4 극한", ["생략", ""], ["실패 (지연 20 ms)", "f"], ["생략", ""], ["–", ""]],
  ["push / hold60 (3회씩)", ["ooo / oxo", "p"], ["ooo / ooo", "p"], ["oox / oox", ""], ["–", ""]],
];
s.addTable([H].concat(R.map(r => [cell(r[0], "", true)].concat(r.slice(1).map(c => cell(c[0], c[1]))))),
  { x: 0.5, y: 1.85, w: 12.3, colW: [2.7, 2.4, 2.4, 2.4, 2.4], rowH: 0.52, border: { type: "solid", color: "D5DCE4", pt: 0.75 }, fontFace: "Malgun Gothic" });
const ks = [["가장 빠름", "CEM-MPC 1.09 s", C.accent1], ["가장 조용함", "팀원 0.32°", C.accent2], ["가장 강건", "PPO_ML (L3 8/10)", C.accent4]];
ks.forEach((k, i) => {
  const x = 0.5 + i * 4.15;
  card(s, x, 6.2, 3.95, 0.85, C.background2, "k" + i);
  T(s, k[0], { x: x + 0.2, y: 6.3, w: 1.6, h: 0.65, fontSize: 14, color: C.text2, valign: "middle" });
  T(s, k[1], { x: x + 1.7, y: 6.3, w: 2.15, h: 0.65, fontSize: 17, bold: true, color: k[2], valign: "middle" });
});
s.addNotes("유효 146회(성환 쪽) + 팀원 49회. 팀원은 추가 시험(L3 요인 분해, L2 하나씩 빼기)과 L0 기준 회차만 공유됨. 'L2 실패 원인 = 노이즈'는 L2 에서 노이즈만 빼면 4/4 통과한 결과.");

// ---------- slide 2: why, and what next
s = pres.addSlide({ masterName: "CONTENT" });
s.addText("원인: 지연·모터 온도·시뮬과 실기의 마찰 차이", { placeholder: "title" });
// card 1: delay
card(s, 0.5, 1.2, 4.0, 4.3, C.background2, "c1");
T(s, "① 지연 = 공통 약점", { x: 0.7, y: 1.35, w: 3.6, h: 0.45, fontSize: 18, bold: true, color: C.accent3 });
T(s, "요인 하나만 넣었을 때", { x: 0.7, y: 1.85, w: 3.6, h: 0.35, fontSize: 12, color: C.text2 });
const D = [["", "지연", "영점", "노이즈"].map(t => cell(t, "h")),
  [cell("팀원", "", true), cell("x", "f"), cell("x", "f"), cell("x", "f")],
  [cell("PPO_ML", "", true), cell("x", "f"), cell("o", "p"), cell("o", "p")],
  [cell("SAC_Py", "", true), cell("x", "f"), cell("x", "f"), cell("o", "p")]];
s.addTable(D, { x: 0.7, y: 2.25, w: 3.6, colW: [1.2, 0.8, 0.8, 0.8], rowH: 0.45, border: { type: "solid", color: "D5DCE4", pt: 0.75 }, fontFace: "Malgun Gothic" });
T(s, "누락·외란은 대부분 통과. 지연은 관측기로 보정이 안 돼 학습 정책 모두에 남음", { x: 0.7, y: 4.25, w: 3.6, h: 1.4, fontSize: 13, color: C.text2 });
// card 2: temperature
card(s, 4.7, 1.2, 4.0, 4.3, C.background2, "c2");
T(s, "② 모터 온도", { x: 4.9, y: 1.35, w: 3.6, h: 0.45, fontSize: 18, bold: true, color: C.accent4 });
T(s, "51~54 °C", { x: 4.9, y: 1.95, w: 3.6, h: 0.8, fontSize: 36, bold: true, color: C.accent4 });
T(s, "SAC_Py 기준 회차 흔들림 0.1~1.3° → 2.8~5.5°, 3번 실패 · 캠페인 자동 중단", { x: 4.9, y: 2.85, w: 3.6, h: 1.0, fontSize: 13, color: C.text2 });
T(s, "45 °C 로 식힌 뒤 회복 → 회차 사이 온도 제한 48 °C", { x: 4.9, y: 4.05, w: 3.6, h: 1.0, fontSize: 15, bold: true });
// card 3: training cost + CEM-RL
card(s, 8.9, 1.2, 3.9, 4.3, C.background2, "c3");
T(s, "③ 학습 비용과 전이", { x: 9.1, y: 1.35, w: 3.5, h: 0.45, fontSize: 18, bold: true, color: C.accent1 });
s.addChart(pres.charts.BAR, [{ name: "만 스텝", labels: ["SAC", "CEM-RL", "PPO"], values: [2.6, 135, 205] }], {
  x: 9.0, y: 1.8, w: 3.7, h: 2.1, barDir: "bar", chartColors: [HX.accent1], showValue: true, dataLabelPosition: "outEnd", dataLabelFormatCode: "General", dataLabelFontSize: 11, dataLabelColor: HX.dk1,
  catAxisLabelFontSize: 11, catAxisLabelColor: HX.dk2, valAxisHidden: true, valGridLine: { style: "none" }, catGridLine: { style: "none" }, showLegend: false,
  showTitle: true, title: "기준 통과까지 시뮬 스텝 (만)", titleFontSize: 11, titleColor: HX.dk2, titleFontFace: "+mn-lt", catAxisLabelFontFace: "+mn-lt", dataLabelFontFace: "+mn-lt", valAxisMaxVal: 260 });
T(s, "CEM-RL: 시뮬 통과 → 실기 0.3 s 만에 팔 15.4 rad/s 안전 정지. 학습 마찰 0.785 vs 실기 0.30 → 실기 모델로 재학습(v5hw)", { x: 9.1, y: 4.0, w: 3.5, h: 1.7, fontSize: 13, color: C.text2 });
// next steps
card(s, 0.5, 5.8, 12.3, 1.0, C.text1, "next");
T(s, "다음 단계", { x: 0.75, y: 5.9, w: 1.6, h: 0.8, fontSize: 17, bold: true, color: C.accent1, valign: "middle" });
T(s, "지연 10~20 ms 무작위화 · 실기 마찰·온도를 학습 모델에 반영 · 비상 정지(48 V 차단) 마련 후 재시험", { x: 2.3, y: 5.9, w: 10.3, h: 0.8, fontSize: 15, color: C.background1, valign: "middle" });
s.addNotes("CEM-MPC 는 학습이 없는 모델 기반 제어(매 주기 3.6 ms 최적화). CEM-RL 은 시드마다 결과가 출렁였고, 개체 수를 16 으로 늘린 v4 가 가장 안정적.");

(async () => { await pres.writeFile({ fileName: OUT }); await applyTheme(OUT, THEME); console.log("wrote", OUT); })();
