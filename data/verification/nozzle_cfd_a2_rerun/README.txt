Case A2 rerun, JPL TR 32-415 runs 275 and 262, heated air, cooled wall. SA on two meshes (coarse 60,170 cells, fine 134,480 cells); SST coarse only.
The JPL measured heat flux was not available here, so nothing below is compared with it.

USE
- SA_fine is the set to use (fine mesh, Co 0.1). Against the coarse mesh at the same settings (SA_co01), heat flux at the 20 stations changes by 1.5% on average and 2.5% at most (275), 1.6% and 2.7% (262). This is a plain mesh change, not a GCI.
- Coarse mesh: halving the time step (SA_co02 to SA_co01) moves it 3.5% on average, 4.5% at most (275); 2.7% and 3.8% (262). Fine-mesh iteration scatter (1 sd) is up to 11% (275) and 16% (262) at a station, because SA alternates between two levels on successive iterations; values are 1000-iteration averages. Energy balance within 0.6 K.
- SST is NOT a usable prediction here. Run 275 changes by 31% on average (100% at worst) with the starting field. Run 262 gives the same nozzle answer from two starts (3% on average), but its approach pipe is laminar-like, which is wrong at a pipe Reynolds number of about 3e5. Both SST sets are included to show this.
- At the 20 stations SST started from SA gives 0.39-0.79 (275) and 0.43-0.69 (262) of the SA heat flux.
- DO NOT compare single stations on their own. The measured T_w points are joined by straight lines, and q reacts to those kinks far more than in proportion. Example: at the run 275 throat T_w is about 40 K below the station just upstream, which raises T_aw - T_w by about 16%, but q doubles (0.33 to 0.66 MW/m2). The throat value of run 275, and its peaks at z/L 0.385 and 0.693, are of this kind. Compare the trend or averages over neighbouring stations. A run with a smoothed T_w was not done.

MASS FLOW (SA): 3.978 kg/s = 8.769 lb/s (275, measured 9.165, -4.3%); 1.181 kg/s = 2.603 lb/s (262, measured 2.557, +1.8%).
Run 275: the measured flow is 4.8% above the ideal one-dimensional maximum (8.742 lb/s at gamma 1.345) for the stated 253.7 psia, 840.6 K and 0.902 in throat, so those inputs and the measured flow cannot all be right. 266.0 psia or 764.8 K would give 9.165 lb/s. Please check the transcription against the report. Run 262 is 1.2% below its ideal 2.587 lb/s, which is plausible; the CFD is 0.6% above ideal because the cooled gas is denser.

BOUNDARY LAYER 1.25 in upstream of the nozzle inlet (edge: 99% of isentropic speed)
run,case,theta_in,delta_star_in
275,SA_fine,0.0371,0.0204
275,SA_co01,0.0375,0.0209
275,SST_clean,0.0251,0.0129
275,SST_fromSA,0.0383,0.0216
275,JPL printed,0.038,0.038
262,SA_fine,0.0429,0.0239
262,SA_co01,0.0432,0.0243
262,SST_clean,0.0292,0.0155
262,SST_fromSA,0.0293,0.0156
262,JPL printed,0.060,0.057
delta* is well below the printed values in every case; the report's definition was not checked.

SETTINGS
OpenFOAM v2312 rhoPimpleFoam, local time stepping, 4 pressure correctors, damping 0.05, viscous-work source. Co 0.1 (SA_fine, SA_co01), 0.2 (all others). SA_fine starts from SA_co01 mapped onto the fine mesh.
SST_clean: from 1-D initial fields. SST_fromSA: flow from SA_co02, k = nut x omega. SA_co01 continues SA_co02.
SA inlet nuTilda 1.5e-5 (275) and 5.2e-5 m2/s (262): a choice made here, effect not tested. Pipe wall 370 K (assumed in the request).
T_aw uses recovery factor Pr^(1/3) and edge Mach from wall pressure, not an adiabatic run. h = q/(T_aw - T_w).
Cases: <case-dir>/nozzle_a2c4 (275_SA, 275_SA_L2 = fine, 275_SAb = co01, 275_SST = clean, 275_SSTb = fromSA; same for 262).
