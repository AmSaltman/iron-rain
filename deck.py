#!/usr/bin/env python3
"""python3 deck.py  ->  iron-rain-deck.pptx : the slide deck, a snapshot of the default mission.

Numbers come from the model itself (sim-core.js, run through node, one process; the cruise-shield tables take
about 8 s for each of the four materials); screenshots of the app are read from deck-shots/. The Slides view in index.html shows the same deck live.
Needs python-pptx and Pillow. Fonts: Michroma (headings), Inter (body), JetBrains Mono (numbers); viewers
without them installed get a substitute.
"""
import io
import json
import os
import subprocess

from PIL import Image, ImageDraw, ImageFilter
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
HEAD, BODY, MONO = 'Michroma', 'Inter', 'JetBrains Mono'
BG, INK, INK2, MUTE, DIM = '050506', 'F7F7F7', 'CDCDCD', '999999', '6D6D6D'
GREEN, AMBER, RED, MARS, FE, ICE = '4FE0A2', 'FFB84D', 'FF5F66', 'FF8A5C', 'FF8A3D', 'E0E0E0'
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
// cruise shield: bags of lunar ice or lunar regolith on the four long walls (slides 14, 15, 16, 17)
const shRun = (o, late) => {
  const q = Object.assign({}, P, o), en = S.buildEnvironment(q), r = S.simulate(q, en, q.seed, true), h = en.shield;
  const out = { g: q.cruiseShieldThickness, E: r.effMSv, cruise: r.rec.E[t1] + r.rec.E[n] - r.rec.E[t2], t: h ? h.thicknessM : 0, mass: h ? h.massT : 0 };
  if (late) { const x = S.lateSummary(q, S.lateSamples(q, en, 800, 5000), 'gyEq'); out.months = x.monthsLost; out.cancer = x.reidCancer.mean; }
  return out;
};
const SHG = [0, 10, 25, 50, 75, 100, 150, 200, 300], shSweep = {};
for (const k of ['ice', 'regolith']) shSweep[k] = SHG.map((g) => shRun({ cruiseShield: g ? k : 'none', cruiseShieldThickness: g || 75 }, g === 75 || g === 100)).map((r, i) => Object.assign(r, { g: SHG[i] }));
const geo = S.shieldGeometry(Object.assign({}, P, { cruiseShield: 'regolith', cruiseShieldThickness: 75 }));
const shield = {
  sweep: shSweep, areaM2: geo.areaM2, openSky: geo.openSky, module: S.CRUISE_MODULE,
  rho: { ice: S.CRUISE_SHIELDS.ice.rho, regolith: S.CRUISE_SHIELDS.regolith.rho },
  label: { ice: S.CRUISE_SHIELDS.ice.label, regolith: S.CRUISE_SHIELDS.regolith.label }, site: S.MATERIALS[S.CRUISE_SHIELDS.regolith.mat].site,
  alt75: { silica: shRun({ cruiseShield: 'silica', cruiseShieldThickness: 75 }).E, mare: shRun({ cruiseShield: 'mare', cruiseShieldThickness: 75 }).E },
  left75: shRun({ cruiseShield: 'regolith', cruiseShieldThickness: 75, cruiseShieldReturn: false }).E,
  comb: { regolith: shRun({ cruiseShield: 'regolith', cruiseShieldThickness: 100, habThickness: 300 }).E,
          ice: shRun({ cruiseShield: 'ice', cruiseShieldThickness: 100, habThickness: 300 }).E },
};
console.log(JSON.stringify({
  shield,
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
SH = N['shield']


def f0(v):
    return f'{v:,.0f}'


def pc(v, d=1):
    return f'{100 * v:.{d}f}%'


SW = {r['h']: r for r in N['sweep']}
ORG = {o['key']: o for o in N['organs']}
WORST = max(N['organs'], key=lambda o: o['fail'])
ICE_S = {r['g']: r for r in SH['sweep']['ice']}        # ice bags on the four long walls, by g/cm2 per wall
REG_S = {r['g']: r for r in SH['sweep']['regolith']}   # regolith bags, same layout
OPEN = SH['openSky']                                   # share of the sky seen through the two open end caps

# ---------- drawing helpers ----------
prs = Presentation()
prs.slide_width, prs.slide_height = Inches(W), Inches(H)
BLANK = prs.slide_layouts[6]


def rgb(h):
    return RGBColor.from_string(h)


def background_image():
    """Near-black sky with a faint warm glow and sparse stars, like the app's backdrop."""
    w, h = 1920, 1080
    img = Image.new('RGB', (w, h), (5, 5, 6))
    glow = Image.new('L', (w, h), 0)
    ImageDraw.Draw(glow).ellipse((1180, -520, 2500, 640), fill=60)
    glow = glow.filter(ImageFilter.GaussianBlur(260))
    img.paste(Image.new('RGB', (w, h), (120, 62, 24)), (0, 0), glow)
    d, seed = ImageDraw.Draw(img), 7
    for _ in range(170):
        seed = (seed * 1103515245 + 12345) & 0x7FFFFFFF
        x, y = seed % w, (seed >> 11) % h
        v = 50 + (seed >> 5) % 90
        d.point((x, y), fill=(v, v, v))
    buf = io.BytesIO()
    img.save(buf, 'JPEG', quality=80, optimize=True)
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


def panel(slide, x, y, w, h, fill='0B0B0E', fa=0.72, line='FFFFFF', la=0.10, r=0.16):
    s = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h))
    s.adjustments[0] = r / min(w, h)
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
            fz.color.rgb = rgb(o.get('color', color))
            # pitch/family hint so a viewer without the font substitutes a sans (or monospace), not a serif
            r._r.get_or_add_rPr().find(qn('a:latin')).set('pitchFamily', '49' if fz.name == MONO else '34')
            if o.get('sup'):
                r._r.get_or_add_rPr().set('baseline', '30000')
            sp = o.get('spc', spc)
            if sp:
                r._r.get_or_add_rPr().set('spc', str(int(sp * 100)))
    return tb


def picture(slide, buf, x, y, w, h, alt):
    pic = slide.shapes.add_picture(buf, Inches(x), Inches(y), Inches(w), Inches(h))
    pic._element.nvPicPr.cNvPr.set('descr', alt)
    geom = pic._element.spPr.find(qn('a:prstGeom'))
    geom.set('prst', 'roundRect')
    av = geom.find(qn('a:avLst'))
    gd = etree.SubElement(av, qn('a:gd')); gd.set('name', 'adj'); gd.set('fmla', 'val %d' % int(50000 * 0.14 / min(w, h)))
    pic.line.color.rgb = rgb('FFFFFF'); pic.line.width = Pt(0.75)
    alpha(pic._element.spPr.find(qn('a:ln')), 0.14)
    return pic


TOTAL = 19
AUTHORS = 'Sandra Vermeulen, Zach Perry'
_n = [0]


def new_slide(eyebrow, title, notes, title_size=26):
    _n[0] += 1
    s = prs.slides.add_slide(BLANK)
    s.shapes.add_picture(io.BytesIO(BG_IMG), 0, 0, prs.slide_width, prs.slide_height)._element.nvPicPr.cNvPr.set('descr', '')
    if eyebrow:
        text(s, M, 0.5, 9, 0.25, eyebrow.upper(), size=9.5, font=HEAD, color=INK2, spc=2.2)
    if title:
        text(s, M, 0.82, W - 2 * M, 0.75, title, size=title_size, font=HEAD, color=INK, spc=0.3)
    text(s, W - M - 4, H - 0.42, 4, 0.2, f'IRON RAIN  ·  {_n[0]:02d} / {TOTAL}', size=8, font=MONO, color=DIM, align='r', spc=1.2)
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
        va.major_gridlines.format.line.color.rgb = rgb('2A2A2E'); va.major_gridlines.format.line.width = Pt(0.5)
    va.format.line.fill.background()
    va.visible = val_visible
    va.tick_labels.font.color.rgb = rgb(MUTE); va.tick_labels.font.size = Pt(10); va.tick_labels.font.name = MONO
    ca.format.line.color.rgb = rgb('3A3A3E')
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
text(s, M, 1.45, 6.2, 1.1, 'IRON RAIN', size=46, font=HEAD, color=INK, spc=6)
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
buf, ar = shot('ions', (25, 300, 895, 805))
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
        ln.line.color.rgb = rgb('3A3A3E'); ln.line.width = Pt(1)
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
buf, ar = shot('paper', (150, 140, 1090, 700))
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
    rect(s, x + 0.03, by, w_ - 0.06, 0.62, MARS if i == 1 else 'FFFFFF', 0.5 if i == 1 else 0.14, MSO_SHAPE.ROUNDED_RECTANGLE).adjustments[0] = 0.2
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
rect(s, bx, byy, bwid, 0.14, 'FFFFFF', 0.10, MSO_SHAPE.ROUNDED_RECTANGLE)
rect(s, bx, byy, bwid * 600 / scale, 0.14, 'F4F4F4', 1, MSO_SHAPE.ROUNDED_RECTANGLE)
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
cols_ = ['E6E6E6', 'A8A8A8', 'A8A8A8', '8A8A8A', '8A8A8A', '8A8A8A', FE]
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
buf, ar = shot('late2', (430, 148, 1195, 278))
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

# ---------- 14 · cruise shield: the concept ----------
I75, R75, I100, R100 = ICE_S[75], REG_S[75], ICE_S[100], REG_S[100]
s = new_slide('13 · Cruise shield', 'Shield the flight with Moon ice or Moon regolith',
              'The two cruises deliver most of the dose, so this is where a shield pays. The idea: flat bags of material from the Moon, strapped outside the '
              '4.5 by 4.5 by 9 metre crew module on its four long walls. The two small end caps stay open for engines and docking; from the middle of the module '
              f'they are only {pc(OPEN, 0)} of the sky. Two fillings are compared at the same 75 grams per square centimetre per wall. Ice: {I75["t"]:.2f} metres thick, '
              f'{f0(I75["mass"])} tonnes, mission dose {f0(I75["E"])} mSv. Regolith, the loose soil of the Moon: {R75["t"]:.2f} metres, {f0(R75["mass"])} tonnes, '
              f'{f0(R75["E"])} mSv. With no shield the mission is {f0(N["E"])} mSv. Regolith is denser, so the bags are thinner, and it does not melt or boil off. '
              f'Ice shields slightly better for the same mass because it contains hydrogen. Regolith here is real highland soil: the {SH["site"]} composition from the '
              'Lunar Sourcebook (Heiken, Vaniman and French 1991, Table 7.15), at the Sourcebook’s bulk density of 1.50 ± 0.05 grams per cubic centimetre for the top '
              '15 centimetres of lunar soil. Caveat: the fuel needed to push this mass to Mars and back is not modelled.', title_size=24)
ox, oy, sc_ = M + 0.35, 2.55, 0.33  # inches per metre
iw = 0.8 * sc_                      # bags drawn about 0.8 m thick (schematic)
LONG, SIDE = SH['module'][2], SH['module'][0]
text(s, M + 0.35, 2.05, 4, 0.3, f'SIDE VIEW · {LONG:g} m', size=9, font=HEAD, color=MUTE, spc=1.5)
for yy in (oy, oy + iw + SIDE * sc_):
    rect(s, ox, yy, LONG * sc_, iw, ICE, 0.55)
    for k in range(1, int(LONG)):  # one bag per metre
        rect(s, ox + k * sc_ - 0.008, yy, 0.016, iw, BG, 0.9)
mod = s.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(ox), Inches(oy + iw), Inches(LONG * sc_), Inches(SIDE * sc_))
mod.fill.solid(); mod.fill.fore_color.rgb = rgb('16161A'); mod.line.color.rgb = rgb(INK2); mod.line.width = Pt(1); mod.shadow.inherit = False
for xx in (ox, ox + LONG * sc_):
    ln = s.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Inches(xx), Inches(oy + iw), Inches(xx), Inches(oy + iw + SIDE * sc_))
    ln.line.color.rgb = rgb(RED); ln.line.width = Pt(2); ln.line.dash_style = MSO_LINE_DASH_STYLE.DASH
