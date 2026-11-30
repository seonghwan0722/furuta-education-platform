# python3 svg2pptx.py <out.pptx> <sheet1.html> [<sheet2.html> ...]
# rev4c 배선도·회로도 SVG(HTML 안)를 PowerPoint 기본 도형(사각형·선·원·텍스트상자)으로 변환.
# 1 SVG px = 0.75 pt (브라우저와 같은 크기). 모든 요소가 개별 도형이라 PPT에서 바로 수정 가능.
import re, sys
from lxml import etree
from pptx import Presentation
from pptx.util import Pt, Emu
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE, MSO_CONNECTOR
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR, MSO_AUTO_SIZE
from pptx.enum.dml import MSO_LINE_DASH_STYLE
from pptx.oxml.ns import qn

PX = 9525            # EMU per px (0.75 pt)
KFONT = '맑은 고딕'
MFONT = 'Consolas'
ASC = 1.06           # Malgun Gothic 기준 baseline 위 높이 / 글자 크기
SVGNS = '{http://www.w3.org/2000/svg}'


def E(v):
    return Emu(int(round(float(v) * PX)))


def rgb(c):
    c = c.strip().lstrip('#')
    if len(c) == 3:
        c = ''.join(ch * 2 for ch in c)
    return RGBColor.from_string(c.upper())


def dash_style(da):
    if not da:
        return None
    a = [float(x) for x in re.split(r'[ ,]+', da.strip()) if x]
    if a[0] <= 4.5:
        return MSO_LINE_DASH_STYLE.SQUARE_DOT
    return MSO_LINE_DASH_STYLE.DASH


def set_line(shape, el, default_w=1.0):
    st = el.get('stroke')
    ln = shape.line
    if not st or st == 'none':
        ln.fill.background()
        return
    ln.color.rgb = rgb(st)
    ln.width = Pt(float(el.get('stroke-width', default_w)) * 0.75)
    d = dash_style(el.get('stroke-dasharray'))
    if d:
        ln.dash_style = d
    if el.get('stroke-linecap') == 'round':
        ln._get_or_add_ln().set('cap', 'rnd')
    if el.get('stroke-linejoin') == 'round':
        l = ln._get_or_add_ln()
        if l.find(qn('a:round')) is None:
            etree.SubElement(l, qn('a:round'))


def set_fill(shape, el):
    f = el.get('fill', '#000')
    if f == 'none':
        shape.fill.background()
        return
    shape.fill.solid()
    shape.fill.fore_color.rgb = rgb(f)
    op = el.get('opacity') or el.get('fill-opacity')
    if op:
        srgb = shape.fill._xPr.find('.//' + qn('a:srgbClr'))
        a = etree.SubElement(srgb, qn('a:alpha'))
        a.set('val', str(int(float(op) * 100000)))


def no_shadow(shape):
    # 테마 기본 효과(그림자) 제거
    sp = shape._element
    style = sp.find(qn('p:style'))
    if style is not None:
        sp.remove(style)


def add_rect(slide, el):
    x, y, w, h = (float(el.get(k)) for k in ('x', 'y', 'width', 'height'))
    if w <= 0 or h <= 0:
        return None
    rx = float(el.get('rx', 0))
    kind = MSO_SHAPE.ROUNDED_RECTANGLE if rx > 0 else MSO_SHAPE.RECTANGLE
    s = slide.shapes.add_shape(kind, E(x), E(y), E(w), E(h))
    no_shadow(s)
    if rx > 0:
        s.adjustments[0] = min(0.5, rx / min(w, h))
    set_fill(s, el)
    set_line(s, el, 1.0)
    if el.get('stroke') in (None, 'none'):
        s.line.fill.background()
    return s


def add_segments(slide, pts, el):
    if len(pts) == 2:
        (x1, y1), (x2, y2) = pts
        s = slide.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, E(x1), E(y1), E(x2), E(y2))
        set_line(s, el, 1.0)
        return s
    fb = slide.shapes.build_freeform(E(pts[0][0]), E(pts[0][1]), scale=1.0)
    fb.add_line_segments([(E(x), E(y)) for x, y in pts[1:]], close=False)
    s = fb.convert_to_shape()
    no_shadow(s)
    s.fill.background()
    set_line(s, el, 1.0)
    return s


def path_subpaths(d):
    toks = re.findall(r'[MLHVZmlhvz]|-?[\d.]+', d)
    subs, cur, x, y, i, cmd = [], None, 0, 0, 0, None
    while i < len(toks):
        t = toks[i]
        if t.isalpha():
            cmd = t; i += 1
            if cmd in 'Zz' and cur:
                cur.append(cur[0])
            continue
        if cmd == 'M':
            x, y = float(toks[i]), float(toks[i + 1]); i += 2
            cur = [(x, y)]; subs.append(cur); cmd = 'L'
        elif cmd == 'L':
            x, y = float(toks[i]), float(toks[i + 1]); i += 2; cur.append((x, y))
        elif cmd == 'H':
            x = float(toks[i]); i += 1; cur.append((x, y))
        elif cmd == 'V':
            y = float(toks[i]); i += 1; cur.append((x, y))
        else:
            raise ValueError('unsupported path cmd ' + cmd)
    return [s for s in subs if len(s) >= 2]


