// Lunar-ice shielding study: node ice.js
// Tether ice outside the crew module on some of its faces, fly the default Moon/Earth -> Mars -> back mission
// (DEFAULTS in sim-core.js), and see how much the cruise dose, heavy-ion hits and cancer risk drop.
// Uses only the model's own transport (sim-core.js physics.march / organTallies, the Curiosity-fitted
// secondary closure) and its own mission engine (simulate / monteCarlo). Prints tables, writes ice-results.json.
//
// Method
//  1. For each source spectrum (GCR at every PHI_GRID modulation potential + phi 400; solar-storm spectra at every
//     R0_GRID value) march the flux through ice (= water composition) in 0.5 g/cm2 steps, and at each point of a
//     grid of ice path lengths L (0..LMAX g/cm2) take a copy through the 20 g/cm2 aluminium hull and then the
//     seven organ depths: table[L] = organ tallies behind (ice L + hull). Storm spectra also get a shelter copy
//     (+20 g/cm2 polyethylene), as the model does.
//  2. Geometry: the crew member sits at the centre of a box-shaped module. Ice is a uniform layer of the given
//     areal density on the chosen faces; the blocks fill the edges/corners between covered faces, so the ice is
//     (outer box) minus (module box). For ~40 000 equal-solid-angle directions the ice path is
//     exit(outer box) - exit(module box), exact for a ray from the centre; it reduces to t/cos(theta) on a face
//     and to 0 through an open face. Cosmic rays are isotropic, so the cabin dose is the solid-angle average
//     of table[L(direction)] (linear interpolation in L).
//     This is the direction-resolved straight-ahead slab approximation used by ray-by-ray shielding codes (each
//     ray is treated as if it crossed an infinite slab of its own path length).
//  3. The averaged organ tallies replace the transit tables (gcrTransit, sepTransit, sepShelter) of the model's
//     own environment; the Mars-surface tables are untouched (the ice stays with the ship in orbit), and the
//     mission is flown with simulate() (seed of the default run) and monteCarlo() (common random numbers).
//     A second environment with the surface tables zeroed gives the cruise-only dose.
// yagni: the 20 g/cm2 hull is taken at normal incidence for every ray, exactly as the model's baseline does,
//   so "no ice" reproduces the default 734 mSv run. A real hull is thicker at slant; upgrade path: put the hull in
//   the ray trace as an inner shell like the ice.
// yagni: one crew position (module centre), empty module (no racks, tanks, other crew). Off-centre positions see
//   the nearest open face at a larger solid angle; upgrade path: average over a grid of crew positions.
// yagni: straight-ahead transport per ray; neutrons and other secondaries scattered sideways into the cabin are
//   not followed (the model's secondary closure is a fitted build-up that saturates by ~10 g/cm2). See caveats.
'use strict';
const fs = require('fs');
const S = require('./sim-core.js');
const P = S.physics, f = P.fields, DAY = 86400, p = S.DEFAULTS;
const ORG = S.ORGANS, NO = ORG.length, BRAIN = ORG.findIndex((o) => o.key === 'brain'), NS = S.SPECIES.length;
const KT = f.SPF + NS;
const ICE_RHO = 0.92; // g/cm3
const NUCLEUS_CM2 = p.nucleusArea * 1e-8;
const HULL = [[p.shieldMaterial, p.shieldThickness]];
const SHELTER = HULL.concat([['polyethylene', p.shelterExtra]]);
const MC_RUNS = 200, MC_SEED = 1000;
const SWEEP = [0, 10, 25, 50, 75, 100, 150, 200, 300, 500]; // g/cm2 of ice per covered face
let failed = 0;
const check = (name, ok, detail) => { if (!ok) failed++; console.log(`${ok ? 'PASS' : 'FAIL'}  ${name}${detail ? '  ' + detail : ''}`); };