text(s, ox, oy + iw + SIDE * sc_ / 2 - 0.15, LONG * sc_, 0.3, 'crew module', size=11, color=INK2, align='c')
text(s, ox, oy + 2 * iw + SIDE * sc_ + 0.12, LONG * sc_, 0.45, ['bags strapped to the four long walls;', 'end caps open (dashed)'], size=11, color=MUTE, align='c', line=1.1)
ex = ox + LONG * sc_ + 0.55
text(s, ex, 2.05, 3, 0.3, f'END VIEW · {SIDE:g} m', size=9, font=HEAD, color=MUTE, spc=1.5)
side = SIDE * sc_
rect(s, ex, oy, side + 2 * iw, side + 2 * iw, ICE, 0.55)
mod = s.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(ex + iw), Inches(oy + iw), Inches(side), Inches(side))
mod.fill.solid(); mod.fill.fore_color.rgb = rgb('16161A'); mod.line.color.rgb = rgb(INK2); mod.line.width = Pt(1); mod.shadow.inherit = False
text(s, ex, oy + side + 2 * iw + 0.12, side + 2 * iw, 0.45, [f'{R75["t"]:.1f} m of regolith', f'or {I75["t"]:.1f} m of ice'], size=11, color=MUTE, align='c', line=1.1)
text(s, M + 0.35, 5.6, 6.3, 0.9, f'Open end caps: {pc(OPEN, 0)} of the sky seen from the centre.\nNo shield: {f0(N["E"])} mSv. The bags act in flight only, not on Mars.',
     size=13, color=INK2, line=1.2)
