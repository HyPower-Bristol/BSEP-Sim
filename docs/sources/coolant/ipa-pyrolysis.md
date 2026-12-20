# IPA thermal decomposition: source note (E5 open item 3)

Searched 2026-12-12 for isopropanol (IPA) and alcohol decomposition or coking data usable for the E5 jacket (coolant-side wall up to about 727 K at the 2.3x working basis, 76 bar, 64 ms residence in the L* 1.2 m channels). Held transcription: `data/extracted/coolant/ipa_pyrolysis_kinetics.csv`. Use in the E5 tool: `tools/e5_ipa_decomp.py` -> `data/e5/e5_ipa_decomp.csv` (L* 1.2 m, adopted; the 0.80 m file is `data/e5/lstar08/e5_ipa_decomp.csv`).

## Held (abstracts only; full texts not obtained)

1. **Trenwith (1975)**, "Thermal decomposition of isopropanol", J. Chem. Soc., Faraday Trans. 1, 71, 2405, doi 10.1039/F19757102405. Static, KCl-coated silica vessel, 721-801 K, 10-100 Torr, below 30 % conversion. Products H2 + acetone (main), propene + H2O (smaller), traces of CH4, C2H6, C2H4, acetaldehyde. First order in IPA. Rate constants: log(kH2/s^-1) = (14.0 +/- 0.6) - (57 700 +/- 2000)/theta; log(kC3H6/s^-1) = (13.1 +/- 1.0) - (58 200 +/- 3600)/theta, theta = 2.303RT/(cal/mol). A marked fall-off of rates with time is reported (chain mechanism, initiated by C-C bond split). Read through the library proxy; the abstract page says "content only available via PDF" so conditions inside the paper (surface treatment checks, scatter) were not read.
2. **Heyne, Dooley, Serinyel, Dryer, Curran (2015)**, Z. Phys. Chem. 229(6), 881-907, doi 10.1515/zpch-2014-0630. Variable pressure flow reactor, 12.5 atm, 976-1000 K, radical trap. Dehydration iC3H7OH -> C3H6 + H2O: k = 8.52e6 T^2.12 exp(-30 667/T), sigma ln A2 = 0.0195 as stated. Units of k are not given in the abstract; taken as s^-1. The C-C fission rate is uncertain by about 2 orders of magnitude (stated). Abstract read on OSTI 1369818 and eCommons.
3. **Lopata (1998)**, already held (`lopata-mit.md`): ethanol, micro-tubes, carbon deposition "unlikely" but the diagnostic could not see carbon.

## What the held rates give for E5 (`e5_ipa_decomp.csv`)

Steady march of the L* 1.2 m / CR 5 jacket (`runs/e5_60bar_2kN`, rectangular channels, the PicoGK option A; 40 stations; residence 64 ms at 2.3x (gas scale 0.247, matched in coolant rise at 60 bar), 51 ms as built; channels only, the 46 mL coolant body adds ring residence not counted), first-order conversion 1 - exp(-int k dt), dt = path length / velocity:

| basis | T_wc max | conversion if the whole stream sat at T_wc (upper bound) |
|---|---|---|
| 2.3x residual (working) | 727 K | 3.8e-7 (Trenwith H2/acetone), 3.3e-8 (propene/water), 3.5e-9 (Heyne) |
| as built (scale 1.0) | 1061 K | 0.259 / 0.0290 / 0.0118 (and 1061 K is beyond Trenwith's 801 K range) |

The 0.80 m layout (41 ms, T_wc 745 K, gas scale 0.271) gave 1.4e-6 / 1.2e-7 / 1.5e-8 at 2.3x and 0.248 / 0.0276 / 0.0115 as built. An earlier version of the tool divided axial station spacing by the along-channel velocity (residence 17.3 ms at 0.80 m, low by 1/cos 65 deg = 2.37), so every conversion quoted before 2026-12-13 was 2.4 times too low; corrected.

Bulk temperature (max 402 K working, 541 K as built) gives zero (below 1e-11). Stagnant film (shutdown soak-back, trapped liquid) at 745 K: 0.12 % of the film per second, 1.2 % in 10 s, 11 % in 100 s (Trenwith H2/acetone); at 800 K 1.7 % per second. The wall-film bound is an overestimate in flow (the boundary layer is a few percent of the stream) and an exact figure for a stagnant film.

## What this does not tell you (UNVALIDATED)

- Both expressions are gas-phase, low-pressure (Trenwith) or 12.5 atm and 976-1000 K (Heyne). E5 is 76 bar liquid/supercritical IPA at 372-745 K. The 76 bar rate is an extrapolation by over a factor of 100 in pressure and, for Heyne, 230 K in temperature.
- Trenwith used a KCl-coated vessel to suppress wall reactions. Hot IN718 (Ni, Fe, Cr) is a known dehydrogenation/dehydration catalyst for alcohols; no rate on IN718 or LPBF surfaces was found. This is the dominant unknown and these rates are a lower bound on it.
- Conversion and deposition are separate quantities. No source found links IPA conversion to a fouling rate. Acetone and propene may polymerise, but no data was found.
- No wall-temperature threshold for IPA coking, no heated-tube IPA deposit data, and no IPA-in-regen test data were found (searches on NTRS, general web, RSC, OSTI; including the MIT ethanol thesis and hydrocarbon coking reviews, which concern kerosene, methane, dodecane).

Result for open item 3: at the working basis the held homogeneous rates predict a negligible decomposition in flow (below 1e-6 of the stream even at the wall temperature) and about 1 % of a stagnant wall film per 10 s of soak-back at 745 K. That says nothing about catalytic or deposit formation on IN718, which is why the post-fire channel inspection stays in the release package. No `bsep_sim` code uses these rates.
