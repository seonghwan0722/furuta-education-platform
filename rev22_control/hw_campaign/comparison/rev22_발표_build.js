const pptxgen = require("pptxgenjs");
const { applyTheme } = require("C:/Users/Lsh/AppData/Local/Claude-Data/claude_pzs8sxrjxfjjc/local-agent-mode-sessions/skills-plugin/ba98e561-b2f8-4540-a659-98faa30237b3/efc3cc28-2180-4f37-88a5-fd5d6188e666/skills/pptx/scripts/apply_theme.js");

const OUT = "C:/Capstone1/rev22_campaign_runs/rev22_실물정책비교_발표.pptx";
const THEME = {
  name: "rev22 Furuta",
  headFontFace: "Malgun Gothic", bodyFontFace: "Malgun Gothic",
  colors: { dk1: "1B2430", lt1: "FFFFFF", dk2: "2E3B4E", lt2: "EEF2F6",
    accent1: "E9A23B", accent2: "2A9D8F", accent3: "E76F51", accent4: "5B7DB1", accent5: "8E9AAF", accent6: "6A4C93",
    hlink: "2A9D8F", folHlink: "6A4C93" },
};
const HX = THEME.colors;
const pres = new pptxgen();
pres.layout = "LAYOUT_WIDE"; // 13.33 x 7.5
pres.theme = { headFontFace: THEME.headFontFace, bodyFontFace: THEME.bodyFontFace };
pres.title = "rev22 실물 정책 비교"; pres.author = "Capstone rev22";
const C = pres.SchemeColor;

pres.defineSlideMaster({ title: "TITLE_DARK", background: { color: C.text1 },
  objects: [
    { placeholder: { options: { name: "title", type: "title", x: 0.8, y: 2.3, w: 11.7, h: 1.4, fontSize: 40, bold: true, color: C.background1, valign: "bottom", align: "left" }, text: "" } },
    { placeholder: { options: { name: "body", type: "body", x: 0.8, y: 3.9, w: 11.7, h: 2.9, fontSize: 18, color: C.accent1, valign: "top" }, text: "" } },
  ] });
pres.defineSlideMaster({ title: "CLOSING_DARK", background: { color: C.text1 },
  objects: [
    { placeholder: { options: { name: "title", type: "title", x: 0.8, y: 1.0, w: 11.7, h: 1.2, fontSize: 40, bold: true, color: C.accent1, valign: "bottom", align: "left" }, text: "" } },
    { placeholder: { options: { name: "body", type: "body", x: 0.8, y: 2.6, w: 11.7, h: 4.0, fontSize: 22, color: C.background1, valign: "top", paraSpaceAfter: 14 }, text: "" } },
  ] });
pres.defineSlideMaster({ title: "CONTENT", background: { color: C.background1 },
  objects: [
    { placeholder: { options: { name: "title", type: "title", x: 0.6, y: 0.35, w: 12.1, h: 0.9, fontSize: 30, bold: true, color: C.text1, valign: "middle" }, text: "" } },
  ],
  slideNumber: { x: 12.4, y: 7.0, w: 0.6, h: 0.3, fontSize: 10, color: C.accent5 } });

const T = (s, text, o) => s.addText(text, Object.assign({ isTextBox: true, fontSize: 14, color: C.text1, margin: 0.05, valign: "top" }, o));
const card = (s, x, y, w, h, fill, name) => s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y, w, h, rectRadius: 0.12, fill: { color: fill }, line: { color: fill }, objectName: name });
const chartBase = { catAxisLabelColor: HX.dk2, valAxisLabelColor: HX.dk2, catAxisLabelFontFace: "+mn-lt", valAxisLabelFontFace: "+mn-lt", dataLabelFontFace: "+mn-lt", titleFontFace: "+mn-lt",
  catAxisLabelFontSize: 12, valAxisLabelFontSize: 11, dataLabelFontSize: 12, dataLabelColor: HX.dk1, valGridLine: { color: "D5DCE4", size: 0.5 }, catGridLine: { style: "none" },
  showLegend: false, showValue: true, showTitle: true, titleFontSize: 14, titleColor: HX.dk1 };