px, pw_ = 7.35, W - M - 7.35
text(s, px, 1.95, pw_, 0.3, 'AT 75 g/cm² PER WALL · FOUR LONG WALLS', size=9, font=HEAD, color=MUTE, spc=1.2)
for k, (name, r, sub) in enumerate([('LUNAR ICE', I75, f'{SH["rho"]["ice"]:g} g/cm³'), ('LUNAR REGOLITH', R75, f'highland soil · {SH["rho"]["regolith"]:g} g/cm³')]):
    y = 2.3 + k * 1.9
    panel(s, px, y, pw_, 1.75)
    text(s, px + 0.3, y + 0.22, pw_ - 0.6, 0.3, [[(name, {}), (f'  ·  {sub}', {'font': MONO, 'color': MUTE, 'spc': 0})]], size=9.5, font=HEAD, color=INK, spc=1.8)
    for i, (b, l) in enumerate([(f'{r["t"]:.2f} m', 'bag thickness'), (f'{f0(r["mass"])} t', 'total mass'), (f'{f0(r["E"])} mSv', f'mission, from {f0(N["E"])}')]):
        x = px + 0.3 + i * 1.66
        text(s, x, y + 0.66, 1.75, 0.45, b, size=22, font=MONO, color=GREEN if i == 2 else INK)
        text(s, x, y + 1.18, 1.6, 0.4, l, size=11, color=MUTE)
