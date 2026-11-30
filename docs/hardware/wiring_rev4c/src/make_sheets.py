# -*- coding: utf-8 -*-
"""Furuta 최종 하드웨어(rev4) 배선도·회로도 SVG/HTML 생성기.
python make_sheets.py <out_dir>  ->  wiring_rev4.html, schematic_rev4.html
"""
import sys, os, html

OUT = sys.argv[1] if len(sys.argv) > 1 else "."

K = 1.28  # 전체 글자 배율 (rev4b)

COL = {
    "AC": "#8d6e63", "V48": "#d32f2f", "GND": "#263238", "V5": "#ef6c00", "V33": "#c2185b",
    "SDA": "#1565c0", "SCL": "#2e7d32", "I2C": "#1565c0", "CANH": "#6a1b9a", "CANL": "#ab47bc",
    "SPI": "#00838f", "NET": "#757575", "UNK": "#f9a825",
}

HEAD = """<!doctype html><html lang="ko"><head><meta charset="utf-8">
<link href="https://fonts.googleapis.com/css2?family=Noto+Sans+KR:wght@400;500;700&family=JetBrains+Mono:wght@500&display=swap" rel="stylesheet">
<style>
body{margin:0;background:#fff;font-family:'Noto Sans KR',sans-serif}
.sheet{width:%dpx;height:%dpx;position:relative;background:#fff}
svg text{font-family:'Noto Sans KR',sans-serif}
.mono{font-family:'JetBrains Mono',monospace}
</style></head><body><div class="sheet"><svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" viewBox="0 0 %d %d">"""
TAIL = "</svg></div></body></html>"

