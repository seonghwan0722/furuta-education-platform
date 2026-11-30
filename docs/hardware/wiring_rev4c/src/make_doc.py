# -*- coding: utf-8 -*-
"""rev4 배선도·회로도 설명 문서 생성: docx (python-docx) + HTML(→ PDF는 playwright로 인쇄)."""
import os, sys, html
from docx import Document
from docx.shared import Pt, Cm, RGBColor
from docx.enum.section import WD_ORIENT
from docx.oxml.ns import qn

F = sys.argv[1]
IMG1 = os.path.join(F, "Furuta_최종_배선도_rev4c.png")
IMG2 = os.path.join(F, "Furuta_최종_회로도_rev4c.png")
TITLE = "Furuta 회전 역진자 교구 — 최종 하드웨어 배선도·회로도 (rev4c)"
DATE = "2026-11-29"

INTRO = ("이 문서는 팀의 최종 하드웨어 구성(Raspberry Pi 5가 CAN으로 RMD-X6를 직접 구동, 48 V)을 기준으로 "
         "블록 단위 배선도와 핀·신호·전압 수준 회로도를 정리한 것이다. 예전 배선도 rev1(XIAO+RS485), rev2·rev3(Teensy 4.1/SimpleFOC/12 V)은 "
         "이 구성과 다르므로 쓰지 않는다. 자료에서 확인되지 않은 값은 추측하지 않고 '미확인'으로 표시했다(도면에서는 주황 점선·주황 표시).")

PARTS = [
    ("제어기", "Raspberry Pi 5", "64비트 Raspberry Pi OS, 정책 20 ms(50 Hz), 학생용 노트북 USB-C로 전원·데이터", "구성표, 최종발표 §4"),
    ("CAN", "SEENGREAT RS485 Dual CAN HAT", "MCP2515 ×2(8 MHz 클럭, SPI) + SN65HVD230DR CAN 트랜시버 ×2(3.3 V), can0 사용, Classical CAN 1 Mbps. RS485 트랜시버 SP3485EN은 미사용", "구성표, handoff 11/19"),
    ("Arm 구동", "MYACTUATOR RMD-X6-P20-60-E", "48 V, 감속비 19.612, 드라이버·FOC·출력축 엔코더 내장, 1.2 A ≈ 2.52 N·m, 요청 0x141/응답 0x241", "구성표, 최종발표 §4"),
    ("진자 각도", "Seeed Grove AS5600", "12 bit, VCC 3.3 V, I²C 0x36, 자석 Ø8, Arm 끝 진자 축", "구성표, backend_hw.py"),
    ("기울기 센서", "MPU6500 (받침)", "6축, VCC 3.3 V, I²C 0x68, AS5600과 같은 I²C-1 버스, 받침 기울기 2°가 0.1 s 이어지면 정지", "구성표, backend_hw.py, hw_campaign README"),
    ("모터 전원", "MEAN WELL LRS-350-48", "48 V · 7.3 A (350 W), AC 입력 L·N·FG, −V에 CAN HAT GND 연결, 퓨즈·비상정지 없음", "구성표"),
    ("회전부 신호", "슬립링", "모터 중공축 통과, Arm 무한 회전, AS5600 4선(3V3·GND·SDA·SCL)", "구성표, 최종발표 §3"),
]

