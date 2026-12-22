---
stage: injector
facts:
  Compares: "The [swirl element model](../models/injector-swirl.md) with published water tests"
  Result: Discharge coefficient 6 to 27 % too high with friction. Exit angle within 7.2°
  Not covered: Hot fire, film thickness and drop size. No CFD of an element is published here
  Code: "`tools/compare_injector_cfd.py`, results in `data/verification/injector_cfd/`"
moved:
  the-tests: [cases, case-a-ahn-lee-2019-and-yoon-ahn-2018-open-access-chungbuk-national-university]
  discharge-coefficient: [case-a-result-bsep-vs-measurement-predictions-above-were-frozen-first]
  why-the-model-reads-high: [why-bsep-differs-from-the-papers-model-read-only-trace-dataverificationinjector_cfddigitisetrace_bazarov_vs_bseppy-output-trace_bazarov_vs_bsepcsv]
---
# Swirl elements on water

Ahn and Lee measured the flow, and [@yoon2018swirl] the spray angle, of coaxial swirl elements on water. The elements are of the size used in a student engine. The predictions were made before the measured points were read from the figures.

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

The authors give a spread of 2 to 10° between photographs. The exit formula was added to the software after these angles had been seen, so its agreement is no blind test. Kenny's element, which was not used to choose it, comes out 1.1° high.

## Why the model reads high

The two formulas that the authors drew on the same plots match their data within 5 %. They define the discharge coefficient as this software does, so the definition is not the cause. The friction in this model is about six times too small for elements with a wide swirl chamber. No published formula for the missing loss could be read, so nothing was added.

To allow for it, size the feed system for the larger pressure drop on the [Injector stage](../guide/injector.md#how-far-to-trust-the-sizes) and measure your element with water.

## References

<!-- references -->
