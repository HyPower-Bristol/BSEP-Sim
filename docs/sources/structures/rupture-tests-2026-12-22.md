# Rupture tests of IN718 sheet, NARloy-Z and GRCop-84

Read 2026-12-22 for `bsep_sim/structures/rupture.py`. All tables and equations were checked on page images.

- **NTRS 19720024270**, D. J. Wilson, "Time-Dependent Edge Notch Sensitivity of Inconel 718 Sheet in the Temperature Range 900 to 1400 F". Tables 7, 9 and 10, smooth specimens of 0.75 mm sheet: 31 ruptures at 538 to 760 C and 138 to 1000 MPa. Solution treated at 927 C, aged at 718 C (tables 7 and 9) or 843 C (table 10). The report prints the Larson-Miller parameter with C = 20 beside each test. Recomputed from each row it agrees within 0.02, except table 7 at 1100 F and 120 ksi, where 95.0 h gives 34.29 against 34.38 printed. The time is used. Tables 2 to 6 and 8 hold heat treatments that are not used for engine parts and were left out.
- **NTRS 19980201213**, Walter and Chiang, NASA/CR-208261, "Creep of Uncoated and Cu-Cr Coated NARloy-Z", Table 1. Five stresses at 482 to 704 C in air, coated and uncoated.
- **NTRS 20020070630**, D. L. Ellis, Aerospace Structural Materials Handbook Supplement GRCop-84, Sect. 3.4. **Misprint:** the lives are printed as exp(a − b ln σ), which gives about 1e-9 h at 100 MPa. With base 10 the same numbers reproduce the lines of Figs. 3.4.5 and 3.4.6, for example 24 h at 80 MPa and 773 K as-HIPed. Base 10 is used.

Data: `bsep_sim/tables/structures/19720024270_IN718_sheet_creep_rupture.csv`, `19980201213_NARloyZ_creep_rupture.csv`, `20020070630_GRCop84_creep_rupture_equations.csv`.