// ---------- 1. transport tables vs ice path length ----------
const LMAX = 1600;
const LGRID = [];
for (let x = 0; x <= LMAX; x += Math.max(1, Math.min(25, 0.08 * x))) LGRID.push(+x.toFixed(3));
if (LGRID[LGRID.length - 1] < LMAX) LGRID.push(LMAX);
const clone = (F) => { const c = F.map((a) => Float64Array.from(a)); c.x = F.x; return c; };
function marchIce(F, X, step) { while (X > 1e-12) { const d = Math.min(X, 40); P.march(F, 'water', d, step || 0.5); X -= d; } return F; }
function iceTables(makeF, tails, cal) {
  const F = makeF(), out = tails.map(() => []);
  let cur = 0;
  for (const L of LGRID) {
    marchIce(F, L - cur); cur = L;
    tails.forEach((tail, i) => out[i].push(P.organTallies(clone(F), tail, cal)));
  }
  return out;
}
const t0 = Date.now();
const cal = !!p.secondaries, ions = p.sepIons;
const PHIS = S.PHI_GRID.includes(400) ? S.PHI_GRID.slice() : S.PHI_GRID.concat([400]);
const gcrTab = {}; for (const phi of PHIS) gcrTab[phi] = iceTables(() => P.gcrSpectrum(phi), [HULL], cal)[0];
const R0S = S.R0_GRID;
const sepTab = R0S.map((r0) => iceTables(() => P.sepSpectrum(r0, ions), [HULL, SHELTER], false));
console.log(`transport tables: ${LGRID.length} ice depths x (${PHIS.length} GCR + ${R0S.length} storm spectra) in ${((Date.now() - t0) / 1000).toFixed(1)} s`);

// ---------- 2. geometry ----------
const M = 100; // cm per m
const GEOMS = {
  A: { label: 'Module flying nose-first: ice on left, right, nose, tail; top & bottom (long faces) open', dims_m: [4.5, 4.5, 9], cover: [true, false, true],
    faces: ['left/right (4.5 x 9 m)', 'top/bottom (4.5 x 9 m)', 'nose/tail (4.5 x 4.5 m)'] },
  B: { label: 'Same module, ice on the four long walls; the two small end caps open', dims_m: [4.5, 4.5, 9], cover: [true, true, false],
    faces: ['wall pair 1 (4.5 x 9 m)', 'wall pair 2 (4.5 x 9 m)', 'end caps (4.5 x 4.5 m)'] },
  ALL6: { label: 'Same module, ice on all six faces', dims_m: [4.5, 4.5, 9], cover: [true, true, true],
    faces: ['x faces (4.5 x 9 m)', 'y faces (4.5 x 9 m)', 'z faces (4.5 x 4.5 m)'] },
  CUBE4: { label: 'Cube of the same volume (5.67 m), ice on 4 faces, 2 open', dims_m: [5.67, 5.67, 5.67], cover: [true, false, true],
    faces: ['x faces', 'y faces (open)', 'z faces'] },
};
// equal-solid-angle directions (Fibonacci sphere); one octant would do by symmetry, the full sphere is cheap
const NDIR = 40000, DIRS = [];
for (let i = 0; i < NDIR; i++) {
  const z = 1 - (2 * i + 1) / NDIR, r = Math.sqrt(1 - z * z), ph = i * Math.PI * (3 - Math.sqrt(5));
  DIRS.push([Math.abs(r * Math.cos(ph)), Math.abs(r * Math.sin(ph)), Math.abs(z)]);
}
const exitDist = (half, d) => { let s = Infinity, face = -1; for (let i = 0; i < 3; i++) { const v = d[i] > 0 ? half[i] / d[i] : Infinity; if (v < s) { s = v; face = i; } } return [s, face]; };
/** Solid-angle weights on LGRID for ice of `t` g/cm2 per covered face; split by the module face each ray leaves through. */
function weights(g, t) {
  const half = g.dims_m.map((d) => (d * M) / 2), tc = t / ICE_RHO, outer = half.map((h, i) => h + (g.cover[i] ? tc : 0));
  const w = [0, 1, 2].map(() => new Float64Array(LGRID.length)), omega = [0, 0, 0];
  let maxL = 0;
  for (const d of DIRS) {
    const [sIn, face] = exitDist(half, d), [sOut] = exitDist(outer, d), L = ICE_RHO * (sOut - sIn);
    if (L > maxL) maxL = L;
    let j = 0; while (j < LGRID.length - 2 && LGRID[j + 1] < L) j++;
    const u = Math.min(1, Math.max(0, (L - LGRID[j]) / (LGRID[j + 1] - LGRID[j])));
    w[face][j] += (1 - u) / NDIR; w[face][j + 1] += u / NDIR; omega[face] += 1 / NDIR;
  }
  if (maxL > LMAX) throw new Error(`ice path ${maxL.toFixed(0)} g/cm2 exceeds LMAX`);
  return { w, omega, maxL };
}
function average(tab, wv) { // tab[L][organ] -> organ tallies averaged with weights wv (one Float64Array or array of them)
  const ws = Array.isArray(wv) ? wv : [wv], out = ORG.map(() => new Float64Array(KT));
  for (const w of ws) for (let j = 0; j < w.length; j++) { const a = w[j]; if (!a) continue; for (let o = 0; o < NO; o++) { const src = tab[j][o], dst = out[o]; for (let k = 0; k < KT; k++) dst[k] += a * src[k]; } }
  return out;
}
const sumW = (W) => { const s = new Float64Array(LGRID.length); for (const w of W.w) for (let j = 0; j < s.length; j++) s[j] += w[j]; return s; };
/** Per-day transit numbers at 1 AU from organ tallies (default biology, hzeFactor 1). */
function rates(orgs) {
  let H = 0, Hh = 0, Hfe = 0;
  for (let o = 0; o < NO; o++) { const a = orgs[o], w = ORG[o].w; H += w * (a[f.HL] + a[f.HH]); Hh += w * a[f.HH]; Hfe += w * a[f.SPH + 25]; }
  const b = orgs[BRAIN];
  return {
    eff_mSv_per_day: H * DAY * 1e3, heavyIonShare: Hh / H, ironShare: Hfe / H,
    brain_Fe_hits_per_nucleus_per_year: b[f.FLU + 5] * NUCLEUS_CM2 * DAY * 365.25,
    brain_Zge3_hits_per_nucleus_per_year: (b[f.FLU + 2] + b[f.FLU + 3] + b[f.FLU + 4] + b[f.FLU + 5]) * NUCLEUS_CM2 * DAY * 365.25,
  };
}