const P = "2A9D8F", F = "E76F51", N = "8E9AAF"; // pass / fail / neutral (hex for table cells)
const cell = (t, kind, bold) => ({ text: t, options: { fill: { color: kind === "p" ? "D7EFEB" : kind === "f" ? "FBE1D9" : kind === "h" ? HX.dk2 : "FFFFFF" },
  color: kind === "h" ? "FFFFFF" : HX.dk1, bold: !!bold || kind === "h", fontSize: 13, valign: "middle", align: "center" } });
const tblOpt = (x, y, w, colW) => ({ x, y, w, colW, border: { type: "solid", color: "D5DCE4", pt: 0.75 }, fontFace: "Malgun Gothic", rowH: 0.42 });

// 1 title
pres.addSection({ title: "개요" });
let s = pres.addSlide({ masterName: "TITLE_DARK", sectionTitle: "개요" });
s.addText("rev22 Furuta 진자 실물 정책 비교", { placeholder: "title" });
s.addText("SAC · PPO · CEM-MPC · CEM-RL · 팀원 정책 — 같은 실기, 같은 조건, 같은 판정\n2026-11-28 ~ 11-29, 유효 146회 (무효 0) + 팀원 49회", { placeholder: "body" });
s.addNotes("rev22 실기에서 강화학습(SAC, PPO, CEM-RL)과 모델 기반 제어(CEM-MPC), 팀원 정책을 같은 조건으로 시험한 결과입니다.");

// 2 summary
s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "개요" });
s.addText("핵심 결과", { placeholder: "title" });
const sm = [
  ["1.09 s", "CEM-MPC 가 가장 빨리 세움", "정상 조건(L0) 5/5, 흔들림 0.75°", C.accent1],
  ["L3", "PPO_ML 이 가장 강건", "L2 까지 통과, L3 10회 중 8회", C.accent2],
  ["지연", "모든 정책의 공통 약점", "10~20 ms 지연 단독에서 실패", C.accent3],
  ["48 °C", "모터 온도가 결과를 바꿈", "54 °C 에서 SAC 흔들림 0.1~1.3° → 2.8~5.5°", C.accent4],
];
sm.forEach((r, i) => {
  const x = 0.6 + i * 3.08;
  card(s, x, 1.6, 2.85, 3.9, C.background2, "sum" + i);
  T(s, r[0], { x: x + 0.25, y: 1.9, w: 2.4, h: 1.2, fontSize: 40, bold: true, color: r[3] });
  T(s, r[1], { x: x + 0.25, y: 3.3, w: 2.4, h: 1.0, fontSize: 17, bold: true });
  T(s, r[2], { x: x + 0.25, y: 4.4, w: 2.4, h: 1.4, fontSize: 14, color: C.text2 });
});
T(s, "CEM-RL: 시뮬 통과 → 실기 첫 스윙업에서 팔 15 rad/s 안전 정지 → 실기 모델로 재학습", { x: 0.6, y: 5.85, w: 12.1, h: 0.8, fontSize: 18, color: C.accent3, bold: true });

// 3 setup
pres.addSection({ title: "시험 방법" });
s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "시험 방법" });
s.addText("실기와 공통 조건", { placeholder: "title" });
const setup = [["실기", "Raspberry Pi 5 · RMD-X6 (CAN 1 Mbps) · AS5600 진자 엔코더 · 받침 IMU"],
  ["제어", "10 ms 주기, 전류 명령 u × 1.5 A (하드 상한), 관측 5개 (진자각 cos·sin, 팔각, 팔·진자 각속도)"],
  ["안전 정지", "팔 ≥ 15 rad/s, 진자 ≥ 25 rad/s, 받침 IMU 2° 0.1 s → 그 회차 실패"],
  ["회차 사이", "넘어뜨리기 펄스 → 매달림 정지 확인 → 온도 48 °C 이하 → 20 s 휴식"],
  ["무효 처리", "CAN/I2C 오류는 세지 않고 다시 (3연속이면 중단)"],
  ["기준 점검", "12회마다 기준 회차, 2연속 실패 시 '실기 변화'로 중단"]];
