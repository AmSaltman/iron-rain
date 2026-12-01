# Iron Rain

A rerunnable simulation of a crewed Earth–Mars mission through galactic cosmic rays (GCR, including the iron nuclei made in supernovae) and solar storms. It asks one question: does the crew die, lose an organ, or get cancer?

**Live:** https://iron-rain-nine.vercel.app (every push to `main` redeploys it)

## Run it

| What | How |
|---|---|
| Open the simulator | Open `iron-rain.html` in a browser (single file), or `index.html` (needs `sim-core.js` beside it) |
| Re-check the model against published data | `node check.js` |
| Rebuild the single-file version after edits | `node bundle.js` (also inlines `iron-rain-deck.pptx` into the Slides download link, if present) |
| Rebuild the slide deck | `python3 deck.py` → `iron-rain-deck.pptx` (needs python-pptx and Pillow; numbers from `sim-core.js` and `ice-results.json`, screenshots from `deck-shots/`) |
| Use the model from code | `const S = require('./sim-core.js')`, then `S.buildEnvironment(params)`, `S.simulate(params, env, seed, true)`, `S.monteCarlo(params, env, runs)`, `S.lateEffects(params, env, runs)` (late effects; `S.LATE` holds the risk coefficients) |

The page has six views and a settings drawer:

| View | What it shows |
|---|---|
| **Flight** | A 3D map of the inner solar system with the flight path, the Sun's magnetic spiral and the cosmic-ray rain. Drag to orbit, scroll to zoom, or pick a camera (Auto, System, Ship, Top). Below it: dose, dose by particle group, organs. On the right: verdict, destination, crew health, solar activity. |
| **Particles** | Every element from hydrogen to nickel, plus the secondary radiation. Five ways to look: periodic table, ranking, energy spectrum, a cell-scale view of tracks crossing nuclei, and a sortable data table. Five measures: biological dose, absorbed dose, particle count, cell hits, and the share stopped by shielding. |
| **Verdict** | The argument as six claims, the 2,000-mission re-fly, and a list of what is and is not simulated. |
| **Long-term** | What happens to the crew over the rest of their lives after they come home. 800 missions are re-flown in the page (recomputed when settings change) and turned into expected months of life lost, the odds of no radiation death, a cancer death or a circulatory death (a 100-person dot grid), and cards for cancer, heart attack, stroke, cataract and brain, each with its formula solved. Also a comparison with Cucinotta et al. 2013 and a switch between RBE-weighted Gy-Eq (central) and absorbed Gy (lower bound) for heart and eyes. |
| **Paper** | A research-paper write-up generated from the settings on screen: all 26 equations for the particles, the biology and the late effects, each followed by its solved numbers, plus tables for every element, every organ and every crew member, and the validation checks recomputed in the page. "Print or save as PDF" exports it. |
| **Slides** | The 18-slide deck, one 16:9 slide at a time: arrows or the arrow keys, a numbered strip to jump, and **Download .pptx**. Every number is recomputed from the settings on screen (the Mars-regolith bars re-fly the mission at five thicknesses when the view opens); the lunar-ice slides are the `ice.js` study of the default mission. The downloadable `iron-rain-deck.pptx` is a snapshot of the default mission, with speaker notes on every slide. |
| **Settings** | Every parameter, in a drawer that opens from the top-right button. The map and the numbers update as you move a slider. |

Every parameter lives in `DEFAULTS` at the top of `sim-core.js`.

## What the default mission shows

Launch 2033-04-13, 180 days out, 600 on Mars, 180 back, 20 g/cm² aluminum hull, four crew. 5,000 re-flown missions with different solar-storm luck:

| Question | Result |
|---|---|
| Death from acute radiation sickness | 1 crew member in 20,000 (an extreme storm with the shelter only 90% used) |
| Organ failure (heart, liver, kidneys, marrow, skin, brain) | None. Closest organ reaches 10% of its failure dose |
| Eyes | Lens ends at 98% of the cataract threshold; crosses it in 33% of missions. Cataract, not blindness |
| Heart | Ends at 92% of the first-effect threshold; crosses it in 11% of missions |
| Cancer | 739 mSv, about +3.9% lifetime risk of fatal cancer (plausible range 1.2–11%). Over NASA's 600 mSv career limit |
| Iron hits | 0.19% of brain-cell nuclei crossed by an iron nucleus over the whole mission; a given nucleus waits about 1,400 years between iron hits. 9.6 million iron nuclei pass through each body |

