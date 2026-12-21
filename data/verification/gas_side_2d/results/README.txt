TC-A gas-side 2-D axisymmetric CFD, no combustion. README
Units SI unless stated; x = 0 at the throat, x in mm in the CSVs. Blind: no BSEP or Bartz result was used or compared.

RESULT IN BRIEF
- Wall heat flux near the throat (x = -0.9 mm): SST 16.8 (coarse) / 16.9 (fine) MW/m2; SA 23.6 / 23.2 MW/m2. SA is about 38% above SST there. The models are reported separately; nothing is averaged.
- Plain mesh change, coarse against fine, over x = -10 to +5 mm: up to 0.7% (SST), up to 4.5% (SA). This is a plain change, not a GCI.
- Mass flow 0.882-0.884 kg/s (isothermal), 0.854-0.855 kg/s (adiabatic). The SPEC's 0.7844 kg/s is not reproduced: see MASS FLOW.
- No separation region. The wall-adjacent axial velocity is negative in 1 (coarse) or 2 (fine) cells at x = -28 mm, where the chamber meets the converging section, in the adiabatic SST runs only.

SOLVER
OpenFOAM v2312 rhoPimpleFoam, pseudo-transient (local time stepping), compressible RANS, transonic pressure equation. One outer loop, 4 pressure correctors, local Courant number 0.2, local-time-step damping 0.05, smoothing 0.1. Pressure: PBiCGStab with a GAMG preconditioner, relative tolerance 0.01. Second-order linearUpwind for U and h, linear for kinetic energy, limitedLinear in the pressure equation, upwind for turbulence variables.
Viscous work div(tau.U) is added as a coded source, because this solver's energy equation omits it.
Gas: perfect gas, R 325.6035, cp 2248.18, gamma 1.169358, Pr 0.636032; mu = 9.9034e-5 (T/2772.71)^0.6 as a degree-7 polynomial (max fit error 0.20% over 200-3200 K). Turbulent Prandtl number 0.85.
Turbulence: k-omega SST and Spalart-Allmaras, both integrated to the wall.

BOUNDARY CONDITIONS
Inlet (injector face): total pressure 60 bar, total temperature 2772.711 K. SST: 2% intensity, 2.6 mm mixing length. SA: nuTilda 4e-5 m2/s. The SPEC gives no inlet turbulence; these are choices made here and their effect was not tested.
Outlet: zero-gradient pressure. Wall: no slip; wall_temperature_bc.csv (isothermal) or zero heat flux (adiabatic).

MESH (5 degree wedge, axis cells collapsed)
Coarse G1: 36,894 cells (429 x 86), first cell 0.14 um at the throat. Fine G2: 82,689 cells (641 x 129), 0.093 um.
Max y+ 0.47. Max non-orthogonality 29.7 deg, skewness 0.46. checkMesh flags aspect ratio (max about 6,400) and nothing else.
Wall smoothed from contour_tca.csv by a local quadratic over +/-0.25 mm; largest change 0.60 um.

CONVERGENCE AND ACCEPTANCE
Each case ran about 3,000-3,500 iterations at the settings above, continuing from earlier fields. Results are averages over the last 1,000 iterations. No residual target was used. Acceptance: mass-averaged total temperature must balance the wall heat upstream. Largest imbalance 0.21-0.30 K (adiabatic) and 1.39-1.84 K (isothermal); the isothermal maximum is at x = -24 mm, at the start of the converging section.
Mean initial residuals over the last 1,000 iterations:
  G1_SST_adia h 3.9e-07, k 3.8e-04, omega 1.5e-02, p 1.8e-07, Ux 8.3e-07, Uy 8.4e-07, Uz 5.2e-03
  G1_SA_adia h 3.6e-06, nuTilda 5.2e-04, p 3.3e-06, Ux 8.3e-06, Uy 9.6e-06, Uz 2.7e-03
  G2_SST_adia h 6.7e-06, k 7.0e-05, omega 2.0e-02, p 7.8e-06, Ux 5.3e-06, Uy 4.4e-05, Uz 6.6e-03
  G2_SA_adia h 7.1e-06, nuTilda 1.3e-04, p 1.1e-05, Ux 7.0e-06, Uy 4.7e-05, Uz 1.8e-03
  G1_SST_iso h 2.5e-06, k 4.2e-07, omega 3.8e-06, p 1.1e-06, Ux 2.5e-07, Uy 4.6e-07, Uz 5.8e-03
  G1_SA_iso h 7.0e-05, nuTilda 3.1e-04, p 2.0e-05, Ux 2.7e-05, Uy 4.6e-05, Uz 2.8e-03
  G2_SST_iso h 2.4e-06, k 6.4e-07, omega 7.1e-06, p 1.2e-06, Ux 3.7e-07, Uy 1.1e-06, Uz 5.7e-03
  G2_SA_iso h 3.0e-05, nuTilda 1.4e-04, p 2.1e-05, Ux 1.1e-05, Uy 3.0e-05, Uz 1.5e-03