setup.forEach((r, i) => {
  const y = 1.55 + i * 0.88;
  s.addShape(pres.shapes.OVAL, { x: 0.7, y: y + 0.08, w: 0.5, h: 0.5, fill: { color: C.accent2 }, line: { color: C.accent2 }, objectName: "dot" + i });
  T(s, String(i + 1), { x: 0.7, y: y + 0.08, w: 0.5, h: 0.5, fontSize: 15, bold: true, color: C.background1, align: "center", valign: "middle", margin: 0 });
  T(s, r[0], { x: 1.45, y, w: 2.2, h: 0.66, fontSize: 17, bold: true, valign: "middle" });
  T(s, r[1], { x: 3.7, y, w: 9.0, h: 0.66, fontSize: 15, color: C.text2, valign: "middle" });
});

// 4 ladder
s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "시험 방법" });
s.addText("조건 사다리 (소프트웨어 주입)", { placeholder: "title" });
const H = ["칸", "영점 오차", "노이즈 σ", "지연", "명령 누락", "일정 외란", "분해능"].map(t => cell(t, "h"));
const lad = [["L0 정상", "–", "–", "–", "–", "–", "4096"], ["L1 미세", "+0.5°", "0.05°", "–", "2 %", "+0.03 N·m", "4096"], ["L2 준준극한", "+1.0°", "0.1°", "–", "5 %", "+0.05 N·m", "4096"],
  ["L3 준극한", "+2.0°", "0.2°", "10 ms", "5 %", "+0.1 N·m", "4096"], ["L4 극한", "−3.0°", "0.3°", "20 ms", "10 %", "−0.1 N·m", "1024"]];
s.addTable([H].concat(lad.map(r => r.map((t, j) => cell(t, "", j === 0)))), tblOpt(0.6, 1.5, 12.1, [2.1, 1.65, 1.65, 1.6, 1.65, 1.8, 1.65]));
card(s, 0.6, 4.35, 5.9, 2.5, C.background2, "box1");
T(s, "기준 칸 (고정 횟수)", { x: 0.85, y: 4.5, w: 5.4, h: 0.45, fontSize: 17, bold: true });
T(s, [{ text: "L0 정상 15 s × 5회", options: { bullet: true, breakLine: true } }, { text: "hold60: 60 s × 3회", options: { bullet: true, breakLine: true } },
  { text: "push: 0.5~2.0 N·m 펄스 8번 × 3회", options: { bullet: true } }], { x: 0.85, y: 5.0, w: 5.4, h: 1.7, fontSize: 15, paraSpaceAfter: 6 });
card(s, 6.8, 4.35, 5.9, 2.5, C.background2, "box2");
T(s, "반복을 줄이는 판정 순서", { x: 7.05, y: 4.5, w: 5.4, h: 0.45, fontSize: 17, bold: true });
T(s, [{ text: "L1~L4 순차 판정: 4연속 통과 / 2연속 실패", options: { bullet: true, breakLine: true } }, { text: "아래 단계 실패 → 위 단계 생략", options: { bullet: true, breakLine: true } },
  { text: "처음 실패 단계는 요인을 하나씩 분해", options: { bullet: true } }], { x: 7.05, y: 5.0, w: 5.4, h: 1.7, fontSize: 15, paraSpaceAfter: 6 });

// 5 criteria
s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "시험 방법" });
s.addText("판정 기준 (시험 전에 고정)", { placeholder: "title" });
const cr = [["E16 세우기", "|φ| < 10° 를 0.5 s 연속으로\n처음 만족한 시각 ≤ 5 s"], ["E15 유지", "마지막 2 s 중 90 % 이상\n|φ| < 10°"],
  ["엄격 기준", "±5°, ±0.5 rad/s 를 5 s 연속\n10 s 안에 시작"], ["E17 (60 s)", "E15 + 처음 선 뒤\n넘어짐 0번, 안전 정지 없음"]];
cr.forEach((r, i) => {
  const x = 0.6 + (i % 2) * 6.15, y = 1.55 + Math.floor(i / 2) * 2.45;
  card(s, x, y, 5.95, 2.2, i === 2 ? "FCEBD2" : C.background2, "cr" + i);
  T(s, r[0], { x: x + 0.3, y: y + 0.25, w: 5.3, h: 0.55, fontSize: 20, bold: true, color: i === 2 ? C.accent1 : C.text1 });
  T(s, r[1], { x: x + 0.3, y: y + 0.9, w: 5.3, h: 1.1, fontSize: 16, color: C.text2 });
});
T(s, "합격선: L0 5회 중 E15·E16·엄격 각 5회 + hold60 3회 중 3회. L1~L4 와 분해 칸은 E15 + 엄격 (스윙업 속도는 보지 않음)", { x: 0.6, y: 6.5, w: 12.1, h: 0.6, fontSize: 14, color: C.text2 });