CONN = [
    ("벽 콘센트", "LRS-350-48 L·N·FG", "AC 220 V", "AC", "FG는 접지. 입력 전압 선택 스위치 230 V 위치 확인"),
    ("LRS-350-48 +V", "RMD V+ (직결)", "DC 48 V", "전원", "퓨즈·비상정지 없음(성환 확인 11-29)"),
    ("LRS-350-48 −V", "RMD GND", "0 V(48 V 귀환)", "전원", "전선 굵기·커넥터 미확인"),
    ("CAN HAT GND", "LRS-350-48 −V", "0 V", "공통 GND", "성환 확인 11-29. CAN 기준 전위를 PSU −V로 맞춤"),
    ("CAN HAT CAN0_H/L", "RMD CAN_H/L", "CAN 차동", "1 Mbps", "꼬임선. 120 Ω 종단 위치 미확인"),
    ("Pi 핀 1 (3V3)", "슬립링 → AS5600 VCC, MPU6500 VCC", "3.3 V", "센서 전원", "두 센서 모두 3.3 V (성환 확인)"),
    ("Pi 핀 3 (GPIO2 SDA1)", "슬립링 → AS5600 SDA, MPU6500 SDA", "3.3 V 로직", "I²C-1", "도면 배선대로 연결됨(성환 확인). 슬립링 채널 순서 미확인"),
    ("Pi 핀 5 (GPIO3 SCL1)", "슬립링 → AS5600 SCL, MPU6500 SCL", "3.3 V 로직", "I²C-1", "버스 속도 설정값 미확인"),
    ("Pi 핀 6 (GND)", "슬립링 → AS5600 GND, MPU6500 GND", "0 V", "GND", ""),
    ("Pi 40핀 헤더 (SPI0)", "CAN HAT MCP2515", "3.3 V 로직", "SPI", "HAT 적층. INT GPIO 번호 미확인"),
    ("학생용 노트북 USB", "Pi 5 USB-C", "5 V", "전원 + 데이터", "한 케이블로 전원과 데이터. 노트북 포트 공급 전류 확인 필요"),
]

PIPINS = [
    ("1", "3V3", "AS5600 VCC, IMU VCC", "3.3 V"),
    ("3", "GPIO2 / SDA1", "AS5600 SDA(슬립링 경유), IMU SDA", "3.3 V, 보드 1.8 kΩ 풀업"),
    ("5", "GPIO3 / SCL1", "AS5600 SCL(슬립링 경유), IMU SCL", "3.3 V, 보드 1.8 kΩ 풀업"),
    ("6", "GND", "AS5600 GND, MPU6500 GND", "0 V"),
    ("19 / 21 / 23", "GPIO10 MOSI / GPIO9 MISO / GPIO11 SCLK", "MCP2515 (HAT)", "3.3 V"),
    ("24 / 26", "GPIO8 CE0 / GPIO7 CE1", "MCP2515 #0 / #1 칩 선택 (어느 쪽이 can0인지 HAT 설정 따름)", "3.3 V"),
    ("미확인", "INT0 / INT1", "MCP2515 인터럽트", "3.3 V"),
    ("USB-C", "5 V 입력 + 데이터", "학생용 노트북 USB", "5 V"),
]

IMU = [
    "기울기 센서는 받침에 붙인 MPU6500이다(성환 확인 11-29). 최종 구성표와 실물 러너 backend_hw.py 주석(0x68, 같은 I²C 버스)과도 일치한다.",
    "설치 위치: 받침(고정부). 회전하지 않으므로 슬립링을 거치지 않고 Pi의 I²C-1에 바로 병렬로 붙는다.",
    "연결(성환 확인): VCC ← Pi 핀 1(3.3 V), GND ← Pi GND, SDA ← Pi 핀 3(GPIO2), SCL ← Pi 핀 5(GPIO3). 주소 0x68(AD0 Low). AS5600(0x36)과 주소가 겹치지 않는다.",
    "동작: 시험 시작 때 기준 자세를 잡고, 기울기 변화가 2°를 넘어 0.1 s 이어지면 모터를 정지하고 그 회차를 실패로 기록한다(rev22 공통 실물 시험 조건).",
]

SAFETY = [
    "현재 장치에는 퓨즈와 비상정지 스위치가 없다(성환 확인 11-29). LRS-350-48의 48 V가 RMD-X6에 바로 연결된다.",
    "따라서 정지 수단은 소프트웨어 인터록(전류 ±1.5 A, Arm 15 rad/s, 진자 25 rad/s, 각도 한계, 센서 유효, CAN 응답, 구동 시간, 받침 IMU 2°/0.1 s), 0x80 Motor Off 명령, AC 전원 차단뿐이다.",
    "Pi가 멈췄을 때 RMD가 마지막 전류를 계속 내는지(watchdog)는 아직 시험하지 않았다. 손이 닿는 곳에서 AC를 끊을 수 있게 해 두고 첫 실물 시험을 지켜보는 것을 권한다.",
    "교구로 학생이 쓰기 전에는 48 V +V 선에 퓨즈와 NC 비상정지 스위치를 넣는 것을 권한다(정격은 RMD 정격 전류 기준으로 정해야 하며 이 문서에서 값을 정하지 않았다).",
    "참고: HARDWARE_TEST_PID_LQR.md에는 ‘물리 enable과 E-stop은 손 닿는 곳에 둔다’고 적혀 있어 실제 장치와 다르다.",
    "Pi 5는 학생용 노트북 USB에서 전원을 받는다. Pi 5 권장 전원은 5 V 5 A(최소 3 A)이므로 노트북 포트가 낮은 전류만 주면 저전압 경고나 USB 전류 제한이 생길 수 있다.",
]