// ---------- 3. missions ----------
const base = S.buildEnvironment(p);
check('storm table grid matches the model environment', base.sepTransit.length === P.refineStorms(sepTab.map((t) => t[0][0])).length && base.gcrTransit.length === P.refineSun(S.PHI_GRID.map((phi) => gcrTab[phi][0])).length);
const zeroLike = (grid) => grid.map((orgs) => orgs.map(() => new Float64Array(KT)));
function envFor(W, transitOnly) {
  const ws = W.w;
  const e = Object.assign({}, base, {
    gcrTransit: P.refineSun(S.PHI_GRID.map((phi) => average(gcrTab[phi], ws))),
    sepTransit: P.refineStorms(sepTab.map((t) => average(t[0], ws))),
    sepShelter: P.refineStorms(sepTab.map((t) => average(t[1], ws))),
  });
  if (transitOnly) { e.gcrSurface = zeroLike(base.gcrSurface); e.sepSurface = zeroLike(base.sepSurface); }
  return e;
}
function mission(W) {
  const env = envFor(W, false), envT = envFor(W, true);
  const run = S.simulate(p, env, p.seed, false), runT = S.simulate(p, envT, p.seed, false);
  const mc = S.monteCarlo(p, env, MC_RUNS, MC_SEED);
  return {
    cruise_eff_mSv: runT.effMSv, cruise_GCR_mSv: runT.effGcrMSv, cruise_storm_mSv: runT.effSepMSv,
    mission_eff_mSv: run.effMSv, mission_eff_mSv_MC_median: mc.effMedian, mission_eff_mSv_MC_p95: mc.eff95,
    cancer_REID_pct_MC_mean: 100 * mc.reidMean,
    brain_Fe_hits_per_nucleus_mission: run.organs[BRAIN].hitFe, brain_Zge3_hits_per_nucleus_mission: run.organs[BRAIN].hitHZE,
    brain_Fe_hits_per_nucleus_cruise: runT.organs[BRAIN].hitFe, brain_Zge3_hits_per_nucleus_cruise: runT.organs[BRAIN].hitHZE,
    fe_nuclei_through_body_mission: run.feThroughBody,
  };
}
function massT(g, t) { // tonnes of ice: total (outer box minus module) and the plain slab on each covered face
  const d = g.dims_m, tm = t / ICE_RHO / 100, o = d.map((x, i) => x + (g.cover[i] ? 2 * tm : 0));
  const total = (o[0] * o[1] * o[2] - d[0] * d[1] * d[2]) * ICE_RHO;
  const face = (i) => (g.cover[i] ? d[(i + 1) % 3] * d[(i + 2) % 3] * tm * ICE_RHO : 0);
  return { total_t: total, perFaceSlab_t: [0, 1, 2].map(face), edgeCornerFill_t: total - 2 * (face(0) + face(1) + face(2)) };
}