// 6 L0 quality charts
pres.addSection({ title: "결과" });
s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "결과" });
s.addText("정상 조건(L0): 모두 세우고, 품질은 다름", { placeholder: "title" });
const pol = ["CEM-MPC", "PPO_ML", "SAC_Py", "팀원(20 ms)"];
s.addChart(pres.charts.BAR, [{ name: "처음 선 시각 s", labels: pol, values: [1.09, 1.29, 1.33, 1.42] }], Object.assign({}, chartBase,
  { x: 0.6, y: 1.5, w: 6.0, h: 4.6, barDir: "bar", title: "처음 선 시각 (s, 중앙값) — 짧을수록 빠름", chartColors: [HX.accent1], dataLabelPosition: "outEnd", valAxisMinVal: 0, valAxisMaxVal: 1.6, dataLabelFormatCode: "0.00" }));
s.addChart(pres.charts.BAR, [{ name: "흔들림 RMS °", labels: pol, values: [0.75, 0.45, 0.52, 0.32] }], Object.assign({}, chartBase,
  { x: 6.8, y: 1.5, w: 6.0, h: 4.6, barDir: "bar", title: "서 있을 때 흔들림 RMS (°) — 작을수록 조용", chartColors: [HX.accent2], dataLabelPosition: "outEnd", valAxisMinVal: 0, valAxisMaxVal: 1.0, dataLabelFormatCode: "0.00" }));
T(s, "L0 결과: CEM-MPC ooooo · PPO_ML ooooo · SAC_Py ooxooooo · 팀원 oooooo (기준·점검 회차). 최대 팔 속도 8.7~9.8 rad/s", { x: 0.6, y: 6.35, w: 12.1, h: 0.6, fontSize: 14, color: C.text2 });

// 7 ladder results table
s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "결과" });
s.addText("조건 사다리 결과: PPO_ML 이 가장 멀리 감", { placeholder: "title" });
const RH = ["칸", "CEM-MPC", "PPO_ML", "SAC_Py"].map(t => cell(t, "h"));
const RR = [["L0 정상", ["통과 ooooo", "p"], ["통과 ooooo", "p"], ["통과 ooxooooo", "p"]], ["L1 미세", ["통과 oooo", "p"], ["통과 oooo", "p"], ["실패 oxx (고온)", "f"]],
  ["L2 준준극한", ["실패 xx", "f"], ["통과 oooo", "p"], ["생략", ""]], ["L3 준극한", ["생략", ""], ["불확정 8/10", ""], ["생략", ""]], ["L4 극한", ["생략", ""], ["실패 xx", "f"], ["생략", ""]],
  ["push 3회", ["ooo", "p"], ["ooo", "p"], ["oox", ""]], ["hold60 3회", ["oxo", ""], ["ooo", "p"], ["oox", ""]]];
s.addTable([RH].concat(RR.map(r => [cell(r[0], "", true)].concat(r.slice(1).map(c => cell(c[0], c[1]))))), Object.assign(tblOpt(0.6, 1.45, 8.2, [2.2, 2.0, 2.0, 2.0]), { rowH: 0.66 }));
card(s, 9.1, 1.45, 3.6, 5.28, C.background2, "note7");
T(s, "읽는 법", { x: 9.35, y: 1.65, w: 3.1, h: 0.45, fontSize: 17, bold: true });
T(s, [{ text: "o 통과 · x 실패, 순서대로", options: { bullet: true, breakLine: true } }, { text: "생략 = 아래 단계가 먼저 실패", options: { bullet: true, breakLine: true } },
  { text: "SAC_Py L1 실패는 모터 50 °C 이상 구간. 식힌 뒤 L1 요인 4칸 모두 통과", options: { bullet: true, breakLine: true } },
  { text: "CEM-MPC 는 정상에서 최고, 오차가 겹치면 먼저 무너짐", options: { bullet: true } }], { x: 9.35, y: 2.2, w: 3.1, h: 4.5, fontSize: 14, paraSpaceAfter: 8, color: C.text2 });

