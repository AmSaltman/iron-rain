# Iron Rain

A rerunnable simulation of a crewed Earth–Mars mission through galactic cosmic rays (GCR, including the iron nuclei made in supernovae) and solar storms. It asks one question: does the crew die, lose an organ, or get cancer?

**Live:** https://iron-rain-nine.vercel.app (every push to `main` redeploys it)

## Run it

| What | How |
|---|---|
| Open the simulator | Open `iron-rain.html` in a browser (single file), or `index.html` (needs `sim-core.js` and `limits/` beside it) |
| Re-check the model against published data | `node check.js` |
| Rebuild the single-file version after edits | `node bundle.js` (also inlines the `limits/` illustrations, and `iron-rain-deck.pptx` into the Slides download link, if present) |
| Rebuild the slide deck | `python3 deck.py` → `iron-rain-deck.pptx` (needs python-pptx and Pillow; numbers from `sim-core.js`, screenshots from `deck-shots/`) |
| Redraw the Limits slide's illustrations | `python3 limits_art.py` → `limits/*.jpg` (needs numpy, scipy and Pillow; only if a picture changes) |
| Use the model from code | `const S = require('./sim-core.js')`, then `S.buildEnvironment(params)`, `S.simulate(params, env, seed, true)`, `S.monteCarlo(params, env, runs)`, `S.lateEffects(params, env, runs)` (late effects; `S.LATE` holds the risk coefficients) |

The page has six views and a settings drawer:

| View | What it shows |
|---|---|
| **Flight** | A 3D map of the inner solar system with the flight path, the Sun's magnetic spiral and the cosmic-ray rain. Drag to orbit, scroll to zoom, or pick a camera (Auto, System, Ship, Top). Below it: dose, dose by particle group, organs. On the right: verdict, destination, crew health, solar activity. |
| **Particles** | Every element from hydrogen to nickel, plus the secondary radiation. Five ways to look: periodic table, ranking, energy spectrum, a cell-scale view of tracks crossing nuclei, and a sortable data table. Five measures: biological dose, absorbed dose, particle count, cell hits, and the share stopped by shielding. |
| **Verdict** | The argument as six claims, the 2,000-mission re-fly, and a list of what is and is not simulated. |
| **Long-term** | What happens to the crew over the rest of their lives after they come home. 800 missions are re-flown in the page (recomputed when settings change) and turned into expected months of life lost, the odds of no radiation death, a cancer death or a circulatory death (a 100-person dot grid), and cards for cancer, heart attack, stroke, cataract and brain, each with its formula solved. Also a comparison with Cucinotta et al. 2013 and a switch between RBE-weighted Gy-Eq (central) and absorbed Gy (lower bound) for heart and eyes. |
| **Paper** | A research-paper write-up generated from the settings on screen: all 26 equations for the particles, the biology and the late effects, each followed by its solved numbers, plus tables for every element, every organ and every crew member, and the validation checks recomputed in the page. "Print or save as PDF" exports it. |
| **Slides** | The 15-slide deck, one 16:9 slide at a time: arrows or the arrow keys, a numbered strip to jump, and **Download .pptx**. Every number is recomputed from the settings on screen (the Mars-regolith bars re-fly the mission at five thicknesses when the view opens). The downloadable `iron-rain-deck.pptx` is a snapshot of the default mission, with speaker notes on every slide. |
| **Settings** | Every parameter, in a drawer that opens from the top-right button. The map and the numbers update as you move a slider. The Shielding tab is hidden from the drawer for now; its parameters keep their defaults in `sim-core.js`. |

Every parameter lives in `DEFAULTS` at the top of `sim-core.js`.

## What the default mission shows

Launch 2033-04-13, 180 days out, 600 on Mars, 180 back, 20 g/cm² aluminum hull, four crew. 5,000 re-flown missions with different solar-storm luck:

| Question | Result |
|---|---|
| Death from acute radiation sickness | 1 crew member in 20,000 (an extreme storm with the shelter only 90% used) |
| Organ failure (heart, liver, kidneys, marrow, skin, brain) | None. Closest organ reaches 10% of its failure dose |
| Eyes | Lens ends at 97% of the cataract threshold; crosses it in 29% of missions. The threshold is the dose where about 1% of people are affected, so crossing it is not a diagnosis. Cataract, not blindness |
| Heart | Ends at 91% of the first-effect threshold; crosses it in 10% of missions |
| Cancer | 734 mSv, about +3.7% lifetime risk of fatal cancer (plausible range 1.2–11%). Over NASA's 600 mSv career limit |
| Iron hits | 0.19% of brain-cell nuclei crossed by an iron nucleus over the whole mission; a given nucleus waits about 1,400 years between iron hits. 9.6 million iron nuclei pass through each body |