So the claim "no acute death and no organ failure" holds with a wide margin. The claim "no cancer mutations" does not: the risk is small but not zero, and it is the reason this mission breaks NASA's current limit.

| Scenario | Dose mSv | Cancer +% | Lens, % of cataract dose | Worst organ, % of failure dose | Acute death | Brain nuclei hit by iron |
|---|---|---|---|---|---|---|
| Default | 739 | 3.9 | 98 | 10 | 0.005% | 0.19% |
| Solar minimum for the whole flight | 1436 | 7.2 | 197 | 20 | 0.0% | 0.26% |
| Solar maximum for the whole flight | 625 | 3.3 | 82 | 8 | 0.0% | 0.17% |
| Hull 5 g/cm² | 754 | 4.0 | 95 | 10 | 0.0% | 0.48% |
| Hull 40 g/cm² aluminum | 660 | 3.4 | 91 | 9 | 0.0% | 0.06% |
| Hull 40 g/cm² polyethylene | 589 | 3.0 | 82 | 8 | 0.0% | 0.01% |
| 90-day transits | 505 | 2.6 | 68 | 7 | 0.0% | 0.10% |
| Dense tracks fully spared (multiplier 0) | 234 | 1.3 | 50 | 5 | 0.0% | 0.19% |
| Dense tracks twice as harmful (multiplier 2) | 1244 | 6.3 | 146 | 15 | 0.0% | 0.19% |
| Cosmic rays ×10 (nearby supernova) | 7362 | 32 | 963 | 96 | 0.0% | 1.9% |
| Cosmic rays ×100 | 73589 | 96 | 9614 | 961 | 21% | 17% |

What moves the answer: when you fly in the solar cycle (factor of two), how long you are in transit, and how harmful dense tracks really are. What barely moves it: hull thickness. Thick shielding stops iron nuclei but replaces them with secondary radiation.

## Late effects after return (Long-term view)

The model's own Monte Carlo is re-run and, for every mission, the heart, lens and brain doses, the effective dose and the cancer risk are kept (`lateSamples` / `lateSummary` / `lateEffects` in `sim-core.js`). The coefficients sit in one table, `LATE`, with sources in comments:

| Effect | How | Source |
|---|---|---|
| Cancer | The model's own REID, 5%/Sv of effective dose, uncertainty factor `cancerUncertainty`; about 15 years of life lost per death (45-year-old, gamma rays; more for heavy ions) | Cucinotta et al. 2013, PLOS ONE 8:e74988 |
| Heart attack (IHD), stroke | Relative risk 1 + ERR·D on heart dose. ERR per Sv: IHD 0.10 (0.04–0.15), stroke 0.21 (0.02–0.39), other heart 0.08 (−0.12–0.28), other circulatory 0.19 (0.00–0.38) | Little et al. 2012, Environ Health Perspect 120:1503 (random effects) |
| All circulatory deaths | 1 − exp(−EAR·D), EAR 4.48%/Sv (US; 2.22–6.74), also UK 5.07, France 2.50, Russia 8.51. No DDREF. About 7.5 years lost per death, half of a cancer death | Little et al. 2012; Cucinotta et al. 2013, 2020 |
| Dose for heart and eyes | RBE-weighted Gy-Eq as the central case, absorbed Gy as a lower bound (switch in the view) | |
| Cataract | Share of missions with lens dose above 0.5 Gy; appears years to decades later, treated by surgery, not blindness | ICRP Publication 118 |
| Brain | Not quantified: dose and iron hits per brain-cell nucleus only. Rodents show synapse loss and memory deficits at comparable heavy-ion doses | NASA HRP CNS evidence report; Parihar et al. 2015 (Limoli lab) |
| Life lost | REID_cancer × 15 + REID_circ × 7.5 years, against about 35 years left at 45 (approximate, US life tables) | |

