---
stage: injector
facts:
  Compares: "The [swirl element model](../models/injector-swirl.md) with published water tests"
  Result: Discharge coefficient 6 to 27 % too high with friction. Exit angle within 7.2° at atmospheric pressure
  Not covered: Hot fire, film thickness and drop size. The CFD of an element is one coarse run
  Code: "`tools/compare_injector_cfd.py`, results in `data/verification/injector_cfd/`"
moved:
  cfd-of-an-element: [case-a-water-285-k-rho-9995-kgm3-mu-12392e-3-pa-s-sigma-0074-nm, sph-team-fjsph-code, sph-predictions-written-before-any-sph-result-qualitative-unvalidated, sph-interim-findings-2026-12-12-from-the-injector-sph-run-code-results-not-yet-scored, sph-result-gate-failed-sheet-cases-not-run-2026-12-12, sph-reopened-2026-12-12-fix-sph-or-use-a-different-code, sph-result-route-b-pysph-gate-1-failed-closed-2026-12-12, sph-reopened-as-a-verification-ladder-2026-12-12-sph-capability-wanted, result-a1_axi-coarse-injector-vof-2026-12-12-dataverificationinjector_cfdcfda1_axi_scalarscsv-scored-by-toolscompare_injector_cfdpy-into-casea_cfd_vs_bsepcsv, sph-rung-a-11-at-r20-sphinxsys-fe6c7ea-1-thread-2026-12-12]
  the-tests: [cases, case-a-ahn-lee-2019-and-yoon-ahn-2018-open-access-chungbuk-national-university]
  discharge-coefficient: [case-a-result-bsep-vs-measurement-predictions-above-were-frozen-first]
  why-the-model-reads-high: [why-bsep-differs-from-the-papers-model-read-only-trace-dataverificationinjector_cfddigitisetrace_bazarov_vs_bseppy-output-trace_bazarov_vs_bsepcsv]
---
# Swirl elements on water

Ahn and Lee measured the flow, and [@yoon2018swirl] the spray angle, of coaxial swirl elements on water. The elements are of the size used in a student engine. The predictions were made before the measured points were read from the figures.

Demo engine results in the text of this page are for its [design before alpha 2](../index.md#the-demo-engine-before-alpha-2), at a mixture ratio of 1.2.

## The tests

| Item | Value |
|---|---|
| Elements | two, each with an inner and an outer swirler |
| Liquid | tap water at 285 K, 4 to 16 bar |
| Flow | 0.03 to 0.16 kg/s in each swirler |
| Not given | length of the passages, film thickness |

The points were taken from the vector figures of the papers, with a reading error of about 0.0007 in the discharge coefficient and 0.4° in the angle.

## Discharge coefficient

| Swirler | Geometric characteristic | Measured | Without friction | With friction |
|---|---:|---:|---:|---:|
| Element 1, inner | 0.98 | 0.357 | 0.443, +24 % | 0.423 to 0.427, +19 % |
| Element 1, outer | 16.5 | 0.0342 | 0.0526, +54 % | 0.0362 to 0.0369, +6 to 8 % |
| Element 2, inner | 0.91 | 0.378 | 0.460, +22 % | outside the range of the friction model |
| Element 2, outer | 2.50 | 0.152 | 0.248, +63 % | 0.186 to 0.193, +22 to 27 % |

The range with friction comes from the unknown length of the passages.

## Spray angle

Full angle, with the inner post level with the face.

| Swirler | Measured | Free-surface formula | Exit formula |
|---|---:|---:|---:|
| Element 1, inner | 65.1° | 93.0° | 57.9° |
| Element 1, outer | 126.2° | 144.3° | 121.4° |

The authors give a spread of 2 to 10° between photographs. The exit formula was added to the software after these angles had been seen, so its agreement is no blind test. Kenny's element, which was not used to choose it, comes out 1.1° high at atmospheric pressure. The measured angle falls as the gas pressure rises and the formula does not, so the error grows to 16.5° at 48 bar.

## CFD of an element

One CFD run of element 1, inner, is held, in `data/verification/injector_cfd/caseA_cfd_vs_bsep.csv`. Its discharge coefficient is 0.440. That is 0.7 % below the model without friction and 23 % above the measurement. The run is a slice around the axis on one coarse mesh, without the inlet holes, so it cannot show the loss in them. CFD of the elements of a test case that this manual does not describe was taken out when the manual moved to the demo engine.

**Particle methods failed.** The break-up of the liquid sheet was to be solved by smoothed particle hydrodynamics (SPH). Each program first had to give the pressure inside a still drop within 10 %.

| Program | Result |
|---|---|
| FJSPH | failed. As supplied it gave almost no pressure. No repair gave a steady one within the limit |
| PySPH | failed. The drop blew apart |
| SPHinXsys | 38 % high on a coarse grid, which was not yet the test. No finer run was reported |

No sheet was run, so nothing in the software rests on these programs.

## Why the model reads high

The two formulas that the authors drew on the same plots match their data within 5 %. They define the discharge coefficient as this software does, so the definition is not the cause. The friction in this model is about six times too small for elements with a wide swirl chamber. No published formula for the missing loss could be read, so nothing was added.

To allow for it, size the feed system for the larger pressure drop on the [Injector stage](../guide/injector.md#how-far-to-trust-the-sizes) and measure your element with water.

## References

<!-- references -->