class S:
    def __init__(s, w, h):
        s.w, s.h, s.o = w, h, []
    def add(s, x): s.o.append(x)
    def text(s, x, y, t, size=13, weight=400, anchor="start", fill="#1d2327", cls="", italic=False):
        st = ' font-style="italic"' if italic else ""
        size = round(size * K, 1)
        s.add(f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{weight}" text-anchor="{anchor}" fill="{fill}" class="{cls}"{st}>{html.escape(t)}</text>')
    def rect(s, x, y, w, h, fill="#fff", stroke="#37474f", sw=1.6, rx=6, dash=None):
        d = f' stroke-dasharray="{dash}"' if dash else ""
        s.add(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}"{d}/>')
    def zone(s, x, y, w, h, title, fill, tx=12):
        s.rect(x, y, w, h, fill=fill, stroke="#b0bec5", sw=1.2, rx=10, dash="6 4")
        s.text(x + tx, y + 22, title, 14, 700, fill="#455a64")
    def wire(s, pts, c, sw=3, dash=None, arrow=False):
        d = f' stroke-dasharray="{dash}"' if dash else ""
        p = " ".join(f"{a},{b}" for a, b in pts)
        s.add(f'<polyline points="{p}" fill="none" stroke="{c}" stroke-width="{sw}" stroke-linejoin="round" stroke-linecap="round"{d}/>')
    def dot(s, x, y, c, r=4.5):
        s.add(f'<circle cx="{x}" cy="{y}" r="{r}" fill="{c}"/>')
    def label(s, x, y, t, c, anchor="start", size=12, bg=True):
        if bg:
            w = len(t) * size * K * 0.62 + 10
            x0 = x - (w / 2 if anchor == "middle" else (w if anchor == "end" else 0)) - 2
            s.add(f'<rect x="{x0}" y="{y-size*K}" width="{w+4}" height="{size*K+8}" rx="3" fill="#fff" opacity="0.92"/>')
        s.text(x, y, t, size, 700, anchor, fill=c)
    def block(s, x, y, w, h, title, lines=(), unk=False, fill="#fafcfd", tsize=15):
        s.rect(x, y, w, h, fill=("#fffbea" if unk else fill), stroke=(COL["UNK"] if unk else "#37474f"),
               sw=(2 if unk else 1.6), dash=("7 4" if unk else None))
        s.text(x + w / 2, y + 28, title, tsize, 700, "middle")
        for i, l in enumerate(lines):
            if l.startswith("*"):
                s.text(x + w / 2, y + 54 + i * 21, l[1:], 12.5, 700, "middle", fill="#b71c1c")
            else:
                s.text(x + w / 2, y + 54 + i * 21, l, 12, 400, "middle", fill="#37474f")
    def unk(s, x, y, t="미확인"):
        w = len(t) * 12 * K + 16
        s.add(f'<rect x="{x}" y="{y-16}" width="{w}" height="23" rx="11" fill="{COL["UNK"]}"/>')
        s.text(x + w / 2, y + 2, t, 11, 700, "middle", fill="#3e2723")
    def pin(s, x, y, name, side, c, size=12):
        s.add(f'<rect x="{x-4}" y="{y-4}" width="8" height="8" fill="{c}"/>')
        if side == "l": s.text(x + 9, y + 5, name, size, 700, "start", cls="mono")
        elif side == "r": s.text(x - 9, y + 5, name, size, 700, "end", cls="mono")
        elif side == "t": s.text(x, y + 18, name, size, 500, "middle", cls="mono")
        else: s.text(x, y - 9, name, size, 500, "middle", cls="mono")
    def gnd(s, x, y):
        c = COL["GND"]
        s.add(f'<path d="M{x-10},{y} H{x+10} M{x-6},{y+5} H{x+6} M{x-2.5},{y+10} H{x+2.5}" stroke="{c}" stroke-width="2" fill="none"/>')
    def title(s, t, sub):
        s.add(f'<rect x="0" y="0" width="{s.w}" height="78" fill="#263238"/>')
        s.text(30, 50, t, 23, 700, fill="#ffffff")
        s.text(s.w - 30, 32, sub[0], 11.5, 500, "end", fill="#eceff1")
        s.text(s.w - 30, 58, sub[1], 11.5, 700, "end", fill="#ffd54f")
    def legend(s, x, y, items, title="범례"):
        s.text(x, y, title, 14, 700, fill="#455a64")
        for i, (c, t, dash) in enumerate(items):
            yy = y + 30 + i * 28
            s.wire([(x, yy - 4), (x + 38, yy - 4)], c, 3.5, dash)
            s.text(x + 48, yy, t, 12)
    def save(s, path):
        with open(path, "w", encoding="utf-8") as f:
            f.write(HEAD % (s.w, s.h, s.w, s.h, s.w, s.h) + "\n".join(s.o) + TAIL)


# ======================================================================= 1. 배선도 (블록)
def wiring():
    s = S(1800, 1060)
    s.title("Furuta 회전 역진자 — 최종 하드웨어 배선도 (rev4c, 블록 단위)",
            ("Raspberry Pi 5 + RMD-X6 CAN 직접 구동 · 48 V", "2026-11-29 · 주황 점선 = 미확인 항목"))
    # zones
    s.zone(320, 90, 1180, 200, "회전부 — Arm(출력축)과 함께 회전", "#f3f8fc")
    s.zone(320, 300, 1180, 248, "기둥·모터 고정부", "#f6f6f6")
    s.zone(320, 560, 1180, 470, "받침(베이스)·전장부 — 고정", "#fbf8f3", tx=880)
    s.zone(30, 90, 270, 940, "외부", "#ffffff")
    s.zone(1520, 90, 250, 940, "외부", "#ffffff")

    # legend (left external zone)
    s.legend(50, 140, [
        (COL["AC"], "AC 220 V (L·N·FG)", None),
        (COL["V48"], "DC 48 V (+V, 직결)", None),
        (COL["GND"], "48 V 귀환 (−V) · 공통 GND", None),
        (COL["CANH"], "CAN_H", None),
        (COL["CANL"], "CAN_L", None),
        (COL["I2C"], "I²C-1 4선(3V3·GND·SDA·SCL)", None),
        (COL["V5"], "USB-C (5 V 전원 + 데이터)", None),
    ])
    s.rect(50, 400, 230, 46, fill="#fffbea", stroke=COL["UNK"], sw=2, dash="7 4")
    s.text(165, 429, "주황 점선 = 미확인", 13, 700, "middle", fill="#6d4c41")

    # rotating zone
    s.block(1220, 112, 250, 160, "AS5600 (진자 각도)",
            ["Seeed Grove AS5600 · 12 bit", "*I²C 0x36 · VCC 3.3 V", "진자 축 자석 Ø8 마주봄", "Arm 끝 진자 축에 장착"])
    s.text(700, 150, "Arm (rev22 ㄱ자 암-진자, 무한 회전)", 14, 500, "middle", fill="#455a64")
    s.add('<path d="M480,190 H940" stroke="#90a4ae" stroke-width="10" stroke-linecap="round"/>')
    s.add('<path d="M940,190 V250" stroke="#90a4ae" stroke-width="6" stroke-linecap="round"/>')
    s.rect(960, 236, 260, 186, fill="#eef4f8", stroke="#37474f", sw=1.6)
    s.add('<line x1="960" y1="290" x2="1220" y2="290" stroke="#90a4ae" stroke-width="1.5" stroke-dasharray="4 3"/>')
    s.text(1090, 264, "슬립링 회전자", 12, 500, "middle", fill="#455a64")
    s.text(1090, 322, "슬립링", 15, 700, "middle")
    s.text(1090, 347, "모터 중공축 통과", 12, 700, "middle", fill="#455a64")
    s.text(1090, 371, "사용 4채널: 3V3·GND·SDA·SCL", 12, 400, "middle", fill="#455a64")
    s.text(1090, 410, "슬립링 고정자", 12, 500, "middle", fill="#455a64")
    s.unk(1228, 330, "총 채널 수·형번 미확인")

    # motor
    s.block(370, 330, 320, 205, "RMD-X6-P20-60-E",
            ["MYACTUATOR · 감속비 19.612", "*48 V · CAN 1 Mbps", "드라이버·FOC·출력축 엔코더 내장", "CAN ID 요청 0x141 / 응답 0x241",
             "전류 지령 0xA1 (0.01 A/LSB, ±1.5 A 사용)", "1.2 A ≈ 2.52 N·m (Kt≈2.1 N·m/A)"])
    s.unk(690, 360, "브레이크 유무 미확인")
    s.unk(690, 386, "커넥터·전선 규격 미확인")

    # base: PSU (퓨즈·비상정지 없음)
    s.block(340, 700, 270, 170, "MEAN WELL LRS-350-48",
            ["AC 입력 L · N · FG", "*출력 48 V · 7.3 A (350 W)", "+V / −V 단자"])
    s.rect(620, 905, 250, 100, fill="#fdecea", stroke="#c62828", sw=2.2)
    s.text(745, 935, "⚠ 퓨즈·비상정지 없음", 15, 700, "middle", fill="#b71c1c")
    s.text(745, 960, "PSU 48 V가 RMD에 직결", 12, 700, "middle", fill="#b71c1c")
    s.text(745, 984, "정지는 SW 인터록·0x80·AC 차단", 12, 400, "middle", fill="#5d4037")

    # Pi + HAT
    s.block(890, 655, 330, 235, "Raspberry Pi 5  +  CAN HAT",
            ["64비트 Raspberry Pi OS", "정책 20 ms(50 Hz) · 제어 슬롯 10 ms", "SEENGREAT RS485 Dual CAN HAT",
             "MCP2515 ×2 (8 MHz) → can0 사용", "*Classical CAN 1 Mbps", "*I²C-1: AS5600 + 기울기 IMU 공유", "*USB-C: 노트북에서 전원+데이터"])
    s.block(1240, 905, 255, 120, "기울기 센서 (MPU6500)",
            ["받침 위 설치 · 6축 가속도·자이로", "*I²C 0x68 · VCC 3.3 V", "2° 0.1 s 지속 → 정지"])

    # externals
    s.block(55, 735, 220, 95, "벽 콘센트", ["AC 220 V 60 Hz", "접지(FG) 포함"])
    s.block(1545, 655, 205, 150, "학생용 노트북", ["RL 블록 실험실 앱", "학습·정책 배포", "*USB로 Pi 전원+데이터"])

    # ---- wires
    s.wire([(275, 782), (340, 782)], COL["AC"], 4)
    s.label(308, 770, "L·N·FG", COL["AC"], "middle", 11)
    s.wire([(440, 700), (440, 520)], COL["V48"], 4)
    s.label(448, 620, "+48 V 직결", COL["V48"], size=12)
    s.wire([(560, 700), (560, 520)], COL["GND"], 4)
    s.label(566, 580, "−V", COL["GND"], size=12)
    # CAN
    s.wire([(890, 700), (625, 700), (625, 520)], COL["CANH"], 3.5)
    s.wire([(890, 724), (652, 724), (652, 520)], COL["CANL"], 3.5)
    s.label(760, 692, "CAN_H", COL["CANH"], "middle", 12)
    s.label(760, 744, "CAN_L  (꼬임선, 1 Mbps)", COL["CANL"], "middle", 12)
    s.unk(640, 787, "120 Ω 종단 위치 미확인")
    # CAN HAT GND -> PSU -V
    s.wire([(890, 840), (610, 840)], COL["GND"], 3.5)
    s.dot(610, 840, COL["GND"])
    s.label(750, 832, "CAN HAT GND → PSU −V", COL["GND"], "middle", 12)
    # I2C to slip ring
    s.wire([(1090, 655), (1090, 422)], COL["I2C"], 5)
    s.label(1098, 520, "I²C-1 4선 (기둥 내부)", COL["I2C"], size=12)
    s.wire([(1090, 236), (1090, 190), (1220, 190)], COL["I2C"], 5)
    s.label(1100, 182, "Grove 4선", COL["I2C"], size=12)
    # IMU
    s.wire([(1220, 860), (1230, 860), (1230, 965), (1240, 965)], COL["I2C"], 5)
    # laptop USB-C power + data
    s.wire([(1545, 735), (1220, 735)], COL["V5"], 5)
    s.label(1385, 727, "USB-C 5 V + 데이터", COL["V5"], "middle", 12)
    s.unk(1250, 775, "노트북 USB 공급 전류 확인")
    # note
    s.text(340, 1050, "출처: 최종 하드웨어 구성표(11-29), 성환 확인(11-29: 센서 3.3 V, 노트북 USB 전원, HAT GND→PSU, 퓨즈·비상정지 없음), handoff_pi_motor_20261119.md, rev22 backend_hw.py", 11, 400, fill="#607d8b")
    s.save(os.path.join(OUT, "wiring_rev4.html"))


# ======================================================================= 2. 회로도 (핀·신호·전압)
def schematic():
    s = S(1800, 1180)
    s.title("Furuta 회전 역진자 — 최종 회로도 (rev4c, 핀·신호·전압 수준)",
            ("Pi 40핀 번호는 물리 핀 번호 · GPIO는 BCM 번호", "2026-11-29 · 주황 점선 = 미확인 항목"))

    # ---------------- Pi 5 header block
    PX, PY, PW, PH = 680, 120, 330, 600
    s.rect(PX, PY, PW, PH, fill="#f4f9f4", stroke="#2e7d32", sw=2)
    s.text(PX + PW / 2, PY + 26, "Raspberry Pi 5", 17, 700, "middle")
    s.text(PX + PW / 2, PY + 46, "40핀 헤더 (3.3 V 로직)", 12, 400, "middle", fill="#455a64")
    L = [  # (y, name, net, side)
        (PY + 90, "1  3V3", "V33"), (PY + 125, "3  GPIO2 SDA1", "SDA"), (PY + 160, "5  GPIO3 SCL1", "SCL"),
        (PY + 195, "6  GND", "GND"),
    ]
    for y, n, net in L: s.pin(PX, y, n, "l", COL[net])
    R = [
        (PY + 90, "MOSI GPIO10  19", "SPI"), (PY + 120, "MISO GPIO9  21", "SPI"), (PY + 150, "SCLK GPIO11  23", "SPI"),
        (PY + 180, "CE0 GPIO8  24", "SPI"), (PY + 210, "CE1 GPIO7  26", "SPI"), (PY + 240, "INT0 / INT1", "SPI"),
        (PY + 300, "3V3 · 5V · GND", "V5"),
    ]
    for y, n, net in R: s.pin(PX + PW, y, n, "r", COL[net])
    s.text(PX + PW / 2, PY + 330, "SPI0 → MCP2515 (HAT 적층)", 12, 500, "middle", fill="#00838f")
    s.text(PX + PW / 2, PY + 350, "INT 핀 번호는 HAT 설정 따름", 11, 400, "middle", fill="#6d4c41")
    s.unk(PX + 70, PY + 372, "INT GPIO 미확인")
    s.text(PX + PW / 2, PY + 420, "I²C-1 (/dev/i2c-1)", 13, 700, "middle", fill=COL["SDA"])
    s.text(PX + PW / 2, PY + 440, "GPIO2/3 보드 내장 1.8 kΩ 풀업(3.3 V)", 11, 400, "middle", fill="#455a64")
    s.text(PX + PW / 2, PY + 458, "버스 속도 설정값 미확인", 11, 400, "middle", fill="#6d4c41")
    s.text(PX + PW / 2, PY + 505, "USB-C 5 V 입력", 13, 700, "middle", fill=COL["V5"])
    s.pin(PX + PW / 2, PY + PH, "USB-C 5V", "b", COL["V5"])
    s.text(PX + PW / 2, PY + 525, "64비트 OS · can0 · smbus2/python-can", 11, 400, "middle", fill="#455a64")

    # ---------------- AS5600 + slip ring (left)
    AX, AY = 40, 150
    s.rect(AX, AY, 210, 230, fill="#f3f8fc", stroke="#37474f", sw=1.6)
    s.text(AX + 105, AY + 24, "AS5600 (Grove)", 15, 700, "middle")
    s.text(AX + 105, AY + 42, "회전부 · 진자 축 · I²C 0x36", 11, 700, "middle", fill="#b71c1c")
    s.text(AX + 105, AY + 58, "12 bit (0.088°) · 자석 Ø8", 11, 400, "middle", fill="#455a64")
    ap = [(AY + 90, "VCC", "V33"), (AY + 125, "SDA", "SDA"), (AY + 160, "SCL", "SCL"), (AY + 195, "GND", "GND")]
    for y, n, net in ap: s.pin(AX + 210, y, n, "r", COL[net])
    s.text(AX + 105, AY + 222, "OUT·DIR·GPO 미사용(미확인)", 10.5, 400, "middle", fill="#6d4c41")

    SX, SY = 340, 150
    s.rect(SX, SY, 200, 230, fill="#eef4f8", stroke="#37474f", sw=1.6)
    s.text(SX + 100, SY + 24, "슬립링", 15, 700, "middle")
    s.text(SX + 100, SY + 42, "모터 중공축 통과", 11, 400, "middle", fill="#455a64")
    s.add(f'<line x1="{SX+100}" y1="{SY+60}" x2="{SX+100}" y2="{SY+215}" stroke="#90a4ae" stroke-dasharray="4 3"/>')
    s.text(SX + 50, SY + 70, "회전자", 10.5, 400, "middle", fill="#607d8b")
    s.text(SX + 150, SY + 70, "고정자", 10.5, 400, "middle", fill="#607d8b")
    chs = [(AY + 90, "CH1", "V33"), (AY + 125, "CH2", "SDA"), (AY + 160, "CH3", "SCL"), (AY + 195, "CH4", "GND")]
    for y, n, net in chs:
        s.pin(SX, y, "", "l", COL[net]); s.pin(SX + 200, y, "", "r", COL[net])
        s.add(f'<ellipse cx="{SX+100}" cy="{y}" rx="12" ry="5" fill="none" stroke="#37474f"/>')
        s.text(SX + 60, y + 4, n, 11, 500, "middle", cls="mono")
    s.unk(SX + 30, SY + 252, "채널 순서·총 채널 수 미확인")

    # wires AS5600 -> slip -> Pi
    for (y, n, net) in ap:
        s.wire([(AX + 214, y), (SX - 4, y)], COL[net], 3)
    pi_y = {"V33": PY + 90, "SDA": PY + 125, "SCL": PY + 160, "GND": PY + 195}
    xs = {"V33": 600, "SDA": 620, "SCL": 640, "GND": 660}
    for (y, n, net) in chs:
        s.wire([(SX + 204, y), (xs[net], y), (xs[net], pi_y[net]), (PX - 4, pi_y[net])], COL[net], 3)
    s.label(270, AY + 82, "3.3 V", COL["V33"], "middle", 11)
    s.label(270, AY + 117, "SDA", COL["SDA"], "middle", 11)
    s.label(270, AY + 152, "SCL", COL["SCL"], "middle", 11)
    s.label(270, AY + 187, "GND", COL["GND"], "middle", 11)
    s.text(40, AY + 300, "AS5600 VCC = 3.3 V (Pi 핀 1)", 12, 700, fill="#2e7d32")

    # ---------------- IMU (left lower)
    IX, IY = 40, 520
    s.rect(IX, IY, 210, 220, fill="#fbf8f3", stroke="#37474f", sw=1.6)
    s.text(IX + 105, IY + 24, "기울기 센서 MPU6500", 15, 700, "middle")
    s.text(IX + 105, IY + 42, "받침(고정부) 설치 · I²C 0x68", 11, 700, "middle", fill="#b71c1c")
    ip = [(IY + 80, "VCC", "V33"), (IY + 110, "SDA", "SDA"), (IY + 140, "SCL", "SCL"), (IY + 170, "GND", "GND")]
    for y, n, net in ip: s.pin(IX + 210, y, n, "r", COL[net])
    s.text(IX + 105, IY + 200, "AD0=Low → 0x68 · INT 미사용", 10.5, 400, "middle", fill="#6d4c41")
    s.text(IX, IY + 250, "MPU6500 VCC = 3.3 V (Pi 핀 1)", 12, 700, fill="#2e7d32")
    # tap into bus lines (same I2C-1 bus)
    for (y, n, net) in ip:
        x = xs[net]
        s.wire([(IX + 214, y), (x, y), (x, pi_y[net])], COL[net], 3)
        s.dot(x, pi_y[net], COL[net])
    s.text(300, IY + 60, "같은 I²C-1 버스 (슬립링 미경유)", 12, 700, fill=COL["SDA"])

    # ---------------- CAN HAT
    HX, HY, HW, HH = 1050, 120, 330, 420
    s.rect(HX, HY, HW, HH, fill="#f3f1f8", stroke="#6a1b9a", sw=2)
    s.text(HX + HW / 2, HY + 26, "SEENGREAT RS485 Dual CAN HAT", 14, 700, "middle")
    s.text(HX + HW / 2, HY + 44, "Pi 40핀 헤더에 적층", 11, 400, "middle", fill="#455a64")
    s.rect(HX + 25, HY + 65, 140, 120, fill="#fff", stroke="#37474f", sw=1.4)
    s.text(HX + 95, HY + 88, "MCP2515 #0", 13, 700, "middle")
    s.text(HX + 95, HY + 106, "8 MHz 클럭", 11, 400, "middle", fill="#455a64")
    s.text(HX + 95, HY + 122, "SPI0 · can0", 11, 400, "middle", fill="#455a64")
    s.text(HX + 95, HY + 138, "1 Mbps Classical", 11, 400, "middle", fill="#455a64")
    s.rect(HX + 25, HY + 200, 140, 60, fill="#fff", stroke="#37474f", sw=1.4)
    s.text(HX + 95, HY + 224, "SN65HVD230DR", 13, 700, "middle")
    s.text(HX + 95, HY + 244, "CAN 트랜시버 · 3.3 V", 11, 400, "middle", fill="#455a64")
    s.wire([(HX + 95, HY + 185), (HX + 95, HY + 200)], COL["CANH"], 2.5)
    s.text(HX + 110, HY + 385, "can1·RS485(SP3485EN) 미사용", 11, 400, "middle", fill="#607d8b")
    # bus from Pi SPI pins to HAT
    for y, n, net in R[:6]:
        s.wire([(PX + PW + 4, y), (HX - 4, y if y < HY + 260 else y)], COL["SPI"], 2.5)
        s.pin(HX, y, "", "l", COL["SPI"])
    s.label(1005, PY + 75, "SPI0 + INT (헤더 적층)", COL["SPI"], "middle", 11)
    s.wire([(PX + PW + 4, PY + 300), (HX - 4, PY + 300)], COL["V5"], 2.5)
    s.pin(HX, PY + 300, "", "l", COL["V5"])
    s.text(HX + 12, PY + 304, "HAT 전원(헤더)", 10.5, 400, fill="#455a64")
    # CAN0 terminal
    tp = [(HY + 330, "CAN0_H", "CANH"), (HY + 360, "CAN0_L", "CANL"), (HY + 390, "GND", "GND")]
    for y, n, net in tp: s.pin(HX + HW, y, "", "r", COL[net])
    s.text(HX + HW - 60, HY + 312, "CAN0 단자", 11, 700, "middle", fill="#6a1b9a")
    s.wire([(HX + 165, HY + 225), (HX + 230, HY + 225), (HX + 230, HY + 330), (HX + HW - 4, HY + 330)], COL["CANH"], 2.5)
    s.wire([(HX + 165, HY + 245), (HX + 215, HY + 245), (HX + 215, HY + 360), (HX + HW - 4, HY + 360)], COL["CANL"], 2.5)
    # 120 ohm
    s.text(HX + 160, HY + 410, "120 Ω 종단 점퍼 상태 미확인", 11, 700, "middle", fill="#6d4c41")

    # ---------------- RMD-X6
    MX, MY, MW, MH = 1490, 120, 280, 420
    s.rect(MX, MY, MW, MH, fill="#fdf3f3", stroke="#b71c1c", sw=2)
    s.text(MX + MW / 2, MY + 26, "RMD-X6-P20-60-E", 16, 700, "middle")
    s.text(MX + MW / 2, MY + 46, "48 V · CAN 1 Mbps · 기둥 고정", 11, 700, "middle", fill="#b71c1c")
    lines = ["드라이버·FOC·17 bit 출력축 엔코더 내장", "감속비 19.612 · Kt ≈ 2.1 N·m/A", "요청 0x141 / 응답 0x241",
             "0x92 각도 · 0xA1 전류(0.01 A/LSB)", "0x80 Motor Off · 0xA2 속도", "SW 전류 상한 ±1.5 A (≈3.15 N·m)"]
    for i, l in enumerate(lines): s.text(MX + MW / 2, MY + 70 + i * 18, l, 11, 400, "middle", fill="#455a64")
    mp = [(HY + 330, "CAN_H", "CANH"), (HY + 360, "CAN_L", "CANL")]
    for y, n, net in mp: s.pin(MX, y, n, "l", COL[net])
    s.wire([(HX + HW + 4, HY + 330), (MX - 4, HY + 330)], COL["CANH"], 3)
    s.wire([(HX + HW + 4, HY + 360), (MX - 4, HY + 360)], COL["CANL"], 3)
    s.wire([(HX + HW + 4, HY + 390), (1440, HY + 390), (1440, 820 + 160)], COL["GND"], 3)
    s.dot(1440, 820 + 160, COL["GND"])
    s.label(1432, HY + 600, "CAN HAT GND → PSU −V", COL["GND"], "end", 11)
    s.label(1420, HY + 322, "CAN_H", COL["CANH"], "middle", 11)
    s.label(1420, HY + 352, "CAN_L", COL["CANL"], "middle", 11)
    pp = [(MY + MH, "V+ 48V", "V48", MX + 80), (MY + MH, "GND", "GND", MX + 200)]
    for y, n, net, x in pp: s.pin(x, y, n, "b", COL[net])
    s.unk(MX + 60, MY + 210, "브레이크 유무 미확인")
    s.unk(MX + 60, MY + 236, "커넥터 형번 미확인")

    # ---------------- Power chain (bottom)
    BY = 820
    s.rect(30, BY - 30, 1740, 340, fill="#fffaf5", stroke="#e0c9b0", sw=1.2, rx=10, dash="6 4")
    s.text(45, BY - 8, "전원부 (48 V 모터 전원 · AC 입력)", 14, 700, fill="#6d4c41")
    # outlet
    s.rect(60, BY + 40, 170, 120, fill="#fff", stroke="#37474f")
    s.text(145, BY + 64, "벽 콘센트", 14, 700, "middle")
    s.text(145, BY + 82, "AC 220 V 60 Hz", 11, 400, "middle", fill="#455a64")
    op = [(BY + 105, "L"), (BY + 125, "N"), (BY + 145, "FG")]
    for y, n in op: s.pin(230, y, n, "r", COL["AC"])
    # PSU
    s.rect(330, BY + 30, 260, 170, fill="#fff", stroke="#37474f")
    s.text(460, BY + 54, "MEAN WELL LRS-350-48", 14, 700, "middle")
    s.text(460, BY + 72, "48 V · 7.3 A · 350 W", 11, 700, "middle", fill="#b71c1c")
    s.text(460, BY + 88, "입력 전압 선택 스위치 → 230 V 위치 확인", 10.5, 400, "middle", fill="#b71c1c")
    for (y, n) in op:
        s.pin(330, y, n, "l", COL["AC"]); s.wire([(234, y), (326, y)], COL["AC"], 3)
    s.pin(590, BY + 110, "+V", "r", COL["V48"]); s.pin(590, BY + 160, "−V", "r", COL["GND"])
    s.wire([(594, BY + 110), (1570, BY + 110), (1570, MY + MH + 4)], COL["V48"], 3.5)
    s.label(1250, BY + 102, "+48 V 직결 → RMD V+", COL["V48"], "middle", 12)
    s.rect(700, BY + 22, 380, 62, fill="#fdecea", stroke="#c62828", sw=2.2)
    s.text(890, BY + 48, "⚠ 퓨즈·비상정지 없음 (48 V 직결)", 14, 700, "middle", fill="#b71c1c")
    s.text(890, BY + 72, "정지 수단: SW 인터록 · 0x80 Motor Off · AC 차단", 11, 400, "middle", fill="#5d4037")
    s.wire([(594, BY + 160), (1690, BY + 160), (1690, MY + MH + 4)], COL["GND"], 3.5)
    s.wire([(1440, BY - 40), (1440, BY + 160)], COL["GND"], 3)
    s.dot(1440, BY + 160, COL["GND"])
    s.label(1500, BY + 182, "−V → RMD GND", COL["GND"], "middle", 12)
    s.unk(1300, BY + 212, "전선 굵기(AWG)·커넥터 미확인")
    # Pi power
    s.rect(700, BY - 20 + 0, 0, 0)
    s.rect(PX - 10, 742, PW + 20, 44, fill="#fff3e0", stroke=COL["V5"], sw=2)
    s.text(PX + PW / 2, 769, "학생용 노트북 USB → USB-C (5 V 전원 + 데이터)", 12, 700, "middle", fill="#e65100")
    s.wire([(PX + PW / 2, PY + PH + 4), (PX + PW / 2, 742)], COL["V5"], 3)

    # ---------------- voltage table (bottom right)
    TX, TY = 300, 1066
    rows = [("DC 48 V", "PSU → RMD (직결)", "모터 전원 · 퓨즈/비상정지 없음"),
            ("5 V", "노트북 USB → Pi USB-C", "Pi·HAT 전원 + 데이터"),
            ("3.3 V", "Pi 핀 1 → AS5600, MPU6500", "센서 전원·I²C 로직"),
            ("CAN 차동", "HAT CAN0 ↔ RMD", "1 Mbps, 열성 ≈2.5 V/우성 차 ≈2 V")]
    s.text(TX, TY, "전압·신호 수준", 13, 700, fill="#455a64")
    for i, (a, b, c) in enumerate(rows):
        x = TX + 120 + i * 330
        s.text(x, TY, a, 12, 700, fill="#263238"); s.text(x, TY + 18, b, 11, 400, fill="#455a64"); s.text(x, TY + 34, c, 11, 400, fill="#455a64")
    s.text(30, 1165, "출처: 최종 하드웨어 구성표(11-29), handoff_pi_motor_20261119.md, rev22 hw_campaign/backend_hw.py(I²C 1·0x36·0x68, can0).  "
           "Pi 헤더 핀 번호·SPI0 핀은 Raspberry Pi 표준 배치. 주황 표시는 실물 확인 필요.", 11, 400, fill="#607d8b")
    s.save(os.path.join(OUT, "schematic_rev4.html"))


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    wiring(); schematic()
    print("ok")
