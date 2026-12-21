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

--- Outlet-patch balance: a measure chosen AFTER the column-balance failure (diagnostic only; the formal status stays withdrawn) ---
Method: the solver's face fluxes phi on the inlet and outlet patches, with face T and U from the patch values and h0 = h(T) + |U|^2/2 using the case's CpCoeffs.
Balance = (m_out x (h0_in - h0_out, mass-averaged) - Q_wall)/Q_wall. Q_wall is the wall-heat integral at the same iteration.
Snapshots: 11000, 11500 and 12000, the only times with phi written. Inlet-face diffusion is 0.001-0.002% of Q, so it is neglected.
Cross-check on A1f 262 SA: patch +0.158% against column +0.142%. They agree.
Boldman (central / low / smooth): patch -3.89% / -4.10% / -3.49%. Snapshot ranges: [-4.79, -3.04] / [-5.04, -3.21] / [-4.31, -2.72]. All FAIL the 3% limit, so all stay withdrawn.
Outlet/inlet mass flow: 0.999526 / 0.999557 / 0.999622.
Likely cause: the runs are not settled in mass. In central, outflow/inflow per 500 iterations rose from 0.998355 at 8000-8500 to 0.999576 at 11500-12000, with the deficit shrinking about 18% per 500. Inlet p is still rising by 53 Pa per 500.
Column mass-flux excess (1.90% median): a limitation of the post-processing method on this mesh. It is exact in the straight pipe (0.99995) and wrong where the index columns curve (1.9-2.9 in the convergent section, 1.004-1.12 in the divergent section).

=== The one extension (CFD team ruling): all three cases continued 12000 -> 18000 ===
Settings unchanged: 0.99 x ideal mass flux, no inlet correction, Co 0.1. Smooth only: nuTilda and nuTildaFinal relaxation 0.5 (chosen by the flip check alone).
Averages cover 17000-18000. phi is written at 17000, 17500 and 18000. Flip check in consecBold3. Values are central / low / smooth.
- Registered column exit balance: 4.85% / 5.80% / 5.85%. FAIL, limit 3%. End balance -2.09 / -2.08 / -2.09%.
  The residual is about 0 along the divergent section. The fail comes from the outlet odd/even zigzag; the last four columns (central) read -0.003, -0.117, +0.144 and -0.044 K, and the check reads +0.144.
- Outlet-patch balance (a measure chosen after the failure): +0.258% / +0.260% / +0.281%. PASS.
- Flip, cells: pass / pass / pass. Smooth's 47-cell flip is gone at 0.5.
- Flip, wall faces: pass. 0 of 416 over 2% in each.
- Halves, largest face: 0.013% / 0.014% / 0.008%. Total wall heat: -0.0012 / -0.0011 / -0.0007%.
- Drift in total wall heat, 17000-18000 against 15000-16000: -0.0071 / -0.0064 / -0.0043%.
- Outflow/inflow over 17000-18000: 0.999953 / 0.999957 / 0.999963. 500-iteration windows from 12000 are in outin_windows.txt.
- Inlet p0/target: 1.00044 / 0.99901 / 0.99538.
- CFD mdot/ideal: 0.99000 in each.
- Smooth setting check, all-face mean h_T0 change from 11000-12000 to 17000-18000 (it mixes the setting with the filling): smooth -0.105%. With filling only, central -0.130% and low -0.130%.
Status: all three cases fail the registered column balance and pass the outlet-patch balance. Whether they are reinstated for reading is the CFD team's call.

=== Column-method test (no heat flux involved; column_method_test.csv) ===
Exact phi flux through the grid-line column surfaces, over inlet phi: 0.99962-1.00000 at every column.
Synthetic uniform flow, method area over exact projected area: 0.99996 in the pipe, 1.69-2.85 in the convergent section, median 1.0193 (the method on the real flow gives 1.0190). The correlation between the two is 0.9955.
Not explained by area: the odd/even pattern in the last three columns.
