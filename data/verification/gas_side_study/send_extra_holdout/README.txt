Extra hold-out for the gas-side study: JPL run 298. Inputs only; no heat flux (blind, stays on the Mac).
Same recipe and files as the earlier pack (jpl_runs.csv, jpl_run<N>_Tw.csv): jpl_runs_extra_holdout.csv has the row for run 298
(p_t, T_t, gamma, theta_in, mdot), jpl_run298_Tw.csv the smoothed wall temperature (cubic smoothing spline, s = n*6^2 K^2; rms residual 6.0 K, max 10.5 K over 20 stations).
Settings are the frozen A1 ones: do not change any model setting or constant after seeing results. Run 298 is a CLEAN hold-out: it is in neither the selection pair (262, 296)
nor the main session's heat-load table; 290 is a hold-out for model choice only and is in that table. 268 stays a hold-out.
Position relative to E5 in (Re_D, K, Tw/T0) distance units (one unit = factor 1.5 in Re and K, 0.05 in Tw/T0): 298 is at 2.4 (Re_D 1.13e6, Tw/T0 0.564 at the throat); 290 is at 0.73, 296 at 1.6, 262 at 1.5. 298 is further from E5 than 290.
Note from the run table: B-3 header prints p_t = 126 psia, Tables B-1 and B-2 print 125.8 psia; the extracted value (126.0 psia) is used here.
in718_conductivity.csv is the corrected IN718 k(T) from the main session (measured Haynes values, 27.1 W/m/K held above 1273 K) for the next coolant CHT pack. For clean-gas cases extend as constant 27.1 W/m/K. The old table is superseded.
