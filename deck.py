#!/usr/bin/env python3
"""python3 deck.py  ->  iron-rain-deck.pptx : the slide deck, a snapshot of the default mission.

Numbers come from the model itself (sim-core.js, run through node, one process);
screenshots of the app are read from deck-shots/. The Slides view in index.html shows the same deck live.
Needs python-pptx and Pillow. Look follows the app: charcoal drafting grid, gold for emphasis, square hairline panels.
Fonts: Barlow (labels, body, small numbers) and Barlow Light (titles, numbers 18 pt and up), free from Google Fonts;
viewers without them installed get a substitute sans.
"""
import io
import json
import math
import os
import re
import subprocess

from PIL import Image, ImageDraw
from pptx import Presentation
from pptx.chart.data import CategoryChartData, XyChartData
from pptx.dml.color import RGBColor
from pptx.enum.chart import XL_CHART_TYPE, XL_LABEL_POSITION, XL_LEGEND_POSITION, XL_MARKER_STYLE
from pptx.enum.dml import MSO_LINE_DASH_STYLE
from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.util import Emu, Inches, Pt
from lxml import etree

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, 'iron-rain-deck.pptx')
HEAD, BODY, MONO = 'Barlow', 'Barlow', 'Barlow'   # HEAD: spaced-capital labels; MONO: figures
TITLE, NUM = 'Barlow Light', 'Barlow Light'       # slide titles; figures set at 18 pt and up
BG, INK, INK2, MUTE, DIM = '1B1B1C', 'EBEBEB', 'A6A6A6', '8A8A8A', '6F6F6F'
GREEN, AMBER, RED, MARS, FE, ICE = '7FD49B', 'F2B233', 'FF8A80', 'EE7B6B', 'F08A4B', 'EBEBEB'
W, H, M = 13.333, 7.5, 0.6

# ---------- numbers from the model ----------
NODE = r"""
const S = require('./sim-core.js');
const P = Object.assign({}, S.DEFAULTS), env = S.buildEnvironment(P), run = S.simulate(P, env, P.seed, true);
const n = run.nDays, I = run.ion, NS = S.SPECIES.length, FE = S.SPECIES.findIndex((x) => x.name === 'Fe'), m = env.mission;
const mc = S.monteCarlo(P, env, 2000, 1000);
const smp = S.lateSamples(P, env, 800, 5000), a = S.lateSummary(P, smp, 'gyEq'), b = S.lateSummary(P, smp, 'gy');
const sumE = (lo, hi) => { let v = 0; for (let s = lo; s <= hi; s++) v += I.gcr.E[s][n] + I.sep.E[s][n]; return v; };
let flu = 0; for (let s = 0; s < NS; s++) flu += I.gcr.flu[s][n] + I.sep.flu[s][n];
const feHit = I.gcr.hit[FE][n] + I.sep.hit[FE][n];
let hze = 0; for (let s = 2; s < NS; s++) hze += I.gcr.hit[s][n] + I.sep.hit[s][n];
const e = run.rec.E, t1 = m.tofOut, t2 = Math.min(n, m.tofOut + m.stay);
const sweep = [0, 10, 100, 200, 300].map((h) => {
  const q = Object.assign({}, P, { habThickness: h }), en = S.buildEnvironment(q), r = S.simulate(q, en, q.seed, true);
  return { h, surface: r.rec.E[t2] - r.rec.E[t1], mission: r.effMSv };
});
console.log(JSON.stringify({
  E: run.effMSv, rate: run.meanDoseRateGyPerS, nDays: n, dep: P.departure, ret: S.isoFromDay(m.d0 + n),
  tof: [m.tofOut, m.stay, m.tofBack], phase: [e[t1], e[t2] - e[t1], e[n] - e[t2]],
  mcRuns: mc.runs, crew: run.crew.length, pDeath: mc.pDeathPerCrew,
  organs: run.organs.map((o, i) => ({ key: o.key, label: o.label, fail: o.failFrac, onset: o.peakInjury / S.ORGANS[i].onset })),
  feHitFrac: 1 - Math.exp(-feHit), hzeHitFrac: 1 - Math.exp(-hze), feN: (I.gcr.flu[FE][n] + I.sep.flu[FE][n]) * S.BODY_AREA,
  feShare: (I.gcr.flu[FE][n] + I.sep.flu[FE][n]) / flu, waitYears: n / feHit / 365.25,
  mix: [['Secondary radiation', sumE(NS, NS)], ['Hydrogen', sumE(0, 0)], ['Helium', sumE(1, 1)], ['Lithium → fluorine', sumE(2, 8)],
        ['Neon → sulfur', sumE(9, 15)], ['Chlorine → manganese', sumE(16, 24)], ['Iron, cobalt, nickel', sumE(25, 27)]],
  heavy: sumE(2, 27), iron: sumE(25, 27),
  late: { runs: a.runs, c: a.reidCancer.mean, cLo: a.reidCancer.lo, cHi: a.reidCancer.hi, circ: a.reidCirc.mean, circGy: b.reidCirc.mean,
          total: a.reidTotal.mean, ihd: a.rrIhd[0], stroke: a.rrStroke[0], yll: a.yll.mean, months: a.monthsLost, lot: a.lottery,
          pCat: a.pCataract, lens: a.lens.p50, heart: a.heart.p50, brain: a.brainGyEq.p50, C13: S.LATE.cucinotta2013,
          yllC: S.LATE.yllCancer, yllCirc: S.LATE.yllCirc, left: S.LATE.lifeLeft45 },
  sweep,
}));
"""
N = json.loads(subprocess.run(['node', '-e', NODE], cwd=HERE, check=True, capture_output=True, text=True).stdout)
L = N['late']


def f0(v):
    return f'{v:,.0f}'


def pc(v, d=1):
    return f'{100 * v:.{d}f}%'


SW = {r['h']: r for r in N['sweep']}
ORG = {o['key']: o for o in N['organs']}
WORST = max(N['organs'], key=lambda o: o['fail'])
# ---------- drawing helpers ----------
prs = Presentation()
prs.slide_width, prs.slide_height = Inches(W), Inches(H)
BLANK = prs.slide_layouts[6]


def rgb(h):
    return RGBColor.from_string(h)


def background_image():
    """Charcoal drafting sheet, as in the app: a faint 24-column grid with a small cross at every fourth line."""
    w, h, c = 1920, 1080, 80
    img = Image.new('RGB', (w, h), (27, 27, 28))
    d = ImageDraw.Draw(img)
    for x in range(0, w, c):
        d.line((x, 0, x, h), fill=(34, 34, 35))
    for y in range(0, h, c):
        d.line((0, y, w, y), fill=(34, 34, 35))
    for x in range(0, w + 1, 4 * c):
        for y in range(0, h + 1, 4 * c):
            d.line((x - 10, y, x + 10, y), fill=(77, 77, 78)); d.line((x, y - 10, x, y + 10), fill=(77, 77, 78))
    buf = io.BytesIO()
    img.save(buf, 'PNG', optimize=True)
    buf.seek(0)
    return buf


BG_IMG = background_image().getvalue()


def shot(name, box, width=1500):
    im = Image.open(os.path.join(HERE, 'deck-shots', name + '.jpg')).convert('RGB').crop(box)
    if im.width > width:
        im = im.resize((width, round(im.height * width / im.width)), Image.LANCZOS)
    buf = io.BytesIO()
    im.save(buf, 'JPEG', quality=80, optimize=True)
    buf.seek(0)
    return buf, im.width / im.height


def alpha(shape_fill_parent, val):
    """Add <a:alpha> to the first srgbClr under an element (python-pptx has no transparency API)."""
    clr = shape_fill_parent.find('.//' + qn('a:srgbClr'))
    if clr is not None:
        a = etree.SubElement(clr, qn('a:alpha'))
        a.set('val', str(int(val * 100000)))


