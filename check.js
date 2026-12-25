// Runnable check: node check.js
// Compares the model against published measurements and reference physics. Exits non-zero if any check fails.
const S = require('./sim-core.js');
const P = S.physics, f = P.fields, DAY = 86400;
let failed = 0;
function check(name, value, lo, hi, note) {
  const ok = value >= lo && value <= hi;
  if (!ok) failed++;
  console.log(`${ok ? 'PASS' : 'FAIL'}  ${name.padEnd(52)} ${String(+value.toPrecision(4)).padStart(10)}  [${lo} .. ${hi}]${note ? '  ' + note : ''}`);
}
const H = S.SPECIES[0], Fe = S.SPECIES.find((x) => x.name === 'Fe');

console.log('\n-- reference physics --');
const tw = P.tables('water'), at = (arr, t) => { let k = 0; while (P.T[k + 1] < t) k++; const u = (t - P.T[k]) / (P.T[k + 1] - P.T[k]); return arr[k] + u * (arr[k + 1] - arr[k]); };
check('proton range in water @100 MeV (g/cm2; PSTAR 7.72)', at(tw.R[0], 100), 7.3, 8.1);
check('proton range in water @1 GeV (g/cm2; PSTAR 325)', at(tw.R[0], 1000), 300, 345);
check('Fe LET in water @1 GeV/n (keV/um; sanity range, no source)', 0.1 * P.stopping(Fe, S.MATERIALS.water, 1000), 138, 162);
check('Fe interaction length in polyethylene (g/cm2; sanity range, no source)', P.lambda(Fe, S.MATERIALS.polyethylene), 6.5, 10);

console.log('\n-- MSL/RAD cruise (Hassler 2014 Table 1: 0.48 mGy/d, 1.84 mSv/d at ~635 MV; Zeitlin 2013 supplement: shielding 30% <5, 50% 8-10, 20% >=20 g/cm2) --');
const cal = P.calibration();
console.log(`      primaries + fragments alone: ${cal.rawD.toFixed(3)} mGy/d, ${cal.rawH.toFixed(3)} mSv/d -> secondary closure fitted: cD=${cal.cD.toFixed(2)}, cH=${cal.cH.toFixed(2)}`);
check('primaries explain this share of measured dose eq.', cal.rawH / S.RAD_CRUISE.doseEq, 0.3, 1);
const radMix = (phi) => { let d = 0; for (const [w, x] of S.RAD_CRUISE.mix) { const t = P.applyCal(P.tally(P.march(P.gcrSpectrum(phi), 'aluminum', x)), true); d += w * (t[f.DL] + t[f.DH]); } return d * DAY * 1e3; };
check('dose-rate ratio phi 800 / phi 550 (0.79 from the detector-E fit of Guo 2015, 0.76 from detector B; our arithmetic)', radMix(800) / radMix(550), 0.63, 0.95, 'not fitted');

console.log('\n-- cell-nucleus hits per year, solar min, 4 g/cm2 Al + 5 g/cm2 tissue (Curtis & Letaw 1989: chance of at least one hit a year 0.49, 0.10, 0.016, 0.0099, turned into mean hits) --');
const F = P.gcrSpectrum(400);
P.march(F, 'aluminum', 4); P.march(F, 'water', 5);
const t = P.tally(F), perYear = (g) => t[f.FLU + g] * DAY * 365.25 * 100e-8;
check('protons (ref ~122 = one per 3 days)', perYear(0), 61, 244);
check('helium (ref ~12 = one per month)', perYear(1), 6, 24);
check('Z 3-9 (ref 0.67)', perYear(2), 0.5, 0.9);
check('Z 10-16 (ref 0.105)', perYear(3), 0.08, 0.14);
check('Z 17-25 (ref 0.016)', perYear(4), 0.012, 0.022);
check('iron Z 26-28 (ref 0.0099 = one per 100 years)', perYear(5), 0.0075, 0.013);
check('elements carried one by one (H to Ni)', S.SPECIES.length, 28, 28);
check('every element has a galactic abundance', S.SPECIES.filter((x) => x.ab > 0).length, 28, 28);
check('iron alone, share of the Z 26-28 hits', (t[f.SPF + 25] / (t[f.SPF + 25] + t[f.SPF + 26] + t[f.SPF + 27])), 0.9, 0.99);

