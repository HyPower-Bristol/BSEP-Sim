# chao-rossini1965 - Chao and Rossini, "Heats of Combustion, Formation, and Isomerization of Nineteen Alkanols", J. Chem. Eng. Data 10(4), Oct 1965, pp. 374-379

DOI 10.1021/je60027a022. Carnegie Institute of Technology, Pittsburgh (ONR/NSF supported; Chao's doctoral work). Received 16 Nov 1964, accepted 30 Jun 1965. Held: `data/external/library/chao-rossini1965/chao_rossini1965_jced.pdf` (6 PDF pp.; p1 carries the end of an unrelated boron-oxide note, the paper starts at the bottom of p1, printed p374). Publisher copyright, internal use only. Tables image-checked: yes (230 dpi crops of Tables IV and VI; 140 dpi pages for the rest). Data: `data/extracted/thermochem/chao-rossini1965_tableIV_V_VI_alkanols.csv`, `..._tableV_2-propanol_prior_values.csv`, `..._table2_2-propanol_calorimetry_B.csv`.

## Method (as stated)
Bomb calorimetry (apparatus and procedures as in earlier reports from the laboratory, refs 4 and 7) with a platinum resistance thermometer; liquid alkanols in glass ampoules; measurements at 30 C and corrected to 25 C standard states; amount of reaction determined from the **mass of CO2 formed** (CO2 molecular weight taken as 44.010; the authors argue the mass-of-sample route biases older results low through absorbed water, p377). Energy unit the absolute joule, 1 cal = 4.184 J exactly (p375). Calibration: NBS benzoic acid 39h, 26,434 +/- 3 J/g (p376; Table I, 7 experiments, E_s 207.015 +/- 15 J/ohm). Washburn corrections to standard states for the C3 alkanols: 0.56 kJ/mol (p376, value stated for C3). Heats of formation "calculated in the same manner as described earlier" (ref 4, Browne and Rossini 1960); the auxiliary dHf(CO2) and dHf(H2O) values are NOT printed in this paper.

## Sample
2-Propanol: commercial sample redistilled in a 100-200 plate column, estimated purity 99.8 mole percent (p375); impurities believed isomeric above C2 so effect on heat per mole CO2 negligible. 4 combustion experiments (Table II).

## 2-Propanol results (as printed; uncertainties are twice the standard deviation per the table footnotes)
| quantity | kJ/mol | kcal/mol | page / table |
|---|---|---|---|
| B (30 C) | 0.0732950 +/- 0.0000060 Ohm/g CO2 | | p375 Table II / p376 Table IV |
| -dE_B (30 C) | 2003.13 +/- 0.22 | | p376 Table IV |
| -dE_B(o) (30 C) | 2002.57 +/- 0.22 | | p376 Table IV |
| -dHc(o) (30 C) | 2006.35 +/- 0.22 | 479.53 +/- 0.05 | p376 Table IV |
| **-dHc(o) liquid (25 C)** | **2006.91 +/- 0.22** | **479.66 +/- 0.05** | p376 Table IV |
| **dHf(o) liquid (25 C)** | **-317.02 +/- 0.29** | **-75.77 +/- 0.07** | p378 Table VI |
| dH(o) isomerization 1-propanol to 2-propanol (liquid, 25 C) | | -2.98 +/- 0.11 | p378 Table VII |
Reaction: C_nH_2n+1OH(liq) + (3/2) n O2(g) = n CO2(g) + (n+1) H2O(liq) at the stated temperature (p376). Unit conversion kcal to kJ per paper: x 4.184 (kcal columns are printed as given; kJ columns printed, not converted by the extractor except where flagged in the CSV).

Extractor consistency check (derived, not printed): with dHf(CO2,g) = -94.0518 and dHf(H2O,l) = -68.3174 kcal/mol (the NBS Circ 500 values printed by Parks et al. 1950 and Snelson and Skinner 1961), -75.77 follows from 479.66: 3(-94.0518) + 4(-68.3174) + 479.66 = -75.765 kcal. So all three IPA primaries appear to use the same auxiliary data; the spread in dHf(liq) is the spread in combustion calorimetry.

## Prior values listed by the authors (Table V, p377), 2-propanol, -dHc liquid 25 C, kcal/mol
Zubow 1903: 474.9; Parks and Moore 1939: 478.9; Parks, Mosley and Peterson 1950: 479.2 +/- ?; present: 479.66 +/- 0.05. The authors say that, within their respective uncertainties, the earlier modern investigations (including Parks et al.) are "in substantial accord" with the present work. Rossini's 1932/1934 NBS values are quoted in Table V only for methanol and ethanol, NOT for 2-propanol.

## Stated uncertainties
Twice the standard deviation, Tables IV, VI, VII footnotes (this is the 0.22/0.05 and 0.29/0.07 above). The Table V "present" row repeats Table IV.

## What this settles
- **T-1 independence claim**: the 2-propanol value here is the authors' own 4-experiment measurement, not derived from Rossini 1934 (which in this paper is only a comparison for methanol and ethanol). The earlier note that it "probably derives from Rossini 1934" is not supported by the paper.
- The C&R value is -317.02 +/- 0.29 kJ/mol (matches the NIST WebBook -317.0 +/- 0.3 entry) with combustion -2006.91 +/- 0.22 (WebBook -2006.9 +/- 0.2).

## Not settled
- Why this value is 1.7 kJ/mol less negative than the Parks (1950) value; the paper compares to Parks only through Table V. See the summary and T-1.
- Gas-phase dfH and dvapH of 2-propanol are not in this paper.

## Transcription doubts
Rows 1-hexanol through 1-decanol of Table IV were read from the 140 dpi page image only (not the 230 dpi crop); not needed for IPA.
