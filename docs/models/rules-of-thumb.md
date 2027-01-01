---
facts:
  Gives: A table that puts a design beside the ranges of a design handbook
  features: [E16]
  Not covered: No row for alcohol in the source. The chamber Mach number and coolant velocity have no range
  Command line: "`bsep rules`"
  Code: "`bsep_sim/engine/rules.py`, tests in `tests/test_rules_of_thumb.py`"
---
# Sizing checks against rules of thumb

One table that puts a design beside the ranges a design handbook gives. A value outside a range is a reason to look. It is no failure, and nothing in the design changes.

Demo engine results in the text of this page are for its [design before alpha 2](../index.md#the-demo-engine-before-alpha-2), at a mixture ratio of 1.2.

`--no-jacket` skips the cooling march.

In the app: Nozzle and chamber, the Sizing checks branch.

## Ranges

SP-125 is [@huzel1967design] and SP-8089 is [@gill1976liquid].

| Check | Range | Source |
|---|---|---|
| Injector pressure drop over Pc, fuel and oxidiser | 0.15 to 0.20 | SP-125, printed page 128. SP-8089 gives 5 to 20 % by element type ([conflict I-2](../sources/conflicts.md)) |
| L\* | 1.02 to 1.27 m (40 to 50 in) | SP-125, Table 4-1, LOx/RP-1 |
| L\*, range used in practice | 0.38 to 3.05 m (15 to 120 in) | SP-125, printed page 87 |
| Propellant stay time | 2 to 40 ms | SP-125, printed page 87 |
| Contraction ratio | 2 to 5, pressure-fed low-thrust engines | SP-125, printed page 88 (1.3 to 2.5 for pump-fed high-pressure engines) |
| Convergent half angle | 20° to 45° | SP-125, printed page 89 |
| Upstream throat radius over R_t | 1.5 for a bell, 0.5 to 1.5 for a cone | SP-125, printed pages 91 and 89 |
| Downstream throat radius over R_t | 0.382 for a bell | SP-125, printed page 91 |
| Bell length over a 15° cone | up to 0.80 | SP-125, printed page 91 |
| Cone half angle | 12° to 18° | SP-125, printed page 90 |
| Lowest coolant Reynolds number | above 10⁴ | Lower limit of Dittus-Boelter, tube measurements in NACA Report 1020 [@humble1951measurements] |
| Coolant pressure over critical pressure, when below 1 | 0.3 to 0.7 | SP-125, printed page 106, for nucleate boiling |

**L\* for alcohols.** Table 4-1 has no row for alcohol, methane or N₂O. The LOx/RP-1 row stands in and the note says so. The same page says that the least L\* that works can only be found by firing.

**Imported contour.** L\*, stay time and contraction come from the contour itself when the config carries one.

**Without a range.** The chamber Mach number and the highest coolant velocity are listed with their values. No published limit is held for them.

## Demo engine

The demo engine lies inside the ranges for injector pressure drop, L\*, convergent angle and upstream throat radius. Outside: contraction ratio 6 (above), stay time 1.7 ms (below), downstream throat radius 0.8 times the throat radius (above), bell length 0.85 (above) and the lowest coolant Reynolds number, 4800 at the cold inlet (below). At that Reynolds number Dittus-Boelter overstates the coolant coefficient, so the inlet end of the jacket runs hotter than the march shows.

## Checks

The tests compute the stay time as L\* c\*/(R T), the Mach number from the area ratio with the hand-calculation routine, and the inlet Reynolds number from flow, area and viscosity.

Table 4-1 was read from the page image, the other values from the text layer.

## References

<!-- references -->