console.log('\n-- Mars surface vs Curiosity/RAD (Hassler 2014: 0.21 mGy/d, 0.64 mSv/d); not fitted --');
const surf = P.surfaceTallies(() => P.gcrSpectrum(S.RAD_SURFACE.phi), { atmColumn: 21, habThickness: 0 }, true)[0];
check('surface absorbed dose (mGy/day)', (surf[f.DL] + surf[f.DH]) * DAY * 1e3, 0.21 * 0.75, 0.21 * 1.25);
check('surface dose equivalent (mSv/day)', (surf[f.HL] + surf[f.HH]) * DAY * 1e3, 0.64 * 0.75, 0.64 * 1.25);

console.log('\n-- solar modulation: solar max should cut the GCR dose --');
const eq = (phi) => { const x = P.organTallies(P.gcrSpectrum(phi), [['aluminum', 20]], true)[2]; return (x[f.HL] + x[f.HH]) * DAY * 1e3; };
check('marrow dose-eq ratio, phi 1000 / phi 400', eq(1000) / eq(400), 0.3, 0.8);
const depth = (x) => { const t = P.applyCal(P.tally(P.march(P.gcrSpectrum(400), 'aluminum', x)), true); return t[f.HL] + t[f.HH]; };
check('dose-eq behind 20 vs 5 g/cm2 Al (shielding barely helps)', depth(20) / depth(5), 0.6, 1.1);
check('free-space dose eq. at solar min (mSv/day; sanity range, no source)', depth(0) * DAY * 1e3, 2.3, 4.3);

console.log('\n-- solar storm like August 1972 (>30 MeV fluence 5e9/cm2, R0 65 MV) --');
const sep = (x, ions) => P.organTallies(P.sepSpectrum(65, ions), [['aluminum', x]], false).map((o) => (o[f.DL] + o[f.DH]) * 5e9);
check('marrow dose behind 5 g/cm2 Al (Gy; ~0.5 to blood-forming organs, Wilson et al., NTRS 20040100724)', sep(5)[2], 0.15, 0.8);
check('skin dose behind 1 g/cm2 Al (Gy; sanity range, no source)', sep(1)[0], 4, 60);
check('marrow dose behind 20 g/cm2 Al (Gy; shelter, <0.1)', sep(20)[2], 0.005, 0.1);
check('helium + heavy ions add this much to the marrow dose', sep(5)[2] / sep(5, 0)[2] - 1, 0.05, 0.25, 'He/H = 0.036 by number, Z2 = 4');
check('...and to the skin dose behind 1 g/cm2', sep(1)[0] / sep(1, 0)[0] - 1, 0.05, 0.4);