def panel(slide, x, y, w, h, fill='1B1B1C', fa=0.6, line='FFFFFF', la=0.2):
    s = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h))
    s.fill.solid(); s.fill.fore_color.rgb = rgb(fill)
    alpha(s._element.spPr.find(qn('a:solidFill')), fa)
    if line:
        s.line.color.rgb = rgb(line); s.line.width = Pt(0.75)
        alpha(s._element.spPr.find(qn('a:ln')), la)
    else:
        s.line.fill.background()
    s.shadow.inherit = False
    s.text_frame.text = ''
    return s


def rect(slide, x, y, w, h, color, a=1.0, shape=MSO_SHAPE.RECTANGLE):
    s = slide.shapes.add_shape(shape, Inches(x), Inches(y), Inches(w), Inches(h))
    s.fill.solid(); s.fill.fore_color.rgb = rgb(color)
    if a < 1:
        alpha(s._element.spPr.find(qn('a:solidFill')), a)
    s.line.fill.background()
    s.shadow.inherit = False
    return s


def dot(slide, cx, cy, d, color, a=1.0):
    return rect(slide, cx - d / 2, cy - d / 2, d, d, color, a, MSO_SHAPE.OVAL)


def text(slide, x, y, w, h, content, size=14, font=BODY, color=INK, align='l', anchor='t', spc=0, line=None, after=0, bold=False):
    """content: str, or list of paragraphs; a paragraph is a str or a list of (text, {overrides}) runs."""
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    tf.vertical_anchor = {'t': MSO_ANCHOR.TOP, 'm': MSO_ANCHOR.MIDDLE, 'b': MSO_ANCHOR.BOTTOM}[anchor]
    paras = content if isinstance(content, list) else [content]
    for i, para in enumerate(paras):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = {'l': PP_ALIGN.LEFT, 'c': PP_ALIGN.CENTER, 'r': PP_ALIGN.RIGHT}[align]
        if line:
            p.line_spacing = line
        if after:
            p.space_after = Pt(after)
        runs = [(para, {})] if isinstance(para, str) else para
        for t, o in runs:
            r = p.add_run()
            r.text = t
            fz = r.font
            fz.size = Pt(o.get('size', size)); fz.name = o.get('font', font); fz.bold = o.get('bold', bold)
            if fz.name == MONO and o.get('size', size) >= 18:
                fz.name = NUM   # large figures are set light, as in the app
            fz.color.rgb = rgb(o.get('color', color))
            # pitch/family hint so a viewer without the font substitutes a sans, not a serif
            r._r.get_or_add_rPr().find(qn('a:latin')).set('pitchFamily', '34')
            if o.get('sup'):
                r._r.get_or_add_rPr().set('baseline', '30000')
            sp = o.get('spc', spc)
            if sp:
                r._r.get_or_add_rPr().set('spc', str(int(sp * 100)))
    return tb


def picture(slide, buf, x, y, w, h, alt):
    pic = slide.shapes.add_picture(buf, Inches(x), Inches(y), Inches(w), Inches(h))
    pic._element.nvPicPr.cNvPr.set('descr', alt)
    pic.line.color.rgb = rgb('FFFFFF'); pic.line.width = Pt(0.75)
    alpha(pic._element.spPr.find(qn('a:ln')), 0.2)
    return pic


class Fig:
    """Small line drawing on a 260 x 76 unit field, the same units and path strings as the Limits cards in index.html."""

    def __init__(self, slide, x, y, w):
        self.s, self.x, self.y, self.k = slide, x, y, w / 260

    def path(self, d, color=None, w=1.2, dash=None, fill=None, fa=1.0):
        """d: SVG path data, absolute M L H V C Z only; curves are sampled into short segments."""
        subs, cur = [], (0.0, 0.0)
        for cmd, args in re.findall(r'([MLHVCZ])([^MLHVCZ]*)', d):
            v = [float(n) for n in re.findall(r'-?[\d.]+', args)]
            if cmd == 'Z':
                subs[-1][1] = True
            elif cmd == 'H':
                cur = (v[0], cur[1]); subs[-1][0].append(cur)
            elif cmd == 'V':
                cur = (cur[0], v[0]); subs[-1][0].append(cur)
            elif cmd == 'C':
                for i in range(0, len(v), 6):
                    p = [cur] + [(v[i + j], v[i + j + 1]) for j in (0, 2, 4)]
                    for n in range(1, 13):
                        t = n / 12; b = ((1 - t) ** 3, 3 * t * (1 - t) ** 2, 3 * t * t * (1 - t), t ** 3)
                        subs[-1][0].append(tuple(sum(bi * q[a] for bi, q in zip(b, p)) for a in (0, 1)))
                    cur = p[3]
            else:
                for i in range(0, len(v), 2):
                    cur = (v[i], v[i + 1])
                    if cmd == 'M' and i == 0:
                        subs.append([[cur], False])
                    else:
                        subs[-1][0].append(cur)
        emu = [([(Inches(self.x + a * self.k), Inches(self.y + b * self.k)) for a, b in pts], closed) for pts, closed in subs]
        fb = None
        for pts, closed in emu:
            if fb is None:
                fb = self.s.shapes.build_freeform(*pts[0], scale=1.0)
            else:
                fb.move_to(*pts[0])
            fb.add_line_segments(pts[1:], close=closed)
        return self._style(fb.convert_to_shape(), color, w, dash, fill, fa)

    def _style(self, sh, color, w, dash, fill, fa):
        if fill:
            sh.fill.solid(); sh.fill.fore_color.rgb = rgb(fill)
            if fa < 1:
                alpha(sh._element.spPr.find(qn('a:solidFill')), fa)
        else:
            sh.fill.background()
        if color:
            sh.line.color.rgb = rgb(color); sh.line.width = Pt(w * self.k * 72)
            if dash:
                sh.line.dash_style = dash
        else:
            sh.line.fill.background()
        sh.shadow.inherit = False
        return sh

    def shape(self, x, y, w, h, color=None, lw=1.2, dash=None, fill=None, fa=1.0, kind=MSO_SHAPE.RECTANGLE):
        sh = self.s.shapes.add_shape(kind, *(Inches(v) for v in (self.x + x * self.k, self.y + y * self.k, w * self.k, h * self.k)))
        return self._style(sh, color, lw, dash, fill, fa)

    def oval(self, cx, cy, rx, ry, **kw):
        return self.shape(cx - rx, cy - ry, 2 * rx, 2 * ry, kind=MSO_SHAPE.OVAL, **kw)

    def arrow(self, x1, y1, x2, y2, color):
        t = math.atan2(y2 - y1, x2 - x1)
        a, b = ((x2 - 5 * math.cos(t + d), y2 - 5 * math.sin(t + d)) for d in (0.5, -0.5))
        self.path(f'M{x1} {y1}L{x2} {y2}M{a[0]:.2f} {a[1]:.2f}L{x2} {y2}L{b[0]:.2f} {b[1]:.2f}', color)

    def label(self, x, y, t, color=INK2, align='c', size=10):
        """x, y: anchor and baseline, like SVG text."""
        w, h = 1.6, size / 72 * 1.2
        left = self.x + x * self.k - {'l': 0, 'c': w / 2, 'r': w}[align]
        text(self.s, left, self.y + y * self.k - h * 0.82, w, h, t, size=size, color=color, align=align)


TOTAL = 15
AUTHORS = 'Sandra Vermeulen, Zach Perry'
_n = [0]


def new_slide(eyebrow, title, notes, title_size=26):
    _n[0] += 1
    s = prs.slides.add_slide(BLANK)
    s.shapes.add_picture(io.BytesIO(BG_IMG), 0, 0, prs.slide_width, prs.slide_height)._element.nvPicPr.cNvPr.set('descr', '')
    if eyebrow:
        text(s, M, 0.5, 9, 0.25, eyebrow.upper(), size=9.5, font=HEAD, color=INK2, spc=2.2)
    if title:
        text(s, M, 0.82, W - 2 * M, 0.75, title, size=round(title_size * 1.08), font=TITLE, color=INK)
    text(s, W - M - 4, H - 0.42, 4, 0.2, f'IRON RAIN  ·  {_n[0]:02d} / {TOTAL}', size=8, font=HEAD, color=MUTE, align='r', spc=2)
    s.notes_slide.notes_text_frame.text = notes
    return s


