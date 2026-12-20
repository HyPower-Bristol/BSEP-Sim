B4 ROUGH HOT WALL: roughness treatment and the pipe check

WARNING: rough-wall HEAT TRANSFER is unvalidated. The check below covers friction only. Both treatments may overpredict heating relative to friction.

TREATMENTS (wall-resolved, no wall function)
SA:  Boeing / Aupoix-Spalart (2003) extension, custom model SpalartAllmarasRough: d + 0.03 ks, chi + 0.5 ks/(d + 0.03 ks), wall condition d(nuTilda)/dn = nuTilda/(0.03 ks).
SST: Knopp, Eisfeld and Calvo (2009) wall values of k and omega, with the F3 rough-wall switch on.

PIPE CHECK
Fully developed air flow, 800 K, 5 bar, D 40 mm, 40 m/s, Re 96,000, fixed bulk velocity. Darcy friction factor.
Limits: smooth within 5% of Colebrook with zero roughness; ks+ near 200 within 5% of the fully rough law; ks+ near 50 within 10% of Colebrook. A model that fails any one does not go on E5.
The looser limit near ks+ 50 is because transitional laws disagree there. Nikuradse's sand-grain law is reported for information only.
These limits were set AFTER the SA results had been seen, so the SA pass is not blind. They were set before either rough SST result was seen.

SA: smooth +2.5% (pass). ks+ 229: -2.0% (pass). ks+ 49: -8.7% against Colebrook (pass at the stated 10%; it would fail at 5%), -3.4% against Nikuradse.
SST: FAILS, so no rough SST case goes on E5. Three published wall treatments were tried (roughpipe_check.csv):
  Knopp k and omega, F3 on (the planned one, set before its result was seen): smooth +1.8%, ks+ 46 -20.9% against Colebrook (fail), ks+ 221 -9.4% against fully rough (fail). Wall k, omega and nut were checked against the formula and are as intended.
  Wilcox omega, F3 off: ks+ 48 -15.2% (fail), ks+ 187 -35.1% (fail).
  Wilcox omega, F3 on: ks+ 49 -8.1% (pass), ks+ 222 -8.2% (fail at the stated 5%).
  The two Wilcox versions were tried after the first failed. No constant was tuned.

SCOPE OF B4 (E5, SA only)
There are no measured rough-wall heat-transfer data in this set.
Inlet: SA eddy viscosity matched to SST at 2 % intensity. The smooth baseline is the existing part B2 run "SA 2 %"; no extra smooth case is run.
The rough model with ks = 0, restarted from that run, changes the wall heat flux by 0.003 % on average and 0.021 % at the worst face, so the two are the same model.
The ks values (10, 25, 50 um equivalent sand grain) are a sensitivity sweep. They are NOT measured roughness of the printed wall.
For scale only, as quoted by the Mac CFD session and not checked here: Boldman et al., NASA TN D-5887, air nozzle, sandblasted walls of 3.05, 4.45 and 8.26 um rms gave +10, +17 and +30% throat heat transfer at 300 psia, and no change at low Reynolds number. rms height is not equivalent sand grain, so these do not map directly onto the ks values above.