const env = S.buildEnvironment(S.DEFAULTS), m = env.mission;
{ // the dose climbs steeply with storm hardness R0, so the table the mission reads must match transport run at that R0
  const hull = [['aluminum', 20]], shelter = hull.concat([['polyethylene', 20]]), sp = (r0) => P.sepSpectrum(r0, 1);
  const eff = (orgs) => orgs.reduce((e, a, o) => e + S.ORGANS[o].w * (a[f.HL] + a[f.HH]), 0) * 1e3;
  const direct = { sepTransit: (r) => P.organTallies(sp(r), hull, false), sepShelter: (r) => P.organTallies(sp(r), shelter, false), sepSurface: (r) => P.surfaceTallies(() => sp(r), S.DEFAULTS, false) };
  for (const [k, label] of [['sepTransit', 'behind the hull'], ['sepShelter', 'in the shelter'], ['sepSurface', 'on Mars']]) {
    const err = [47, 50, 65, 70, 95, 130, 180].map((r) => S.sepEffDose(env, S.DEFAULTS, r, k) / eff(direct[k](r)) - 1);
    check(`storm table vs direct transport ${label}, worst error`, Math.max(...err.map(Math.abs)), 0, 0.005, 'was 0.6 to 1.7 at 50 MV with straight lines');
  }
  const sun = [280, 400, 520, 700, 900, 1100, 1400]; // solar levels between the 8 where transport is run
  const errS = sun.map((v) => S.gcrEffRate(env, S.DEFAULTS, v, false) / (eff(P.organTallies(P.gcrSpectrum(v), hull, true)) * DAY) - 1);
  check('cosmic-ray table vs direct transport, worst error', Math.max(...errS.map(Math.abs)), 0, 0.001, 'was 0.015 with straight lines');
  // slowing down in many small steps against the exact one-step answer, for storm protons alone (no fragments)
  const T = P.T, n = T.length, lerp = (x, X, Y) => { let lo = 0, hi = n - 1; while (hi - lo > 1) { const c = (lo + hi) >> 1; if (X[c] <= x) lo = c; else hi = c; } return Y[lo] + ((Y[hi] - Y[lo]) * (x - X[lo])) / (X[hi] - X[lo]); };
  const MP = 938.272, LT = Array.from(T, Math.log), tb = ['aluminum', 'water'].map((k) => P.tables(k)), S0 = (k, t) => Math.exp(lerp(Math.log(t), LT, tb[k].LS[0]));
  const back = (k, t, x) => Math.exp(lerp(Math.log(Math.exp(lerp(Math.log(t), LT, tb[k].LR[0])) + x), tb[k].LR[0], LT)); // energy needed x g/cm2 earlier
  const src = (t, R0) => { const R = Math.sqrt(t * (t + 2 * MP)), R30 = Math.sqrt(30 * (30 + 2 * MP)); return (Math.exp(-(R - R30) / R0) / R0) * ((t + MP) / R); };
  const worst = Math.max(...[40, 65, 110].map((R0) => {
    const F = P.sepSpectrum(R0, 0); P.march(F, 'aluminum', 20); P.march(F, 'water', 5);
    let got = 0, want = 0;
    for (let k = 0; k < n; k++) {
      const w = 0.5 * ((k < n - 1 ? T[k + 1] : T[k]) - (k ? T[k - 1] : T[k])) * tb[1].S[0][k], t1 = back(1, T[k], 5);
      if (T[k] > 5e4) continue; // the range table ends at 1e5
      const t2 = back(0, t1, 20);
      got += w * F[0][k]; want += w * src(t2, R0) * (S0(1, t1) / S0(1, T[k])) * (S0(0, t2) / S0(0, t1)) * Math.exp(-20 / tb[0].lam[0] - 5 / tb[1].lam[0]);
    }
    return Math.abs(got / want - 1);
  }));
  check('storm protons through 20 Al + 5 water vs exact, worst error', worst, 0, 0.01, 'was 0.12 with straight lines between energies');
}

console.log('\n-- trajectory --');
check('Lambert arc reaches Mars (miss, AU)', m.out.miss, 0, 1e-4);
check('Lambert arc reaches Earth on return (miss, AU)', m.back.miss, 0, 1e-4);
check('outbound departure v-infinity (km/s)', m.out.vinfDep, 2.5, 6);