// 8 factor decomposition
s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "결과" });
s.addText("요인 분해: 지연이 공통 약점", { placeholder: "title" });
const DH = ["요인 하나만 넣었을 때", "팀원 (L3 값)", "PPO_ML (L4 값)", "CEM-MPC (L2 값)", "SAC_Py (L3, 각 1회)"].map(t => cell(t, "h"));
const DR = [["영점 오차", ["실패 (+2°)", "f"], ["통과 (−3°)", "p"], ["통과 (+1°)", "p"], ["x (+2°)", "f"]],
  ["노이즈", ["실패 (0.2°)", "f"], ["통과 (0.3°)", "p"], ["통과 (0.1°)", "p"], ["o (0.2°)", "p"]],
  ["지연", ["실패 (10 ms)", "f"], ["실패 (20 ms)", "f"], ["L2 에 없음", ""], ["x (10 ms)", "f"]],
  ["명령 누락", ["통과 (5 %)", "p"], ["통과 (10 %)", "p"], ["통과 (5 %)", "p"], ["x (5 %)", "f"]],
  ["일정 외란", ["통과 (+0.1)", "p"], ["통과 (−0.1)", "p"], ["통과 (+0.05)", "p"], ["o (+0.1)", "p"]],
  ["분해능 1024", ["–", ""], ["통과", "p"], ["–", ""], ["–", ""]]];
s.addTable([DH].concat(DR.map(r => [cell(r[0], "", true)].concat(r.slice(1).map(c => cell(c[0], c[1]))))), tblOpt(0.6, 1.45, 12.1, [2.6, 2.4, 2.4, 2.35, 2.35]));
T(s, "단계 값이 다른 칸은 경향만 비교. 지연은 측정 오차와 달리 관측기로 보정할 수 없어 학습 정책 모두에서 마지막까지 남는 약점", { x: 0.6, y: 4.65, w: 12.1, h: 0.7, fontSize: 15, color: C.text2 });
card(s, 0.6, 5.55, 12.1, 1.3, "FBE1D9", "call8");
T(s, "다음 학습 개선 1순위: 지연 10~20 ms 를 도메인 무작위화에 포함", { x: 0.9, y: 5.75, w: 11.5, h: 0.9, fontSize: 20, bold: true, color: C.accent3, valign: "middle" });

// 9 teammate L2 leave-one-out
s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "결과" });
s.addText("팀원 정책: L2 실패의 원인은 노이즈", { placeholder: "title" });
const LO = [["노이즈 뺌", "영점 +1°, 누락 5 %, 외란 +0.05", "통과 oooo", C.accent2], ["누락 뺌", "영점 +1°, 노이즈 0.1°, 외란 +0.05", "불확정 8/10", C.accent5],
  ["영점 뺌", "노이즈 0.1°, 누락 5 %, 외란 +0.05", "실패 xox", C.accent3], ["외란 뺌", "영점 +1°, 노이즈 0.1°, 누락 5 %", "실패 xox", C.accent3]];
LO.forEach((r, i) => {
  const y = 1.5 + i * 1.05;
  card(s, 0.6, y, 7.4, 0.88, C.background2, "lo" + i);
  T(s, r[0], { x: 0.85, y: y + 0.14, w: 1.6, h: 0.6, fontSize: 17, bold: true, valign: "middle" });
  T(s, r[1], { x: 2.5, y: y + 0.14, w: 3.6, h: 0.6, fontSize: 14, color: C.text2, valign: "middle" });
  T(s, r[2], { x: 6.1, y: y + 0.14, w: 1.8, h: 0.6, fontSize: 16, bold: true, color: r[3], valign: "middle" });
});
T(s, "L2 에서 요인 하나씩 빼 보기 (팀원 추가 분석, 20 ms 주기, 43회 계수, 무효 0)", { x: 0.6, y: 5.8, w: 7.4, h: 0.6, fontSize: 13, color: C.accent5 });
card(s, 8.3, 1.5, 4.4, 5.0, C.text1, "side9");
T(s, "해석", { x: 8.6, y: 1.75, w: 3.8, h: 0.5, fontSize: 18, bold: true, color: C.accent1 });
T(s, [{ text: "노이즈 0.1° 만 빼면 통과 → 가장 결정적", options: { bullet: true, breakLine: true } },
  { text: "CEM-MPC 는 요인 하나씩은 모두 통과, 합치면 실패 → 같은 L2 실패라도 원인 구조가 다름", options: { bullet: true, breakLine: true } },
  { text: "실측 센서 잡음은 0.004~0.009°, 주입 노이즈는 그 10~20배", options: { bullet: true } }], { x: 8.6, y: 2.35, w: 3.8, h: 4.0, fontSize: 14, color: C.background1, paraSpaceAfter: 10 });