So the claim "no acute death and no organ failure" holds with a wide margin. The claim "no cancer mutations" does not: the risk is small but not zero, and it is the reason this mission breaks NASA's current limit.

| Scenario | Dose mSv | Cancer +% | Lens, % of cataract dose | Worst organ, % of failure dose | Acute death | Brain nuclei hit by iron |
|---|---|---|---|---|---|---|
| Default | 734 | 3.7 | 97 | 10 | 0.005% | 0.19% |
| Solar minimum for the whole flight | 1430 | 7.0 | 195 | 20 | 0.005% | 0.26% |
| Solar maximum for the whole flight | 625 | 3.1 | 82 | 8 | 0.005% | 0.17% |
| Hull 5 g/cm² | 747 | 3.8 | 95 | 9 | 0.05% | 0.47% |
| Hull 40 g/cm² aluminum | 657 | 3.3 | 90 | 9 | 0% | 0.06% |
| Hull 40 g/cm² polyethylene | 587 | 2.9 | 81 | 8 | 0% | 0.01% |
| 90-day transits | 502 | 2.5 | 67 | 7 | 0% | 0.10% |
| Dense tracks fully spared (multiplier 0) | 232 | 1.2 | 49 | 5 | 0% | 0.19% |
| Dense tracks twice as harmful (multiplier 2) | 1236 | 6.1 | 144 | 14 | 0.02% | 0.19% |
| Cosmic rays ×10 (nearby supernova) | 7309 | 30 | 953 | 95 | 0.01% | 1.9% |
| Cosmic rays ×100 | 73059 | 96 | 9516 | 952 | 19% | 17% |

What moves the answer: when you fly in the solar cycle (factor of two), how long you are in transit, and how harmful dense tracks really are. What barely moves it: a thicker aluminium hull. It stops iron nuclei but replaces them with secondary radiation.

## Shielding added after launch: out of scope

The page covers only the shielding the ship launches with (hull, storm shelter) and what Mars itself provides (air, the planet blocking half the sky, regolith over the habitat). Shielding gathered after launch, such as lunar ice or lunar regolith tethered around the crew module for the cruises, is not shown in any view. `sim-core.js` still contains that model (`cruiseShield`, `S.CRUISE_SHIELDS`, `S.shieldGeometry`, `S.LUNAR_SOILS`) and `node check.js` still tests it, but it is off by default and the page never turns it on.

## Late effects after return (Long-term view)

The model's own Monte Carlo is re-run and, for every mission, the heart, lens and brain doses, the effective dose and the cancer risk are kept (`lateSamples` / `lateSummary` / `lateEffects` in `sim-core.js`). The coefficients sit in one table, `LATE`, with sources in comments:

| Effect | How | Source |
|---|---|---|
| Cancer | The model's own REID, 5%/Sv of effective dose, uncertainty factor `cancerUncertainty`; about 15 years of life lost per death (45-year-old, gamma rays; more for heavy ions) | 5%/Sv: ICRP 103, paragraph 87. Life lost: Cucinotta et al. 2013, PLOS ONE 8:e74988 |
| Heart attack (IHD), stroke | Relative risk 1 + ERR·D on heart dose. ERR per Sv: IHD 0.10 (0.04–0.15), stroke 0.21 (0.02–0.39), other heart 0.08 (−0.12–0.28), other circulatory 0.19 (−0.00–0.38) | Little et al. 2012, Environ Health Perspect 120:1503, Table 2 (random effects) |
| All circulatory deaths | 1 − exp(−EAR·D), EAR 4.48%/Sv (US; 2.22–6.74), also UK 5.07, France 2.50, Russia 8.51: four of the nine national populations in the paper's Table 3, which are all-age figures applied here to a 45-year-old crew. No DDREF, as in Cucinotta et al. 2013. 7.5 years lost per death is 15 ÷ 2, our arithmetic from "about 2-times higher loss of life expectancy for cancer deaths" | Little et al. 2012; Cucinotta et al. 2013; Cucinotta, Cacao, Kim & Saganti 2020 (abstract) |
| Dose for heart and eyes | RBE-weighted Gy-Eq as the central case, absorbed Gy as a lower bound (switch in the view) | |
| Cataract | Share of missions with lens dose above 0.5 Gy; appears years to decades later, treated by surgery, not blindness | ICRP Publication 118 |
| Brain | Not quantified: dose and iron-group (Z 26–28) hits per brain-cell nucleus only. Rodents show lasting reductions in neuron branching and synapse number, and memory deficits, at heavy-ion doses below 0.5 Gy | Nelson, Simonsen & Huff 2016, NASA HRP evidence report on CNS risks; Parihar et al. 2015 (Limoli lab; 0.05–0.3 Gy in mice) |
| Life lost | Deaths from cancer × 15 + deaths from circulatory disease × 7.5 years. Nobody dies twice: the two risks compete, sharing 1 − (1 − REID_cancer)(1 − REID_circ) in proportion to their hazards (`S.competing`). Set against about 35 years left at 45 | United States Life Tables, 2022 (35.3 years) |