Default mission, 800 re-flights: heart 0.46 Gy-Eq median (0.46–0.53), lens 0.49 Gy-Eq, above 0.5 Gy in 33% of missions, brain 0.47 Gy-Eq. Lifetime risk of radiation death 5.9% (cancer 3.8%, circulatory 2.1%; 1.1% on absorbed Gy). Heart-attack risk ×1.048, stroke ×1.100. Expected life lost about 9 months per crew member, but as a lottery: 94% lose nothing, 3.8% lose about 15 years, 2.1% about 7.5. Cucinotta et al. 2013 (Table 1, 940-day Mars mission, 45-year-old never-smokers) give cancer 2.75% / 3.56%, circulatory 1.62% / 1.55%, combined 4.28% / 4.98% (men / women); `node check.js` checks the default mission lands in that range. Caveats: straight-line dose response, no measured heavy-ion RBE for blood vessels, coefficients from atomic-bomb and occupational cohorts, all crew at a nominal 45 with sex not modelled. The 15 Gy-Eq heart "failure" bar used in flight is acute, radiotherapy-scale damage; the late risk is slow atherosclerosis over 10–30 years.

## Which particles are simulated

| Radiation | Status | How |
|---|---|---|
| Galactic cosmic rays, hydrogen to nickel | Included | All 28 elements carried one by one, each with its own measured abundance, charge, mass, spectrum, stopping power and nuclear cross-section |
| Fragments of those nuclei | Included | A nucleus that breaks up in the hull, Mars's air, regolith or tissue carries on as lighter elements; charge is conserved |
| Neutrons, pions, knocked-out protons, target fragments | Fitted | One build-up term sized to the dose Curiosity measured in cruise |
| Solar-storm protons | Included | Random storms that follow the solar cycle |
| Solar-storm helium and heavier ions | Included | 20 elements at the average composition of large storms. Helium adds about 14% to a storm's dose; the rest stop in the first centimetre of hull |
| Elements heavier than nickel | Left out | Together about 0.1% of the iron flux (Mewaldt 1989) |
| Cosmic-ray electrons, positrons, gamma rays | Left out | About 1% of the particle flux, sparsely ionising |
| Earth's radiation belts | Left out | Crossed in hours |
| Solar wind, anomalous cosmic rays | Left out | Stopped by the first millimetre of hull |
| Isotopes | Simplified | One mass number per element (helium-3 counted as helium-4) |

Where the default mission's 739 mSv comes from:

| Source | mSv | Share |
|---|---|---|
| Secondary radiation (fitted term) | 616 | 83% |
| Hydrogen | 42 | 5.6% |
| Helium | 12 | 1.6% |
| Lithium to fluorine | 14 | 1.9% |
| Neon to sulfur | 24 | 3.3% |
| Chlorine to manganese | 21 | 2.8% |
| Iron, cobalt, nickel | 10 | 1.3% |
| Solar storms (all particles, included in the rows above) | 3 | 0.4% |

Behind 20 g/cm² of hull plus the body's own depth, 95% of iron nuclei are stopped or broken up before they reach bone marrow. The split between "secondary radiation" and everything else is the least certain number in the model (see Limits).

## FLASH does not apply here; sparsity does

FLASH sparing is seen when tissue receives roughly 40 Gy per second or more, delivered in well under a second. The crew's tissue receives about 3×10⁻⁹ Gy per second: ten orders of magnitude slower. A single iron nucleus does deposit its energy in a cell in under a picosecond, but FLASH is a whole-tissue effect that needs many tracks overlapping in time, and in space no two tracks overlap.

The mechanism that does support the hypothesis is the opposite one: tracks are so rare and so far apart that damage sites stay isolated and neighbouring cells are untouched. The radiotherapy analogue is minibeam or microbeam (spatially fractionated) therapy, not FLASH. The Cell view in the Particles tab shows this directly: run it at one second per year and watch how long a nucleus waits for an iron track.

The **dense-track harm multiplier** lets you test the hypothesis directly. It scales the extra harm that standard quality factors assign to densely ionising tracks. At 1 it is the consensus. At 0 heavy ions are no worse than X-rays per unit dose. Above 1 it represents non-targeted (bystander) effects, which some models say double Mars-mission cancer risk. The evidence currently leans above 1 rather than below: fractionated iron exposure raised mouse tumour risk about 50% compared with a single dose, the reverse of sparing.

## How the model works

