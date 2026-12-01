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
check('Fe LET in water @1 GeV/n (keV/um; ~150)', 0.1 * P.stopping(Fe, S.MATERIALS.water, 1000), 138, 162);
check('Fe interaction length in polyethylene (g/cm2; ~8)', P.lambda(Fe, S.MATERIALS.polyethylene), 6.5, 10);

console.log('\n-- MSL/RAD cruise (Zeitlin 2013, Guo 2015: ~0.47 mGy/d, ~1.8 mSv/d, shielding 30% <5, 50% 8-10, 20% >20 g/cm2) --');
const cal = P.calibration();
console.log(`      primaries + fragments alone: ${cal.rawD.toFixed(3)} mGy/d, ${cal.rawH.toFixed(3)} mSv/d -> secondary closure fitted: cD=${cal.cD.toFixed(2)}, cH=${cal.cH.toFixed(2)}`);
check('primaries explain this share of measured dose eq.', cal.rawH / S.RAD_CRUISE.doseEq, 0.3, 1);
const radMix = (phi) => { let d = 0; for (const [w, x] of S.RAD_CRUISE.mix) { const t = P.applyCal(P.tally(P.march(P.gcrSpectrum(phi), 'aluminum', x)), true); d += w * (t[f.DL] + t[f.DH]); } return d * DAY * 1e3; };
check('dose-rate ratio phi 800 / phi 550 (Guo 2015 fit: 0.79)', radMix(800) / radMix(550), 0.63, 0.95, 'not fitted');

console.log('\n-- cell-nucleus hits per year, solar min, 4 g/cm2 Al + 5 g/cm2 tissue (Curtis & Letaw 1989) --');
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
check('free-space dose eq. at solar min (mSv/day; lit. ~3.3)', depth(0) * DAY * 1e3, 2.3, 4.3);

console.log('\n-- solar storm like August 1972 (>30 MeV fluence 5e9/cm2, R0 65 MV) --');
const sep = (x, ions) => P.organTallies(P.sepSpectrum(65, ions), [['aluminum', x]], false).map((o) => (o[f.DL] + o[f.DH]) * 5e9);
check('marrow dose behind 5 g/cm2 Al (Gy; literature ~0.3-0.5)', sep(5)[2], 0.15, 0.8);
check('skin dose behind 1 g/cm2 Al (Gy; literature ~10-30)', sep(1)[0], 4, 60);
check('marrow dose behind 20 g/cm2 Al (Gy; shelter, <0.1)', sep(20)[2], 0.005, 0.1);
check('helium + heavy ions add this much to the marrow dose', sep(5)[2] / sep(5, 0)[2] - 1, 0.05, 0.25, 'He/H = 0.036 by number, Z2 = 4');
check('...and to the skin dose behind 1 g/cm2', sep(1)[0] / sep(1, 0)[0] - 1, 0.05, 0.4);

console.log('\n-- trajectory --');
const env = S.buildEnvironment(S.DEFAULTS), m = env.mission;
check('Lambert arc reaches Mars (miss, AU)', m.out.miss, 0, 1e-4);
check('Lambert arc reaches Earth on return (miss, AU)', m.back.miss, 0, 1e-4);
check('outbound departure v-infinity (km/s)', m.out.vinfDep, 2.5, 6);

console.log('\n-- default mission --');
const run = S.simulate(S.DEFAULTS, env, S.DEFAULTS.seed, true);
check('mission effective dose (mSv; literature ~0.6-1.2 Sv)', run.effMSv, 350, 1500);
check('crew deaths from acute radiation syndrome', run.deaths, 0, 0);
check('worst organ, fraction of failure dose', Math.max(...run.organs.map((o) => o.failFrac)), 0, 0.5);
const last = run.nDays, NS = S.SPECIES.length;
let ionSum = 0, secShare = 0, feShare = 0;
for (let s = 0; s <= NS; s++) ionSum += run.ion.gcr.E[s][last] + run.ion.sep.E[s][last];
secShare = run.ion.gcr.E[NS][last] / run.effMSv; feShare = run.ion.gcr.E[25][last] / run.effMSv;
check('per-element doses add up to the total (ratio)', ionSum / run.effMSv, 0.999, 1.001);
check('share of dose from secondary radiation (fitted term)', secShare, 0.3, 0.9, 'the least certain split in the model');
check('share of dose from iron nuclei', feShare, 0.005, 0.2);
const mc = S.monteCarlo(S.DEFAULTS, env, 300);
check('Monte Carlo: P(acute death per crew member)', mc.pDeathPerCrew, 0, 0.01);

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
check('mean life lost per crew member (years; ~0.74)', late.yll.mean, 0.3, 1.5);
check('lottery adds to one', late.lottery.none + late.lottery.cancer + late.lottery.circ + late.lottery.acute, 0.999, 1.001);

console.log(failed ?`\n${failed} check(s) FAILED` : '\nall checks passed');
process.exit(failed ? 1 : 0);