text(s, px, 6.15, pw_, 0.55, ['Regolith is thinner and easier to store.', 'Ice shields slightly better.'], size=13, color=INK2, line=1.15)

# ---------- 15 · cruise shield: how much ----------
GS = [r['g'] for r in SH['sweep']['ice']]
s = new_slide('14 · How much shield', '75–100 g/cm² is the knee, for either material',
              'More shield keeps helping, but each extra layer helps less. The curves show the whole-mission dose against the mass per square centimetre on each '
              f'of the four long walls. At 75 to 100 grams per square centimetre, ice brings the mission from {f0(N["E"])} to {f0(I75["E"])}–{f0(I100["E"])} mSv '
              f'and regolith to {f0(R75["E"])}–{f0(R100["E"])} mSv, both under NASA’s 600 mSv career limit. Expected life lost falls from about {L["months"]:.1f} months to '
              f'{I75["months"]:.1f}–{I100["months"]:.1f} with ice and {R75["months"]:.1f}–{R100["months"]:.1f} with regolith. Per gram, regolith shields a little less than ice '
              f'({pc(R100["E"] / I100["E"] - 1, 0)} more mission dose at 100) because it has no hydrogen. But it is 1.6 times denser, so the bags are thinner '
              f'({R100["t"]:.2f} against {I100["t"]:.2f} metres) and the total mass is similar or slightly lower. Regolith here is real highland soil, the {SH["site"]} '
              'composition in the Lunar Sourcebook, Table 7.15. The kind of soil hardly matters: at 75 grams per square centimetre highland soil gives '
              f'{f0(R75["E"])} mSv, mare soil {f0(SH["alt75"]["mare"])} and pure silica {f0(SH["alt75"]["silica"])}. So bag whatever soil is at hand. '
              'Honest caveats. The model’s gain in thick shields is an upper bound: its secondary radiation is a fitted term that levels off. Full transport codes '
              'find that behind aluminium the dose equivalent reaches a minimum near 20 grams per square centimetre and then rises as neutrons and light particles '
              'build up, while behind hydrogen-rich polyethylene it roughly flattens after about 20 (Norman and colleagues 2017, NASA NTRS 20170005580). An earlier '
              'NASA Langley summary says extra mass only slightly lowers exposure beyond about 40 (Slaba and Clowdsley 2015). Those studies cover aluminium and '
              'polyethylene, not regolith or ice. The fuel to carry this mass to Mars and back is not modelled.',
              title_size=24)
cd = XyChartData()
for name, rows_ in [('Lunar ice', SH['sweep']['ice']), ('Lunar regolith (highland soil)', SH['sweep']['regolith'])]:
    se = cd.add_series(name)
    for r in rows_:
        se.add_data_point(r['g'], round(r['E'], 1))
