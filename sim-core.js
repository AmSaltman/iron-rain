/* SandyMars — radiation survival model for an Earth→Mars crew.
 * Pure math, no DOM. Works as a browser <script> (window.SandyMars) and in Node (require).
 * Every number that drives a conclusion is a parameter in DEFAULTS or a table below; see README.md
 * for sources and for what is measured, what is modelled, and what is a guess.
 */
(function (root, factory) {
  const api = factory();
  if (typeof module === 'object' && module.exports) module.exports = api;
  else root.SandyMars = api;
})(typeof globalThis !== 'undefined' ? globalThis : this, function () {
  'use strict';

  // ---------- constants ----------
  const MP = 938.272, MU = 931.494, ME = 0.510999; // MeV
  const GY_PER_MEV_G = 1.602177e-10;
  const DAY = 86400;
  const BODY_AREA = 4500; // cm2: a body's surface area / 4, so fluence x BODY_AREA = particles that pass through it
  const K2 = 0.01720209895 ** 2; // Sun GM, AU^3/day^2
  const AUD_KMS = 1731.45683; // AU/day -> km/s
  const J2000_MS = Date.UTC(2000, 0, 1, 12);

  // ---------- particle species: every element from hydrogen to nickel ----------
  // [Z, symbol, mass number, gcr, sep]
  // gcr: galactic cosmic-ray composition near Earth at ~1 GeV per nucleon, Si = 1000 (Mewaldt 1988, Table 1;
  //      JPL Publication 88-28, NTRS 19890019095). All 28 values re-read against the table.
  // sep: average composition of large solar-storm (gradual SEP) events, O = 1000 (Reames 1995, as tabulated in
  //      Reames 2014, Table 1). Elements with no row in that table are set to zero.
  // Elements above nickel are left out. In Mewaldt's Table 1 copper and zinc together are about 0.13% of the iron
  // flux, and he puts everything above zinc (Z > 30) at about 0.1% of iron.
  const ELEMENTS = [
    [1, 'H', 1, 3e6, 1.57e6], [2, 'He', 4, 2.7e5, 57000], [3, 'Li', 7, 1360, 0], [4, 'Be', 8, 670, 0], [5, 'B', 11, 1920, 0],
    [6, 'C', 12, 6400, 465], [7, 'N', 14, 1820, 124], [8, 'O', 16, 5930, 1000], [9, 'F', 19, 143, 0], [10, 'Ne', 20, 993, 152],
    [11, 'Na', 23, 224, 10.4], [12, 'Mg', 24, 1240, 196], [13, 'Al', 27, 224, 15.7], [14, 'Si', 28, 1000, 152], [15, 'P', 31, 51.1, 0.65],
    [16, 'S', 32, 189, 31.8], [17, 'Cl', 35, 47.1, 0.24], [18, 'Ar', 38, 79.5, 3.3], [19, 'K', 39, 57.0, 0.55], [20, 'Ca', 40, 124.4, 10.6],
    [21, 'Sc', 45, 28.5, 0], [22, 'Ti', 48, 82.1, 0.34], [23, 'V', 51, 41.0, 0], [24, 'Cr', 52, 80.9, 2.1], [25, 'Mn', 55, 59.9, 0],
    [26, 'Fe', 56, 587, 134], [27, 'Co', 59, 3.3, 0], [28, 'Ni', 58, 29.6, 6.4],
  ];
  // ab = abundance relative to protons at the same kinetic energy per nucleon (high energy).
  // Helium: number ratio to protons 0.05 in the local interstellar spectrum (Usoskin et al. 2005, paragraph 9, from
  // AMS, BESS and CAPRICE: 5% +- 0.2%). Every heavier element takes its ratio to helium from the Mewaldt table, times
  // one common factor (HEAVY_SCALE) set so the model reproduces the cell-nucleus hit rates of Curtis & Letaw 1989 for
  // all four heavy charge groups at once (see check.js). The factor sits inside the table's own +-22% on helium.
  const HE_AB = 0.05, HEAVY_SCALE = 0.88;
  const SPECIES = ELEMENTS.map(([Z, name, A, gcr, sep]) => ({
    name, Z, A, gcr, ab: Z === 1 ? 1 : Z === 2 ? HE_AB : (HEAVY_SCALE * HE_AB * gcr) / ELEMENTS[1][3], sep: sep / ELEMENTS[0][4],
  }));
  const NS = SPECIES.length;
  const groupOf = (Z) => (Z === 1 ? 0 : Z === 2 ? 1 : Z < 10 ? 2 : Z < 17 ? 3 : Z < 26 ? 4 : 5);
  const GROUPS = ['H', 'He', 'Z 3-9', 'Z 10-16', 'Z 17-25', 'Fe (Z 26-28)'];

  // ---------- materials ----------
  // ZA = <Z/A>, I = mean excitation energy (eV), M = molar mass, atoms = [A, count]
  const MATERIALS = {
    aluminum: { label: 'Aluminum', ZA: 0.48181, I: 166, M: 26.98, atoms: [[27, 1]] },
    polyethylene: { label: 'Polyethylene', ZA: 0.57034, I: 57.4, M: 14.03, atoms: [[12, 1], [1, 2]] },
    water: { label: 'Water', ZA: 0.55508, I: 75, M: 18.015, atoms: [[16, 1], [1, 2]] },
    co2: { label: 'CO2 (Mars air)', ZA: 0.49989, I: 85, M: 44.01, atoms: [[12, 1], [16, 2]] },
    regolith: { label: 'Regolith', ZA: 0.4993, I: 139, M: 60.08, atoms: [[28, 1], [16, 2]] },
  };
  // Real lunar soil, built from the average oxide analyses (wt.%) in the Lunar Sourcebook (Heiken, Vaniman & French 1991),
  // Table 7.15: Apollo 16 average (feldspathic highland) and Apollo 11 soil 10002 (high-titanium mare).
  // Per element: [Z, standard atomic weight, mass number used for cross-sections, mean excitation energy in eV (NIST STAR database)].
  const SOIL_EL = { O: [8, 15.999, 16, 95], Na: [11, 22.99, 23, 149], Mg: [12, 24.305, 24, 156], Al: [13, 26.982, 27, 166], Si: [14, 28.086, 28, 173],
    K: [19, 39.098, 39, 190], Ca: [20, 40.078, 40, 191], Ti: [22, 47.867, 48, 233], Cr: [24, 51.996, 52, 257], Mn: [25, 54.938, 55, 272], Fe: [26, 55.845, 56, 286] };
  const OXIDES = { SiO2: ['Si', 1, 2], TiO2: ['Ti', 1, 2], Al2O3: ['Al', 2, 3], Cr2O3: ['Cr', 2, 3], FeO: ['Fe', 1, 1], MnO: ['Mn', 1, 1], MgO: ['Mg', 1, 1], CaO: ['Ca', 1, 1], Na2O: ['Na', 2, 1], K2O: ['K', 2, 1] };
  const LUNAR_SOILS = {
    lunarHighland: { label: 'Lunar highland soil', site: 'Apollo 16 average', wt: { SiO2: 45.0, TiO2: 0.54, Al2O3: 27.3, Cr2O3: 0.33, FeO: 5.1, MnO: 0.30, MgO: 5.7, CaO: 15.7, Na2O: 0.46, K2O: 0.17 } },
    lunarMare: { label: 'Lunar mare soil', site: 'Apollo 11 soil 10002', wt: { SiO2: 42.2, TiO2: 7.8, Al2O3: 13.6, Cr2O3: 0.30, FeO: 15.3, MnO: 0.20, MgO: 7.8, CaO: 11.9, Na2O: 0.47, K2O: 0.16 } },
  };
  /** Material record from oxide weight per cent. I by Bragg additivity of the elemental values, scaled by 139.2 / (the same sum for SiO2) so it agrees with NIST's condensed-phase value for silicon dioxide. */
  function fromOxides(def) {
    const mol = {}; let total = 0;
    for (const [ox, w] of Object.entries(def.wt)) {
      const [el, n, no] = OXIDES[ox], mw = n * SOIL_EL[el][1] + no * SOIL_EL.O[1];
      mol[el] = (mol[el] || 0) + (n * w) / mw; mol.O = (mol.O || 0) + (no * w) / mw; total += w;
    }
    const bragg = (m, tot) => { let za = 0, num = 0; for (const [el, x] of Object.entries(m)) { const [Z, A, , I] = SOIL_EL[el], zw = (x * Z) / tot; za += zw; num += zw * Math.log(I); } return [za, Math.exp(num / za)]; };
    const [ZA, Ib] = bragg(mol, total), sio2 = bragg({ Si: 1, O: 2 }, SOIL_EL.Si[1] + 2 * SOIL_EL.O[1])[1];
    let meanA = 0, nAtoms = 0; for (const [el, x] of Object.entries(mol)) { meanA += x * SOIL_EL[el][1]; nAtoms += x; }
    return { label: def.label, site: def.site, wt: def.wt, ZA, I: (Ib * 139.2) / sio2, M: total, meanA: meanA / nAtoms, atoms: Object.entries(mol).map(([el, x]) => [SOIL_EL[el][2], x]) };
  }
  for (const [k, def] of Object.entries(LUNAR_SOILS)) MATERIALS[k] = fromOxides(def);

  // ---------- organs ----------
  // depth: tissue self-shielding (g/cm2).
  // w: share of effective dose this organ stands in for. Skin 0.01, marrow 0.12 and brain 0.01 are ICRP 103 Table 3
  //    weights; heart, liver and kidneys carry the rest (0.86) as stand-ins for all other deep organs. That split is
  //    this model's own grouping, not an ICRP table.
  // onset: Gy-Eq for the first clinical tissue reaction. From ICRP Publication 118: skin 2 (early transient erythema,
  //    Table 2.2), lens 0.5 (cataract), marrow 0.5 (depressed blood formation), heart 0.5 (cardiovascular disease),
  //    brain 1.5 (middle of 1-2 for cognitive defects), kidneys 7 (renal failure, 7-8 acute). Liver 5 has no source:
  //    ICRP 118 gives no acute liver threshold.
  // fail: Gy-Eq at which the organ is taken as failed. Illustrative values chosen for this model, not from ICRP 118
  //    or any other source (marrow 4 is the LD50 below).
  // tau: tissue recovery time constant in days (Infinity = damage accumulates, no repair credit). Model assumption.
  // nasa: NASA-STD-3001 Volume 1 Revision C, Table 4.8-1, limits [30-day, 1-year, career] in mGy-Eq, except the
  //    brain (central nervous system) row, which the standard states in absorbed mGy at the hippocampus.
  const ORGANS = [
    { key: 'skin', label: 'Skin', depth: 0.1, w: 0.01, onset: 2, fail: 15, tau: 30, nasa: [1500, 3000, 6000] },
    { key: 'lens', label: 'Eyes (lens)', depth: 0.3, w: 0, onset: 0.5, fail: 5, tau: Infinity, nasa: [1000, 2000, 4000] },
    { key: 'marrow', label: 'Bone marrow', depth: 5, w: 0.12, onset: 0.5, fail: 4, tau: 30, nasa: [250, 500, null] },
    { key: 'brain', label: 'Brain', depth: 6, w: 0.01, onset: 1.5, fail: 15, tau: 365, nasa: [500, 1000, 1500] },
    { key: 'heart', label: 'Heart', depth: 7, w: 0.32, onset: 0.5, fail: 15, tau: Infinity, nasa: [250, 500, 1000] },
    { key: 'liver', label: 'Liver', depth: 9, w: 0.34, onset: 5, fail: 15, tau: 60, nasa: null },
    { key: 'kidneys', label: 'Kidneys', depth: 10, w: 0.2, onset: 7, fail: 10, tau: 90, nasa: null },
  ];
  const NO = ORGANS.length;
  const MARROW = ORGANS.findIndex((o) => o.key === 'marrow');
  const BRAIN = ORGANS.findIndex((o) => o.key === 'brain');
  const LENS = ORGANS.findIndex((o) => o.key === 'lens');

  // ---------- parameters ----------
  const DEFAULTS = {
    // mission
    departure: '2033-04-13',
    missionType: 'roundtrip', // or 'oneway'
    tofOut: 180, stayDays: 600, tofBack: 180, crew: 4,
    // orbits (Milankovitch-scale knobs: eccentricities)
    earthEcc: 0.01671, marsEcc: 0.09339,
    // sun
    cycleMinYear: 2019.96, cyclePeriod: 11, cycleShift: 0,
    phiMin: 400, phiMax: 1000, gcrLagYears: 0.7, // modulation potential (MV)
    // JPL lognormal fluence model (Feynman et al. 1993) with the updated >30 MeV parameters of Glover et al. 2008, as
    // tabulated in ECSS-E-ST-10-04C Table I-2: mu 7.42, sigma 1.2, 5.40 events per active year. sepRatePeak is the
    // rate at the peak of this model's activity curve, a model setting. The spectrum hardness (sepR0, its spread),
    // the fluence cap and the 1/r^2 fall-off are model assumptions with no source.
    sepRatePeak: 6.9, sepMu: 7.42, sepSigma: 1.2,
    sepR0: 65, sepR0Sigma: 0.4, sepCap: 3e10, sepRadialExp: 2,
    sepIons: 1, // helium and heavier nuclei in solar storms: 0 = protons only, 1 = average large event
    seed: 7,
    // galaxy
    gcrMultiplier: 1, gcrGradient: 0.03,
    // shielding (g/cm2)
    shieldMaterial: 'aluminum', shieldThickness: 20,
    shelterExtra: 20, shelterCompliance: 0.9,
    habThickness: 10, atmColumn: 21,
    // biology
    // Multiplier on the high-LET excess, i.e. on (quality factor - 1) and (RBE - 1): 1 = the standard weighting,
    // <1 = densely ionising tracks are spared (the FLASH-like hypothesis), >1 = non-targeted effects make them worse.
    hzeFactor: 1,
    nucleusArea: 100, // um^2
    // 5% per Sv: ICRP Publication 103, paragraph 87 (overall fatal risk coefficient). LD50 4 Gy without medical care:
    // ICRP 103 Annex A (around 4 Gy, range 3-5); ICRP 118 paragraph 57 gives 3.3-4.5 Gy.
    cancerRiskPerSv: 0.05, cancerUncertainty: 3,
    ld50: 4, ldSigma: 0.3, repairScale: 1,
    secondaries: true, // add the secondary-radiation closure fitted to MSL/RAD
    // cruise shield: bags of lunar material tethered outside the crew module for the flights (not on Mars)
    cruiseShield: 'none', // 'none' | 'ice' | 'regolith'
    cruiseShieldThickness: 75, // g/cm2 on each covered face
    cruiseShieldCover: 'walls', // 'walls' = the four long walls, end caps open; 'all' = all six faces
    cruiseShieldReturn: true, // false = cassettes left in Mars orbit, the return cruise flies bare
  };

  // ---------- energy grid (MeV per nucleon) ----------
  const N = 150, TMIN = 1, TMAX = 1e5;
  const T = new Float64Array(N), LT = new Float64Array(N), WT = new Float64Array(N);
  for (let k = 0; k < N; k++) { T[k] = TMIN * Math.pow(TMAX / TMIN, k / (N - 1)); LT[k] = Math.log(T[k]); }
  for (let k = 0; k < N; k++) WT[k] = 0.5 * ((k < N - 1 ? T[k + 1] : T[k]) - (k > 0 ? T[k - 1] : T[k]));

  // ---------- stopping power (Bethe, effective charge; no shell/density corrections) ----------
  function stopping(sp, mat, t) { // MeV cm2/g for the whole ion at t MeV/n
    const m0 = sp.A === 1 ? MP : MU, g = 1 + t / m0, b2 = 1 - 1 / (g * g), bg2 = b2 * g * g;
    const r = ME / (sp.A * m0), tmax = (2 * ME * bg2) / (1 + 2 * g * r + r * r);
    const zeff = sp.Z * (1 - Math.exp(-125 * Math.sqrt(b2) * Math.pow(sp.Z, -2 / 3)));
    const I = mat.I * 1e-6;
    const L = 0.5 * Math.log((2 * ME * bg2 * tmax) / (I * I)) - b2;
    return (0.307075 * zeff * zeff * mat.ZA * Math.max(L, 0.5)) / b2;
  }

  // ---------- nuclear interaction lengths ----------
  // Proton on a nucleus, mb: Letaw, Silberberg & Tsao 1983, eq. 2 (high-energy value; their energy dependence is not
  // applied). Their formula is for nuclei heavier than hydrogen; the 33 mb for proton on proton is this model's value
  // and has no source.
  const sigPA = (A) => (A === 1 ? 33 : 45 * Math.pow(A, 0.7) * (1 + 0.016 * Math.sin(5.3 - 2.63 * Math.log(A))));
  // Nucleus on nucleus, mb: the Bradt-Peters form pi r0^2 (Ap^1/3 + At^1/3 - b)^2 with the parameters Westfall et al.
  // 1979 fitted to charge-changing cross-sections of 1.88 GeV/nucleon iron: r0 = 1.35 fm, b = 0.83.
  const sigAA = (a, b) => 57.256 * (Math.cbrt(a) + Math.cbrt(b) - 0.83) ** 2;
  function lambda(sp, mat) { // g/cm2
    let s = 0;
    for (const [At, n] of mat.atoms) s += n * (sp.A === 1 ? sigPA(At) : At === 1 ? sigPA(sp.A) : sigAA(sp.A, At));
    // A nucleon that interacts usually carries on as a leading nucleon with less energy, so the nucleon
    // flux dies away over ~1.6 interaction lengths (matches the ~130 g/cm2 attenuation seen in atmospheres).
    return ((sp.A === 1 ? 1.6 : 1) * mat.M) / (0.60221 * s * 1e-3);
  }

  // Projectile fragmentation: charge-conserving, velocity-preserving. YIELD[p] = [[j, multiplicity], ...]
  const YIELD = SPECIES.map((p, pi) => {
    if (p.Z === 1) return [];
    if (p.Z === 2) return [[0, 2]];
    const out = []; let zsum = 0;
    for (let j = 2; j < pi; j++) {
      const f = SPECIES[j], dZ = p.Z - f.Z;
      const y = (0.035 + 0.055 / dZ) * (f.Z <= 5 ? 1.5 : 1);
      out.push([j, y]); zsum += y * f.Z;
    }
    const cap = 0.75 * p.Z;
    if (zsum > cap) { for (const o of out) o[1] *= cap / zsum; zsum = cap; }
    const rem = p.Z - zsum;
    out.push([1, (0.4 * rem) / 2], [0, 0.6 * rem]);
    return out;
  });

  const tableCache = {};
  function tables(matKey) {
    if (tableCache[matKey]) return tableCache[matKey];
    const mat = MATERIALS[matKey], S = [], LS = [], R = [], LR = [], lam = [];
    for (const sp of SPECIES) {
      const s = new Float64Array(N), ls = new Float64Array(N), r = new Float64Array(N), lr = new Float64Array(N);
      for (let k = 0; k < N; k++) { s[k] = stopping(sp, mat, T[k]); ls[k] = Math.log(s[k]); }
      r[0] = (0.6 * sp.A * T[0]) / s[0];
      for (let k = 1; k < N; k++) r[k] = r[k - 1] + sp.A * (T[k] - T[k - 1]) * 0.5 * (1 / s[k] + 1 / s[k - 1]);
      for (let k = 0; k < N; k++) lr[k] = Math.log(r[k]);
      S.push(s); LS.push(ls); R.push(r); LR.push(lr); lam.push(lambda(sp, mat));
    }
    return (tableCache[matKey] = { S, LS, R, LR, lam });
  }

  // ---------- slab transport ----------
  const planCache = new Map();
  function stepPlan(matKey, dx) {
    const key = matKey + '|' + dx.toPrecision(8);
    let plan = planCache.get(key);
    if (plan) return plan;
    const tb = tables(matKey);
    plan = SPECIES.map((sp, s) => {
      const J = new Int32Array(N), Fr = new Float64Array(N), Ra = new Float64Array(N), B = new Int32Array(N), W = new Float64Array(4 * N);
      const R = tb.R[s], LR = tb.LR[s], LS = tb.LS[s], S = tb.S[s];
      for (let k = 0; k < N; k++) {
        const rt = R[k] + dx;
        if (rt >= R[N - 1]) { J[k] = -1; continue; }
        let lo = k, hi = N - 1;
        while (hi - lo > 1) { const mid = (lo + hi) >> 1; if (R[mid] <= rt) lo = mid; else hi = mid; }
        const f = (Math.log(rt) - LR[lo]) / (LR[lo + 1] - LR[lo]);
        J[k] = lo; Fr[k] = f; Ra[k] = Math.exp(LS[lo] + f * (LS[lo + 1] - LS[lo])) / S[k];
        // cubic (4-point Lagrange) weights on ln(flux), at nodes B..B+3 of the logarithmic energy grid
        const b = Math.min(Math.max(lo - 1, 0), N - 4), x = lo + f - b;
        B[k] = b;
        W[4 * k] = -((x - 1) * (x - 2) * (x - 3)) / 6; W[4 * k + 1] = (x * (x - 2) * (x - 3)) / 2;
        W[4 * k + 2] = -(x * (x - 1) * (x - 3)) / 2; W[4 * k + 3] = (x * (x - 1) * (x - 2)) / 6;
      }
      return { J, Fr, Ra, B, W, surv: Math.exp(-dx / tb.lam[s]) };
    });
    if (planCache.size > 400) planCache.clear();
    planCache.set(key, plan);
    return plan;
  }

  const scratch = new Float64Array(N), lnF = new Float64Array(N);
  /** Move the flux F (array of per-species spectra) through X g/cm2 of a material. Mutates F. */
  function march(F, matKey, X, maxStep) {
    if (X <= 0) return F;
    F.x = (F.x || 0) + X;
    const n = Math.min(80, Math.max(1, Math.ceil(X / (maxStep || 0.5)))), plan = stepPlan(matKey, X / n);
    for (let i = 0; i < n; i++) {
      for (let p = NS - 1; p >= 0; p--) { // nuclear removal + fragments, heavy to light
        const Fp = F[p]; if (!Fp) continue;
        const surv = plan[p].surv, loss = 1 - surv, ys = YIELD[p];
        for (let q = 0; q < ys.length; q++) {
          const Fj = F[ys[q][0]], c = ys[q][1] * loss;
          for (let k = 0; k < N; k++) Fj[k] += c * Fp[k];
        }
        for (let k = 0; k < N; k++) Fp[k] *= surv;
      }
      for (let s = 0; s < NS; s++) { // continuous slowing down
        const Fs = F[s]; if (!Fs) continue;
        const { J, Fr, Ra, B, W } = plan[s];
        // Straight lines between grid points cut under a curved spectrum a little at every step, and the errors add up:
        // up to 12% of the dose too low for soft storm protons. A cubic through four points removes that.
        for (let k = 0; k < N; k++) lnF[k] = Fs[k] > 0 ? Math.log(Fs[k]) : -Infinity;
        for (let k = 0; k < N; k++) {
          const j = J[k];
          if (j < 0) { scratch[k] = 0; continue; }
          const m = B[k], q = 4 * k, y = W[q] * lnF[m] + W[q + 1] * lnF[m + 1] + W[q + 2] * lnF[m + 2] + W[q + 3] * lnF[m + 3];
          if (lnF[m] > -Infinity && lnF[m + 1] > -Infinity && lnF[m + 2] > -Infinity && lnF[m + 3] > -Infinity) { scratch[k] = Math.exp(y) * Ra[k]; continue; }
          const a = Fs[j], b = Fs[j + 1]; // next to an empty part of the spectrum
          scratch[k] = (a > 0 && b > 0 ? a * Math.pow(b / a, Fr[k]) : a + (b - a) * Fr[k]) * Ra[k];
        }
        Fs.set(scratch);
      }
    }
    return F;
  }

  // ---------- dosimetry ----------
  const qICRP60 = (L) => (L < 10 ? 1 : L <= 100 ? 0.32 * L - 2.2 : 300 / Math.sqrt(L));
  // tally fields: absorbed dose (Gy), dose equivalent (Sv), Gy-Eq (RBE-weighted), each split light (H, He) / heavy (Z>=3)
  // SRC: ionisation dose of nucleons energetic enough to make secondaries, times the build-up factor for the
  // material already crossed. It feeds the secondary-radiation closure below.
  // SD / SH: absorbed dose and dose equivalent of the secondary-radiation closure (filled by applyCal).
  // SPD / SPH / SPF: absorbed dose, dose equivalent and fluence of each element, one slot per species.
  const K = 18, DL = 0, DH = 1, HL = 2, HH = 3, GL = 4, GH = 5, DZ10 = 6, FLU = 7, LET10 = 13, LET100 = 14, SRC = 15, SD = 16, SH = 17;
  const SPD = K, SPH = K + NS, SPF = K + 2 * NS, KT = K + 3 * NS;
  const SEC_T0 = 400, SEC_BUILDUP = 10, SEC_RBE = 2; // MeV/n, g/cm2, Gy-Eq per Gy
  function tally(F) {
    const out = new Float64Array(KT), Sw = tables('water').S;
    for (let s = 0; s < NS; s++) {
      const Fs = F[s]; if (!Fs) continue;
      const heavy = SPECIES[s].Z >= 3;
      let d = 0, h = 0, n = 0, n10 = 0, n100 = 0, src = 0;
      for (let k = 0; k < N; k++) {
        const f = Fs[k] * WT[k]; if (f === 0) continue;
        const S = Sw[s][k], L = 0.1 * S; // keV/um in water
        d += f * S; h += f * S * qICRP60(L); n += f;
        if (L > 10) n10 += f; if (L > 100) n100 += f;
        if (!heavy) src += (f * S * T[k] * T[k]) / (T[k] * T[k] + SEC_T0 * SEC_T0);
      }
      out[LET10] += n10; out[LET100] += n100; out[SRC] += src * GY_PER_MEV_G;
      out[SPD + s] = d * GY_PER_MEV_G; out[SPH + s] = h * GY_PER_MEV_G; out[SPF + s] = n;
    }
    out[SRC] *= 1 - Math.exp(-(F.x || 0) / SEC_BUILDUP);
    return sumElements(out);
  }
  /** Fill the light / heavy / group totals of a tally from its per-element slots, so the two can never disagree. */
  function sumElements(out) {
    for (const k of [DL, DH, HL, HH, GL, GH, DZ10]) out[k] = 0;
    for (let q = 0; q < 6; q++) out[FLU + q] = 0;
    for (let s = 0; s < NS; s++) {
      const Z = SPECIES[s].Z, heavy = Z >= 3, d = out[SPD + s];
      out[heavy ? DH : DL] += d; out[heavy ? HH : HL] += out[SPH + s]; out[heavy ? GH : GL] += d * (Z === 1 ? 1.5 : 2.5);
      if (Z >= 10) out[DZ10] += d;
      out[FLU + groupOf(Z)] += out[SPF + s];
    }
    return out;
  }

  // ---------- source spectra ----------
  // Local interstellar proton spectrum of Burger et al. 2000 as written by Usoskin et al. 2005 (eq. 2),
  // particles/(m2 s sr GeV/n) vs rigidity GV. Giving heavier nuclei the same shape at their own rigidity is a model choice.
  const lisShape = (P) => (1.9e4 * Math.pow(P, -2.78)) / (1 + 0.4866 * Math.pow(P, -2.51));
  /** GCR flux at 1 AU for modulation potential phi (MV), force-field approximation. particles/(cm2 s MeV/n), 4pi. */
  function gcrSpectrum(phiMV, mult) {
    const F = [], Tr = 0.938, phi = phiMV / 1000;
    for (const sp of SPECIES) {
      const f = new Float64Array(N), zA = sp.Z / sp.A, Phi = zA * phi, norm = sp.ab * Math.pow(1 / zA, 2.78);
      for (let k = 0; k < N; k++) {
        const t = T[k] / 1000, tl = t + Phi;
        const lis = norm * lisShape(Math.sqrt(tl * (tl + 2 * Tr)) / zA);
        f[k] = lis * ((t * (t + 2 * Tr)) / (tl * (tl + 2 * Tr))) * 1.2566e-6 * (mult || 1);
      }
      F.push(f);
    }
    F.x = 0;
    return F;
  }
  /** Solar-storm particles, event-integrated, per unit >30 MeV proton fluence. Protons are exponential in rigidity
   *  (R0 in MV). Helium and heavier nuclei follow the proton spectrum at the same energy per nucleon, scaled by the
   *  average large-event composition (the CREME96 convention); ions = 0 gives protons only. */
  function sepSpectrum(R0, ions) {
    const f = new Float64Array(N), R30 = Math.sqrt(30 * (30 + 2 * MP));
    for (let k = 0; k < N; k++) {
      const R = Math.sqrt(T[k] * (T[k] + 2 * MP)), v = (Math.exp(-(R - R30) / R0) / R0) * ((T[k] + MP) / R);
      f[k] = v > 1e-200 ? v : 0;
    }
    const m = ions == null ? 1 : ions;
    const F = SPECIES.map((sp, s) => (s === 0 ? f : f.map((v) => v * sp.sep * m)));
    F.x = 0;
    return F;
  }

  // ---------- secondary radiation, fitted to MSL/RAD cruise ----------
  // The transport above carries primary ions and their projectile fragments. It does not carry what nucleons
  // knock out of the hull and the body: neutrons, pions, target fragments, knock-on protons, showers. Inside a
  // real spacecraft those roughly double the absorbed dose. They are represented as
  //   D_sec = cD * SRC,  H_sec = cH * SRC
  // with the two constants fitted so the model reproduces the dose and dose equivalent RAD measured on the way
  // to Mars: 0.48 +- 0.08 mGy/day and 1.84 +- 0.30 mSv/day, galactic cosmic rays only, at a modulation potential of
  // about 635 MV (Hassler et al. 2014, Table 1 and text; Zeitlin et al. 2013). Shielding: about 30% of directions
  // under 5 g/cm2, 50% at 8-10 and 20% at 20 or more, mean 16 (Zeitlin et al. 2013, supplement). The three depths
  // 3, 9 and 50 g/cm2 standing in for those bands are this model's picks (mean 15.4).
  const RAD_CRUISE = { phi: 635, mix: [[0.3, 3], [0.5, 9], [0.2, 50]], dose: 0.48, doseEq: 1.84 }; // mGy/day, mSv/day
  // Mars surface, Gale crater: 0.210 +- 0.040 mGy/day, 0.64 +- 0.12 mSv/day, about 577 MV, 21 g/cm2 of air
  // (Hassler et al. 2014). Not fitted: used only as a test.
  const RAD_SURFACE = { phi: 577, atm: 21, dose: 0.21, doseEq: 0.64 };
  let CAL = null;
  function calibration() {
    if (CAL) return CAL;
    let d = 0, h = 0, src = 0;
    for (const [w, x] of RAD_CRUISE.mix) {
      const t = tally(march(gcrSpectrum(RAD_CRUISE.phi), 'aluminum', x));
      d += w * (t[DL] + t[DH]); h += w * (t[HL] + t[HH]); src += w * t[SRC];
    }
    const rawD = d * DAY * 1e3, rawH = h * DAY * 1e3, s = src * DAY * 1e3;
    return (CAL = { rawD, rawH, cD: Math.max(0, (RAD_CRUISE.dose - rawD) / s), cH: Math.max(0, (RAD_CRUISE.doseEq - rawH) / s) });
  }
  function applyCal(t, on) {
    if (!on) return t;
    const c = calibration();
    t[SD] = c.cD * t[SRC]; t[SH] = c.cH * t[SRC];
    return addSecondaries(t);
  }
  function addSecondaries(t) { t[DL] += t[SD]; t[GL] += SEC_RBE * t[SD]; t[HL] += t[SH]; return t; }

  /** Tallies at every organ depth behind a stack of layers [[material, g/cm2], ...]. */
  function organTallies(F, layers, cal) {
    for (const [m, x] of layers) march(F, m, x);
    const out = []; let cur = 0;
    for (const o of ORGANS) { march(F, 'water', o.depth - cur, 0.5); cur = o.depth; out.push(applyCal(tally(F), cal)); }
    return out;
  }
  // Mars surface: planet blocks half the sky; slant paths through the atmosphere by 3-point Gauss quadrature in cos(zenith)
  const ZEN = [[0.887298, 5 / 18], [0.5, 8 / 18], [0.112702, 5 / 18]];
  function surfaceTallies(makeF, p, cal) {
    const acc = ORGANS.map(() => new Float64Array(KT));
    for (const [c, w] of ZEN) {
      const t = organTallies(makeF(), [['co2', p.atmColumn / c], ['regolith', p.habThickness]], cal);
      for (let o = 0; o < NO; o++) for (let k = 0; k < KT; k++) acc[o][k] += 0.5 * w * t[o][k];
    }
    return acc;
  }

  // Transport is run at 8 solar levels (modulation potential, MV) and 6 storm hardnesses (R0, MV); every other value is
  // interpolated. The dose is a curve in both, so straight lines between those points overstate it: by up to 1.5% for
  // cosmic rays, and for a 50 MV storm by 65% behind the hull and 169% in the shelter, because there the dose climbs about
  // as e^(-R/R0) for the rigidity R needed to get through. refine() instead puts a cubic through ln(value) at the four
  // nearest points, against the solar level or against 1/R0, element by element, and tabulates it on a fine grid
  // (PHI_FINE, R0_FINE) where the straight lines simulate() uses are good enough.
  const PHI_GRID = [250, 350, 450, 600, 800, 1000, 1250, 1600], PHI_FINE = [];
  for (let v = PHI_GRID[0]; v <= PHI_GRID[PHI_GRID.length - 1]; v += 25) PHI_FINE.push(v);
  const R0_GRID = [40, 60, 80, 110, 150, 210], R0_FINE = [];
  for (let i = 0, n = 64, a = 1 / R0_GRID[0], b = 1 / R0_GRID[R0_GRID.length - 1]; i <= n; i++) R0_FINE.push(i === n ? 1 / b : 1 / (a + ((b - a) * i) / n));
  /** rows[grid point] -> rows[fine point], each row an array of numbers >= 0. x maps a grid value to its coordinate. */
  function refineRows(rows, grid, fine, x) {
    const X = grid.map(x), ln = rows.map((a) => a.map((v) => (v > 0 ? Math.log(v) : -Infinity)));
    return fine.map((v) => {
      let j = 0; while (j < grid.length - 2 && grid[j + 1] < v) j++;
      const b = Math.min(Math.max(j - 1, 0), grid.length - 4), c = x(v), u = (c - X[j]) / (X[j + 1] - X[j]);
      const w = [0, 1, 2, 3].map((p) => { let q = 1; for (let t = 0; t < 4; t++) if (t !== p) q *= (c - X[b + t]) / (X[b + p] - X[b + t]); return q; });
      return rows[j].map((a, k) => {
        const y = w[0] * ln[b][k] + w[1] * ln[b + 1][k] + w[2] * ln[b + 2][k] + w[3] * ln[b + 3][k];
        return isFinite(y) ? Math.exp(y) : a + (rows[j + 1][k] - a) * u; // straight line where a value is zero
      });
    });
  }
  /** The same for tab[grid point][organ] of tallies; the totals are added up again from the interpolated elements. */
  function refine(tab, grid, fine, x) {
    const byOrgan = tab[0].map((_, o) => refineRows(tab.map((orgs) => orgs[o]), grid, fine, x));
    return fine.map((_, i) => byOrgan.map((rows) => addSecondaries(sumElements(rows[i]))));
  }
  const refineSun = (tab) => refine(tab, PHI_GRID, PHI_FINE, (v) => v), refineStorms = (tab) => refine(tab, R0_GRID, R0_FINE, (v) => 1 / v);
  const memo = new Map();
  function memoize(key, fn) {
    if (!memo.has(key)) { if (memo.size > 60) memo.clear(); memo.set(key, fn()); }
    return memo.get(key);
  }

  // ---------- cruise shield (lunar ice or regolith tethered outside the crew module) ----------
  // The crew sits at the centre of a box-shaped module. The shield is a uniform layer on the covered faces, filling
  // the edges between them (outer box minus module box). Cosmic rays are isotropic, so the cabin dose is the
  // solid-angle average over directions of the dose behind (shield path along that ray + hull): each ray is treated
  // as an infinite slab of its own path length, the straight-ahead approximation of ray-by-ray shielding codes.
  // yagni: hull at normal incidence on every ray (as the unshielded baseline), one crew position, empty module,
  //   no neutrons scattered sideways through the open faces. Upgrade path: ray-trace the hull and a grid of positions.
  // rho: bulk density in g/cm3. Ice 0.92. Lunar soil 1.5: the Lunar Sourcebook's best estimate for the top 15 cm in place
  //   (1.50 +- 0.05; 1.66 +- 0.05 for the top 60 cm), taken as the density of bagged soil. 'regolith' and 'mare' use the real
  //   soil compositions above; 'silica' is pure SiO2 (the stand-in still used for the Mars habitat cover), same assumed density.
  const CRUISE_SHIELDS = {
    none: { label: 'None' },
    ice: { label: 'Lunar ice', mat: 'water', rho: 0.92 },
    regolith: { label: 'Lunar regolith, highland soil', mat: 'lunarHighland', rho: 1.5 },
    mare: { label: 'Lunar regolith, mare soil', mat: 'lunarMare', rho: 1.5 },
    silica: { label: 'Silica only (refined)', mat: 'regolith', rho: 1.5 },
  };
  const CRUISE_MODULE = [4.5, 4.5, 9]; // m
  const CRUISE_COVER = { walls: { label: 'Four long walls', cover: [true, true, false] }, all: { label: 'All six faces', cover: [true, true, true] } };
  // shield path lengths (g/cm2) at which transport is tabulated; longer slant paths are clamped to the last one (conservative)
  const SHIELD_L = [0, 2.5, 5, 7.5, 10, 15, 20, 25, 30, 40, 50, 60, 75, 90, 110, 130, 160, 200, 250, 320, 400, 500, 650, 800];
  const SHIELD_DIRS = (() => { // equal-solid-angle directions (Fibonacci sphere), folded into one octant
    const n = 20000, d = new Float64Array(3 * n);
    for (let i = 0; i < n; i++) {
      const z = 1 - (2 * i + 1) / n, r = Math.sqrt(1 - z * z), ph = i * Math.PI * (3 - Math.sqrt(5));
      d[3 * i] = Math.abs(r * Math.cos(ph)); d[3 * i + 1] = Math.abs(r * Math.sin(ph)); d[3 * i + 2] = Math.abs(z);
    }
    return d;
  })();
  const cloneFlux = (F) => { const c = F.map((a) => Float64Array.from(a)); c.x = F.x; return c; };
  /** out[tail][L][organ]: organ tallies behind (L g/cm2 of shield material, then the layers of that tail). */
  function shieldTables(F, matKey, tails, cal) {
    const out = tails.map(() => []);
    let cur = 0;
    for (const L of SHIELD_L) {
      for (let x = L - cur; x > 1e-12;) { const d = Math.min(x, 40); march(F, matKey, d, 0.5); x -= d; }
      cur = L;
      tails.forEach((tail, i) => out[i].push(organTallies(cloneFlux(F), tail, cal)));
    }
    return out;
  }
  /** Geometry of a cruise shield: solid-angle weights on SHIELD_L, mass, thickness and the share of sky left open. */
  function shieldGeometry(p) {
    const def = CRUISE_SHIELDS[p.cruiseShield], t = Math.max(0, +p.cruiseShieldThickness || 0);
    if (!def || !def.mat || !(t > 0)) return null;
    const cover = (CRUISE_COVER[p.cruiseShieldCover] || CRUISE_COVER.walls).cover;
    const half = CRUISE_MODULE.map((d) => d * 50), tc = t / def.rho, outer = half.map((h, i) => h + (cover[i] ? tc : 0));
    const w = new Float64Array(SHIELD_L.length), n = SHIELD_DIRS.length / 3, last = SHIELD_L.length - 1;
    let open = 0, clamped = 0, meanL = 0;
    for (let q = 0; q < n; q++) {
      let sIn = Infinity, sOut = Infinity, face = 0;
      for (let i = 0; i < 3; i++) {
        const d = SHIELD_DIRS[3 * q + i]; if (!(d > 0)) continue;
        const a = half[i] / d, b = outer[i] / d;
        if (a < sIn) { sIn = a; face = i; }
        if (b < sOut) sOut = b;
      }
      const L = def.rho * (sOut - sIn);
      if (!cover[face]) open += 1 / n;
      meanL += L / n;
      if (L >= SHIELD_L[last]) { w[last] += 1 / n; if (L > SHIELD_L[last]) clamped += 1 / n; continue; }
      let j = 0; while (j < last - 1 && SHIELD_L[j + 1] < L) j++;
      const u = (L - SHIELD_L[j]) / (SHIELD_L[j + 1] - SHIELD_L[j]);
      w[j] += (1 - u) / n; w[j + 1] += u / n;
    }
    const dm = CRUISE_MODULE, tm = tc / 100, o = dm.map((x, i) => x + (cover[i] ? 2 * tm : 0));
    const area = 2 * ((cover[0] ? dm[1] * dm[2] : 0) + (cover[1] ? dm[0] * dm[2] : 0) + (cover[2] ? dm[0] * dm[1] : 0));
    return {
      key: p.cruiseShield, label: def.label, mat: def.mat, rho: def.rho, gcm2: t, thicknessM: tm, cover: p.cruiseShieldCover in CRUISE_COVER ? p.cruiseShieldCover : 'walls',
      massT: (o[0] * o[1] * o[2] - dm[0] * dm[1] * dm[2]) * def.rho, slabMassT: area * tm * def.rho, areaM2: area,
      openSky: open, clamped, meanPath: meanL, bothLegs: p.cruiseShieldReturn !== false, w,
    };
  }
  function shieldAverage(tab, w) { // tab[L][organ] -> organ tallies averaged over directions
    const out = ORGANS.map(() => new Float64Array(KT));
    for (let j = 0; j < w.length; j++) { const a = w[j]; if (!a) continue; for (let o = 0; o < NO; o++) { const src = tab[j][o], dst = out[o]; for (let k = 0; k < KT; k++) dst[k] += a * src[k]; } }
    return out;
  }

  // ---------- orbits ----------
  const rad = Math.PI / 180;
  function elements(p) {
    return {
      earth: { a: 1.00000261, e: p.earthEcc, L0: 100.46457166, w: 102.93768193, n: 35999.37244981 },
      mars: { a: 1.52371034, e: p.marsEcc, L0: -4.55343205, w: -23.94362959, n: 19140.30268499 },
    };
  }
  /** Heliocentric position (AU) and velocity (AU/day) in the ecliptic plane, d = days since J2000. */
  function planetState(el, d) {
    let M = ((el.L0 + (el.n * d) / 36525 - el.w) * rad) % (2 * Math.PI);
    let E = M;
    for (let i = 0; i < 12; i++) E -= (E - el.e * Math.sin(E) - M) / (1 - el.e * Math.cos(E));
    const b = Math.sqrt(1 - el.e * el.e), c = Math.cos(el.w * rad), s = Math.sin(el.w * rad);
    const xp = el.a * (Math.cos(E) - el.e), yp = el.a * b * Math.sin(E);
    const Ed = Math.sqrt(K2 / el.a ** 3) / (1 - el.e * Math.cos(E));
    const vxp = -el.a * Math.sin(E) * Ed, vyp = el.a * b * Math.cos(E) * Ed;
    return { x: xp * c - yp * s, y: xp * s + yp * c, vx: vxp * c - vyp * s, vy: vxp * s + vyp * c };
  }
  const stC = (z) => (z > 1e-6 ? (1 - Math.cos(Math.sqrt(z))) / z : z < -1e-6 ? (Math.cosh(Math.sqrt(-z)) - 1) / -z : 0.5);
  const stS = (z) => {
    if (z > 1e-6) { const s = Math.sqrt(z); return (s - Math.sin(s)) / (s * s * s); }
    if (z < -1e-6) { const s = Math.sqrt(-z); return (Math.sinh(s) - s) / (s * s * s); }
    return 1 / 6;
  };
  /** Lambert's problem, prograde, single revolution (universal variables). Returns departure/arrival velocity or null. */
  function lambert(r1, r2, tof) {
    const a = Math.hypot(r1.x, r1.y), b = Math.hypot(r2.x, r2.y);
    let th = Math.acos(Math.max(-1, Math.min(1, (r1.x * r2.x + r1.y * r2.y) / (a * b))));
    if (r1.x * r2.y - r1.y * r2.x < 0) th = 2 * Math.PI - th;
    const A = Math.sin(th) * Math.sqrt((a * b) / (1 - Math.cos(th)));
    if (!(Math.abs(A) > 1e-9)) return null;
    const y = (z) => a + b + (A * (z * stS(z) - 1)) / Math.sqrt(stC(z));
    const Ft = (z) => { const yy = y(z); return Math.pow(yy / stC(z), 1.5) * stS(z) + A * Math.sqrt(yy) - Math.sqrt(K2) * tof; };
    let lo = -40, hi = 4 * Math.PI * Math.PI - 1e-6;
    while (lo < hi && !(y(lo) > 0)) lo += 0.25;
    if (!(Ft(lo) < 0) || !(Ft(hi) > 0)) return null;
    for (let i = 0; i < 70; i++) { const mid = 0.5 * (lo + hi); if (Ft(mid) > 0) hi = mid; else lo = mid; }
    const yy = y(0.5 * (lo + hi)), f = 1 - yy / a, g = A * Math.sqrt(yy / K2), gd = 1 - yy / b;
    return { v1: { x: (r2.x - f * r1.x) / g, y: (r2.y - f * r1.y) / g }, v2: { x: (gd * r2.x - r1.x) / g, y: (gd * r2.y - r1.y) / g } };
  }
  /** One transfer leg: Lambert arc + RK4 two-body propagation, sampled once per day. */
  function leg(from, to, dep, tof) {
    const s1 = planetState(from, dep), s2 = planetState(to, dep + tof), L = lambert(s1, s2, tof);
    const xs = new Float64Array(tof + 1), ys = new Float64Array(tof + 1);
    if (!L) { // degenerate geometry: draw a straight line, flag it
      for (let i = 0; i <= tof; i++) { xs[i] = s1.x + ((s2.x - s1.x) * i) / tof; ys[i] = s1.y + ((s2.y - s1.y) * i) / tof; }
      return { xs, ys, vinfDep: NaN, vinfArr: NaN, ok: false };
    }
    let q = [s1.x, s1.y, L.v1.x, L.v1.y];
    const acc = (u) => { const r3 = Math.pow(u[0] * u[0] + u[1] * u[1], 1.5); return [u[2], u[3], (-K2 * u[0]) / r3, (-K2 * u[1]) / r3]; };
    const add = (u, k, h) => u.map((v, i) => v + k[i] * h), sub = 8, h = 1 / sub;
    xs[0] = q[0]; ys[0] = q[1];
    for (let i = 1; i <= tof; i++) {
      for (let j = 0; j < sub; j++) {
        const k1 = acc(q), k2 = acc(add(q, k1, h / 2)), k3 = acc(add(q, k2, h / 2)), k4 = acc(add(q, k3, h));
        q = q.map((v, n) => v + (h / 6) * (k1[n] + 2 * k2[n] + 2 * k3[n] + k4[n]));
      }
      xs[i] = q[0]; ys[i] = q[1];
    }
    return {
      xs, ys, ok: true, miss: Math.hypot(q[0] - s2.x, q[1] - s2.y),
      vinfDep: Math.hypot(L.v1.x - s1.vx, L.v1.y - s1.vy) * AUD_KMS, vinfArr: Math.hypot(L.v2.x - s2.vx, L.v2.y - s2.vy) * AUD_KMS,
    };
  }
  const dayFromISO = (iso) => (Date.parse(iso + 'T12:00:00Z') - J2000_MS) / 864e5;
  const isoFromDay = (d) => new Date(J2000_MS + d * 864e5).toISOString().slice(0, 10);
  const yearOf = (d) => 2000 + d / 365.25;

  function buildMission(p) {
    const el = elements(p), d0 = Math.round(dayFromISO(p.departure));
    const tofOut = Math.round(p.tofOut), stay = Math.round(p.stayDays), tofBack = Math.round(p.tofBack);
    const round = p.missionType === 'roundtrip';
    const out = leg(el.earth, el.mars, d0, tofOut);
    const back = round ? leg(el.mars, el.earth, d0 + tofOut + stay, tofBack) : null;
    const nDays = tofOut + stay + (round ? tofBack : 0);
    const phase = new Uint8Array(nDays + 1), x = new Float64Array(nDays + 1), y = new Float64Array(nDays + 1), r = new Float64Array(nDays + 1);
    for (let i = 0; i <= nDays; i++) {
      if (i <= tofOut) { phase[i] = 0; x[i] = out.xs[i]; y[i] = out.ys[i]; }
      else if (i <= tofOut + stay || !round) { phase[i] = 1; const m = planetState(el.mars, d0 + i); x[i] = m.x; y[i] = m.y; }
      else { phase[i] = 2; const j = i - tofOut - stay; x[i] = back.xs[j]; y[i] = back.ys[j]; }
      r[i] = Math.hypot(x[i], y[i]);
    }
    return { el, d0, nDays, tofOut, stay, tofBack, round, out, back, phase, x, y, r };
  }
  /** Scan for the cheapest departure (and, for round trips, the cheapest stay) after a given date. */
  function findWindow(p, fromISO) {
    const el = elements(p), from = Math.round(dayFromISO(fromISO || p.departure));
    const cost = (a, b, dep, tof) => {
      const s1 = planetState(a, dep), s2 = planetState(b, dep + tof), L = lambert(s1, s2, tof);
      return L ? Math.hypot(L.v1.x - s1.vx, L.v1.y - s1.vy) + Math.hypot(L.v2.x - s2.vx, L.v2.y - s2.vy) : Infinity;
    };
    let best = { c: Infinity, d: from };
    for (let d = from; d < from + 800; d += 2) { const c = cost(el.earth, el.mars, d, p.tofOut); if (c < best.c) best = { c, d }; }
    let stay = p.stayDays, bc = Infinity;
    for (let s = 20; s <= 800; s += 4) { const c = cost(el.mars, el.earth, best.d + p.tofOut + s, p.tofBack); if (c < bc) { bc = c; stay = s; } }
    return { departure: isoFromDay(best.d), stayDays: stay };
  }

  // ---------- sun ----------
  function activity(year, p) { // 0 = solar minimum, 1 = maximum; fast rise, slow decay
    let ph = ((year - p.cycleMinYear - p.cycleShift) / p.cyclePeriod) % 1;
    if (ph < 0) ph += 1;
    return Math.sin(Math.PI * Math.pow(ph, 0.75)) ** 2;
  }
  const phiAt = (year, p) => p.phiMin + (p.phiMax - p.phiMin) * activity(year - p.gcrLagYears, p);

  // ---------- environment: everything that does not depend on chance ----------
  const NS1 = NS + 1; // every element, plus one slot for the secondary radiation
  /** Per-element view of a table of organ tallies. For each grid point: [dose | dose equivalent | brain fluence |
   *  marrow fluence], each NS1 long; dose and dose equivalent are weighted over organs like the effective dose. */
  function speciesTable(grid) {
    return grid.map((orgs) => {
      const t = new Float64Array(4 * NS1);
      for (let o = 0; o < NO; o++) {
        const w = ORGANS[o].w, a = orgs[o];
        for (let s = 0; s < NS; s++) { t[s] += w * a[SPD + s]; t[NS1 + s] += w * a[SPH + s]; }
        t[NS] += w * a[SD]; t[NS1 + NS] += w * a[SH];
      }
      for (let s = 0; s < NS; s++) { t[2 * NS1 + s] = orgs[BRAIN][SPF + s]; t[3 * NS1 + s] = orgs[MARROW][SPF + s]; }
      return t;
    });
  }
  function buildEnvironment(p) {
    const cal = !!p.secondaries, ions = Math.max(0, p.sepIons == null ? 1 : p.sepIons);
    const hull = [[p.shieldMaterial, p.shieldThickness]];
    const transitKey = ['t', p.shieldMaterial, p.shieldThickness, cal].join('|');
    const shelterKey = ['s', p.shieldMaterial, p.shieldThickness, p.shelterExtra, ions].join('|');
    const surfKey = ['m', p.atmColumn, p.habThickness, cal].join('|');
    const gcrTransit = memoize(transitKey, () => refineSun(PHI_GRID.map((phi) => organTallies(gcrSpectrum(phi), hull, cal))));
    const gcrSurface = memoize(surfKey, () => refineSun(PHI_GRID.map((phi) => surfaceTallies(() => gcrSpectrum(phi), p, cal))));
    const sepTransit = memoize('e' + transitKey + ions, () => refineStorms(R0_GRID.map((r0) => organTallies(sepSpectrum(r0, ions), hull, false))));
    const sepShelter = memoize(shelterKey, () => refineStorms(R0_GRID.map((r0) => organTallies(sepSpectrum(r0, ions), hull.concat([['polyethylene', p.shelterExtra]]), false))));
    const sepSurface = memoize('e' + surfKey + ions, () => refineStorms(R0_GRID.map((r0) => surfaceTallies(() => sepSpectrum(r0, ions), p, false))));
    const free = memoize('free', () => refineRows(PHI_GRID.map((phi) => tally(gcrSpectrum(phi)).slice(SPF, SPF + NS)), PHI_GRID, PHI_FINE, (v) => v));
    const sp = { gcrTransit: speciesTable(gcrTransit), gcrSurface: speciesTable(gcrSurface), sepTransit: speciesTable(sepTransit), sepShelter: speciesTable(sepShelter), sepSurface: speciesTable(sepSurface), free };
    const env = { mission: buildMission(p), gcrTransit, gcrSurface, sepTransit, sepShelter, sepSurface, sp, shield: null, back: null };
    const sh = shieldGeometry(p);
    if (sh) {
      // transport through the shield material is tabulated once per material and hull; thickness and coverage only re-weight it
      const shelter = hull.concat([['polyethylene', p.shelterExtra]]);
      const gTab = memoize('cg|' + sh.mat + transitKey, () => PHI_GRID.map((phi) => shieldTables(gcrSpectrum(phi), sh.mat, [hull], cal)[0]));
      const sTab = memoize('cs|' + sh.mat + shelterKey, () => R0_GRID.map((r0) => shieldTables(sepSpectrum(r0, ions), sh.mat, [hull, shelter], false)));
      const bare = { gcrTransit, sepTransit, sepShelter, sp: { gcrTransit: sp.gcrTransit, sepTransit: sp.sepTransit, sepShelter: sp.sepShelter } };
      env.gcrTransit = refineSun(gTab.map((t) => shieldAverage(t, sh.w)));
      env.sepTransit = refineStorms(sTab.map((t) => shieldAverage(t[0], sh.w)));
      env.sepShelter = refineStorms(sTab.map((t) => shieldAverage(t[1], sh.w)));
      env.sp = Object.assign({}, sp, { gcrTransit: speciesTable(env.gcrTransit), sepTransit: speciesTable(env.sepTransit), sepShelter: speciesTable(env.sepShelter) });
      env.shield = sh; env.bare = bare;
      if (!sh.bothLegs) env.back = bare; // cassettes left at Mars: the return cruise has the hull only
    }
    return env;
  }
  function gridPos(grid, v) {
    if (v <= grid[0]) return [0, 0];
    for (let i = 1; i < grid.length; i++) if (v <= grid[i]) return [i - 1, (v - grid[i - 1]) / (grid[i] - grid[i - 1])];
    return [grid.length - 2, 1];
  }

  /** GCR effective dose rate (mSv/day) for a given modulation potential; used for the "how much is the Sun deflecting" readout. */
  function gcrEffRate(env, p, phi, surface) {
    const tab = surface ? env.gcrSurface : env.gcrTransit, [g0, gf] = gridPos(PHI_FINE, phi);
    let e = 0;
    for (let o = 0; o < NO; o++) {
      const a = tab[g0][o], b = tab[g0 + 1][o];
      const v = (k) => a[k] + (b[k] - a[k]) * gf, d = v(DL) + v(DH);
      e += ORGANS[o].w * (d + p.hzeFactor * (v(HL) + v(HH) - d));
    }
    return e * DAY * 1e3 * p.gcrMultiplier;
  }

  /** Effective dose (mSv) of one storm per unit >30 MeV proton fluence, as the mission reads it off the tables, for a
   *  hardness r0 in MV. where: 'sepTransit' (hull), 'sepShelter' or 'sepSurface'. */
  function sepEffDose(env, p, r0, where) {
    const [j, jf] = gridPos(R0_FINE, r0);
    let e = 0;
    for (let o = 0; o < NO; o++) {
      const a = env[where][j][o], b = env[where][j + 1][o], v = (k) => a[k] + (b[k] - a[k]) * jf, d = v(DL) + v(DH);
      e += ORGANS[o].w * (d + p.hzeFactor * (v(HL) + v(HH) - d));
    }
    return e * 1e3;
  }

  // ---------- random ----------
  function rngFrom(seed) {
    let a = (seed >>> 0) + 0x9e3779b9;
    const u = () => { a |= 0; a = (a + 0x6d2b79f5) | 0; let t = Math.imul(a ^ (a >>> 15), 1 | a); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };
    const normal = () => Math.sqrt(-2 * Math.log(1 - u())) * Math.cos(2 * Math.PI * u());
    const poisson = (l) => { if (l <= 0) return 0; const L = Math.exp(-l); let k = 0, q = 1; do { k++; q *= u(); } while (q > L); return k - 1; };
    return { u, normal, poisson };
  }

  const CANCER_SPREAD = 0.3; // person-to-person spread of cancer sensitivity (sigma of ln c); model assumption
  /** Lifetime risk of radiation-induced fatal cancer for an effective dose in Sv (linear at low dose, saturating). */
  const reidOf = (p, sv, personal) => 1 - Math.exp(-p.cancerRiskPerSv * sv * (personal || 1));

  // ---------- the mission ----------
  /** Fly one mission. record=true keeps day-by-day arrays for playback; false returns only the summary (Monte Carlo). */
  function simulate(p, env, seed, record) {
    const m = env.mission, n = m.nDays, rng = rngFrom(seed == null ? p.seed : seed);
    const crewN = Math.max(1, Math.round(p.crew));
    const crew = [];
    // sens and lethal are lognormal around a median (LD50 is a median). The 5% per Sv cancer coefficient is a population
    // mean, so the cancer factor must average 1: exp(s x) alone averages exp(s^2 / 2), 4.6% too high at s = CANCER_SPREAD.
    for (let c = 0; c < crewN; c++) crew.push({ sens: Math.exp(0.15 * rng.normal()), cancer: Math.exp(CANCER_SPREAD * rng.normal() - CANCER_SPREAD ** 2 / 2), lethal: p.ld50 * Math.exp(p.ldSigma * rng.normal()), deadDay: -1, peakFrac: 0 });
    const fail = ORGANS.map((o, i) => (i === MARROW ? p.ld50 : o.fail));
    const decay = ORGANS.map((o) => (isFinite(o.tau) ? Math.exp(-1 / (o.tau * p.repairScale)) : 1));
    const cumD = new Float64Array(NO), cumH = new Float64Array(NO), cumG = new Float64Array(NO), inj = new Float64Array(NO), peakInj = new Float64Array(NO);
    const hitFe = new Float64Array(NO), hitHZE = new Float64Array(NO), flu = new Float64Array(6);
    const dailyG = ORGANS.map(() => new Float32Array(n + 1));
    let E = 0, Egcr = 0, Esep = 0, dz10Brain = 0, dz10Year = 0, maxSepE = 0, gcrDoseSum = 0;
    const dz10Daily = new Float32Array(n + 1), brainDaily = new Float32Array(n + 1); // absorbed Gy in the brain
    const events = [];
    const rec = record ? {
      E: new Float32Array(n + 1), rate: new Float32Array(n + 1), phi: new Float32Array(n + 1), act: new Float32Array(n + 1),
      inj: ORGANS.map(() => new Float32Array(n + 1)), cumG: ORGANS.map(() => new Float32Array(n + 1)),
      hp: crew.map(() => new Float32Array(n + 1)), hitFe: new Float32Array(n + 1), hitHZE: new Float32Array(n + 1), feCount: new Float32Array(n + 1),
    } : null;
    const areaCm2 = p.nucleusArea * 1e-8, hz = p.hzeFactor;
    let feCount = 0;
    // per-element ledger (playback only): running totals for cosmic rays (g) and solar storms (s)
    const ledger = () => ({ E: [], D: [], hit: [], flu: [] });
    const ion = record ? { gcr: ledger(), sep: ledger(), free: [] } : null;
    const cg = new Float64Array(4 * NS1), cs = new Float64Array(4 * NS1), cf = new Float64Array(NS);
    if (ion) {
      for (const L of [ion.gcr, ion.sep]) for (const k of ['E', 'D', 'hit', 'flu']) for (let s = 0; s < NS1; s++) L[k].push(new Float32Array(n + 1));
      for (let s = 0; s < NS; s++) ion.free.push(new Float32Array(n + 1));
    }
    const addIons = (acc, A, B, f, wgt) => {
      for (let s = 0; s < NS1; s++) {
        const d = (A[s] + (B[s] - A[s]) * f) * wgt, h = (A[NS1 + s] + (B[NS1 + s] - A[NS1 + s]) * f) * wgt;
        acc[s] += d + hz * (h - d); acc[NS1 + s] += d;
        acc[2 * NS1 + s] += (A[2 * NS1 + s] + (B[2 * NS1 + s] - A[2 * NS1 + s]) * f) * wgt * areaCm2;
        acc[3 * NS1 + s] += (A[3 * NS1 + s] + (B[3 * NS1 + s] - A[3 * NS1 + s]) * f) * wgt;
      }
    };

    for (let i = 0; i <= n; i++) {
      const year = yearOf(m.d0 + i), act = activity(year, p), phi = phiAt(year, p), surface = m.phase[i] === 1, r = m.r[i];
      const dayG = new Float64Array(NO); let dayE = 0;
      if (i > 0) {
        // galactic cosmic rays: one day's worth
        const tr = env.back && m.phase[i] === 2 ? env.back : env; // transit tables for this leg
        const tab = surface ? env.gcrSurface : tr.gcrTransit, [g0, gf] = gridPos(PHI_FINE, phi);
        const scale = DAY * p.gcrMultiplier * (1 + p.gcrGradient * (r - 1));
        for (let o = 0; o < NO; o++) {
          const a = tab[g0][o], b = tab[g0 + 1][o], v = (k) => (a[k] + (b[k] - a[k]) * gf) * scale;
          const d = v(DL) + v(DH), h = d + hz * (v(HL) + v(HH) - d), g = d + hz * (v(GL) + v(GH) - d);
          cumD[o] += d;
          cumH[o] += h; dayG[o] += g; dayE += ORGANS[o].w * h;
          hitFe[o] += v(FLU + 5) * areaCm2;
          hitHZE[o] += (v(FLU + 2) + v(FLU + 3) + v(FLU + 4) + v(FLU + 5)) * areaCm2;
          if (o === BRAIN) { brainDaily[i] = d; dz10Daily[i] = v(DZ10); }
          if (o === MARROW) { for (let q = 0; q < 6; q++) flu[q] += v(FLU + q); feCount += v(FLU + 5) * BODY_AREA; gcrDoseSum += v(DL) + v(DH); }
        }
        Egcr += dayE;
        if (ion) {
          const st = surface ? env.sp.gcrSurface : tr.sp.gcrTransit, fr = env.sp.free;
          addIons(cg, st[g0], st[g0 + 1], gf, scale);
          for (let s = 0; s < NS; s++) cf[s] += (fr[g0][s] + (fr[g0 + 1][s] - fr[g0][s]) * gf) * scale;
        }
        // solar storms
        const nEv = rng.poisson((p.sepRatePeak * act) / 365.25);
        for (let e = 0; e < nEv; e++) {
          const f30 = Math.min(p.sepCap, Math.pow(10, p.sepMu + p.sepSigma * rng.normal())) * Math.pow(r, -p.sepRadialExp);
          const r0 = Math.min(210, Math.max(40, p.sepR0 * Math.exp(p.sepR0Sigma * rng.normal()))), [j0, jf] = gridPos(R0_FINE, r0);
          const open = surface ? env.sepSurface : tr.sepTransit, shel = surface ? env.sepSurface : tr.sepShelter, sc = surface ? 0 : p.shelterCompliance;
          let evE = 0, evM = 0;
          for (let o = 0; o < NO; o++) {
            const v = (k) => f30 * ((1 - sc) * (open[j0][o][k] + (open[j0 + 1][o][k] - open[j0][o][k]) * jf) + sc * (shel[j0][o][k] + (shel[j0 + 1][o][k] - shel[j0][o][k]) * jf));
            const d = v(DL) + v(DH), h = d + hz * (v(HL) + v(HH) - d), g = d + hz * (v(GL) + v(GH) - d);
            cumD[o] += d; cumH[o] += h; dayG[o] += g; evE += ORGANS[o].w * h;
            hitFe[o] += v(FLU + 5) * areaCm2;
            hitHZE[o] += (v(FLU + 2) + v(FLU + 3) + v(FLU + 4) + v(FLU + 5)) * areaCm2;
            if (o === BRAIN) { brainDaily[i] += d; dz10Daily[i] += v(DZ10); }
            if (o === MARROW) { evM = g; for (let q = 0; q < 6; q++) flu[q] += v(FLU + q); feCount += v(FLU + 5) * BODY_AREA; }
          }
          dayE += evE; Esep += evE; maxSepE = Math.max(maxSepE, evE);
          if (ion) {
            const so = surface ? env.sp.sepSurface : tr.sp.sepTransit, ss = surface ? env.sp.sepSurface : tr.sp.sepShelter;
            addIons(cs, so[j0], so[j0 + 1], jf, f30 * (1 - sc)); addIons(cs, ss[j0], ss[j0 + 1], jf, f30 * sc);
          }
          events.push({ day: i, fluence30: f30, r0, effMSv: evE * 1e3, marrowGyEq: evM, surface });
        }
        E += dayE;
        for (let o = 0; o < NO; o++) {
          cumG[o] += dayG[o]; dailyG[o][i] = dayG[o];
          inj[o] = inj[o] * decay[o] + dayG[o];
          if (inj[o] > peakInj[o]) peakInj[o] = inj[o];
        }
      }
      for (let c = 0; c < crewN; c++) {
        const cr = crew[c];
        if (cr.deadDay < 0 && inj[MARROW] * cr.sens > cr.lethal) cr.deadDay = i;
        let frac = 0;
        for (let o = 0; o < NO; o++) frac = Math.max(frac, (inj[o] * cr.sens) / fail[o]);
        cr.peakFrac = Math.max(cr.peakFrac, frac);
        if (rec) rec.hp[c][i] = cr.deadDay >= 0 ? 0 : Math.max(0, 100 * (1 - Math.min(1, frac) - reidOf(p, E, cr.cancer)));
      }
      if (rec) {
        rec.E[i] = E * 1e3; rec.rate[i] = dayE * 1e3; rec.phi[i] = phi; rec.act[i] = act;
        for (let o = 0; o < NO; o++) { rec.inj[o][i] = inj[o]; rec.cumG[o][i] = cumG[o]; }
        rec.hitFe[i] = hitFe[BRAIN]; rec.hitHZE[i] = hitHZE[BRAIN]; rec.feCount[i] = feCount;
        for (let s = 0; s < NS1; s++) {
          ion.gcr.E[s][i] = cg[s] * 1e3; ion.gcr.D[s][i] = cg[NS1 + s] * 1e3; ion.gcr.hit[s][i] = cg[2 * NS1 + s]; ion.gcr.flu[s][i] = cg[3 * NS1 + s];
          ion.sep.E[s][i] = cs[s] * 1e3; ion.sep.D[s][i] = cs[NS1 + s] * 1e3; ion.sep.hit[s][i] = cs[2 * NS1 + s]; ion.sep.flu[s][i] = cs[3 * NS1 + s];
        }
        for (let s = 0; s < NS; s++) ion.free[s][i] = cf[s];
      }
    }

    const window = (arr, w) => { let s = 0, best = 0; for (let i = 0; i < arr.length; i++) { s += arr[i]; if (i >= w) s -= arr[i - w]; if (s > best) best = s; } return best; };
    const organs = ORGANS.map((o, i) => ({
      key: o.key, label: o.label, doseGy: cumD[i], doseEqSv: cumH[i], gyEq: cumG[i], peakInjury: peakInj[i],
      failFrac: peakInj[i] / fail[i], onsetExceeded: peakInj[i] > o.onset,
      max30: window(dailyG[i], 30) * 1e3, maxYear: window(dailyG[i], 365) * 1e3,
      hitFe: hitFe[i], hitHZE: hitHZE[i],
    }));
    dz10Year = window(dz10Daily, 365); dz10Brain = dz10Daily.reduce((a, b) => a + b, 0);
    const limits = [];
    ORGANS.forEach((o, i) => {
      if (!o.nasa) return;
      const s = organs[i], abs = i === BRAIN; // the brain row of the standard is in absorbed mGy, the others in mGy-Eq
      limits.push({ organ: o.label, unit: abs ? 'mGy' : 'mGy-Eq', d30: abs ? window(brainDaily, 30) * 1e3 : s.max30, d30Limit: o.nasa[0],
        year: abs ? window(brainDaily, 365) * 1e3 : s.maxYear, yearLimit: o.nasa[1], career: (abs ? s.doseGy : s.gyEq) * 1e3, careerLimit: o.nasa[2] });
    });
    const reid = crew.map((c) => reidOf(p, E, c.cancer));
    return {
      nDays: n, events, organs, limits, rec, crew, ion,
      effMSv: E * 1e3, effGcrMSv: Egcr * 1e3, effSepMSv: Esep * 1e3, maxSepMSv: maxSepE * 1e3,
      deaths: crew.filter((c) => c.deadDay >= 0).length,
      reid, reidMean: reid.reduce((a, b) => a + b, 0) / crewN,
      cnsZ10: { year: dz10Year * 1e3, career: dz10Brain * 1e3, yearLimit: 100, careerLimit: 250 },
      fluence: Array.from(flu), feThroughBody: feCount,
      meanDoseRateGyPerS: n ? gcrDoseSum / (n * DAY) : 0,
      vinf: { outDep: env.mission.out.vinfDep, outArr: env.mission.out.vinfArr, backDep: env.mission.back ? env.mission.back.vinfDep : null, backArr: env.mission.back ? env.mission.back.vinfArr : null },
    };
  }

  /** Repeat the mission with different solar-storm luck and crew sensitivity. */
  function monteCarlo(p, env, runs, seed0) {
    const E = [], worstSep = []; let deaths = 0, anyDeath = 0, over600 = 0, reid = 0;
    const onset = new Float64Array(NO), failed = new Float64Array(NO);
    for (let i = 0; i < runs; i++) {
      const s = simulate(p, env, (seed0 || 1000) + i * 7919, false);
      E.push(s.effMSv); worstSep.push(s.maxSepMSv); deaths += s.deaths; if (s.deaths) anyDeath++;
      if (s.effMSv > 600) over600++;
      reid += s.reidMean;
      s.organs.forEach((o, k) => { if (o.onsetExceeded) onset[k]++; if (o.failFrac >= 1) failed[k]++; });
    }
    E.sort((a, b) => a - b); worstSep.sort((a, b) => a - b);
    const q = (arr, f) => arr[Math.min(arr.length - 1, Math.floor(f * arr.length))];
    const crewN = Math.max(1, Math.round(p.crew));
    return {
      runs, E, effMedian: q(E, 0.5), eff05: q(E, 0.05), eff95: q(E, 0.95), effMax: E[E.length - 1],
      worstSep95: q(worstSep, 0.95), worstSepMax: worstSep[worstSep.length - 1],
      pDeathPerCrew: deaths / (runs * crewN), pAnyDeath: anyDeath / runs, pOver600: over600 / runs, reidMean: reid / runs,
      pOnset: ORGANS.map((o, k) => ({ label: o.label, p: onset[k] / runs, pFail: failed[k] / runs })),
    };
  }

  // ---------- late effects: what the crew carry home ----------
  // Risk coefficients for the decades after return. Each value is from the paper named beside it.
  const LATE = {
    // Little MP et al. 2012, "Systematic review and meta-analysis of circulatory disease from exposure to low-level
    // ionizing radiation and estimates of potential population mortality risks", Environ Health Perspect 120:1503.
    // Table 2, random-effects excess relative risk per Sv, [central, 95% CI low, high]. The lower bound of `other`
    // is printed as -0.00.
    err: {
      ihd: [0.10, 0.04, 0.15], // ischaemic heart disease (heart attack)
      stroke: [0.21, 0.02, 0.39], // cerebrovascular disease
      nonIhd: [0.08, -0.12, 0.28], // heart disease other than IHD
      other: [0.19, 0.00, 0.38], // all other circulatory disease
    },
    // Same paper, Table 3: excess population mortality risk, all circulatory disease, per Sv. Four of its nine
    // countries. These are all-age population figures; the model applies the US one to a 45-year-old crew.
    ear: { US: [0.0448, 0.0222, 0.0674], UK: [0.0507, 0.0255, 0.0758], France: [0.0250, 0.0077, 0.0422], Russia: [0.0851, 0.0400, 0.1302] },
    population: 'US',
    // No dose-and-dose-rate effectiveness factor is applied to circulatory risk (as in Cucinotta et al. 2013).
    ddrefCirc: 1,
    // Years of life lost per radiation-induced death. Cancer: ~15 y for a 45-year-old astronaut, gamma rays
    // (Cucinotta et al. 2013, PLOS ONE 8:e74988; more for heavy ions). Circulatory: 7.5 y is 15 / 2, this model's
    // arithmetic from "about 2-times higher loss of life expectancy for cancer deaths compared to circulatory related
    // deaths" (Cucinotta, Cacao, Kim & Saganti 2020, Acta Astronautica 166:529, abstract). No source prints 7.5.
    yllCancer: 15, yllCirc: 7.5,
    // Remaining life expectancy at 45: 35.3 years (United States Life Tables, 2022, NVSR 74(2)).
    lifeLeft45: 35, crewAge: 45,
    // Lens of the eye: ICRP Publication 118 (2012) threshold for vision-impairing cataract, Gy.
    cataractGy: 0.5,
    // Cross-check: Cucinotta et al. 2013 PLOS ONE Table 1, 940-day Mars mission, 45-year-old never-smokers, %REID.
    cucinotta2013: { days: 940, male: { cancer: 2.75, circ: 1.62, total: 4.28 }, female: { cancer: 3.56, circ: 1.55, total: 4.98 } },
  };
  const LATE_KEYS = ['heartGy', 'heartGyEq', 'lensGy', 'lensGyEq', 'brainGyEq', 'brainFeHits', 'brainHzeHits', 'effSv', 'reidCancer', 'deathFrac'];

  /** Re-fly the mission and keep, for every run, the doses that matter after return. Arrays, one entry per run. */
  function lateSamples(p, env, runs, seed0) {
    const out = {}; for (const k of LATE_KEYS) out[k] = [];
    const H = ORGANS.findIndex((o) => o.key === 'heart');
    for (let i = 0; i < runs; i++) {
      const s = simulate(p, env, (seed0 || 5000) + i * 7919, false), o = s.organs;
      out.heartGy.push(o[H].doseGy); out.heartGyEq.push(o[H].gyEq);
      // lens damage is never repaired (tau = Infinity), so the peak unrepaired dose is the whole mission's dose
      out.lensGy.push(o[LENS].doseGy); out.lensGyEq.push(o[LENS].peakInjury);
      out.brainGyEq.push(o[BRAIN].gyEq); out.brainFeHits.push(o[BRAIN].hitFe); out.brainHzeHits.push(o[BRAIN].hitHZE);
      out.effSv.push(s.effMSv / 1e3); out.reidCancer.push(s.reidMean); out.deathFrac.push(s.deaths / s.crew.length);
    }
    return out;
  }

  /** Share of people who die of each of two competing causes, given the risk of each on its own. Nobody dies twice: a risk
   *  R is a cumulative hazard h = -ln(1 - R), the hazards add, and the deaths split in proportion to them (this assumes
   *  both hazards run over the same years of life). cancer + circ + none = 1, and cancer + circ = 1 - (1 - Rc)(1 - Rr). */
  function competing(cancer, circ) {
    const hz = (r) => -Math.log(1 - Math.min(r, 1 - 1e-12)), a = hz(cancer), b = hz(circ), any = 1 - Math.exp(-a - b);
    return a + b > 0 ? { cancer: (any * a) / (a + b), circ: (any * b) / (a + b), none: 1 - any } : { cancer: 0, circ: 0, none: 1 };
  }

  /** Turn per-run samples into lifetime risks. basis 'gyEq' (RBE-weighted, central) or 'gy' (absorbed, lower bound). */
  function lateSummary(p, smp, basis) {
    const L = LATE, n = smp.effSv.length, eq = basis !== 'gy';
    const heart = eq ? smp.heartGyEq : smp.heartGy, lens = eq ? smp.lensGyEq : smp.lensGy;
    const ear = L.ear[L.population];
    const circ = (d, k) => 1 - Math.exp(-(k == null ? ear[0] : k) * d / L.ddrefCirc);
    const mean = (a) => a.reduce((x, y) => x + y, 0) / Math.max(1, a.length);
    const qs = (a) => { const s = a.slice().sort((x, y) => x - y), q = (f) => s[Math.min(s.length - 1, Math.floor(f * s.length))]; return { p05: q(0.05), p50: q(0.5), p95: q(0.95), mean: mean(a) }; };
    const reidCirc = heart.map((d) => circ(d)), pAcute = mean(smp.deathFrac);
    const both = smp.reidCancer.map((c, i) => 1 - (1 - c) * (1 - reidCirc[i]));
    const split = smp.reidCancer.map((c, i) => competing(c, reidCirc[i])), late = (k) => mean(split.map((x, i) => (1 - smp.deathFrac[i]) * x[k]));
    const yll = split.map((x, i) => smp.deathFrac[i] * L.lifeLeft45 + (1 - smp.deathFrac[i]) * (x.cancer * L.yllCancer + x.circ * L.yllCirc));
    const D = mean(heart), rr = (e) => [1 + e[0] * D, 1 + e[1] * D, 1 + e[2] * D];
    const U = p.cancerUncertainty || 1, rc = mean(smp.reidCancer), rcirc = mean(reidCirc);
    return {
      runs: n, basis: eq ? 'gyEq' : 'gy', unit: eq ? 'Gy-Eq' : 'Gy',
      heart: qs(heart), heartGy: qs(smp.heartGy), heartGyEq: qs(smp.heartGyEq), lens: qs(lens), lensGy: qs(smp.lensGy), lensGyEq: qs(smp.lensGyEq),
      brainGyEq: qs(smp.brainGyEq), brainFeHits: qs(smp.brainFeHits), brainHzeHits: qs(smp.brainHzeHits), effSv: qs(smp.effSv),
      pCataract: lens.filter((d) => d > L.cataractGy).length / Math.max(1, n),
      pCataractGy: smp.lensGy.filter((d) => d > L.cataractGy).length / Math.max(1, n),
      pCataractGyEq: smp.lensGyEq.filter((d) => d > L.cataractGy).length / Math.max(1, n),
      pAcute,
      reidCancer: Object.assign(qs(smp.reidCancer), { lo: rc / U, hi: Math.min(1, rc * U) }),
      reidCirc: Object.assign(qs(reidCirc), { lo: circ(D, ear[1]), hi: circ(D, ear[2]) }),
      reidCircByPop: Object.keys(L.ear).map((k) => ({ pop: k, perSv: L.ear[k][0], reid: circ(D, L.ear[k][0]) })),
      reidTotal: qs(both),
      yll: qs(yll), monthsLost: mean(yll) * 12,
      rrIhd: rr(L.err.ihd), rrStroke: rr(L.err.stroke), rrNonIhd: rr(L.err.nonIhd), rrOther: rr(L.err.other),
      // per crew member, the lifetime "lottery": which way radiation ends a life, if it does
      lottery: { acute: pAcute, cancer: late('cancer'), circ: late('circ'), none: late('none') },
    };
  }

  /** Monte Carlo of late effects: re-fly `runs` missions and summarise what happens over the rest of the crew's lives. */
  function lateEffects(p, env, runs, seed0, basis) { return lateSummary(p, lateSamples(p, env, runs, seed0), basis); }

  return {
    DEFAULTS, ORGANS, SPECIES, MATERIALS, LUNAR_SOILS, CRUISE_SHIELDS, CRUISE_COVER, CRUISE_MODULE, shieldGeometry, GROUPS, PHI_GRID, R0_GRID, RAD_CRUISE, RAD_SURFACE, BODY_AREA, LATE,
    lateSamples, lateSummary, lateEffects, competing,
    buildEnvironment, simulate, monteCarlo, findWindow, gcrEffRate, sepEffDose, reidOf, buildMission, planetState, elements, lambert, leg,
    activity, phiAt, yearOf, dayFromISO, isoFromDay,
    // exposed for checks and for anyone who wants to poke at the physics
    physics: { T, stopping, tables, march, tally, yields: YIELD, gcrSpectrum, sepSpectrum, organTallies, surfaceTallies, refineSun, refineStorms, calibration, lambda, applyCal, fields: { DL, DH, HL, HH, GL, GH, DZ10, FLU, LET10, LET100, SRC, SD, SH, SPD, SPH, SPF } },
  };
});