Uz is the wedge-normal component, whose true value is zero. Its residual, and omega in the adiabatic SST runs, do not fall.
Iteration scatter is given as iteration_sd columns. SA isothermal total heat alternates between two levels on successive iterations: 1 sd 2.0% (coarse), 0.7% (fine); by region about 5-10% rms (coarse, 12% at worst) and 1-6% rms (fine, 9% at worst). Fine SST isothermal: 0.14%.

LIMITS TO READ BEFORE USING THE NUMBERS
1. The result depended on solver settings before they were corrected. With 2 pressure correctors the fine adiabatic case lost energy and the wall read about 50 K cold. With 6, the isothermal cases lost heat. The settings above were chosen on energy balance and wall noise, not on any target value.
2. Fine SST isothermal depends on its starting field. Continued from its own earlier, noisy field, it kept a patch of collapsed near-wall turbulence (x about -24 to -16 mm and beyond +19 mm) with heat flux about 25-35% lower there, and that state was also steady. Restarted from the coarse solution, the patch did not return and the two meshes agree. The restarted run is the one reported. Near the throat (-10 to +5 mm) the two starts mostly agree within about 2%. As a further check the coarse SST isothermal case was restarted from the SA flow with matching near-wall turbulence: it returned to the same heat flux (largest difference 0.7% anywhere, below 0.1% over -10 to +5 mm).
3. T_aw beyond the throat is less certain: up to about 30 K between meshes for SST, about 15 K for SA, with a few K of iteration scatter on the fine mesh. The adiabatic SST runs show patchy near-wall turbulence there on both meshes. Estimated effect on h on the T_aw basis: 1-2%.
4. Only two meshes and two turbulence models were run. No experimental comparison.

MASS FLOW
The spec gas with this throat (r = 8.214 mm) gives an ideal one-dimensional mass flow of about 0.860 kg/s (hand calculation). The adiabatic runs are about 0.6% below it. The isothermal runs are about 2.7% above it: the cooled gas averages about 168 K below T0 at the throat, which raises mass flow. The SPEC's 0.7844 kg/s is about 9% below the ideal value and cannot follow from these gas properties, total conditions and throat. Please check which input differs.

DEFINITIONS
q_wall: positive into the wall. h_g T0 basis = q/(T0 - T_wall); T_aw basis = q/(T_aw - T_wall), T_aw from the adiabatic run of the same model and mesh.
Boundary-layer edge: first cell from the wall where speed reaches 99% of the isentropic speed for T0, 60 bar and the local static pressure. Edge M, p, T are that cell's values, so they step by a cell at a time.
Recovery factor = (T_aw - T_edge)/(T0 - T_edge), adiabatic run; blank where T0 - T_edge < 20 K.
Thrust: integral of rho u^2 + p over the exit plane (minus 101,325 Pa for the 1 atm value). Internal flow only. Mass flow, heat and thrust are scaled to the full circle.
Profiles: true shortest distance to the wall. Mesh columns bend in the converging section, so each row carries its own x and r.
Rows at the two ends of the wall-temperature grid are blank where they lie outside the first or last wall cell centre.

CHANGES FROM THE SPEC
- Pseudo-transient solver (allowed by the SPEC). - Wall smoothing above. - Viscosity as a polynomial fit. - Adiabatic run done for both models and both meshes, not once.

FILES
key_numbers.csv; q_wall.csv; h_g_T0_basis.csv; h_g_Taw_basis.csv; T_aw.csv; recovery_factor.csv; y_plus.csv; edge_iso.csv; edge_adia.csv; profiles_<mesh>_<model>_<wall>.csv (x = -100, -20, -5, 0, +5, +30 mm); PNG figures. G1 = coarse, G2 = fine.
Maps, near-wall temperature: fine mesh, isothermal wall.
