A1f: JPL run 262, Spalart-Allmaras, mesh 1.5x finer in both directions (1072 wall faces vs 715). Rules fixed before the run: RULES_A1f.txt.
Run: rhoPimpleFoam LTS, 4 ranks, Co 0.2 to 4500 then 0.1 to 12000, U/h and turbulence relaxation 0.7 (as A1c). Started from the A1c field interpolated. Averages 11000-12000; halves 11000-11500 vs 11500-12000.

Checks (all pass)
- Flip: 0 of 1072 wall faces change by 2 % or more per iteration (worst 0.00004 %); cells: nuTilda change 99.9th percentile 1.5e-5, no alternation two iterations apart. flip_262_SA.csv.
- Theta at -1.25 in over printed value: 1.072 (A1c 1.079). Length not adjusted.
- Exit energy balance: 0.14 % of Q including axial diffusion; end balance -0.17 %.
- Halves: largest per-face half-to-half difference 0.018 % (throat region).
- Drift: total wall heat 46.3282 kW (9000-10000 mean) vs 46.3296 kW (11000-12000 mean), +0.003 %, limit 0.5 %. Every iteration in qtot.txt (column 2 is the 5-degree wedge integral in W, negative = out of gas).
- mdot/ideal 1.0126 (A1c 1.0126); Q 46.33 kW (A1c 46.33); y+ max 0.068.

Comparison with A1c (7000-8000), plain difference: compare.txt, face_diff_262_SA.csv. Coarse q interpolated linearly onto fine-face x; region means on each mesh's own faces.
- Region means: convergent -0.32 %, throat -0.61 %, divergent -0.01 %, -82..+8 mm -0.79 %, whole wall -0.05 %.
- Faces -82..+8 mm: 239, none over 2 %, one over 1 % (-1.08 % at -14.6 mm).
- Verdict by the fixed rule: coarse mesh good enough.
- Outside the judged window: the first two faces at the inlet (-819 mm) differ by +22 %. This is where the heated wall starts at the inlet. The faces after them are within 1 %.

No error estimate is given. The plain difference is the result.