// 10 temperature
s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "결과" });
s.addText("모터 온도가 오르면 SAC_Py 균형이 무너짐", { placeholder: "title" });
const lb = ["#1 40°C", "#14 45°C", "#27 48°C", "#40 51°C", "#41 52°C", "#54 54°C", "#55 54°C", "#56 44°C", "#69 48°C", "#82 48°C", "#95 48°C"];
const sw = [1.32, 0.14, 0.27, 5.53, 0.22, 3.71, 2.83, 0.23, 0.58, 0.08, 1.11], ok = [1, 1, 1, 0, 1, 0, 0, 1, 1, 1, 1];
s.addChart(pres.charts.BAR, [{ name: "통과", labels: lb, values: sw.map((v, i) => ok[i] ? v : 0) }, { name: "실패", labels: lb, values: sw.map((v, i) => ok[i] ? 0 : v) }], Object.assign({}, chartBase,
  { x: 0.6, y: 1.5, w: 7.6, h: 4.9, barDir: "col", barGrouping: "stacked", title: "SAC_Py 기준 점검 회차별 흔들림 RMS (°) · 시작 온도", chartColors: [HX.accent2, HX.accent3], dataLabelPosition: "inEnd", dataLabelFormatCode: "0.0;;;", valAxisMinVal: 0, valAxisMaxVal: 6, showLegend: true, legendPos: "t", legendFontFace: "+mn-lt", legendFontSize: 12, catAxisLabelFontSize: 10, dataLabelColor: "FFFFFF" }));
card(s, 8.5, 1.5, 4.2, 2.3, C.background2, "t1");
T(s, "54 °C 에서 2연속 실패", { x: 8.75, y: 1.7, w: 3.7, h: 0.5, fontSize: 17, bold: true, color: C.accent3 });
T(s, "#54·#55 엄격 기준 미달 → 기준 점검 규칙으로 캠페인 자동 중단", { x: 8.75, y: 2.3, w: 3.7, h: 1.3, fontSize: 14, color: C.text2 });
card(s, 8.5, 4.1, 4.2, 2.3, C.background2, "t2");
T(s, "45 °C 로 식힌 뒤 회복", { x: 8.75, y: 4.3, w: 3.7, h: 0.5, fontSize: 17, bold: true, color: C.accent2 });
T(s, "재개 뒤 기준 점검 4회 모두 통과 → 온도 제한을 48 °C 로 낮춤", { x: 8.75, y: 4.9, w: 3.7, h: 1.3, fontSize: 14, color: C.text2 });
T(s, "51~54 °C 에서 3번 실패(흔들림 2.8~5.5°), 44~48 °C 에서는 모두 통과. PPO_ML 은 54 °C 에서도 통과", { x: 0.6, y: 6.55, w: 12.1, h: 0.5, fontSize: 12, color: C.accent5 });

// 11 training cost
pres.addSection({ title: "학습 비용과 CEM" });
s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "학습 비용과 CEM" });
s.addText("기준 통과까지 학습 비용", { placeholder: "title" });
s.addChart(pres.charts.BAR, [{ name: "시뮬 스텝", labels: ["SAC_Py", "CEM-RL v2", "PPO_ML", "CEM-RL v4"], values: [25600, 1350000, 2048000, 3300000] }], Object.assign({}, chartBase,
  { x: 0.6, y: 1.5, w: 7.6, h: 4.9, barDir: "bar", title: "기준 처음 통과까지 시뮬 스텝 (로그 축)", chartColors: [HX.accent1], dataLabelPosition: "outEnd", valAxisLogScaleBase: 10, valAxisMinVal: 10000, valAxisMaxVal: 10000000, dataLabelFormatCode: "#,##0", valAxisLabelFormatCode: "#,##0" }));