se = cd.add_series('NASA career limit, 600 mSv')
se.add_data_point(0, 600); se.add_data_point(GS[-1], 600)
gf = s.shapes.add_chart(XL_CHART_TYPE.XY_SCATTER_LINES, Inches(M), Inches(1.9), Inches(7.4), Inches(4.6), cd)
ch = gf.chart
style_chart(ch); quiet_axes(ch, grid=True)
ch.category_axis.minimum_scale = 0; ch.category_axis.maximum_scale = GS[-1]; ch.category_axis.major_unit = 50
ch.category_axis.tick_labels.font.name = MONO; ch.category_axis.tick_labels.font.size = Pt(10); ch.category_axis.tick_labels.font.color.rgb = rgb(MUTE)
ch.value_axis.minimum_scale = 0; ch.value_axis.maximum_scale = 800; ch.value_axis.major_unit = 200
ch.has_legend = True; ch.legend.position = XL_LEGEND_POSITION.TOP; ch.legend.include_in_layout = False
ch.legend.font.size = Pt(11); ch.legend.font.color.rgb = rgb(INK2)
# the two materials differ in line style and marker shape as well as in shade
for se, c, wdt, dash, mk in zip(ch.plots[0].series, [INK, MUTE, RED], [2.75, 2.25, 1.25],
                                [MSO_LINE_DASH_STYLE.SOLID, MSO_LINE_DASH_STYLE.DASH, MSO_LINE_DASH_STYLE.SQUARE_DOT],
                                [XL_MARKER_STYLE.CIRCLE, XL_MARKER_STYLE.SQUARE, XL_MARKER_STYLE.NONE]):
    se.format.line.color.rgb = rgb(c); se.format.line.width = Pt(wdt); se.format.line.dash_style = dash; se.smooth = False
    se.marker.style = mk
    if mk != XL_MARKER_STYLE.NONE:
        se.marker.size = 7
        se.marker.format.fill.solid(); se.marker.format.fill.fore_color.rgb = rgb(c if mk == XL_MARKER_STYLE.CIRCLE else BG)
        se.marker.format.line.color.rgb = rgb(c)
text(s, M, 6.5, 7.4, 0.25, 'Shield on each of the four long walls, g/cm². Whole-mission effective dose, mSv', size=10, color=DIM)
text(s, M, 6.76, 7.6, 0.25, f'At 75 g/cm²: highland soil {f0(R75["E"])}, silica only {f0(SH["alt75"]["silica"])}, mare soil {f0(SH["alt75"]["mare"])} mSv: '
                            'the choice of soil hardly matters.', size=10.5, color=INK2)
px = 8.35
panel(s, px, 1.95, W - M - px, 4.6)
tcols = [0.85, 0.95, 0.9, 1.08]
for k, (name, tab, rho) in enumerate([('LUNAR ICE', ICE_S, SH['rho']['ice']), ('HIGHLAND SOIL', REG_S, SH['rho']['regolith'])]):
    by = 2.2 + k * 1.85
    if k == 0:
        rect(s, px + 0.3, by + 0.085, 0.34, 0.035, INK)
    else:
        ln = s.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Inches(px + 0.3), Inches(by + 0.1), Inches(px + 0.64), Inches(by + 0.1))
        ln.line.color.rgb = rgb(MUTE); ln.line.width = Pt(2.25); ln.line.dash_style = MSO_LINE_DASH_STYLE.DASH
    text(s, px + 0.78, by, 3.55, 0.25, [[(name, {}), (f'  ·  {rho:g} g/cm³', {'font': MONO, 'color': MUTE, 'spc': 0})]], size=9.5, font=HEAD, color=INK, spc=1.8)
    for j, hname in enumerate(['g/cm²', 'Thick', 'Mass', 'Mission']):
        text(s, px + 0.3 + sum(tcols[:j]), by + 0.36, tcols[j], 0.22, hname.upper(), size=8, font=HEAD, color=MUTE, spc=1.2)
    for i, g in enumerate((50, 75, 100)):
        r, y = tab[g], by + 0.7 + i * 0.36
        rect(s, px + 0.3, y - 0.07, W - M - px - 0.6, 0.01, 'FFFFFF', 0.1)
        for j, v in enumerate([str(g), f'{r["t"]:.2f} m', f'{f0(r["mass"])} t', f'{f0(r["E"])} mSv']):
            text(s, px + 0.3 + sum(tcols[:j]), y, tcols[j], 0.28, v, size=12, font=MONO, color=INK if j == 3 else INK2)
text(s, px + 0.3, 5.9, W - M - px - 0.6, 0.55, 'Upper bound in thick shields: transport codes find dose behind aluminium rising again past about 20 g/cm². This model has no such rise.',
     size=10, color=AMBER, line=1.05)