def text_width(txt, size):
    w = 0
    for ch in txt:
        o = ord(ch)
        if 0xAC00 <= o <= 0xD7A3 or 0x3130 <= o <= 0x318F or 0x2E80 <= o <= 0x9FFF:
            w += 1.0
        elif ch in ' ·':
            w += 0.32
        else:
            w += 0.6
    return w * size


def add_text(slide, el):
    txt = ''.join(el.itertext())
    if not txt.strip():
        return
    x, y = float(el.get('x')), float(el.get('y'))
    size = float(el.get('font-size', 12))
    anchor = el.get('text-anchor', 'start')
    w = text_width(txt, size) * 1.15 + 20
    h = size * 1.5
    if anchor == 'middle':
        left, align = x - w / 2, PP_ALIGN.CENTER
    elif anchor == 'end':
        left, align = x - w, PP_ALIGN.RIGHT
    else:
        left, align = x, PP_ALIGN.LEFT
    top = y - size * ASC
    tb = slide.shapes.add_textbox(E(left), E(top), E(w), E(h))
    tf = tb.text_frame
    tf.word_wrap = False
    tf.auto_size = MSO_AUTO_SIZE.NONE
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    tf.vertical_anchor = MSO_ANCHOR.TOP
    p = tf.paragraphs[0]
    p.alignment = align
    p.line_spacing = 1.0
    r = p.add_run()
    r.text = txt
    f = r.font
    f.size = Pt(size * 0.75)
    f.bold = int(el.get('font-weight', 400)) >= 600
    f.color.rgb = rgb(el.get('fill', '#000'))
    mono = 'mono' in (el.get('class') or '')
    fam = MFONT if mono else KFONT
    f.name = fam
    rPr = r._r.get_or_add_rPr()
    for tag in ('a:ea', 'a:cs'):
        e = rPr.find(qn(tag))
        if e is None:
            e = etree.SubElement(rPr, qn(tag))
        e.set('typeface', KFONT)
    tb.name = 'T: ' + txt[:30]


def convert(slide, svg):
    counts = {}
    for el in svg.iter():
        if not isinstance(el.tag, str):
            continue
        tag = el.tag.replace(SVGNS, '')
        counts[tag] = counts.get(tag, 0) + 1
        if tag == 'rect':
            add_rect(slide, el)
        elif tag == 'polyline':
            nums = [float(v) for v in re.split(r'[ ,]+', el.get('points').strip()) if v]
            add_segments(slide, list(zip(nums[0::2], nums[1::2])), el)
        elif tag == 'line':
            add_segments(slide, [(float(el.get('x1')), float(el.get('y1'))),
                                 (float(el.get('x2')), float(el.get('y2')))], el)
        elif tag == 'path':
            for sub in path_subpaths(el.get('d')):
                add_segments(slide, sub, el)
        elif tag in ('circle', 'ellipse'):
            cx, cy = float(el.get('cx')), float(el.get('cy'))
            rx = float(el.get('r') or el.get('rx')); ry = float(el.get('r') or el.get('ry'))
            s = slide.shapes.add_shape(MSO_SHAPE.OVAL, E(cx - rx), E(cy - ry), E(2 * rx), E(2 * ry))
            no_shadow(s)
            set_fill(s, el)
            set_line(s, el, 1.0)
        elif tag == 'text':
            add_text(slide, el)
        elif tag in ('svg', 'tspan', 'title', 'desc', 'g'):
            pass
        else:
            print('skip', tag)
    return counts


def main():
    out, sheets = sys.argv[1], sys.argv[2:]
    svgs = []
    for f in sheets:
        s = open(f, encoding='utf-8').read()
        m = re.search(r'<svg.*?</svg>', s, re.S)
        svgs.append(etree.fromstring(m.group(0).encode('utf-8')))
    W = max(float(s.get('width')) for s in svgs)
    H = max(float(s.get('height')) for s in svgs)
    prs = Presentation()
    prs.slide_width, prs.slide_height = E(W), E(H)
    blank = prs.slide_layouts[6]
    for svg in svgs:
        sl = prs.slides.add_slide(blank)
        bg = sl.background.fill
        bg.solid(); bg.fore_color.rgb = RGBColor(255, 255, 255)
        print(convert(sl, svg))
        dy = E((H - float(svg.get('height'))) / 2)
        if dy:
            for shp in sl.shapes:
                shp.top = shp.top + dy
    prs.save(out)


if __name__ == '__main__':
    main()
