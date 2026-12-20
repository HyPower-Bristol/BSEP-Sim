E5 2-D axisymmetric gas-side CFD (Windows, OpenFOAM). Built by tools/gas_side_2d_pack.py from configs/e5_60bar_2kN.yaml.
Send to Windows: contour_e5.csv, gas_properties.csv, wall_temperature_bc.csv.
Keep on the Mac (blind): bsep_bartz_predictions_FROZEN.csv (Bartz h_g and q at scale 1 and 0.247, evaluated at the same wall temperature as the BC).
Gas model = Bartz's own assumptions (frozen composition, constant cp and Pr, mu = mu0 (T/T0)^0.6, inlet total temperature T0 = Tc eta_c*^2 = 2772.7 K),
so CFD minus Bartz isolates boundary-layer physics (acceleration and laminarisation, throat curvature, history, wall-temperature ratio).
Throat arcs (BSEP geometry): upstream R1 = 4.0 r_t, downstream R2 = 0.382 r_t; chamber-to-cone arc 1.0 r_t; 30 deg convergent.