# ---------- 16 · regolith cassettes: how they would be built ----------
BAG_KG, BAGS = R75['g'] * 10, round(SH['areaM2'])  # a 1 m x 1 m bag holds g/cm2 x 10 kg; one bag per square metre of wall
s = new_slide('15 · Cassettes', 'Regolith cassettes: how they would be built',
              'This slide is design reasoning, not simulation. The model only knows the mass per square centimetre on each wall; it knows nothing about fabric, seals or '
              f'straps. A cassette is a flat fabric bag of lunar soil. At 75 grams per square centimetre a one-metre-square bag is {R75["t"]:.1f} metres deep and holds '
              f'{f0(BAG_KG)} kilograms, and the four long walls need about {BAGS} of them; that is arithmetic from the model’s wall area and the soil density. '
              'What the sources say. Fabric: the landing airbags of the Mars Exploration Rovers were protected by six layers of cloth woven from Vectran fibre '
              '(JPL press kit, jpl.nasa.gov/news/press_kits/merlandings.pdf); that makes it a candidate here, nothing more. Dust: NASA describes lunar dust as very fine, '
              'abrasive and sharp, and says it is electrically charged and clings to everything like static '
              '(nasa.gov/humans-in-space/dust-an-out-of-this-world-problem). Soil: the Lunar Sourcebook defines lunar soil as the part of the regolith finer than one centimetre. '
              'Escape velocity is 2.38 kilometres per second from the Moon and 11.2 from Earth (NASA NSSDC fact sheets). Supply: the Interlune excavator figure, about 100 '
              'tonnes of regolith an hour, is the company’s design target for a full-scale prototype built with Vermeer, as reported by space.com on 19 May 2025; it is not a '
              'demonstrated rate. Sealing, strapping, keep-clear zones and assembly are our own reasoning with no source. The one result here that does come from the model: '
              f'leaving the bags in Mars orbit makes the return cruise unshielded, and the mission dose is {f0(SH["left75"])} mSv instead of {f0(R75["E"])}. '
              'The fuel cost of carrying the bags is not modelled.', title_size=24)
panel(s, W - M - 4.9, 0.4, 4.9, 0.36, r=0.12)
dot(s, W - M - 4.67, 0.58, 0.11, AMBER)
text(s, W - M - 4.5, 0.4, 4.4, 0.36, 'DESIGN REASONING, NOT SIMULATED', size=8.5, font=HEAD, color=AMBER, spc=1.4, anchor='m')
cas = [('Bag and fabric', f'A flat bag, 1 × 1 m, filled {R75["t"]:.1f} m deep: {f0(BAG_KG)} kg each, about {BAGS} for the four long walls. '
                          'A candidate fabric: woven Vectran, the cloth that protected the Mars rover landing airbags.'),
       ('Sealing', 'Lunar dust is very fine, abrasive and clings like static (NASA). So: a dust-tight liner, and a rolled, clamped or heat-sealed fill end. '
                   'Fill on the Moon, in vacuum, so no gas is trapped.'),
       ('Tethering, keep-clear', 'Webbing straps to hard points, or a net over the bags, sized for engine burns. Keep clear of thrusters, radiators, '
                                 'solar arrays, docking ports and windows. So the end caps stay open.'),
       ('Supply', 'Interlune’s full-scale prototype excavator, built with Vermeer, is designed for about 100 t of regolith an hour (company target). '
                  f'At that rate {f0(R75["mass"])} t is under two hours of digging.'),
       ('Assembly in lunar orbit', 'Lunar soil is the part of the regolith finer than 1 cm; leave larger rocks out. Escape velocity is 2.38 km/s from the Moon, '
                                   '11.2 from Earth. Attach by robot arm or spacewalk before departure.'),
       ('Do not leave them at Mars', f'Dropping the bags in Mars orbit saves return fuel, but the return cruise is then unshielded: {f0(SH["left75"])} mSv '
                                     f'instead of {f0(R75["E"])} (model, 75 g/cm²). Keep them on, or re-attach.')]