def style_chart(ch, size=11):
    ch.has_title = False
    ch.font.size = Pt(size); ch.font.name = BODY; ch.font.color.rgb = rgb(INK2)
    cs = ch._chartSpace
    for parent in (cs, cs.find(qn('c:chart')).find(qn('c:plotArea'))):
        sp = parent.find(qn('c:spPr'))
        if sp is None:
            sp = etree.SubElement(parent, qn('c:spPr'))
            if parent is cs:  # c:spPr must come before c:txPr in chartSpace
                tx = cs.find(qn('c:txPr'))
                if tx is not None:
                    tx.addprevious(sp)
        for c in list(sp):
            sp.remove(c)
        etree.SubElement(sp, qn('a:noFill'))
        ln = etree.SubElement(sp, qn('a:ln')); etree.SubElement(ln, qn('a:noFill'))


def quiet_axes(ch, grid=True, val_visible=True):
    va, ca = ch.value_axis, ch.category_axis
    va.has_major_gridlines = grid
    if grid:
        va.major_gridlines.format.line.color.rgb = rgb('323233'); va.major_gridlines.format.line.width = Pt(0.5)
    va.format.line.fill.background()
    va.visible = val_visible
    va.tick_labels.font.color.rgb = rgb(MUTE); va.tick_labels.font.size = Pt(10); va.tick_labels.font.name = MONO
    ca.format.line.color.rgb = rgb('494949')
    ca.tick_labels.font.color.rgb = rgb(INK2); ca.tick_labels.font.size = Pt(11)
    ca.has_major_gridlines = False


def stat(s, x, y, w, big, label, color=INK, big_size=34, label_size=12, font=MONO, label_h=0.7):
    text(s, x, y, w, big_size / 72 * 1.25, big, size=big_size, font=font, color=color)
    text(s, x, y + big_size / 72 * 1.3, w, label_h, label, size=label_size, color=MUTE, line=1.1)


# ---------- 1 · title ----------
s = new_slide(None, None, 'Iron Rain is a rerunnable simulation of a crewed round trip to Mars through galactic cosmic rays and solar storms. '
              'The question is simple: does the crew die, lose an organ, or get cancer? This deck walks through the model and the answer '
              f'for the default mission: {f0(N["E"])} mSv, no acute deaths, no organ failure, and a cancer risk that is small but not zero.')
text(s, M, 0.95, 6.1, 0.3, 'RADIATION MISSION SIMULATOR', size=9.5, font=HEAD, color=INK2, spc=2.2)
text(s, M, 1.45, 6.2, 1.1, 'IRON RAIN', size=48, font=TITLE, color=INK, spc=7.5)
text(s, M, 2.75, 5.6, 1.3, 'Can a crew fly to Mars and back through the galaxy’s cosmic rays, and come home healthy?',
     size=19, color=INK2, line=1.15)
for i, (b, l, c) in enumerate([(f'{f0(N["E"])} mSv', 'effective dose,\n960-day mission', INK),
                                ('0', f'acute deaths in\n{N["mcRuns"] * N["crew"]:,} simulated crew', GREEN),
                                (f'+{pc(L["c"])}', 'lifetime risk of\nfatal cancer', AMBER)]):
    x = M + i * 1.95
    panel(s, x, 4.45, 1.8, 1.45)
    text(s, x + 0.18, 4.62, 1.5, 0.45, b, size=20, font=MONO, color=c)
    text(s, x + 0.18, 5.12, 1.5, 0.7, l, size=10.5, color=MUTE, line=1.1)
text(s, M, 3.98, 6, 0.3, AUTHORS, size=12, color=INK2)
text(s, M, 6.45, 6, 0.3, f'Default mission · launch {N["dep"]} · snapshot of the model on this date', size=10, color=DIM)
buf, ar = shot('flight', (0, 0, 1600, 1000), 1600)
picture(s, buf, 6.75, 1.45, 6.0, 6.0 / ar, 'Iron Rain Flight view: the inner solar system with the flight path, Earth, Mars and the cosmic-ray rain, with dose and organ panels below.')
text(s, 6.75, 1.45 + 6.0 / ar + 0.12, 6, 0.25, 'Flight view, day 95 of 960: outbound cruise', size=10, color=DIM)

# ---------- 2 · the question ----------
s = new_slide('01 · The question', 'Three ways radiation can end a mission',
              'Radiation can end a mission three ways: acute radiation sickness from a big solar storm, failure of an organ, or cancer years later. '
              'The fourth card is the hypothesis that started the project: iron nuclei are so rare and so fast that they might spare tissue, '
              'the way FLASH radiotherapy seems to. Each of these gets its own answer later in the deck.')
cards = [('01', 'Acute death', 'A solar storm delivers a lethal bone-marrow dose within days.', RED),
         ('02', 'Organ failure', 'Heart, liver, kidneys, marrow, skin, brain or eye lens pushed past its failure dose.', AMBER),
         ('03', 'Cancer', 'DNA damage that turns into a fatal cancer 10 to 30 years after landing.', AMBER),
         ('04', 'The FLASH idea', 'Iron nuclei are rare and fast. Does that spare tissue, like FLASH radiotherapy?', ICE)]
cw = (W - 2 * M - 3 * 0.3) / 4
for i, (no, t, b, c) in enumerate(cards):
    x = M + i * (cw + 0.3)
    panel(s, x, 2.0, cw, 3.0)
    text(s, x + 0.3, 2.3, 1, 0.3, no, size=11, font=MONO, color=MUTE)
    dot(s, x + 0.36, 3.12, 0.13, c)
    text(s, x + 0.58, 2.95, cw - 0.8, 0.4, t, size=17, color=INK, bold=True)
    text(s, x + 0.3, 3.65, cw - 0.6, 1.7, b, size=14, color=INK2, line=1.2)
text(s, M, 5.55, W - 2 * M, 0.6, [[('The hypothesis  ', {'font': HEAD, 'size': 10, 'color': MUTE, 'spc': 2}),
                                  ('iron from supernovae is too sparse to fail an organ or cause cancer.', {'size': 16, 'color': INK})]])

# ---------- 3 · the radiation ----------
s = new_slide('02 · The radiation', 'Every nucleus from hydrogen to nickel',
              'Cosmic rays are mostly protons and helium, but every element up to nickel is there, and the model carries all 28 one by one '
              'with Mewaldt’s measured abundances. Iron is the one that matters for the hypothesis: rare, but each track ionises 676 times more '
              'densely than a proton. Solar storms add protons and 20 heavier ions at the average composition of large events.')
buf, ar = shot('ions', (25, 305, 885, 840))
pw = 7.2
picture(s, buf, M, 1.95, pw, pw / ar, 'Particles view: a periodic table from hydrogen to nickel coloured by biological dose, with iron selected, and a bar showing which particles deliver the dose.')
text(s, M, 1.95 + pw / ar + 0.12, pw, 0.25, 'Particles view: periodic table, biological dose per element', size=10, color=DIM)
rows = [('28', 'elements carried one by one, with measured abundances (Mewaldt 1988)', INK),
        (f'1 in {round(1 / N["feShare"] / 1000):,}K', 'particles reaching the body is iron, forged in supernovae', FE),
        ('676×', 'denser ionisation than a proton at the same speed (26²)', FE),
        ('+20 ions', 'protons plus helium to nickel in solar storms (JPL statistics)', INK)]
for i, (b, l, c) in enumerate(rows):
    y = 1.95 + i * 1.12
    text(s, 8.3, y, 4.4, 0.5, b, size=26, font=MONO, color=c)
    text(s, 8.3, y + 0.5, 4.4, 0.55, l, size=12, color=MUTE, line=1.1)

# ---------- 4 · the model ----------
s = new_slide('03 · The model', 'Physics first, fitted once, checked on Mars',
              'The model starts from the interstellar spectrum of each element, bends it with the solar cycle, and marches it through hull, '
              'Martian air, regolith and tissue with Bethe stopping and nuclear fragmentation. Only the secondary radiation, the neutrons and pions, '
              'is fitted, with two constants, to Curiosity’s cruise dose. The strongest test is the Mars surface: nothing was tuned to it, and the '
              'model lands within 10% of what Curiosity measured (the measurement itself is plus or minus 19%).')