const results = {}, baseRun = S.simulate(p, base, p.seed, false), baseMC = S.monteCarlo(p, base, MC_RUNS, MC_SEED);
for (const [key, g] of Object.entries(GEOMS)) {
  results[key] = [];
  for (const t of SWEEP) {
    const W = weights(g, t), all = sumW(W);
    const r400 = rates(average(gcrTab[400], all)), r1000 = rates(average(gcrTab[1000], all));
    const openFaces = [0, 1, 2].filter((i) => !g.cover[i]);
    const leak400 = openFaces.length ? rates(average(gcrTab[400], openFaces.map((i) => W.w[i]))).eff_mSv_per_day / r400.eff_mSv_per_day : 0;
    results[key].push({ t, W, r400, r1000, leak400, mass: massT(g, t), m: mission(W), openOmega: openFaces.reduce((s, i) => s + W.omega[i], 0), maxL: W.maxL });
  }
}

// ---------- checks ----------
const A0 = results.A[0];
check('no ice reproduces the default mission (mSv)', Math.abs(A0.m.mission_eff_mSv - baseRun.effMSv) < 1e-6 * baseRun.effMSv, `${A0.m.mission_eff_mSv.toFixed(2)} vs ${baseRun.effMSv.toFixed(2)}`);
check('no ice reproduces the default Monte Carlo REID', Math.abs(A0.m.cancer_REID_pct_MC_mean - 100 * baseMC.reidMean) < 1e-9);
check('cube: open faces subtend 1/3 of the sky', Math.abs(results.CUBE4[0].openOmega - 1 / 3) < 0.003, results.CUBE4[0].openOmega.toFixed(4));
{ // rectangle solid angle, exact: end cap a x b at distance d, Omega = 4 asin(ab / sqrt((a^2+4d^2)(b^2+4d^2)))
  const a = 4.5, d = 4.5, cap = (4 * Math.asin((a * a) / (a * a + 4 * d * d))) / (4 * Math.PI);
  check('4.5x4.5x9 m box: end caps solid angle vs analytic', Math.abs(results.B[0].openOmega - 2 * cap) < 0.003, `${results.B[0].openOmega.toFixed(4)} vs ${(2 * cap).toFixed(4)}`);
}
{ // ice path on a face is t/cos(theta): a ray 30 deg off the left-face normal, 10 g/cm2 of ice
  const g = GEOMS.A, half = g.dims_m.map((d) => (d * M) / 2), tc = 10 / ICE_RHO, d = [Math.cos(Math.PI / 6), 0, Math.sin(Math.PI / 6)];
  const L = ICE_RHO * (exitDist(half.map((h, i) => h + (g.cover[i] ? tc : 0)), d)[0] - exitDist(half, d)[0]);
  check('ice path = t / cos(theta) on a covered face', Math.abs(L - 10 / Math.cos(Math.PI / 6)) < 1e-9, `${L.toFixed(3)} g/cm2`);
}
{ // step-size convergence of the ice march at 300 g/cm2
  const e = (step) => { const F = marchIce(P.gcrSpectrum(400), 300, step); const o = P.organTallies(F, HULL, cal); let H = 0; for (let k = 0; k < NO; k++) H += ORG[k].w * (o[k][f.HL] + o[k][f.HH]); return H; };
  const a = e(0.5), b = e(0.25);
  check('ice march converged (0.5 vs 0.25 g/cm2 steps, 300 g/cm2)', Math.abs(a / b - 1) < 0.01, `${(100 * (a / b - 1)).toFixed(2)}%`);
}