1. **Source.** Local interstellar spectrum (Burger/Usoskin) for each of the 28 elements, bent by the Sun with the force-field approximation. The modulation potential follows an 11-year cycle. Hydrogen and helium follow AMS/BESS. Each heavier element takes its ratio to helium from the measured composition at about 1 GeV per nucleon (Mewaldt 1989, Table 1), times one common factor of 0.85.
2. **Transport.** Each spectrum is marched through hull, storm shelter, Mars air, regolith and body tissue: Bethe stopping power with effective charge, nuclear attenuation (Bradt–Peters and Letaw cross-sections), and charge-conserving projectile fragmentation into every lighter element.
3. **Secondaries.** Neutrons, pions and target fragments are not transported. They are a build-up term with two constants fitted to the dose and dose equivalent Curiosity measured in cruise. Turn it off with `secondaries: false`.
4. **Solar storms.** Poisson arrivals scaled by solar activity; event size from the JPL lognormal fluence model (μ = 7.42, σ = 1.2 for >30 MeV, 5.4 events per active year); proton spectra exponential in rigidity; fluence falls as 1/r². Helium and heavier ions follow the proton spectrum at the same energy per nucleon, scaled by the average composition of large events (Reames 1995). `sepIons` scales them: 0 is protons only.
5. **Trajectory.** Coplanar Kepler orbits for Earth and Mars, Lambert arcs for the transfers, RK4 propagation. Eccentricities are parameters. Mercury and Venus in the map are scenery only.
6. **Biology.** Per organ: absorbed dose, dose equivalent (ICRP 60 Q), RBE-weighted Gy-Eq. Tissue injury repairs exponentially (30 days for marrow and skin; none for lens and heart). Acute death when marrow injury passes an individual lethal dose drawn around LD50 = 4 Gy-Eq. Cancer risk = 5% per sievert, saturating. Cell hits are Poisson from particle fluence and a 100 µm² nucleus.
7. **Per-element ledger.** For every element, every day: effective-dose contribution, absorbed dose, hits on a brain-cell nucleus, and particles reaching bone marrow, kept separately for cosmic rays and solar storms. They add up to the mission total exactly (checked).
8. **Health bar.** `100 × (1 − worst organ's fraction of its failure dose − radiation cancer risk)`; zero on acute death.

## What it is checked against (`node check.js`)

| Check | Reference | Model | Fitted? |
|---|---|---|---|
| Proton range in water, 100 MeV / 1 GeV | 7.72 / 325 g/cm² (PSTAR) | 7.72 / 325 | no |
| Annual cell-nucleus hits, solar min, 4 g/cm² Al + 5 g/cm² tissue: Z 3–9, 10–16, 17–25, 26–28 | 0.67, 0.105, 0.016, 0.0099 (Curtis & Letaw 1989) | 0.66, 0.106, 0.016, 0.0097 | one common scale for all Z ≥ 3 |
| Same, protons and helium | ~122 and ~12 | 147 and 12.9 | no |
| Curiosity cruise dose | 0.47 mGy/d, 1.8 mSv/d | same | yes (two constants) |
| Curiosity Mars surface dose | 0.21 mGy/d, 0.64 mSv/d | 0.20, 0.63 | no |
| Dose-rate change with solar modulation 550→800 MV | ×0.79 (Guo 2015) | ×0.67 | no |
| August-1972-class storm, marrow dose behind 5 g/cm² Al | 0.3–0.5 Gy | 0.37 Gy (0.33 from protons alone) | no |
| Per-element doses add up to the mission total | 1 | 1.000 | no |
| Late effects, default mission: cancer / circulatory / combined %REID | 2.75–3.56 / 1.55–1.62 / 4.28–4.98 (Cucinotta 2013) | 3.8 / 2.1 / 5.8 (circulatory 1.1 on absorbed Gy) | no |
| NASA planning rates | ~1.5 mSv/d transit, ~0.5 mSv/d surface | 1.8 and 0.53 at the 2012 solar level | no |

With the common heavy-ion factor at 1 (pure Mewaldt ratios to helium) the four heavy groups come out 15–21% above Curtis & Letaw. The table's own uncertainty on helium is ±22%, so 0.85 is inside the data.

## Limits you should know about