steps = [('Source', '28 spectra, solar modulation'), ('Transport', 'Bethe stopping, nuclear break-up'),
         ('Secondaries', 'neutrons, pions: fitted once'), ('Mission', 'Lambert orbits, JPL storms'), ('Biology', '7 organs, Q, RBE, repair, risk')]
sw_ = (W - 2 * M) / 5
for i, (t, b) in enumerate(steps):
    x = M + i * sw_
    c = s.shapes.add_shape(MSO_SHAPE.OVAL, Inches(x), Inches(1.95), Inches(0.42), Inches(0.42))
    c.fill.background(); c.line.color.rgb = rgb(INK2); c.line.width = Pt(1); c.shadow.inherit = False
    text(s, x, 1.95, 0.42, 0.42, str(i + 1), size=12, font=MONO, color=INK, align='c', anchor='m')
    if i < 4:
        ln = s.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Inches(x + 0.52), Inches(2.16), Inches(x + sw_ - 0.1), Inches(2.16))
        ln.line.color.rgb = rgb('494949'); ln.line.width = Pt(1)
    text(s, x, 2.52, sw_ - 0.15, 0.3, t, size=14, bold=True)
    text(s, x, 2.85, sw_ - 0.25, 0.5, b, size=12, color=MUTE, line=1.1)
# validation table
tx, ty, tw_ = M, 3.75, 7.0
panel(s, tx, ty, tw_, 2.95)
hdr = ['Check', 'Measured', 'Model', 'Fitted?']
cols = [3.0, 1.35, 1.35, 0.9]
rowsv = [('Curiosity cruise, mGy/d · mSv/d', '0.48 · 1.84', '0.48 · 1.84', 'yes', MUTE),
         ('Curiosity Mars surface, mGy/d · mSv/d', '0.21 · 0.64', '0.22 · 0.70', 'no', GREEN),
         ('Iron hits per nucleus per year', '0.0099', '0.0096', 'scale', MUTE),
         ('Proton range in water, 100 MeV', '7.72 g/cm²', '7.72 g/cm²', 'no', GREEN)]
x0 = tx + 0.25
for j, hname in enumerate(hdr):
    text(s, x0 + sum(cols[:j]), ty + 0.22, cols[j], 0.25, hname.upper(), size=8.5, font=HEAD, color=MUTE, spc=1.2)
for i, (a, b, c, d, col) in enumerate(rowsv):
    y = ty + 0.65 + i * 0.55
    rect(s, x0, y - 0.1, tw_ - 0.5, 0.01, 'FFFFFF', 0.1)
    text(s, x0, y, cols[0] - 0.1, 0.4, a, size=12, color=INK2)
    text(s, x0 + cols[0], y, cols[1], 0.4, b, size=12, font=MONO)
    text(s, x0 + cols[0] + cols[1], y, cols[2], 0.4, c, size=12, font=MONO)
    text(s, x0 + sum(cols[:3]), y, cols[3], 0.4, d, size=12, font=MONO, color=col)
buf, ar = shot('paper', (145, 135, 1095, 700))
ph_ = 2.95
picture(s, buf, 8.0, ty, ph_ * ar, ph_, 'Paper view: a research-paper write-up with the abstract and a table of what is calculated, fitted and assumed.')
text(s, 8.0, ty + ph_ + 0.1, 4.8, 0.25, 'Paper view: 30 equations, each solved live', size=10, color=DIM)

# ---------- 5 · the mission ----------
s = new_slide('04 · The mission', f'{N["nDays"]} days, most of them on Mars',
              f'The default mission leaves on {N["dep"]}: 180 days out, 600 days on the surface, 180 days back, four crew behind 20 g/cm² of aluminium. '
              'Mars’s thin air and the planet itself cut the dose rate on the surface to about a third of the cruise rate, so the two cruises deliver '
              'most of the dose even though they are shorter. A polyethylene storm shelter is used during solar storms.')
tot = sum(N['tof'])
x, bw, by = M, W - 2 * M, 2.35
labels = [('OUT', 'Outbound cruise'), ('MARS SURFACE', 'Mars surface'), ('BACK', 'Return cruise')]
for i, d in enumerate(N['tof']):
    w_ = bw * d / tot
    rect(s, x + 0.03, by, w_ - 0.06, 0.62, MARS if i == 1 else 'FFFFFF', 0.5 if i == 1 else 0.14)
    text(s, x + 0.2, by + 0.15, w_ - 0.3, 0.35, f'{labels[i][0]} · {d} d', size=9.5, font=HEAD, color=INK, spc=1.5, anchor='m')
    rate = N['phase'][i] / d
    text(s, x + 0.2, by + 0.85, w_ - 0.3, 0.5, f'{f0(N["phase"][i])} mSv', size=24, font=MONO, color=INK)
    text(s, x + 0.2, by + 1.35, w_ - 0.3, 0.3, f'{rate:.2f} mSv per day', size=12, color=MUTE)
    x += w_
text(s, M, by - 0.4, 3, 0.3, N['dep'], size=11, font=MONO, color=MUTE)
text(s, W - M - 3, by - 0.4, 3, 0.3, N['ret'], size=11, font=MONO, color=MUTE, align='r')
facts = [('4', 'crew, each a nominal 45-year-old'), ('20 g/cm²', 'aluminium hull'), ('+20 g/cm²', 'polyethylene storm shelter, used 90% of the time'),
         ('10 g/cm²', 'regolith over the Mars habitat, under 21 g/cm² of CO₂ air')]
fw = (W - 2 * M - 3 * 0.3) / 4
for i, (b, l) in enumerate(facts):
    x = M + i * (fw + 0.3)
    panel(s, x, 4.65, fw, 1.75)
    text(s, x + 0.25, 4.9, fw - 0.5, 0.5, b, size=22, font=MONO)
    text(s, x + 0.25, 5.5, fw - 0.5, 0.8, l, size=12, color=MUTE, line=1.1)

# ---------- 6 · the verdict ----------
s = new_slide('05 · The verdict', 'Survivable. Not harmless.',
              f'Across {N["mcRuns"]:,} re-flown missions with different solar-storm luck, nobody died of acute radiation sickness; over 5,000 missions the rate is '
              f'about one crew member in 20,000. No organ came within {pc(WORST["fail"], 0)} of failing. The two numbers that are not comfortable are the eye lens, '
              f'at {pc(ORG["lens"]["onset"], 0)} of the cataract threshold, and cancer: {f0(N["E"])} mSv is over NASA’s 600 mSv career limit.')
panel(s, M, 1.95, 5.6, 4.6)
text(s, M + 0.35, 2.2, 5, 0.3, 'EFFECTIVE DOSE, PER CREW MEMBER', size=9, font=HEAD, color=MUTE, spc=1.8)
text(s, M + 0.35, 2.55, 5, 1.4, [[(f0(N['E']), {'size': 80, 'font': MONO}), ('  mSv', {'size': 18, 'color': INK2})]])
scale = max(600, N['E']) * 1.12
bx, bwid, byy = M + 0.35, 4.9, 4.35
rect(s, bx, byy, bwid, 0.14, 'FFFFFF', 0.10)
rect(s, bx, byy, bwid * 600 / scale, 0.14, INK, 1)
rect(s, bx + bwid * 600 / scale, byy, bwid * (N['E'] - 600) / scale, 0.14, RED, 1)
rect(s, bx + bwid * 600 / scale - 0.01, byy - 0.18, 0.025, 0.5, RED)
text(s, bx + bwid * 600 / scale - 1.5, byy + 0.42, 3, 0.3, 'NASA career limit 600', size=10, font=MONO, color=RED, align='c')
text(s, M + 0.35, 5.35, 5, 1.0, f'{pc(N["E"] / 600 - 1, 0)} over the limit. Re-flown: median {f0(N["E"])} mSv; the dose barely depends on storm luck.', size=12, color=MUTE, line=1.15)
cards = [('0', f'acute deaths in {N["mcRuns"] * N["crew"]:,} simulated crew (≈1 in 20,000 over 5,000 missions)', GREEN),
         (pc(WORST['fail'], 0), 'of its failure dose: the closest organ, the eye lens', GREEN),
         (pc(ORG['lens']['onset'], 0), f'of the cataract threshold; crossed in {pc(L["pCat"], 0)} of missions', AMBER),
         (f'+{pc(L["c"])}', f'lifetime fatal-cancer risk (plausible {pc(L["cLo"])}–{pc(L["cHi"], 0)})', AMBER)]