UNK = [
    "RMD-X6 브레이크 유무(P20-60-E 모델명에는 브레이크 표기가 없어 도면에 브레이크 배선을 그리지 않음)",
    "RMD-X6 전원·CAN 커넥터 형번, 48 V 전선 굵기(AWG)",
    "CAN 120 Ω 종단 위치(HAT 점퍼, RMD 내부)",
    "MCP2515 INT GPIO 번호와 can0가 CE0/CE1 중 어느 쪽인지(/boot/firmware/config.txt의 dtoverlay 확인)",
    "슬립링 형번, 총 채널 수, 채널 순서",
    "I²C 버스 속도 설정값, 노트북 USB 포트 공급 전류",
    "제어 주기 표기 차이: 구성표는 정책 20 ms(50 Hz), handoff·최종발표 정리는 10 ms 주기(5 ms 슬롯 2개)",
]

SRC = ["final_hw_table.png (성환 업로드, 11-29)", "handoff_pi_motor_20261119.md", "final_presentation/최종발표_전체정리.md §4",
       "rev22_control/hw_campaign/backend_hw.py, README.md", "rev22_control/hw_campaign/teammate_handoff/rev22_공통실물시험조건_팀원전달.md",
       "HARDWARE_TEST_PID_LQR.md", "wiring/Furuta_Pendulum_wiring_rev1~rev3.html (구버전, 비교용)"]


# ------------------------------------------------------------------ docx
def docx_out(path):
    d = Document()
    st = d.styles["Normal"]; st.font.name = "맑은 고딕"; st.font.size = Pt(11.5)
    st.element.rPr.rFonts.set(qn("w:eastAsia"), "맑은 고딕")
    for s in d.sections:
        s.orientation = WD_ORIENT.LANDSCAPE; s.page_width, s.page_height = Cm(29.7), Cm(21.0)
        s.left_margin = s.right_margin = Cm(1.6); s.top_margin = s.bottom_margin = Cm(1.4)
    def h(t, lv):
        p = d.add_heading(t, lv)
        for r in p.runs: r.font.name = "맑은 고딕"; r._element.rPr.rFonts.set(qn("w:eastAsia"), "맑은 고딕")
    def table(hdr, rows, widths=None):
        t = d.add_table(rows=1, cols=len(hdr)); t.style = "Light Grid Accent 1"
        for i, x in enumerate(hdr): t.rows[0].cells[i].text = x
        for r in rows:
            c = t.add_row().cells
            for i, x in enumerate(r): c[i].text = x
        for row in t.rows:
            for cell in row.cells:
                for p in cell.paragraphs:
                    for run in p.runs: run.font.size = Pt(10.5)
        d.add_paragraph()
    h(TITLE, 0)
    d.add_paragraph(f"작성 {DATE} · 기준: 팀 최종 하드웨어 구성 (Pi 5 + RMD-X6 CAN 직접 구동, 48 V)")
    d.add_paragraph(INTRO)
    h("1. 최종 구성", 1); table(["구분", "부품", "값·조건", "근거"], PARTS)
    h("2. 배선도 (블록 단위)", 1); d.add_picture(IMG1, width=Cm(26))
    h("2.1 연결표", 2); table(["출발", "도착", "전압", "신호", "비고"], CONN)
    d.add_page_break()
    h("3. 회로도 (핀·신호·전압 수준)", 1); d.add_picture(IMG2, width=Cm(26))
    h("3.1 Raspberry Pi 5 핀 사용", 2); table(["물리 핀", "기능", "연결", "전압"], PIPINS)
    h("4. 기울기 센서 (받침 IMU)", 1)
    for x in IMU: d.add_paragraph(x, style="List Bullet")
    h("5. 비상정지·안전", 1)
    for x in SAFETY: d.add_paragraph(x, style="List Bullet")
    h("6. 미확인 항목 (실물 확인 필요)", 1)
    for x in UNK: d.add_paragraph(x, style="List Number")
    h("7. 근거 자료", 1)
    for x in SRC: d.add_paragraph(x, style="List Bullet")
    d.save(path)