console.log('\n-- default mission --');
const run = S.simulate(S.DEFAULTS, env, S.DEFAULTS.seed, true);
check('mission effective dose (mSv; sanity range, no source)', run.effMSv, 350, 1500);
check('crew deaths from acute radiation syndrome', run.deaths, 0, 0);
check('worst organ, fraction of failure dose', Math.max(...run.organs.map((o) => o.failFrac)), 0, 0.5);
const last = run.nDays, NS = S.SPECIES.length;
let ionSum = 0, secShare = 0, feShare = 0;
for (let s = 0; s <= NS; s++) ionSum += run.ion.gcr.E[s][last] + run.ion.sep.E[s][last];
secShare = run.ion.gcr.E[NS][last] / run.effMSv; feShare = run.ion.gcr.E[25][last] / run.effMSv;
check('per-element doses add up to the total (ratio)', ionSum / run.effMSv, 0.999, 1.001);
check('iron-group hits: organ tally over per-element ledger', run.organs.find((o) => o.key === 'brain').hitFe / [25, 26, 27].reduce((v, s) => v + run.ion.gcr.hit[s][last] + run.ion.sep.hit[s][last], 0), 0.999, 1.001, 'cosmic rays and storms');
{ const b = run.limits.find((x) => x.organ === 'Brain'), o = run.organs.find((x) => x.key === 'brain'); check('brain limit is compared in absorbed mGy, as NASA-STD-3001 states it (ratio)', b.career / (o.doseGy * 1e3), 0.999, 1.001); }
check('share of dose from secondary radiation (fitted term)', secShare, 0.3, 0.9, 'the least certain split in the model');
check('share of dose from iron nuclei', feShare, 0.005, 0.2);
const mc = S.monteCarlo(S.DEFAULTS, env, 300);
check('Monte Carlo: P(acute death per crew member)', mc.pDeathPerCrew, 0, 0.01);
{ // the 5%/Sv coefficient is a population mean, so personal cancer factors must average 1 (a plain exp(0.3 x) averages 1.046)
  let s = 0, k = 0; const p1 = Object.assign({}, S.DEFAULTS, { tofOut: 1, stayDays: 1, tofBack: 1, crew: 5000 }), e1 = S.buildEnvironment(p1);
  for (let i = 0; i < 10; i++) for (const q of S.simulate(p1, e1, 50 + i, false).crew) { s += q.cancer; k++; }
  check('personal cancer factor averages one', s / k, 0.99, 1.01);
}

console.log('\n-- late effects vs Cucinotta et al. 2013 PLOS ONE Table 1 (940-day Mars mission, age 45: cancer 2.75/3.56%, circulatory 1.62/1.55%, combined 4.28/4.98% REID, M/F) --');
const L = S.LATE, lsmp = S.lateSamples(S.DEFAULTS, env, 300), late = S.lateSummary(S.DEFAULTS, lsmp, 'gyEq'), lateGy = S.lateSummary(S.DEFAULTS, lsmp, 'gy');
check('coefficient: circulatory EAR, US (Little 2012: 4.48%/Sv)', L.ear.US[0], 0.0448, 0.0448);
check('coefficient: IHD ERR/Sv (Little 2012: 0.10)', L.err.ihd[0], 0.1, 0.1);
check('coefficient: stroke ERR/Sv (Little 2012: 0.21)', L.err.stroke[0], 0.21, 0.21);
check('cancer REID, % (ref 2.75-3.56; model 5%/Sv)', 100 * late.reidCancer.mean, 1.5, 6);
check('circulatory REID, heart Gy-Eq, % (ref 1.55-1.62)', 100 * late.reidCirc.mean, 0.8, 3.5);
check('circulatory REID, heart absorbed Gy, % (lower bound)', 100 * lateGy.reidCirc.mean, 0.4, 2);
check('...absorbed Gy is the lower bound', lateGy.reidCirc.mean / late.reidCirc.mean, 0.2, 1);
check('combined REID, % (ref 4.28-4.98)', 100 * late.reidTotal.mean, 2.5, 9);
check('heart Gy-Eq, median', late.heart.p50, 0.3, 0.8);
check('P(lens above 0.5 Gy cataract threshold), Gy-Eq', late.pCataract, 0.05, 0.8);
check('mean life lost per crew member (years; ~0.70)', late.yll.mean, 0.3, 1.5);
check('lottery adds to one', late.lottery.none + late.lottery.cancer + late.lottery.circ + late.lottery.acute, 0.999, 1.001);
check('...and its radiation deaths equal the combined REID (ratio)', (late.lottery.cancer + late.lottery.circ) / late.reidTotal.mean, 0.999, 1.001);
{ const x = S.competing(0.9, 0.8); check('nobody dies twice: two high risks still add to 1 - (1-a)(1-b)', x.cancer + x.circ, 0.98 - 1e-9, 0.98 + 1e-9); }