const tc = [["SAC_Py", "2만 6천 스텝, 449 s"], ["PPO_ML", "205만 스텝 + SAC 시작점, 약 21분"], ["CEM-RL", "135만~330만 스텝, 20~45분, 시드마다 출렁임"], ["CEM-MPC", "학습 없음, 대신 매 주기 3.6 ms 최적화"]];
tc.forEach((r, i) => {
  const y = 1.55 + i * 1.22;
  card(s, 8.5, y, 4.2, 1.05, C.background2, "tc" + i);
  T(s, r[0], { x: 8.75, y: y + 0.1, w: 3.7, h: 0.4, fontSize: 16, bold: true });
  T(s, r[1], { x: 8.75, y: y + 0.5, w: 3.7, h: 0.5, fontSize: 13, color: C.text2 });
});
T(s, "같은 PC. SAC 시간은 평가 포함, CEM-RL 은 평가 제외·2~4개 동시 실행. 샘플 수는 알고리즘 차이를 포함한 대략 비교", { x: 0.6, y: 6.55, w: 12.1, h: 0.5, fontSize: 12, color: C.accent5 });

// 12 CEM-RL sim2real
s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "학습 비용과 CEM" });
s.addText("CEM-RL: 시뮬 통과, 실기 첫 스윙업에서 안전 정지", { placeholder: "title" });
const st = [["0.30 s", "팔 15.4 rad/s 로 정지", C.accent3], ["0.30 vs 0.785", "실기 팔 마찰 vs 학습 플랜트", C.accent4], ["9.4 rad/s", "실기 모델 재학습 v5hw 팔 최대(시뮬)", C.accent2]];
st.forEach((r, i) => {
  const x = 0.6 + i * 4.1;
  card(s, x, 1.55, 3.85, 2.3, C.background2, "st" + i);
  T(s, r[0], { x: x + 0.25, y: 1.75, w: 3.4, h: 1.0, fontSize: 34, bold: true, color: r[2] });
  T(s, r[1], { x: x + 0.25, y: 2.85, w: 3.4, h: 0.8, fontSize: 15, color: C.text2 });
});
T(s, [{ text: "v4s2 는 거의 최대 전류로 한 방향으로 길게 밀어, 마찰이 낮은 실기에서 0.3 s 만에 한계 초과", options: { bullet: true, breakLine: true } },
  { text: "실기 모델 시뮬이 현상을 재현: v4s2 12.5, v1s1 16.3, SAC_Py 10.2 rad/s (실기는 약 +3 rad/s)", options: { bullet: true, breakLine: true } },
  { text: "실기 모델 + 마찰 범위 ±35% 로 재학습 → v5hw s2 가 실기 모델에서 16/16, 팔 최대 9.4~9.7 rad/s", options: { bullet: true, breakLine: true } },
  { text: "실기 시험은 하드웨어 전원 차단 수단 확보 후로 보류", options: { bullet: true } }], { x: 0.6, y: 4.15, w: 12.1, h: 2.8, fontSize: 15, paraSpaceAfter: 8 });

// 13 conclusion
pres.addSection({ title: "결론" });
s = pres.addSlide({ masterName: "CLOSING_DARK", sectionTitle: "결론" });
s.addText("결론과 다음 단계", { placeholder: "title" });
s.addText([{ text: "정상 조건은 모두 해결 — 빠르기는 CEM-MPC, 조용함은 팀원 정책, 강건성은 PPO_ML", options: { bullet: true, breakLine: true } },
  { text: "공통 약점은 지연 → 지연 무작위화를 넣어 재학습", options: { bullet: true, breakLine: true } },
  { text: "실기 마찰·온도를 학습 모델에 반영해야 시뮬→실기 전이가 안전", options: { bullet: true, breakLine: true } },
  { text: "실험 전 하드웨어 비상 정지(48 V 차단) 마련", options: { bullet: true } }], { placeholder: "body" });

(async () => {
  await pres.writeFile({ fileName: OUT });
  await applyTheme(OUT, THEME);
  console.log("wrote", OUT);
})();