# ------------------------------------------------------------------ html (for PDF)
def tbl(hdr, rows):
    o = "<table><tr>" + "".join(f"<th>{html.escape(x)}</th>" for x in hdr) + "</tr>"
    for r in rows: o += "<tr>" + "".join(f"<td>{html.escape(x)}</td>" for x in r) + "</tr>"
    return o + "</table>"

def ul(items, tag="ul"):
    return f"<{tag}>" + "".join(f"<li>{html.escape(x)}</li>" for x in items) + f"</{tag}>"

def html_out(path):
    css = """@page{size:A4 landscape;margin:12mm 14mm}
body{font-family:'Noto Sans KR',sans-serif;font-size:12pt;color:#1d2327;line-height:1.55}
h1{font-size:22pt;margin:0 0 4px}h2{font-size:16pt;border-bottom:2px solid #263238;padding-bottom:3px;margin-top:18px}
h3{font-size:11.5pt;margin:12px 0 6px}.sub{color:#607d8b;margin-bottom:10px}
table{border-collapse:collapse;width:100%;font-size:10.5pt;margin:6px 0 10px}th{background:#263238;color:#fff;text-align:left}
th,td{border:1px solid #b0bec5;padding:4px 6px;vertical-align:top}tr:nth-child(even) td{background:#f5f7f8}
img{max-width:100%;max-height:160mm;display:block;margin:0 auto;border:1px solid #cfd8dc}.pb{page-break-before:always}li{margin:2px 0}
.unk{background:#fffbea;border-left:4px solid #f9a825;padding:6px 10px}"""
    b = f"""<!doctype html><html lang="ko"><head><meta charset="utf-8">
<link href="https://fonts.googleapis.com/css2?family=Noto+Sans+KR:wght@400;700&display=swap" rel="stylesheet">
<title>최종 배선도·회로도 rev4</title><style>{css}</style></head><body>
<h1>{html.escape(TITLE)}</h1><div class="sub">작성 {DATE} · 기준: 팀 최종 하드웨어 구성 (Pi 5 + RMD-X6 CAN 직접 구동, 48 V)</div>
<p>{html.escape(INTRO)}</p><h2>1. 최종 구성</h2>{tbl(["구분","부품","값·조건","근거"],PARTS)}
<div class="pb"></div><h2>2. 배선도 (블록 단위)</h2><img src="file://{IMG1}">
<div class="pb"></div><h3>2.1 연결표</h3>{tbl(["출발","도착","전압","신호","비고"],CONN)}
<div class="pb"></div><h2>3. 회로도 (핀·신호·전압 수준)</h2><img src="file://{IMG2}">
<div class="pb"></div><h3>3.1 Raspberry Pi 5 핀 사용</h3>{tbl(["물리 핀","기능","연결","전압"],PIPINS)}
<h2>4. 기울기 센서 (받침 IMU)</h2>{ul(IMU)}
<div class="pb"></div><h2>5. 비상정지·안전</h2>{ul(SAFETY)}
<h2>6. 미확인 항목 (실물 확인 필요)</h2><div class="unk">{ul(UNK,'ol')}</div>
<h2>7. 근거 자료</h2>{ul(SRC)}</body></html>"""
    open(path, "w", encoding="utf-8").write(b)


if __name__ == "__main__":
    docx_out(os.path.join(F, "Furuta_최종_배선도_회로도_rev4c.docx"))
    html_out(os.path.join(F, "src", "doc_rev4c.html"))
    print("ok")