// ---------- print ----------
const fx = (v, n) => (v == null ? '-' : v.toFixed(n));
const pad = (s, n) => String(s).padStart(n);
function table(key) {
  const g = GEOMS[key];
  console.log(`\n== ${key}: ${g.label}; module ${g.dims_m.join(' x ')} m, crew at centre, + 20 g/cm2 Al hull ==`);
  console.log(`open faces subtend ${(100 * results[key][0].openOmega).toFixed(1)}% of the sky -> best possible cut in cruise dose ~${(100 * (1 - results[key][0].openOmega)).toFixed(0)}%`);
  console.log('ice/face   thick   ice mass | cruise mSv/d     Z>=3 share | leak  | 2 cruises  mission  mission MC   REID | Fe hits/nucleus  Z>=3 hits/nucleus');
  console.log(' g/cm2       m        t     | min    max      min        | open  | mSv        mSv      med   p95   %    | mission (cruise) mission (cruise)');
  for (const r of results[key]) {
    console.log(`${pad(r.t, 6)} ${pad(fx(r.t / ICE_RHO / 100, 2), 8)} ${pad(fx(r.mass.total_t, 0), 9)}   | ${pad(fx(r.r400.eff_mSv_per_day, 2), 4)}  ${pad(fx(r.r1000.eff_mSv_per_day, 2), 5)}    ${pad(fx(100 * r.r400.heavyIonShare, 0), 5)}%      | ${pad(fx(100 * r.leak400, 0), 3)}%  | ${pad(fx(r.m.cruise_eff_mSv, 0), 6)}   ${pad(fx(r.m.mission_eff_mSv, 0), 7)}  ${pad(fx(r.m.mission_eff_mSv_MC_median, 0), 6)} ${pad(fx(r.m.mission_eff_mSv_MC_p95, 0), 5)}  ${pad(fx(r.m.cancer_REID_pct_MC_mean, 2), 5)} | ${fx(r.m.brain_Fe_hits_per_nucleus_mission, 4)} (${fx(r.m.brain_Fe_hits_per_nucleus_cruise, 4)})  ${fx(r.m.brain_Zge3_hits_per_nucleus_mission, 3)} (${fx(r.m.brain_Zge3_hits_per_nucleus_cruise, 3)})`);
  }
}
for (const k of Object.keys(GEOMS)) table(k);

// knee: the first sweep thickness that already buys >= 2/3 of the cruise-dose cut available at 500 g/cm2
function knee(key) {
  const rs = results[key], d0 = rs[0].m.cruise_eff_mSv, dEnd = rs[rs.length - 1].m.cruise_eff_mSv;
  return rs.find((r) => (d0 - r.m.cruise_eff_mSv) >= (2 / 3) * (d0 - dEnd));
}
// equal mass: 6-sided thickness with the same ice mass as 4-sided layout B (and A) at its knee
function equalMass6(mass) { let lo = 0, hi = 500; for (let i = 0; i < 50; i++) { const mid = (lo + hi) / 2; if (massT(GEOMS.ALL6, mid).total_t < mass) lo = mid; else hi = mid; } return lo; }
const eqm = {};
console.log('\n== knee of the curve (first thickness with >= 2/3 of the cut available at 500 g/cm2) and equal-mass comparison ==');
for (const key of ['A', 'B', 'ALL6']) {
  const k = knee(key), out = { knee_ice_gcm2_per_face: k.t, knee_ice_m: k.t / ICE_RHO / 100, knee_mass_t: k.mass.total_t, knee_cruise_eff_mSv: k.m.cruise_eff_mSv, knee_mission_eff_mSv: k.m.mission_eff_mSv };
  if (key !== 'ALL6') {
    const t6 = equalMass6(k.mass.total_t), W = weights(GEOMS.ALL6, t6), m6 = mission(W);
    Object.assign(out, { sameMass_6sided_ice_gcm2: t6, sameMass_6sided_cruise_eff_mSv: m6.cruise_eff_mSv, sameMass_6sided_mission_eff_mSv: m6.mission_eff_mSv });
  }
  eqm[key] = out;
  console.log(`${key}: knee ${k.t} g/cm2 (${out.knee_ice_m.toFixed(2)} m, ${k.mass.total_t.toFixed(0)} t) -> cruises ${k.m.cruise_eff_mSv.toFixed(0)} mSv, mission ${k.m.mission_eff_mSv.toFixed(0)} mSv` +
    (out.sameMass_6sided_ice_gcm2 != null ? `; same ${k.mass.total_t.toFixed(0)} t spread on 6 faces = ${out.sameMass_6sided_ice_gcm2.toFixed(0)} g/cm2 -> cruises ${out.sameMass_6sided_cruise_eff_mSv.toFixed(0)} mSv, mission ${out.sameMass_6sided_mission_eff_mSv.toFixed(0)} mSv` : ''));
}

