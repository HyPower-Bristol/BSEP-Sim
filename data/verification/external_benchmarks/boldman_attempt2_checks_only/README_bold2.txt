Boldman TN D-5887, second attempt (bold2). Record only: no case passes every check, so there is no comparison and no heat-flux or h values on this page.
Set-up: the same mesh, gas, wall T, turbulence model and numerics as attempt 1. The inlet is now a fixed mass flux at 0.99 x ideal (4.0590 kg/s against ideal 4.1001), using the developed pipe-profile shape (coded BC, bmflux.py).
An outer p0 correction was tried at 2000, 3000 ... 8000. It applies only when outflow/inflow is within 0.1%. It never applied: 21 tries, gate never met (bcorr_<case>.log). Co was 0.2 up to 3000, then 0.1 up to 12000. Averages cover 11000-12000. Relaxation is 0.7 on U, h and nuTilda (including Final).

Checks, as fixed (central / low / smooth):
- Flip, cells (99.9% under 2% per iteration): pass / pass / FAIL. Smooth has 47 of 45760 cells (0.103%) in a period-2 flip at x -29..-16 mm, r 22.6..32.4 mm, nuTilda about 1e-6.
- Flip, wall faces (99% under 2%): pass / pass / pass. Worst 0.00022% / 0.00025% / 0.148%.
- Exit energy balance with axial diffusion (within 3%): FAIL 9.00% / FAIL 10.16% / 9.62%. End balance without axial diffusion: 2.09% / 2.32% / 1.72%.
  The exit value is driven by one column at x 97.9 mm (0.266 K against 0.06-0.10 K nearby, an odd/even zigzag). The column mass flux reads 1.90% above the inlet phi sum in every case.
- Halves, largest face change: 0.127% / 0.141% / 0.080%. Largest station change: 0.060% / 0.056% / 0.042%. Change in total Q: -0.012% / -0.011% / -0.007%.
- Drift in total wall heat, 11000-12000 against 9000-10000: -0.071% / -0.064% / -0.043%.
- Outflow/inflow over 11000-12000: 0.999531 / 0.999561 / 0.999626.
- Inlet p0/target over 11000-12000: 1.00032 / 0.99889 / 0.99529. All are within 1%.
- CFD mdot/ideal: 0.99000 in all three. Full mass flow = wedge x 72 x 5deg/sin5deg.
Throat: mass-averaged Mach 0.989 / 0.991 / 0.994. ks+ 320 / 130 / 0. u_tau 32.4 / 29.3 / 20.7 m/s. nu_w 3.71e-6 / 3.73e-6 / 3.66e-6 m2/s.
Wall p first drops below 101325 Pa at x 58.6 / 58.3 / 58.1 mm.
Status: smooth is withdrawn (cell flip). Both rough cases fail the exit balance as defined. The next step is the CFD team's call.