for i, (b, l, c) in enumerate(cards):
    x, y = 6.55 + (i % 2) * 3.14, 1.95 + (i // 2) * 2.35
    panel(s, x, y, 2.94, 2.2)
    dot(s, x + 0.35, y + 0.4, 0.12, c)
    text(s, x + 0.25, y + 0.6, 2.5, 0.65, b, size=32, font=MONO, color=c)
    text(s, x + 0.25, y + 1.3, 2.5, 0.8, l, size=12, color=INK2, line=1.12)

# ---------- 7 · where the dose comes from ----------
sec_share = N['mix'][0][1] / N['E']
s = new_slide('06 · Where the dose comes from', 'Mostly secondaries, not iron',
              f'{pc(sec_share, 0)} of the dose comes from secondary radiation, the neutrons, pions and fragments the cosmic rays knock out of the hull and the body. '
              'That share is fitted to Curiosity, so it is the least certain number in the model; full transport codes give heavy ions more. '
              f'Iron, cobalt and nickel deliver only {pc(N["iron"] / N["E"])} of the dose directly.')
cd = CategoryChartData()
cd.categories = [k for k, _ in N['mix']]
cd.add_series('mSv', [round(v, 1) for _, v in N['mix']])
gf = s.shapes.add_chart(XL_CHART_TYPE.BAR_CLUSTERED, Inches(M), Inches(1.9), Inches(7.6), Inches(4.8), cd)
ch = gf.chart
style_chart(ch); quiet_axes(ch, grid=False, val_visible=False)
ch.has_legend = False
ch.category_axis.reverse_order = True
pl = ch.plots[0]; pl.gap_width = 55
pl.has_data_labels = True
dl = pl.data_labels; dl.number_format = '0'; dl.number_format_is_linked = False; dl.position = XL_LABEL_POSITION.OUTSIDE_END
dl.font.size = Pt(11); dl.font.name = MONO; dl.font.color.rgb = rgb(INK)
cols_ = ['EBEBEB', 'A8A8A8', 'A8A8A8', '8A8A8A', '8A8A8A', '8A8A8A', FE]
for i, c in enumerate(cols_):
    pt = pl.series[0].points[i]; pt.format.fill.solid(); pt.format.fill.fore_color.rgb = rgb(c)
text(s, M, 6.72, 7.6, 0.3, f'Effective dose by source, mSv per crew member, whole mission (total {f0(N["E"])})', size=10, color=DIM)
for i, (b, l, c) in enumerate([(pc(sec_share, 0), 'secondary radiation: neutrons, pions, fragments made in the hull and body. Fitted: the least certain number', INK),
                                (pc(N['heavy'] / N['E'], 0), 'heavy ions, lithium to nickel, directly', INK),
                                (pc(N['iron'] / N['E']), 'iron, cobalt and nickel', FE)]):
    y = 1.95 + i * 1.55
    text(s, 8.75, y, 4, 0.6, b, size=32, font=MONO, color=c)
    text(s, 8.75, y + 0.62, 3.95, 0.8, l, size=12, color=MUTE, line=1.12)

# ---------- 8 · sparsity, not FLASH ----------
ratio_exp = round(__import__('math').log10(40 / N['rate']))


def SCI(v):
    e = __import__('math').floor(__import__('math').log10(v))
    o = {'font': MONO, 'color': INK2}
    return [(f'{v / 10 ** e:.0f}×10', o), (str(e).replace('-', '−'), dict(o, sup=True))]

s = new_slide('07 · Iron hits', 'Iron hits are rare. This is not FLASH.',
              f'Over the whole mission an iron nucleus crosses only {pc(N["feHitFrac"], 2)} of brain-cell nuclei; a given nucleus would wait about '
              f'{f0(N["waitYears"])} years between iron hits. FLASH sparing needs about 40 gray per second; the crew gets about {N["rate"] * 1e9:.0f} billionths of a gray per second, '
              f'ten to the {ratio_exp} times slower. What protects them is sparsity, closer to minibeam therapy than FLASH, and each hit is still the clustered '
              'DNA damage that can mutate a cell.')
panel(s, M, 1.95, 5.9, 4.75)
text(s, M + 0.35, 2.2, 5, 0.3, 'SPARSITY', size=9.5, font=HEAD, color=GREEN, spc=2)
for i, (b, l) in enumerate([(pc(N['feHitFrac'], 2), 'of brain-cell nuclei crossed by an iron nucleus in 960 days'),
                            (f'{N["feN"] / 1e6:.1f} million', 'iron nuclei pass through each body'),
                            (f'≈{f0(round(N["waitYears"], -2))} years', 'one nucleus waits between iron hits')]):
    y = 2.65 + i * 1.3
    text(s, M + 0.35, y, 5.3, 0.6, b, size=30, font=MONO, color=FE if i == 0 else INK)
    text(s, M + 0.35, y + 0.6, 5.3, 0.4, l, size=12, color=MUTE)
px = M + 6.2
panel(s, px, 1.95, W - M - px, 4.75)
text(s, px + 0.35, 2.2, 5, 0.3, 'DOSE RATE · GY/S · LOG SCALE', size=9.5, font=HEAD, color=AMBER, spc=2)
ax0, ax1, ay = px + 0.45, W - M - 0.45, 3.85
rect(s, ax0, ay, ax1 - ax0, 0.02, 'FFFFFF', 0.35)
lo_e, hi_e = -10, 2
for e in range(lo_e, hi_e + 1, 2):
    xx = ax0 + (ax1 - ax0) * (e - lo_e) / (hi_e - lo_e)
    rect(s, xx, ay - 0.06, 0.012, 0.14, 'FFFFFF', 0.35)
    text(s, xx - 0.4, ay + 0.15, 0.8, 0.25, [[('10', {}), (str(e).replace('-', '−'), {'sup': True})]] if e else '1', size=9, font=MONO, color=MUTE, align='c')
xc = ax0 + (ax1 - ax0) * (__import__('math').log10(N['rate']) - lo_e) / (hi_e - lo_e)
xf = ax0 + (ax1 - ax0) * (__import__('math').log10(40) - lo_e) / (hi_e - lo_e)
dot(s, xc, ay + 0.01, 0.24, INK)
dot(s, xf, ay + 0.01, 0.24, AMBER)
text(s, xc - 0.2, ay - 0.95, 2.6, 0.6, [[('Crew', {'bold': True})], SCI(N['rate']) + [(' Gy/s', {'font': MONO, 'color': INK2})]], size=12)
text(s, xf - 2.3, ay - 0.95, 2.5, 0.6, [[('FLASH', {'bold': True, 'color': AMBER})], [('≥ 40 Gy/s', {'font': MONO, 'color': INK2})]], size=12, align='r')
text(s, px + 0.35, 4.5, W - M - px - 0.7, 0.7, [[('10', {'font': MONO, 'size': 30, 'color': AMBER}), (str(ratio_exp), {'font': MONO, 'size': 30, 'color': AMBER, 'sup': True}), ('×', {'font': MONO, 'size': 30, 'color': AMBER}), ('  too slow for FLASH', {'size': 14, 'color': INK2})]])
text(s, px + 0.35, 5.35, W - M - px - 0.7, 1.2, 'Tracks are so rare that damage sites never overlap. That is spatial sparsity, like minibeam therapy. Each hit is still clustered DNA damage.', size=12, color=MUTE, line=1.15)

# ---------- 9 · organs ----------
s = new_slide('08 · Organs', 'No organ comes close to failure',
              f'Grey bars show how close each organ came to its failure dose: the worst is the eye lens at {pc(WORST["fail"], 0)}. Amber bars show the first-effect '
              f'threshold, where clinical effects become possible years later. The lens ({pc(ORG["lens"]["onset"], 0)}) and the heart ({pc(ORG["heart"]["onset"], 0)}) '
              'come close to that line. Those are cataracts and faster-hardening arteries, not organ failure.')
order = ['lens', 'heart', 'brain', 'marrow', 'kidneys', 'liver', 'skin']
cd = CategoryChartData()
cd.categories = [ORG[k]['label'] for k in order]
cd.add_series('Share of failure dose', [round(100 * ORG[k]['fail'], 1) for k in order])
cd.add_series('Share of first-effect threshold', [round(100 * ORG[k]['onset'], 1) for k in order])
gf = s.shapes.add_chart(XL_CHART_TYPE.BAR_CLUSTERED, Inches(M), Inches(1.85), Inches(8.3), Inches(4.85), cd)
ch = gf.chart
style_chart(ch); quiet_axes(ch, grid=True)
ch.category_axis.reverse_order = True
ch.value_axis.maximum_scale = 110; ch.value_axis.minimum_scale = 0; ch.value_axis.major_unit = 25
ch.value_axis.tick_labels.number_format = '0"%"'; ch.value_axis.tick_labels.number_format_is_linked = False
ch.has_legend = True; ch.legend.position = XL_LEGEND_POSITION.TOP; ch.legend.include_in_layout = False
ch.legend.font.size = Pt(11); ch.legend.font.color.rgb = rgb(INK2)
pl = ch.plots[0]; pl.gap_width = 60; pl.overlap = -10
pl.series[0].format.fill.solid(); pl.series[0].format.fill.fore_color.rgb = rgb('D9D9D9')
pl.series[1].format.fill.solid(); pl.series[1].format.fill.fore_color.rgb = rgb(AMBER)
pl.has_data_labels = True
dl = pl.data_labels; dl.number_format = '0"%"'; dl.number_format_is_linked = False; dl.position = XL_LABEL_POSITION.OUTSIDE_END
dl.font.size = Pt(10); dl.font.name = MONO; dl.font.color.rgb = rgb(INK)
panel(s, 9.3, 1.95, W - M - 9.3, 4.75)
text(s, 9.6, 2.2, 3, 0.3, 'CLOSEST TO FAILURE', size=9, font=HEAD, color=MUTE, spc=1.8)
text(s, 9.6, 2.55, 3.2, 0.7, pc(WORST['fail'], 0), size=40, font=MONO, color=GREEN)
text(s, 9.6, 3.35, 3.1, 0.6, 'eye lens; every other organ below 4%', size=12, color=INK2, line=1.1)
text(s, 9.6, 4.25, 3, 0.3, 'NEAREST FIRST EFFECTS', size=9, font=HEAD, color=MUTE, spc=1.8)
text(s, 9.6, 4.6, 3.2, 0.7, f'{pc(ORG["lens"]["onset"], 0)} · {pc(ORG["heart"]["onset"], 0)}', size=28, font=MONO, color=AMBER)
text(s, 9.6, 5.25, 3.1, 1.2, 'lens (cataract) and heart (raised disease risk): effects years later, not failure', size=12, color=INK2, line=1.1)

# ---------- 10 · life expectancy lottery ----------
lot = L['lot']
s = new_slide('09 · After return', 'Life expectancy is a lottery',
              f'Re-flying the mission {L["runs"]} times and following the crew for the rest of their lives gives an average loss of about {L["months"]:.0f} months each. '
              f'But nobody loses the average: {pc(lot["none"], 0)} lose nothing, {pc(lot["cancer"])} die of a radiation cancer and lose about {L["yllC"]} years, '
              f'and {pc(lot["circ"])} die of heart disease or stroke and lose about {L["yllCirc"]}. These are risks that show up 10 to 30 years after landing.')
gx, gy, gs = M + 0.45, 2.15, 0.40
nc, ncirc = round(lot['cancer'] * 100), round(lot['circ'] * 100)
panel(s, M, 1.95, 4.95, 4.75)
for i in range(100):
    c, a = ('FFFFFF', 0.16)
    if i < nc:
        c, a = RED, 1
    elif i < nc + ncirc:
        c, a = AMBER, 1
    dot(s, gx + (i % 10) * gs + 0.2, gy + (i // 10) * gs + 0.2, 0.27, c, a)
text(s, M + 0.45, 6.3, 4.4, 0.25, 'If 100 people flew this mission', size=10, color=MUTE)
text(s, 6.0, 1.95, 6.7, 0.3, 'EXPECTED LIFE LOST PER CREW MEMBER', size=9.5, font=HEAD, color=MUTE, spc=1.8)
text(s, 6.0, 2.3, 6.7, 1.1, [[(f'≈ {L["months"]:.0f} months', {'size': 54, 'font': MONO})]])
text(s, 6.0, 3.35, 6.7, 0.3, f'{L["yll"]:.2f} years of about {L["left"]} left at 45', size=13, color=INK2)
lrows = [('FFFFFF', 0.4, pc(lot['none'], 0), 'lose nothing to radiation'),
         (RED, 1, pc(lot['cancer']), f'die of a radiation-induced cancer: ≈ {L["yllC"]} years lost'),
         (AMBER, 1, pc(lot['circ']), f'die of heart disease or stroke: ≈ {L["yllCirc"]} years lost')]
for i, (c, a, v, t) in enumerate(lrows):
    y = 4.15 + i * 0.72
    rect(s, 6.0, y - 0.15, 6.7, 0.01, 'FFFFFF', 0.1)
    dot(s, 6.12, y + 0.2, 0.16, c, a)
    text(s, 6.4, y, 1.4, 0.4, v, size=20, font=MONO, color=INK)
    text(s, 7.9, y + 0.05, 4.8, 0.4, t, size=13, color=INK2)

# ---------- 11 · heart and stroke ----------
C13 = L['C13']
s = new_slide('10 · Heart & stroke', 'Slightly harder arteries',
              f'The heart gets about {L["heart"]:.2f} gray-equivalent. With the Little 2012 meta-analysis coefficients that raises the risk of dying of a heart attack by about '
              f'{pc(L["ihd"] - 1, 0)} and of a stroke by about {pc(L["stroke"] - 1, 0)}; all circulatory disease adds {pc(L["circ"])} lifetime risk of death, '
              f'or {pc(L["circGy"])} if absorbed gray is used instead. Together with cancer that is {pc(L["total"])}, the same ballpark as NASA’s own estimate in Cucinotta 2013.')
for i, (b, l, c) in enumerate([(f'×{L["ihd"]:.2f}', 'risk of dying of a heart attack (ERR 0.10 per Sv)', AMBER),
                                (f'×{L["stroke"]:.2f}', 'risk of dying of a stroke (ERR 0.21 per Sv)', AMBER),
                                (pc(L['circ']), f'lifetime risk of a circulatory death ({pc(L["circGy"])} on absorbed Gy)', AMBER)]):
    y = 1.95 + i * 1.6
    text(s, M, y, 4.3, 0.7, b, size=38, font=MONO, color=c)
    text(s, M, y + 0.75, 4.0, 0.6, l, size=12, color=MUTE, line=1.1)
tx, ty, tw_ = 5.2, 1.95, W - M - 5.2
panel(s, tx, ty, tw_, 2.55)
cols = [2.0, 1.5, 1.75, 1.55]
for j, hname in enumerate(['% lifetime risk', 'NASA, men', 'NASA, women', 'This model']):
    text(s, tx + 0.3 + sum(cols[:j]), ty + 0.22, cols[j], 0.25, hname.upper(), size=8.5, font=HEAD, color=MUTE, spc=1.2)
for i, (lab, k, mine) in enumerate([('Cancer', 'cancer', L['c']), ('Circulatory', 'circ', L['circ']), ('Combined', 'total', L['total'])]):
    y = ty + 0.65 + i * 0.58
    rect(s, tx + 0.3, y - 0.1, tw_ - 0.6, 0.01, 'FFFFFF', 0.1)
    text(s, tx + 0.3, y, cols[0], 0.4, lab, size=13, color=INK2)
    text(s, tx + 0.3 + cols[0], y, cols[1], 0.4, f'{C13["male"][k]:.2f}', size=13, font=MONO)
    text(s, tx + 0.3 + sum(cols[:2]), y, cols[2], 0.4, f'{C13["female"][k]:.2f}', size=13, font=MONO)
    text(s, tx + 0.3 + sum(cols[:3]), y, cols[3], 0.4, f'{100 * mine:.2f}', size=13, font=MONO, color=AMBER)
text(s, tx, ty + 2.62, tw_, 0.3, 'NASA: Cucinotta et al. 2013, 940-day Mars mission, 45-year-old never-smokers', size=10, color=DIM)
buf, ar = shot('late2', (427, 150, 1202, 290))
picture(s, buf, tx, 5.05, tw_, tw_ / ar, 'Long-term view: heart attack card, relative risk ×1.048, and stroke card, relative risk ×1.100, each with its formula solved.')
text(s, tx, 5.05 + tw_ / ar + 0.1, tw_, 0.25, 'Long-term view: each risk with its formula solved', size=10, color=DIM)

# ---------- 12 · eyes and brain ----------
s = new_slide('11 · Eyes & brain', 'Cataracts likely. The brain: unknown.',
              f'The eye lens never repairs, so the whole mission counts: it ends at {pc(ORG["lens"]["onset"], 0)} of the 0.5 gray cataract threshold and crosses it in about a third of missions. '
              'A cataract would appear years later and is fixed by a routine operation. For the brain there is no human risk coefficient; rodents given comparable '
              'heavy-ion doses show lasting reductions in neuron branching and synapse number and do worse on memory tests (NASA CNS evidence report 2016; Parihar 2015), so the deck reports the dose and the hits and does not put a number on the harm.')
hw = (W - 2 * M - 0.3) / 2
for k, (title, col, big, bl, rows_) in enumerate([
        ('EYES · CATARACT', AMBER, pc(ORG['lens']['onset'], 0), 'of the 0.5 Gy cataract threshold (ICRP 118)',
         [(f'1 in {round(1 / L["pCat"])}', 'missions push the lens past it'), ('treatable', 'years later; a routine operation, not blindness')]),
        ('BRAIN · NOT QUANTIFIED', INK2, f'{L["brain"]:.2f} Gy-Eq', 'brain dose over the whole mission',
         [(pc(N['feHitFrac'], 2), f'of nuclei crossed by iron; {pc(N["hzeHitFrac"], 0)} by any Li–Ni nucleus'), ('no human data', 'rodents show synapse loss and memory deficits')])]):
    x = M + k * (hw + 0.3)
    panel(s, x, 1.95, hw, 4.75)
    dot(s, x + 0.42, 2.34, 0.13, col)
    text(s, x + 0.62, 2.22, hw - 1, 0.3, title, size=9.5, font=HEAD, color=col, spc=1.8)
    text(s, x + 0.35, 2.7, hw - 0.7, 0.9, big, size=46, font=MONO)
    text(s, x + 0.35, 3.6, hw - 0.7, 0.4, bl, size=13, color=INK2)
    for j, (b, l) in enumerate(rows_):
        y = 4.4 + j * 1.05
        rect(s, x + 0.35, y - 0.15, hw - 0.7, 0.01, 'FFFFFF', 0.1)
        text(s, x + 0.35, y, 2.3, 0.5, b, size=20, font=MONO, color=INK)
        text(s, x + 2.7, y + 0.05, hw - 3.05, 0.8, l, size=12, color=MUTE, line=1.1)

# ---------- 13 · shielding on Mars ----------
s = new_slide('12 · Shielding on Mars', 'Bury the habitat',
              'Mars has no global magnetic field and its air is only about 21 grams per square centimetre thick, against about 1,030 on Earth, so the habitat needs '
              f'its own cover. Piling regolith on top works: about two metres, 300 grams per square centimetre, cuts the 600-day surface dose from {f0(SW[10]["surface"])} '
              f'to {f0(SW[300]["surface"])} mSv and the whole mission from {f0(SW[10]["mission"])} to {f0(SW[300]["mission"])}.')
cats = ['0', '10 (default)', '100 · 0.7 m', '200 · 1.3 m', '300 · 2 m']
cd = CategoryChartData(); cd.categories = cats
cd.add_series('Surface dose, 600 days (mSv)', [round(SW[h]['surface']) for h in (0, 10, 100, 200, 300)])
gf = s.shapes.add_chart(XL_CHART_TYPE.COLUMN_CLUSTERED, Inches(M), Inches(1.9), Inches(7.8), Inches(4.6), cd)
ch = gf.chart
style_chart(ch); quiet_axes(ch, grid=True)
ch.has_legend = False
ch.value_axis.minimum_scale = 0; ch.value_axis.maximum_scale = 300; ch.value_axis.major_unit = 100
pl = ch.plots[0]; pl.gap_width = 70
pl.has_data_labels = True
dl = pl.data_labels; dl.number_format = '0'; dl.number_format_is_linked = False; dl.position = XL_LABEL_POSITION.OUTSIDE_END
dl.font.size = Pt(12); dl.font.name = MONO; dl.font.color.rgb = rgb(INK)
for i, c in enumerate(['8A8A8A', 'D9D9D9', 'D9D9D9', 'D9D9D9', GREEN]):
    pt = pl.series[0].points[i]; pt.format.fill.solid(); pt.format.fill.fore_color.rgb = rgb(c)
text(s, M, 6.55, 7.8, 0.3, 'Regolith over the habitat, g/cm² · depth. Effective dose on the surface, mSv, 600-day stay', size=10, color=DIM)
for i, (b, l, c) in enumerate([('21 vs 1,030', 'g/cm² of air overhead on Mars vs Earth; no global magnetic field', INK),
                                (f'{f0(SW[10]["mission"])} → {f0(SW[300]["mission"])}', 'mSv for the whole mission with 2 m of regolith', GREEN),
                                (f'−{pc(1 - SW[300]["surface"] / SW[10]["surface"], 0)}', 'surface dose; the cruises are untouched', INK)]):
    y = 1.95 + i * 1.55
    text(s, 8.95, y, 3.8, 0.6, b, size=28, font=MONO, color=c)
    text(s, 8.95, y + 0.6, 3.8, 0.8, l, size=12, color=MUTE, line=1.1)

# ---------- 14 · limits ----------
s = new_slide('13 · Limits', 'What this model cannot tell you',
              'Six things to keep in mind. The 84% secondary share is fitted, not transported, so the split between primaries and secondaries is the weakest number. '
              'Geometry is one-dimensional, the thresholds are conventional ones, risk is assumed linear with no threshold, and nobody has measured how heavy ions '
              'harm blood vessels or the human brain. '
              'This is a physics argument, not medical clearance.')
lim = [('Secondaries fitted', 'The 84% share is fitted to Curiosity, not transported. Full codes give heavy ions more.'),
       ('One-dimensional', 'Organs sit at one depth in a slab; real bodies are shielded differently from every side.'),
       ('Thresholds', 'First-effect thresholds are ICRP 118 values; limits are NASA-STD-3001. Organ failure doses are illustrative, with no source.'),
       ('Linear, no threshold', 'Risk is proportional to dose all the way down. Debated below about 0.5 Gy.'),
       ('Heavy-ion RBE unknown', 'No measured heavy-ion RBE for blood vessels, and no human coefficient for the brain.'),
       ('Not medical clearance', 'A physics argument about odds. Check limits against NASA-STD-3001.')]
DASH, DOTS = MSO_LINE_DASH_STYLE.DASH, MSO_LINE_DASH_STYLE.SQUARE_DOT
G1, G2, G3 = 'D9D9D9', '8A8A8A', '5C5C5D'


def fig_fitted(f):
    share = N['mix'][0][1] / N['E']; w = 260 * share
    f.shape(0.8, 26, w - 1.6, 24, color=AMBER, dash=DASH, fill=AMBER, fa=0.14)
    f.shape(w + 1.5, 25.4, 258.5 - w, 25.2, fill=G1)
    f.label(0, 16, f'{pc(share, 0)} fitted', AMBER, 'l'); f.label(260, 16, 'calculated', G1, 'r'); f.label(0, 68, 'share of the total dose', G2, 'l')


def fig_slab(f):
    f.shape(44, 4, 42, 50, color=G2, fill='FFFFFF', fa=0.07)
    for y in (16, 29, 42):
        f.arrow(12, y, 38, y, G1)
    f.path('M44 29H65', G2, 1, DOTS); f.oval(69, 29, 4.5, 4.5, fill=AMBER); f.label(56, 71, 'model')
    f.oval(192, 29, 29, 17, color=G2, fill='FFFFFF', fa=0.07); f.oval(181, 25, 4.5, 4.5, fill=AMBER)
    for v in ((136, 29, 158, 29), (248, 29, 226, 29), (150, 3, 167, 13), (234, 3, 217, 13), (150, 55, 167, 45), (234, 55, 217, 45)):
        f.arrow(*v, G1)
    f.label(192, 71, 'real body')


def fig_thresholds(f):
    f.arrow(2, 44, 256, 44, G2); f.label(2, 36, 'dose', G2, 'l')
    f.path('M74 24V52', AMBER, 2.4); f.label(74, 14, 'first effect', AMBER); f.label(74, 68, 'published')
    f.path('M190 24V52', RED, 2.4, DOTS); f.label(190, 14, 'organ failure', RED); f.label(190, 68, 'no source')


def fig_linear(f):
    f.shape(30, 4, 76, 52, fill=AMBER, fa=0.1)
    f.path('M30 4V56H254', G2); f.path('M30 56L106 38', AMBER, 2, DOTS); f.path('M106 38L245 5', G1, 2)
    f.label(68, 16, 'debated', AMBER); f.label(106, 71, '0.5 Gy'); f.label(254, 71, 'dose', G2, 'r'); f.label(24, 14, 'risk', G2, 'r')


def fig_heavy(f):
    f.path('M8 18C34 8 60 28 92 18', G2, 1.4); f.path('M8 42C34 32 60 52 92 42', G2, 1.4)
    for x, y in ((22, 27), (70, 34), (84, 27)):
        f.oval(x, y, 5, 3, color=G3)
    f.arrow(32, 56, 62, 2, FE); f.label(50, 71, 'blood vessel'); f.label(112, 37, '?', AMBER, size=20)
    f.path('M158 40C148 38 147 27 155 24C154 14 166 9 173 13C179 5 193 6 197 12C207 9 216 17 213 25C221 30 218 41 208 41C204 48 194 48 190 43C182 48 164 48 158 40Z', G2, 1.4)
    f.path('M173 13C171 19 175 22 180 21M197 12C194 18 197 23 203 23M155 24C160 25 163 29 161 33M190 43C187 38 190 33 196 33M176 35C180 31 185 30 187 26', G3)
    f.arrow(168, 56, 198, 2, FE); f.label(183, 71, 'brain'); f.label(238, 37, '?', AMBER, size=20)


def fig_clearance(f):
    f.path('M10 54H100', G2); f.path('M10 53C36 53 38 8 55 8C72 8 74 53 100 53Z', G1, 1.6, fill='FFFFFF', fa=0.09); f.label(55, 71, 'odds')
    f.path('M121 25H141M121 35H141M137 17L125 43', RED, 2)
    f.shape(184, 7, 38, 47, color=G2, lw=1.4); f.shape(195, 3, 16, 8, color=G2, lw=1.4, fill=BG)
    f.path('M203 17V31M196 24H210', G1, 3); f.path('M192 39H214M192 46H206', G3, 1.4); f.label(203, 71, 'medical clearance')


cw, chh = (W - 2 * M - 2 * 0.2) / 3, 2.45
for i, ((t, b), draw) in enumerate(zip(lim, (fig_fitted, fig_slab, fig_thresholds, fig_linear, fig_heavy, fig_clearance))):
    x, y = M + (i % 3) * (cw + 0.2), 1.75 + (i // 3) * (chh + 0.2)
    panel(s, x, y, cw, chh)
    draw(Fig(s, x + 0.24, y + 0.18, cw - 0.48))
    dot(s, x + 0.31, y + 1.44, 0.12, AMBER if i < 5 else RED)
    text(s, x + 0.5, y + 1.32, cw - 0.7, 0.26, t, size=13, bold=True, line=1.05)
    text(s, x + 0.24, y + 1.66, cw - 0.48, 0.7, b, size=12, color=INK2, line=1.1)

# ---------- 15 · sources ----------
s = new_slide('14 · Sources', 'Sources',
              'The model leans on measured data at every step: Mewaldt for the abundances, Curtis and Letaw for cell-hit rates, Curiosity for the cruise and surface doses, '
              'and Little and Cucinotta for the late effects. '
              'Thick-shield transport results: Norman, Clowdsley, Slaba, Heilbronn, Zeitlin and colleagues, “Early Results from the '
              'Advanced Radiation Protection Thick GCR Shielding Project”, conference paper, Applied Space Environments Conference 2017, Huntsville, Alabama, 15–19 May 2017, '
              'https://ntrs.nasa.gov/citations/20170005580 ; Slaba and Clowdsley, “Radiation Hazard for Deep Space Human Exploration”, slides, 7th Space Weather and '
              'NASA Robotic Mission Ops Workshop, Goddard Space Flight Center, 29–30 September 2015'
              '. The full list with links is in the README and the Paper view.')
src = [('Mewaldt 1988', 'Elemental composition and energy spectra of galactic cosmic rays · JPL Publication 88-28'),
       ('Curtis & Letaw 1989', 'Galactic cosmic rays and cell-hit frequencies outside the magnetosphere'),
       ('Zeitlin et al. 2013', 'Science 340:1080 · Curiosity cruise dose'),
       ('Hassler et al. 2014', 'Science 343:1244797 · Mars surface dose'),
       ('Guo et al. 2015', 'A&A 577:A58 · Curiosity dose rate vs solar modulation'),
       ('Little et al. 2012', 'Environ Health Perspect 120:1503 · circulatory disease'),
       ('Cucinotta et al. 2013', 'PLOS ONE 8:e74988 · Mars mission risk, years of life lost'),
       ('NASA-STD-3001', 'Volume 1 Rev C, Table 4.8-1 · OCHMO technical brief TB-020'),
       ('ICRP 60 · 103 · 118', 'Quality factor · 5% per Sv · tissue thresholds'),
       ('Norman et al. 2017', 'Thick GCR Shielding Project, early results · NASA NTRS 20170005580'),
       ('Slaba & Clowdsley 2015', 'Radiation Hazard for Deep Space Human Exploration · NASA Langley slides')]
half = (W - 2 * M - 0.4) / 2
for i, (a, b) in enumerate(src):
    x, y = M + (i // 7) * (half + 0.4), 1.95 + (i % 7) * 0.635
    rect(s, x, y - 0.08, half, 0.01, 'FFFFFF', 0.1)
    text(s, x, y, half, 0.26, a, size=13, bold=True)
    text(s, x, y + 0.27, half, 0.26, b, size=11.5, color=MUTE)
text(s, M, 6.42, W - 2 * M, 0.25, 'Also: Usoskin 2005, Letaw 1983, Westfall 1979, Reames 1995/2014, Feynman 1993, Glover 2008, Cucinotta 2020, Parihar 2015, NASA CNS report 2016. Full list in the Paper view.', size=10, color=DIM)

assert _n[0] == TOTAL, _n[0]
cp = prs.core_properties  # the default template carries its creator's name: replace it
cp.author, cp.title, cp.last_modified_by = AUTHORS, 'Iron Rain', ''
prs.save(OUT)
print(f'{os.path.basename(OUT)}  {os.path.getsize(OUT) / 1024:.0f} KB  {TOTAL} slides')