assert R75['mass'] / 100 < 2
cw, chh = (W - 2 * M - 2 * 0.3) / 3, 2.3
for i, (t, b) in enumerate(cas):
    x, y = M + (i % 3) * (cw + 0.3), 1.95 + (i // 3) * (chh + 0.2)
    panel(s, x, y, cw, chh)
    dot(s, x + 0.38, y + 0.45, 0.12, GREEN if i == 5 else INK2)
    text(s, x + 0.6, y + 0.3, cw - 0.8, 0.35, t, size=15, bold=True)
    text(s, x + 0.3, y + 0.82, cw - 0.6, 1.4, b, size=12, color=INK2, line=1.13)

# ---------- 17 · what it would take ----------
CR, CI = SH['comb']['regolith'], SH['comb']['ice']
s = new_slide('16 · What it would take', 'Under the limit: shield in flight, rock on Mars',
              f'Two shields together, in one simulation: regolith bags at 100 grams per square centimetre on the four long walls for both cruises, and two metres of '
              f'regolith over the habitat on Mars. The default mission falls from {f0(N["E"])} mSv to {f0(R100["E"])} with the bags alone, and to {f0(CR)} with both. '
              f'With ice bags instead the figures are {f0(I100["E"])} and {f0(CI)}. Burying the habitat alone gives {f0(SW[300]["mission"])}. All of these are under NASA’s '
              '600 mSv career limit. Caveats: at 100 grams per square centimetre the flight-shield gain is an upper bound, because the model only approximates neutron build-up '
              f'in thick shields; the fuel to carry about {f0(R100["mass"])} tonnes of bags to Mars and back is not modelled. The flight bags are real lunar highland soil '
              '(Lunar Sourcebook, Table 7.15); the cover over the Mars habitat is Martian soil, still modelled as plain silica, SiO2, as a stand-in. '
              'The other levers are timing and speed: flying near solar maximum and shortening the transits both help, while a thicker aluminium hull barely does, '
              'because it trades iron nuclei for secondary radiation.', title_size=24)
cd = CategoryChartData()
cd.categories = ['Default mission', '+ regolith bags in flight (100 g/cm²)', '+ 2 m of regolith on Mars']
cd.add_series('mSv', [round(N['E']), round(R100['E']), round(CR)])
gf = s.shapes.add_chart(XL_CHART_TYPE.BAR_CLUSTERED, Inches(M), Inches(2.25), Inches(7.3), Inches(3.4), cd)
ch = gf.chart
style_chart(ch); quiet_axes(ch, grid=False, val_visible=False)
ch.has_legend = False; ch.category_axis.reverse_order = True
ch.value_axis.minimum_scale = 0; ch.value_axis.maximum_scale = 900
pl = ch.plots[0]; pl.gap_width = 50; pl.has_data_labels = True
dl = pl.data_labels; dl.number_format = '0" mSv"'; dl.number_format_is_linked = False; dl.position = XL_LABEL_POSITION.OUTSIDE_END
dl.font.size = Pt(12); dl.font.name = MONO; dl.font.color.rgb = rgb(INK)
for i, c in enumerate([RED, AMBER, GREEN]):
    pt = pl.series[0].points[i]; pt.format.fill.solid(); pt.format.fill.fore_color.rgb = rgb(c)
text(s, M, 1.95, 7.3, 0.3, 'WHOLE-MISSION EFFECTIVE DOSE · NASA LIMIT 600 mSv', size=9, font=HEAD, color=MUTE, spc=1.2)
text(s, M, 5.8, 7.3, 0.7, f'One simulation with both shields. With ice bags instead of regolith: {f0(I100["E"])}, then {f0(CI)} mSv. '
                          'Fuel to carry the bags is not modelled.', size=11, color=DIM, line=1.1)
px = 8.35
panel(s, px, 1.95, W - M - px, 4.6)
text(s, px + 0.3, 2.2, 4, 0.3, 'OTHER LEVERS · WHOLE MISSION', size=9.5, font=HEAD, color=MUTE, spc=1.8)
lev = [('625', 'fly at solar maximum (1,439 at minimum)'), ('506', '90-day transits instead of 180'),
       ('592', '40 g/cm² polyethylene hull'), ('662', '40 g/cm² aluminium hull: barely helps')]
for i, (b, l) in enumerate(lev):
    y = 2.7 + i * 0.92
    rect(s, px + 0.3, y - 0.14, W - M - px - 0.6, 0.01, 'FFFFFF', 0.1)
    text(s, px + 0.3, y, 1.1, 0.4, b, size=20, font=MONO, color=INK)
    text(s, px + 1.4, y + 0.04, W - M - px - 1.65, 0.75, l, size=12, color=MUTE, line=1.1)

# ---------- 18 · limits ----------
s = new_slide('17 · Limits', 'What this model cannot tell you',
              'Eight things to keep in mind. The 84% secondary share is fitted, not transported, so the split between primaries and secondaries is the weakest number. '
              'Geometry is one-dimensional, the thresholds are conventional ones, risk is assumed linear with no threshold, and nobody has measured how heavy ions '
              'harm blood vessels or the human brain. Two limits belong to the flight shield. First, the fuel needed to push '
              f'{f0(R75["mass"])} to {f0(I100["mass"])} tonnes of ice or regolith to '
              'Mars and back is not modelled, so the shield looks cheaper here than it is. Second, neutrons build up inside thick shields. Full transport codes find that '
              'behind aluminium the dose equivalent has a minimum near 20 grams per square centimetre and then rises (Norman and colleagues 2017, NASA NTRS 20170005580); '
              'those studies did not cover regolith or ice. This model has no such rise, so its gain in thick shields is an upper bound. '
              'This is a physics argument, not medical clearance.')
lim = [('Secondaries fitted', 'The 84% share is fitted to Curiosity, not transported. Full codes give heavy ions more.'),
       ('One-dimensional', 'Organs sit at one depth in a slab; real bodies are shielded differently from every side.'),
       ('Thresholds', 'First-effect thresholds are ICRP 118 values; limits are NASA-STD-3001. Organ failure doses are illustrative, with no source.'),
       ('Linear, no threshold', 'Risk is proportional to dose all the way down. Debated below about 0.5 Gy.'),
       ('Heavy-ion RBE unknown', 'No measured heavy-ion RBE for blood vessels, and no human coefficient for the brain.'),
       ('Shield mass not costed', f'The fuel to push {f0(R75["mass"])}–{f0(I100["mass"])} t of bags to Mars and back is not modelled.'),
       ('Neutron build-up', 'Codes find dose behind aluminium rising past about 20 g/cm². Not in this model: thick-shield gains are an upper bound.'),
       ('Not medical clearance', 'A physics argument about odds. Check limits against NASA-STD-3001.')]
cw, chh = (W - 2 * M - 3 * 0.25) / 4, 2.2
for i, (t, b) in enumerate(lim):
    x, y = M + (i % 4) * (cw + 0.25), 1.95 + (i // 4) * (chh + 0.3)
    panel(s, x, y, cw, chh)
    dot(s, x + 0.36, y + 0.42, 0.12, AMBER if i < 7 else RED)
    text(s, x + 0.56, y + 0.3, cw - 0.7, 0.5, t, size=13, bold=True, line=1.05)
    text(s, x + 0.28, y + 0.95, cw - 0.56, 1.15, b, size=12, color=INK2, line=1.15)

# ---------- 19 · sources ----------
INTERLUNE = 'https://www.space.com/astronomy/moon/moon-mining-machine-interlune-unveils-helium-3-harvester-prototype-photo'
s = new_slide('18 · Sources', 'Sources',
              'The model leans on measured data at every step: Mewaldt for the abundances, Curtis and Letaw for cell-hit rates, Curiosity for the cruise and surface doses, '
              'and Little and Cucinotta for the late effects. Lunar soil compositions are from the Lunar Sourcebook (Heiken, Vaniman and French, editors, 1991), chapter 7, '
              'Table 7.15, and its bulk density from chapter 9: lpi.usra.edu/publications/books/lunar_sourcebook . Mean excitation energies are from the NIST STAR database: '
              'physics.nist.gov/cgi-bin/Star/compos.pl . The thick-shield caveat rests on Norman, Clowdsley, Slaba, Heilbronn, Zeitlin and colleagues, “Early Results from the '
              'Advanced Radiation Protection Thick GCR Shielding Project”, conference paper, Applied Space Environments Conference 2017, Huntsville, Alabama, 15–19 May 2017, '
              'https://ntrs.nasa.gov/citations/20170005580 , and on Slaba and Clowdsley, “Radiation Hazard for Deep Space Human Exploration”, slides, 7th Space Weather and '
              'NASA Robotic Mission Ops Workshop, Goddard Space Flight Center, 29–30 September 2015. The regolith supply figure is a company design target reported for the '
              f'Interlune and Vermeer prototype excavator: {INTERLUNE} . The full list with links is in the README and the Paper view.')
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
       ('Slaba & Clowdsley 2015', 'Radiation Hazard for Deep Space Human Exploration · NASA Langley slides'),
       ('Heiken, Vaniman & French (eds.) 1991', 'Lunar Sourcebook · Table 7.15 soil compositions; chapter 9 bulk density'),
       ('NIST STAR database', 'Mean excitation energies of the elements and silicon dioxide'),
       ('Interlune & Vermeer 2025', 'Prototype lunar regolith excavator, about 100 t per hour (design target)')]
half = (W - 2 * M - 0.4) / 2
for i, (a, b) in enumerate(src):
    x, y = M + (i // 7) * (half + 0.4), 1.95 + (i % 7) * 0.635
    rect(s, x, y - 0.08, half, 0.01, 'FFFFFF', 0.1)
    text(s, x, y, half, 0.26, a, size=13, bold=True)
    text(s, x, y + 0.27, half, 0.26, b, size=11.5, color=MUTE)
text(s, M, 6.42, W - 2 * M, 0.25, 'Also: Usoskin 2005, Letaw 1983, Westfall 1979, Reames 1995/2014, Feynman 1993, Glover 2008, Cucinotta 2020, Parihar 2015, NASA CNS report 2016. Full list in the Paper view.', size=10, color=DIM)
text(s, M, 6.68, W - 2 * M, 0.22, 'Interlune: ' + INTERLUNE.replace('https://www.', ''), size=9, font=MONO, color=DIM)

assert _n[0] == TOTAL, _n[0]
cp = prs.core_properties  # the default template carries its creator's name: replace it
cp.author, cp.title, cp.last_modified_by = AUTHORS, 'Iron Rain', ''
prs.save(OUT)
print(f'{os.path.basename(OUT)}  {os.path.getsize(OUT) / 1024:.0f} KB  {TOTAL} slides')
