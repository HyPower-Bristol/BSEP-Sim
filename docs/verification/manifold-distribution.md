---
stage: cooling
---
# Manifold flow distribution (TC-A)

!!! note "Status, 2026-12-17"
    The TC-A config carries a predicted inlet and outlet ring loss of 1.67 bar (`feed.dp_lines_fuel` in the TC-A config), taken from this study. The CFD check of it ([manifold CFD](manifold-cfd-results.md)) did not agree on the pressure budget.

**Model:** `bsep_sim/heat/manifold.py`, a 1-D network of ring inlet and outlet headers and N parallel channels. **Study:** the TC-A study script.
- **Header segments:** Darcy friction, using Colebrook, or 64/Re when laminar.
- **Tees:** an axial momentum balance on each node gives p_R − p_L = ρ(u_L² − u_R²)(1 − γ/2).
  - γ is the fraction of the mean header velocity that the side flow carries axially.
  - It is not known for the TC-A tee geometry, so every case is run at both physical bounds, γ = 0 and γ = 1.
- **Branches:** the regen march's own channel Δp(ṁ), plus K_in = 0.5 (sharp entry, textbook vena contracta) and K_out = 1.0 (Borda-Carnot) on the channel dynamic head.
- **Not modelled:**
  - swirl from the 65° helical channels entering the outlet header;
  - port jet impingement;
  - header curvature;
  - conduction between neighbouring channels. This last one makes the starved-channel wall temperature an upper bound.

**Verification** (`tests/test_manifold.py`):
- uniform flow when the headers are large;
- exact periodicity with symmetric ports;
- mirror symmetry of the ring walk;
- maldistribution rising monotonically as the header shrinks.

## TC-A result (the TC-A config, 9 channels, counter-flow: inlet ring at the nozzle exit, outlet ring at the injector end)

**Channel characteristic.** From the march with every channel at 0.6-1.4× nominal flow (`data/tca/tca_manifold_channel_curve.csv`):
- Δp is 4.19 bar at the nominal 0.0349 kg/s, at the 2.3× residual.
- T_wg,max moves only −2.4 K per +10 % flow. The wall is gas-side limited, and h_c is already high.

**Sweep.** Square headers of area 0.5-4× the total channel area (40.5 mm²), 1-3 ports per ring, γ 0 and 1 (`data/tca/tca_manifold_sweep.csv`):

| Header area / channel area | Header side | Worst min/mean channel flow (any ports, either γ) | Starved-channel T_wg rise | Extra feed loss (entry + exit + headers) |
|---|---|---|---|---|
| 0.5 | 4.5 mm | 0.987 | +1.2 K | 0.57 bar |
| 1.0 | 6.4 mm | 0.997 | +0.3 K | 0.57 bar |
| 2.0 | 9.0 mm | 0.999 | < 0.1 K | 0.57 bar |
| 4.0 | 12.7 mm | 1.000 | < 0.1 K | 0.57 bar |

## Findings
1. **Distribution is not an TC-A design driver.**
   - The channels are stiff (4.2 bar each) compared with the header dynamic heads, so even a header half the total channel area keeps every channel within 1.5 % of the mean.
   - Combined with the weak dependence of T_wg on flow, the starved channel runs at most 1.2 K hotter, at either γ bound.
2. **The cost is the entry and exit losses.** They add 0.57 bar, which the march does not include. This lowers the stage E fuel-feed margin from 5.1 to about 4.5 bar.
3. **Recommendation:** a header of at least the total channel area (≥ 6.4 mm square), with 1 port. The ports can be chosen for plumbing.
4. **Cross-check status:** UNVERIFIED by CFD. The the CFD host has OpenFOAM v2312/v2406 in Linux, which is the candidate for a 3-D header-and-stubs check. It also covers the helical swirl that this model leaves out.
