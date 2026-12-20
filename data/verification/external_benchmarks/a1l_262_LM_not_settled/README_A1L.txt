A1L: JPL run 262, k-omega SST with Langtry-Menter transition (LM), approach length 1.2607 m (lengths_262_296.json). 4 ranks, Co 0.2 to 3000 then 0.1 to 12000, U/h and turbulence relaxation 0.7 (as A1c). Averages 11000-12000. Run paused by PC sleep 01:49-11:42 18 Dec, resumed without restart.

Result: transition NOT SETTLED. By the rule fixed beforehand (drift under 1 mm over the last 1000 iterations), no comparison is made.

Transition point (measure stated beforehand: x in the approach where |tau_w| first rises halfway between its laminar minimum and the downstream turbulent level), x from throat:
  11000: -586.7 mm   11500: -589.1 mm   12000: -592.2 mm   (turbulent level = peak within 150 mm of the rise)
  11000: -587.0 mm   11500: -589.7 mm   12000: -592.7 mm   (turbulent level = mean over 100 mm after the peak)
  Drift 11000->12000: -5.4 / -5.7 mm, monotonic upstream. Face spacing there 1.57 mm.
  Approach section taken upstream of -200 mm, which excludes the convergent-entry corner at -69 mm (|tau| dips to about 3 Pa then spikes to 15 Pa there). transition_262_LM.csv, tau.npz.

Checks
- Flip: 0 of 1043 wall faces change by 2 % or more per iteration (worst 0.031 %). omega 99.9th percentile change 6.9e-4, no alternation two iterations apart. Pass. The flip check samples omega only; k, gammaInt and ReThetat were not checked.
- Theta at -1.25 in over printed: 1.028. Pass.
- Exit energy balance: -0.71 % of Q including axial diffusion (end -1.10 %). Pass.
- Halves, max per-face difference: convergent 4.1 %, throat 5.1 %, divergent 0.7 %. Reported, not used.
- Total wall heat is not steady. 3000-12000 every 1000 iterations, kW: 43.43 40.97 41.82 43.68 42.48 42.69 43.28 43.61 42.61 42.82. Mean 9000-10000 43.54 vs 11000-12000 42.64, -2.05 %. qtot.txt.
- mdot/ideal 1.011; y+ max 0.097.