Default mission, 800 re-flights: heart 0.46 Gy-Eq median (0.45–0.52), lens 0.48 Gy-Eq, above 0.5 Gy in 28% of missions (1% on absorbed Gy), brain 0.46 Gy-Eq. Lifetime risk of radiation death 5.6% (cancer 3.6%, circulatory 2.1%; 1.1% on absorbed Gy). Heart-attack risk ×1.047, stroke ×1.100. Expected life lost about 8 months per crew member, but as a lottery: 94% have no radiation death, 3.6% lose about 15 years, 2.1% about 7.5. Cucinotta et al. 2013 (Table 1, 940-day Mars mission, 45-year-old never-smokers) give cancer 2.75% / 3.56%, circulatory 1.62% / 1.55%, combined 4.28% / 4.98% (men / women), for average solar minimum with 20 g/cm² of aluminium in transit and 10 on the surface, no solar storms, and a circulatory risk driven by the blood-forming-organ dose equivalent rather than a heart dose; `node check.js` checks the default mission lands in that range. Caveats: straight-line dose response, no measured heavy-ion RBE for blood vessels, coefficients from atomic-bomb and occupational cohorts, all crew at a nominal 45 with sex not modelled. The 15 Gy-Eq heart "failure" bar used in flight is acute, radiotherapy-scale damage; the late risk is slow atherosclerosis over 10–30 years.

## Which particles are simulated

| Radiation | Status | How |
|---|---|---|
| Galactic cosmic rays, hydrogen to nickel | Included | All 28 elements carried one by one, each with its own measured abundance, charge, mass, spectrum, stopping power and nuclear cross-section |
| Fragments of those nuclei | Included | A nucleus that breaks up in the hull, Mars's air, regolith or tissue carries on as lighter elements; charge is conserved |
| Neutrons, pions, knocked-out protons, target fragments | Fitted | One build-up term sized to the dose Curiosity measured in cruise |
| Solar-storm protons | Included | Random storms that follow the solar cycle |
| Solar-storm helium and heavier ions | Included | 20 elements at the average composition of large storms. Helium adds about 14% to a storm's dose; the rest stop in the first centimetre of hull |
| Elements heavier than nickel | Left out | Copper and zinc are about 0.13% of the iron flux (Mewaldt 1988, Table 1); everything above zinc about 0.1% (same paper) |
| Cosmic-ray electrons, positrons, gamma rays | Left out | About 1% of the particle flux, sparsely ionising |
| Earth's radiation belts | Left out | Crossed in hours |
| Solar wind, anomalous cosmic rays | Left out | Stopped by the first millimetre of hull |
| Isotopes | Simplified | One mass number per element (helium-3 counted as helium-4) |

Where the default mission's 734 mSv comes from:

| Source | mSv | Share |
|---|---|---|
| Secondary radiation (fitted term) | 612 | 83% |
| Hydrogen | 41 | 5.6% |
| Helium | 12 | 1.6% |
| Lithium to fluorine | 14 | 2.0% |
| Neon to sulfur | 24 | 3.3% |
| Chlorine to manganese | 21 | 2.9% |
| Iron, cobalt, nickel | 10 | 1.4% |
| Solar storms (all particles, included in the rows above) | 3 | 0.4% |