// ---------- cruise shield (lunar ice / regolith tethered outside the module) ----------
console.log('\n-- cruise shield --');
{
  const mk = (o) => { const p = Object.assign({}, S.DEFAULTS, o), e = S.buildEnvironment(p); return { p, e, r: S.simulate(p, e, p.seed, false) }; };
  const base = mk({}), ice = mk({ cruiseShield: 'ice', cruiseShieldThickness: 100 }), reg = mk({ cruiseShield: 'regolith', cruiseShieldThickness: 100 });
  const thin = mk({ cruiseShield: 'regolith', cruiseShieldThickness: 1e-6 }), out = mk({ cruiseShield: 'regolith', cruiseShieldThickness: 100, cruiseShieldReturn: false });
  const all = mk({ cruiseShield: 'regolith', cruiseShieldThickness: 100, cruiseShieldCover: 'all' });
  const a = 4.5, d = 4.5, caps = (2 * 4 * Math.asin((a * a) / (a * a + 4 * d * d))) / (4 * Math.PI);
  check('no shield: default mission unchanged, mSv (733.82)', base.r.effMSv, 733.72, 733.92);
  check('vanishing shield reproduces no shield (ratio)', thin.r.effMSv / base.r.effMSv, 0.9995, 1.0005);
  check('open end caps, share of sky (analytic 0.1282)', ice.e.shield.openSky / caps, 0.98, 1.02);
  check('all six faces leave no open sky', all.e.shield.openSky, 0, 1e-9);
  check('ice walls 100 g/cm2: mission mSv (428.8)', ice.r.effMSv, 426.8, 430.8);
  check('ice walls 100 g/cm2: mass, t (ice.js: 201.1)', ice.e.shield.massT, 200.5, 201.7);
  check('regolith vs ice at equal g/cm2 (regolith shields less)', reg.r.effMSv / ice.r.effMSv, 1.005, 1.15);
  check('regolith is thinner than ice at equal g/cm2 (ratio 0.92/1.5)', reg.e.shield.thicknessM / ice.e.shield.thicknessM, 0.61, 0.62);
  check('cassettes left at Mars: about half the benefit', (base.r.effMSv - out.r.effMSv) / (base.r.effMSv - reg.r.effMSv), 0.35, 0.65);
  check('six faces beat four walls', all.r.effMSv / reg.r.effMSv, 0.7, 0.99);
  // real lunar soil (Lunar Sourcebook Table 7.15) vs the pure-silica stand-in
  const hi = S.MATERIALS.lunarHighland, ma = S.MATERIALS.lunarMare, sil = mk({ cruiseShield: 'silica', cruiseShieldThickness: 100 }), mare = mk({ cruiseShield: 'mare', cruiseShieldThickness: 100 });
  const oWt = (m) => (100 * m.atoms.find((x) => x[0] === 16)[1] * 15.999) / m.M;
  check('highland soil: oxygen, wt% (Korotev: 41-45% of lunar soil)', oWt(hi), 41, 46);
  check('mare soil: oxygen, wt%', oWt(ma), 41, 46);
  check('highland soil: mean atomic mass (SiO2 = 20.03)', hi.meanA, 20.5, 23);
  check('real highland soil vs pure silica, mission dose ratio', reg.r.effMSv / sil.r.effMSv, 1.0, 1.03);
  check('mare soil vs highland soil, mission dose ratio', mare.r.effMSv / reg.r.effMSv, 1.0, 1.03);
  const ws = reg.e.shield.w.reduce((x, y) => x + y, 0);
  check('direction weights add to one', ws, 0.999999, 1.000001);
}

console.log(failed ?`\n${failed} check(s) FAILED` : '\nall checks passed');
process.exit(failed ? 1 : 0);