- Without the fitted secondaries term, primaries and their fragments explain only about half of the dose equivalent Curiosity measured. The totals are anchored to measurement; the split between primary ions and secondaries deep in the body is not. Full transport codes put the secondary share lower than this model's 83% and the heavy-ion share higher, so read the per-element doses as lower bounds on the direct contribution and the hit counts as the firmer numbers.
- The Mewaldt abundance table was read from a scanned copy of the paper. A misread digit in a rare element would not be caught by the checks.
- Solar-storm ions are given the proton spectrum at the same energy per nucleon. Real events vary several-fold in helium and iron content from one storm to the next.
- Organs sit at one depth in a slab. A real body is shielded differently from every direction.
- The organ thresholds, the NASA limit table, the 5%/Sv cancer coefficient and the LD50 are standard values I entered from memory of ICRP 118, NASA-STD-3001 and NCRP 132; I verified only the 600 mSv career limit and the 250 mSv storm design limit against a NASA document. Check the others before relying on them.
- Heavy-ion effects on the brain and on the heart at these doses are an open research question. The model applies conventional thresholds and cannot settle it.
- Milankovitch cycles act over 20,000–100,000 years and do not change the radiation a crew meets. The cycles that matter are the 26-month launch window, Mars's 15-year distance cycle and the 11-year solar cycle. Earth's and Mars's eccentricities are adjustable so you can see this.
- Cosmic-ray iron does not arrive in bursts from individual supernovae. It is a steady, well-mixed background; the supernova slider models a hypothetical nearby event.
- The map exaggerates planet sizes several thousand times and draws iron nuclei about 400 times too often.

## Sources

- Zeitlin et al. 2013, *Science* 340:1080 (cruise dose); [Guo et al. 2015](https://arxiv.org/abs/1503.06631) (dose versus solar modulation, shielding distribution)
- Hassler et al. 2014, *Science* 343:1244797 (Mars surface dose)
- [Mewaldt 1989, "Elemental Composition and Energy Spectra of Galactic Cosmic Rays"](https://ntrs.nasa.gov/api/citations/19890019095/downloads/19890019095.pdf) (Table 1: element abundances near 1 GeV per nucleon; heavier-than-nickel flux)
- [Reames 2014, "Element Abundances in Solar Energetic Particles and the Solar Corona"](https://arxiv.org/abs/1306.2246) (Table 1, which reprints the Reames 1995 solar-storm composition used here)
- [Curtis, "Fluence Rates, Delta Rays and Cell Nucleus Hit Rates from Galactic Cosmic Rays"](https://three.jsc.nasa.gov/articles/tracksinspace.pdf) (hit-rate table; 10–30 neighbouring nuclei see a delta ray per iron core hit)
- [NASA OCHMO technical brief on NASA-STD-3001 radiation limits](https://www.nasa.gov/wp-content/uploads/2023/03/radiation-protection-technical-brief-ochmo.pdf)
- [ECSS-E-ST-10-04C, JPL solar proton model parameters](https://spenvis.oma.be/ecss/e_st_10_04c/ecss_20_08_02.htm)
- FLASH: [mechanisms review](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC9537695/), [carbon-ion FLASH in vivo](https://www.redjournal.org/article/S0360-3016(24)03662-9/fulltext), [carbon FLASH and LET](https://pmc.ncbi.nlm.nih.gov/articles/PMC12699875)
- Heavy-ion cancer risk: [NASA evidence report](https://humanresearchroadmap.nasa.gov/Evidence/reports/Cancer.pdf), [non-targeted effects and Mars risk](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC5431989/), [Harderian gland analysis finding no such term](https://pubmed.ncbi.nlm.nih.gov/32330076/)
- Late effects: Little et al. 2012, *Environ Health Perspect* 120:1503 (circulatory disease meta-analysis); Cucinotta et al. 2013, *PLOS ONE* 8:e74988 (Mars mission REID, years of life lost); Cucinotta et al. 2020 (circulatory vs cancer life loss); ICRP 118 (lens threshold); Parihar et al. 2015, *Science Advances* 1:e1400256 (heavy ions and the rodent brain)
- Usoskin et al. 2005 (interstellar spectrum, modulation potential); Letaw et al. 1983 (cross-sections); ICRP 60, ICRP 118, NCRP 132