// ---------- JSON ----------
const json = {
  about: {
    question: 'Lunar polar ice tethered outside a Moon/Earth -> Mars -> back crew module on 4 of 6 faces: how much ice per face, and what does it buy?',
    model: 'SandyMars sim-core.js: 28 GCR elements H-Ni, force-field modulation, Bethe stopping + nuclear attenuation + charge-conserving fragmentation, secondary closure fitted to MSL/RAD cruise; organ tallies at 7 depths; ICRP-60 quality factors; effective dose = organ-weighted dose equivalent.',
    mission: { departure: p.departure, cruiseOut_days: p.tofOut, marsStay_days: p.stayDays, cruiseBack_days: p.tofBack, crew: p.crew, hull: `${p.shieldThickness} g/cm2 ${p.shieldMaterial}`, marsHabitat: `${p.habThickness} g/cm2 regolith under ${p.atmColumn} g/cm2 CO2` },
    method: 'Transport tables vs ice path length (ice = water, 0.92 g/cm3, outside the hull), then solid-angle average over 40 000 isotropic directions from the module centre with the exact ray path through the ice (outer box minus module box). The averaged tallies replace the transit tables of the model environment; the mission is then flown with simulate() (default seed) and monteCarlo() (200 runs). Ice shields only the two cruises; the Mars stay is unchanged. Straight-ahead slab transport per ray.',
    units: 'ice_gcm2_per_face = areal density on each covered face (g/cm2); ice_thickness_m = that / 0.92 / 100; masses in metric tonnes; doses are effective dose (mSv); per-day rates are GCR only, at 1 AU, crew at module centre; hits = cell-nucleus (100 um2) traversals in the brain (6 g/cm2 tissue depth); REID = lifetime risk of radiation-induced fatal cancer, Monte Carlo mean (%).',
    caveats: [
      'Secondary radiation (neutrons, target fragments) is a fitted build-up term that saturates by ~10 g/cm2 and then falls off with the primary nucleon flux. In metre-thick ice real neutron build-up is larger, so the model likely overstates the benefit at very large thickness (hundreds of g/cm2); below ~100 g/cm2 the shape is closer to transport-code results.',
      'Straight-ahead approximation per ray; no side-scattered neutrons from the ice into the open faces.',
      'Hull at normal incidence on every ray (as the model baseline); one crew position at the centre of an empty module.',
      'Fragmentation cross-sections are parameterised, not a nuclear database; solar-storm dose uses the model storm statistics.',
    ],
  },
  geometries: Object.fromEntries(Object.entries(GEOMS).map(([k, g]) => [k, {
    label: g.label, module_dims_m: g.dims_m, faces_by_axis: g.faces, covered_by_axis: g.cover,
    solidAngleFraction_by_axis: results[k][0].W.omega.map((x) => +x.toFixed(4)), openFaces_solidAngleFraction: +results[k][0].openOmega.toFixed(4),
    bestPossibleCruiseDoseCut_pct_ifIceWereInfinite: +(100 * (1 - results[k][0].openOmega)).toFixed(1),
  }])),
  baseline_noIce: { mission_eff_mSv: baseRun.effMSv, cancer_REID_pct_MC_mean: 100 * baseMC.reidMean, mc_runs: MC_RUNS },
  sweep: Object.fromEntries(Object.entries(results).map(([k, rs]) => [k, rs.map((r) => ({
    ice_gcm2_per_face: r.t, ice_thickness_m: +(r.t / ICE_RHO / 100).toFixed(3),
    ice_mass_total_t: +r.mass.total_t.toFixed(1), ice_mass_slab_per_face_by_axis_t: r.mass.perFaceSlab_t.map((x) => +x.toFixed(1)), ice_mass_edgeCornerFill_t: +r.mass.edgeCornerFill_t.toFixed(1),
    maxIcePath_gcm2: +r.maxL.toFixed(0),
    cruise_GCR_eff_mSv_per_day_solarMin_phi400: +r.r400.eff_mSv_per_day.toFixed(4), cruise_GCR_eff_mSv_per_day_solarMax_phi1000: +r.r1000.eff_mSv_per_day.toFixed(4),
    heavyIon_Zge3_share_of_eff_dose_solarMin: +r.r400.heavyIonShare.toFixed(4), heavyIon_Zge3_share_of_eff_dose_solarMax: +r.r1000.heavyIonShare.toFixed(4),
    iron_share_of_eff_dose_solarMin: +r.r400.ironShare.toFixed(4),
    brain_Fe_hits_per_nucleus_per_year_solarMin: +r.r400.brain_Fe_hits_per_nucleus_per_year.toFixed(5), brain_Zge3_hits_per_nucleus_per_year_solarMin: +r.r400.brain_Zge3_hits_per_nucleus_per_year.toFixed(4),
    openFaceLeak_share_of_remaining_cruise_dose_solarMin: +r.leak400.toFixed(4),
    cruiseDoseCut_vs_noIce_pct: +(100 * (1 - r.m.cruise_eff_mSv / rs[0].m.cruise_eff_mSv)).toFixed(1),
    ...Object.fromEntries(Object.entries(r.m).map(([a, v]) => [a, +v.toPrecision(5)])),
  }))])),
  knee_and_equalMass: eqm,
  literature: [
    { source: 'Norman, Clowdsley, Slaba et al., Early Results from the Advanced Radiation Protection Thick GCR Shielding Project (NASA NTRS 20170005580)', url: 'https://ntrs.nasa.gov/api/citations/20170005580/downloads/20170005580.pdf',
      finding: 'With forward-backward neutrons and pion/EM cascades, HZETRN and four Monte Carlo codes find dose equivalent behind aluminium has a minimum near 20 g/cm2 and rises beyond it (neutron build-up). Polyethylene (hydrogen-rich, like ice) does not rise, but "the dose equivalent flattens out at higher depths instead of increasing". 1977 solar-minimum GCR, slab geometry with shielding before and behind the target.' },
    { source: 'Slaba & Clowdsley, Radiation Hazard for Deep Space Human Exploration (NASA LaRC, 2015 GSFC space-weather workshop slides)', url: 'https://ccmc.gsfc.nasa.gov/publicData/SWxWorkshops/2015/Slaba1_radhazard_gsfc-swrc_sep2015_tcs.pdf',
      finding: 'Older straight-ahead HZETRN: "Increased shielding (mass) only slightly decreases exposures beyond ~40 g/cm2"; newer transport: "simply adding more mass to the vehicle design can actually make the problem worse" (aluminium); the minimum is less pronounced for effective dose because body self-shielding attenuates neutrons.' },
    { comparison: 'This model keeps falling with ice depth (primary nucleons removed over ~125 g/cm2 of water and the fitted secondaries fall with them), whereas full transport for hydrogen-rich shields flattens beyond a few tens of g/cm2. Treat the model numbers above ~50 g/cm2 as an upper bound on the benefit; the 4-face leak through open faces is geometric and robust.' },
  ],
};
fs.writeFileSync(__dirname + '/ice-results.json', JSON.stringify(json, null, 1));
console.log(`\nwrote ice-results.json in ${((Date.now() - t0) / 1000).toFixed(1)} s total`);
console.log(failed ? `${failed} check(s) FAILED` : 'ice checks passed');
process.exit(failed ? 1 : 0);