Behind 20 g/cm² of hull plus the body's own depth, 95% of iron nuclei are stopped or broken up before they reach bone marrow (a net figure: for lighter elements, fragments made on the way are counted back in). The split between "secondary radiation" and everything else is the least certain number in the model (see Limits).

## FLASH does not apply here; sparsity does

FLASH sparing is seen when tissue receives roughly 40 Gy per second or more, delivered in well under a second. The crew's tissue receives about 3×10⁻⁹ Gy per second: ten orders of magnitude slower. A single iron nucleus does deposit its energy in a cell in under a picosecond, but FLASH is a whole-tissue effect that needs many tracks overlapping in time, and in space no two tracks overlap.

The mechanism that does support the hypothesis is the opposite one: tracks are so rare and so far apart that damage sites stay isolated and neighbouring cells are untouched. The radiotherapy analogue is minibeam or microbeam (spatially fractionated) therapy, not FLASH. The Cell view in the Particles tab shows this directly: run it at one second per year and watch how long a nucleus waits for an iron track.

The **dense-track harm multiplier** lets you test the hypothesis directly. It scales the extra harm that standard quality factors assign to densely ionising tracks. At 1 it is the consensus. At 0 heavy ions are no worse than X-rays per unit dose. Above 1 it represents non-targeted (bystander) effects, which some models say double Mars-mission cancer risk. Some evidence points above 1 rather than below: seven fractions of iron ions raised Harderian gland tumour risk in mice by 50% compared with a single dose (Alpen et al. 1994, as reported in NASA's cancer evidence report), the reverse of sparing. A 2020 analysis of three combined mouse datasets found no support for adding a non-targeted term.

## How the model works

1. **Source.** Local interstellar proton spectrum of Burger et al. 2000 as written by Usoskin et al. 2005 (equation 2), given to each of the 28 elements at its own rigidity, bent by the Sun with the force-field approximation. The modulation potential follows an 11-year cycle. Helium is 0.05 of hydrogen by number (Usoskin et al. 2005, from AMS, BESS and CAPRICE). Each heavier element takes its ratio to helium from the measured composition at about 1 GeV per nucleon (Mewaldt 1988, Table 1), times one common factor of 0.88.
2. **Transport.** Each spectrum is marched through hull, storm shelter, Mars air, regolith and body tissue: Bethe stopping power with effective charge, nuclear attenuation (the Bradt–Peters form with the Westfall et al. 1979 parameters for nucleus on nucleus, Letaw et al. 1983 for proton on nucleus), and charge-conserving projectile fragmentation into every lighter element. Between energies the spectrum is read off a cubic in ln(flux); straight lines lose up to 12% of a soft storm's dose over the thickness of the hull.
3. **Secondaries.** Neutrons, pions and target fragments are not transported. They are a build-up term with two constants fitted to the dose and dose equivalent Curiosity measured in cruise. The same constants are used for every material (probably too high behind water or polyethylene, which make fewer neutrons) and for cosmic rays only. Applied to storms they would raise the marrow dose equivalent of an average storm about 1.5 times behind the hull and 1.8 times in the shelter, so storm doses are more likely too low than too high. Turn it off with `secondaries: false`.
4. **Solar storms.** Poisson arrivals scaled by solar activity; event size from the JPL lognormal fluence model with the >30 MeV parameters updated by Glover et al. 2008 (μ = 7.42, σ = 1.2; ECSS-E-ST-10-04C Table I-2, which gives 5.4 events per active year). The model's own rate is 6.9 per year at the peak of its activity curve, a setting with no source; proton spectra exponential in rigidity around 65 MV and fluence falling as 1/r² (both model assumptions). The fluence cap of 3×10¹⁰ per cm² touches 0.54% of storms but takes 45% off the average fluence of a storm. Transport is run at 8 solar levels and 6 hardness values; values between are read off a cubic through ln(dose), against the solar level or 1/R0. That matches direct transport within 0.05% for cosmic rays and 0.3% for storms. Helium and heavier ions follow the proton spectrum at the same energy per nucleon, scaled by the average composition of large events (Reames 1995). `sepIons` scales them: 0 is protons only.
5. **Trajectory.** Coplanar Kepler orbits for Earth and Mars, Lambert arcs for the transfers, RK4 propagation. Eccentricities are parameters. Mercury and Venus in the map are scenery only.
6. **Biology.** Per organ: absorbed dose, dose equivalent (ICRP 60 Q), RBE-weighted Gy-Eq. Tissue injury repairs exponentially (30 days for marrow and skin; none for lens and heart). Acute death when marrow injury passes an individual lethal dose drawn around LD50 = 4 Gy-Eq. Cancer risk = 5% per sievert, saturating, times a personal factor that averages 1. Cell hits are Poisson from particle fluence and a 100 µm² nucleus.
7. **Per-element ledger.** For every element, every day: effective-dose contribution, absorbed dose, hits on a brain-cell nucleus, and particles reaching bone marrow, kept separately for cosmic rays and solar storms. They add up to the mission total exactly (checked).
8. **Health bar.** `100 × (1 − personal sensitivity × worst organ's fraction of its failure dose − radiation cancer risk)`; zero on acute death.

## What it is checked against (`node check.js`)

| Check | Reference | Model | Fitted? |
|---|---|---|---|
| Proton range in water, 100 MeV / 1 GeV | 7.72 / 325 g/cm² (PSTAR) | 7.72 / 325 | no |
| Annual cell-nucleus hits, solar min, 4 g/cm² Al + 5 g/cm² tissue: Z 3–9, 10–16, 17–25, 26–28 | 0.67, 0.105, 0.016, 0.0099: mean hits from the published chance of at least one hit a year, 0.49, 0.10, 0.016, 0.0099 (Curtis & Letaw 1989) | 0.66, 0.106, 0.016, 0.0097 | one common scale for all Z ≥ 3 |
| Same, protons and helium | ~122 and ~12 ("about once every 3 days", "about once a month") | 147 and 12.4 | no |
| Curiosity cruise dose | 0.48 ± 0.08 mGy/d, 1.84 ± 0.30 mSv/d at about 635 MV (Hassler et al. 2014) | same | yes (two constants) |
| Curiosity Mars surface dose | 0.210 ± 0.040 mGy/d, 0.64 ± 0.12 mSv/d at about 577 MV (Hassler et al. 2014) | 0.22, 0.70 | no |
| Dose-rate change with solar modulation 550→800 MV | ×0.79 from the detector-E fit of Guo et al. 2015, ×0.76 from detector B (our arithmetic on their fits) | ×0.67 | no |
| August-1972-class storm, marrow dose behind 5 g/cm² Al | about 0.5 Gy to blood-forming organs (Wilson et al., NTRS 20040100724) | 0.39 Gy (0.34 from protons alone) | no |
| Doses read from the tables against transport run at that solar level or storm hardness | equal | within 0.05% (cosmic rays), 0.3% (storms) | no |
| Storm protons through 20 g/cm² Al + 5 g/cm² water against the exact slowing-down answer | equal | within 0.4% | no |
| Per-element doses add up to the mission total | 1 | 1.000 | no |
| Late effects, default mission: cancer / circulatory / combined %REID | 2.75–3.56 / 1.55–1.62 / 4.28–4.98 (Cucinotta 2013) | 3.6 / 2.1 / 5.6 (circulatory 1.1 on absorbed Gy) | no |
| NASA planning rates | 1.5 mSv/d transit, about 0.5 mSv/d surface (NASA OCHMO technical brief) | 1.8 and 0.53 at the 2012 solar level | no |

With the common heavy-ion factor at 1 (pure Mewaldt ratios to helium) the four heavy groups come out 10–16% above Curtis & Letaw. The table's own uncertainty on helium is ±22%, so 0.88 is inside the data.

## Limits you should know about

- Without the fitted secondaries term, primaries and their fragments explain only about half of the dose equivalent Curiosity measured. The totals are anchored to measurement; the split between primary ions and secondaries deep in the body is not. Full transport codes put the secondary share lower than this model's 83% and the heavy-ion share higher, so read the per-element doses as lower bounds on the direct contribution and the hit counts as the firmer numbers.
- The Mewaldt abundance table was read from a scanned copy of the paper. All 28 values, and all 20 solar-storm values from Reames, were re-read against the source tables in December 2026 and match.
- Solar-storm ions are given the proton spectrum at the same energy per nucleon. Real events vary several-fold in helium and iron content from one storm to the next.
- Organs sit at one depth in a slab. A real body is shielded differently from every direction.
- Checked against the documents: the NASA organ limits (NASA-STD-3001 Volume 1 Rev C, Table 4.8-1; the brain row there is in mGy at the hippocampus, not mGy-Eq, and the model compares it that way), the 600 mSv career and 250 mSv storm design limits (OCHMO technical brief), 5%/Sv and an LD50 of about 4 Gy (ICRP 103), and the first-effect thresholds for skin, lens, marrow, heart, brain and kidneys (ICRP 118).
- Not from any source: the organ failure doses, the liver's first-effect threshold, the tissue repair times, the split of the remaining effective-dose weight between heart, liver and kidneys, the storm spectrum hardness (65 MV) and fluence cap, the 33 mb proton–proton cross-section, and the three depths (3, 9, 50 g/cm²) that stand for Curiosity's shielding bands. They are settings of this model.
- The Mars-surface prediction is 6% high in absorbed dose and 9% high in dose equivalent. That is inside the measurement's ±19%, but it is not the 5% an earlier version of this page claimed: that figure came from testing at 650 MV instead of the 577 MV the paper reports.
- Heavy-ion effects on the brain and on the heart at these doses are an open research question. The model applies conventional thresholds and cannot settle it.
- Milankovitch cycles act over 20,000–100,000 years and do not change the radiation a crew meets. The cycles that matter are the 26-month launch window, Mars's 15-year distance cycle and the 11-year solar cycle. Earth's and Mars's eccentricities are adjustable so you can see this.
- Cosmic-ray iron does not arrive in bursts from individual supernovae. It is a steady, well-mixed background; the supernova slider models a hypothetical nearby event.
- The map exaggerates planet sizes several thousand times and draws iron nuclei about 400 times too often.

## Sources

- Zeitlin et al. 2013, "Measurements of Energetic Particle Radiation in Transit to Mars on the Mars Science Laboratory", *Science* 340:1080 ([supplement](https://www.science.org/doi/suppl/10.1126/science.1235989/suppl_file/zeitlin.sm.pdf) read: shielding distribution, 635 MV; the main text was not opened)
- Hassler et al. 2014, "Mars' Surface Radiation Environment Measured with the Mars Science Laboratory's Curiosity Rover", *Science* 343:1244797 (cruise and surface dose rates, modulation potentials, 21 g/cm² of air)
- [Guo et al. 2015, "Variations of dose rate observed by MSL/RAD in transit to Mars"](https://arxiv.org/abs/1503.06631), *Astron. Astrophys.* 577:A58 (dose rate versus solar modulation)
- [Mewaldt 1988, "Elemental Composition and Energy Spectra of Galactic Cosmic Rays"](https://ntrs.nasa.gov/citations/19890019095), in *Interplanetary Particle Environment*, JPL Publication 88-28, pp. 121–132 (Table 1: element abundances near 1 GeV per nucleon). NASA's archive lists it under 1989, the year it was filed
- [Usoskin et al. 2005, "Heliospheric modulation of cosmic rays: Monthly reconstruction for 1951–2004"](https://cosmicrays.oulu.fi/phi/2005JA011250.pdf), *J. Geophys. Res.* 110:A12108 (interstellar spectrum, helium ratio, force field). Burger, Potgieter & Heber 2000, *J. Geophys. Res.* 105:27447, is cited through it and was not opened
- [Reames 2014, "Element Abundances in Solar Energetic Particles and the Solar Corona"](https://arxiv.org/abs/1306.2246), *Solar Physics* 289:977 (Table 1, which reprints the Reames 1995 solar-storm composition used here)
- Letaw, Silberberg & Tsao 1983, "Proton-nucleus total inelastic cross sections: an empirical formula for E > 10 MeV", *Astrophys. J. Suppl.* 51:271; [Westfall et al. 1979, "Fragmentation of relativistic ⁵⁶Fe"](https://escholarship.org/uc/item/04b0v42b), *Phys. Rev. C* 19:1309 (read as preprint LBL-7162). Bradt & Peters 1950, *Phys. Rev.* 77:54, gave the form and was not opened
- Curtis & Letaw 1989, "Galactic cosmic rays and cell-hit frequencies outside the magnetosphere", *Adv. Space Res.* 9(10):293 (abstract read); its table as reprinted in [Curtis 2013, "Fluence Rates, Delta Rays and Cell Nucleus Hit Rates from Galactic Cosmic Rays"](https://three.jsc.nasa.gov/articles/TracksinSpace.pdf) (also: no more than 10–30 neighbouring nuclei see a delta ray per iron core hit)
- [NASA-STD-3001 Volume 1 Revision C](https://standards.nasa.gov/sites/default/files/standards/NASA/C//nasa-std-3001-vol-1-rev-c-signature.pdf), Table 4.8-1 (organ limits); [NASA OCHMO technical brief OCHMO-TB-020 Rev E, "Design for Ionizing Radiation Protection"](https://www.nasa.gov/wp-content/uploads/2023/03/radiation-protection-technical-brief-ochmo.pdf) (600 mSv career limit, 250 mSv storm design limit, planning dose rates)
- [ECSS-E-ST-10-04C, Annex I, Table I-2](https://spenvis.oma.be/ecss/e_st_10_04c/ecss_20_08_02.htm) (storm fluence parameters of the JPL model, Feynman et al. 1993, as updated by Glover et al. 2008; neither paper was opened)
- ICRP Publication 103, 2007, *Ann. ICRP* 37(2–4) (5%/Sv, tissue weights, LD50, and the quality factor formula of ICRP Publication 60, which was itself not opened); ICRP Publication 118, 2012, *Ann. ICRP* 41(1/2) (tissue reaction thresholds)
- [NIST PSTAR](https://physics.nist.gov/PhysRefData/Star/Text/PSTAR.html) (proton ranges in water); [Wilson et al., "Biological Response to SPE Exposures"](https://ntrs.nasa.gov/citations/20040100724) (August 1972 storm); UNSCEAR 2008 Report, Annex B, Table 5 (0.32 mSv a year from cosmic rays outdoors at sea level)
- FLASH: [mechanisms review](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC9537695/), [carbon-ion FLASH in vivo](https://www.redjournal.org/article/S0360-3016(24)03662-9/fulltext), [carbon FLASH and LET](https://pmc.ncbi.nlm.nih.gov/articles/PMC12699875)
- Heavy-ion cancer risk: [NASA evidence report](https://humanresearchroadmap.nasa.gov/Evidence/reports/Cancer.pdf), [non-targeted effects and Mars risk](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC5431989/), [Harderian gland analysis finding no such term](https://pubmed.ncbi.nlm.nih.gov/32330076/)
- Late effects: [Little et al. 2012](https://pmc.ncbi.nlm.nih.gov/articles/PMC3556625/), *Environ Health Perspect* 120(11):1503–1511 (circulatory disease meta-analysis); Cucinotta et al. 2013, *PLOS ONE* 8:e74988 (Mars mission REID, years of life lost); Cucinotta, Cacao, Kim & Saganti 2020, "Cancer and circulatory disease risks for a human mission to Mars: Private mission considerations", *Acta Astronautica* 166:529 (abstract read: circulatory vs cancer life loss); [Parihar et al. 2015, "What happens to your brain on the way to Mars"](https://pmc.ncbi.nlm.nih.gov/articles/PMC4500198/), *Science Advances* 1(4):e1400256; [Nelson, Simonsen & Huff 2016, NASA evidence report on central nervous system risks](https://humanresearchroadmap.nasa.gov/evidence/reports/CNS.pdf); [United States Life Tables, 2022](https://www.cdc.gov/nchs/data/nvsr/nvsr74/nvsr74-02.pdf); [Mortality in the United States, 2024](https://www.cdc.gov/nchs/products/databriefs/db548.htm)
- Thick shields: Norman, Clowdsley, Slaba, Heilbronn, Zeitlin et al., "Early Results from the Advanced Radiation Protection Thick GCR Shielding Project", Applied Space Environments Conference (ASEC) 2017, Huntsville, AL, 15–19 May 2017, [NASA NTRS 20170005580](https://ntrs.nasa.gov/citations/20170005580); Slaba & Clowdsley, ["Radiation Hazard for Deep Space Human Exploration"](https://ccmc.gsfc.nasa.gov/publicData/SWxWorkshops/2015/Slaba1_radhazard_gsfc-swrc_sep2015_tcs.pdf), NASA Langley Research Center, 7th Space Weather and NASA Robotic Mission Ops Workshop, 29–30 September 2015
