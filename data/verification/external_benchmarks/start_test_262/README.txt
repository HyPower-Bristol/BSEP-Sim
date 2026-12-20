JPL nozzle run 262, start-dependence test, SA and k-omega SST. 17 December 2026, coarse mesh. Blind: no measured heat flux was used.

RESULT: NOT START-DEPENDENT, for both models, by the limits fixed beforehand.

 Slug start (11000-12000) against usual start  SA, %            SST, %           limit, %         
 Convergent mean, -69 to -16 mm                +0.08            +0.09            2                
 Throat mean, -16 to +9 mm                     +0.06            +0.09            2                
 Divergent mean, +9 to exit                    +0.11            +0.04            2                
 Worst single face, -82 to +8 mm               +0.13            +0.14            5                
 Worst single face, whole wall                 +0.14            +0.14            reported         

Checks. "Usual" is the A1 run. "Slug" is the test run. 7-8k and 11-12k are the averaging windows in thousands of iterations.
 Check                                         SA usual 7-8k    SA slug 7-8k     SA slug 11-12k   SST usual 7-8k   SST slug 7-8k    SST slug 11-12k  limit            
 Flip: worst wall face, % per iteration        0.0005           0.0022           0.0002           0.0012           0.0023           0.0002           2                
 Flip: turbulence variable, 99.9 % of cells, % 0.009            0.079            0.002            0.013            0.016            0.001            2                
 Theta at the station over printed             1.079            1.083            1.084            1.073            1.044            1.067            0.90-1.10        
 Exit balance, complete sum, % of wall heat    +0.46            +19.96           +0.56            +0.57            +14.68           +0.35            3                
 Largest q change between halves, %            0.07             1.35             0.06             0.06             1.34             0.08             reported         
 Mass flow over ideal 1-D                      1.013            1.014            1.013            1.012            1.013            1.012            reported         
 RESULT                                        pass             FAIL             pass             pass             FAIL             pass                              

HOW THE WINDOW WAS CHOSEN. The plan was to compare over 7000 to 8000. In that window the slug-start runs failed the energy balance (+20.0 % SA, +14.7 % SST) and were visibly still moving.
 The extension was decided AFTER seeing that. It was agreed with the Mac session before any later result existed: continue unchanged to 12000, average 11000 to 12000 only, the same checks and limits,
 and "not determined" with no further extension if the balance still failed. The first-window comparison had already been computed when the failure was noticed; it is not used.

The two starts
 Usual start: developed pipe flow in the approach pipe, older converged 262 SA flow in the nozzle.
 Slug start: 1-D isentropic flow, uniform across every section, no boundary layer, inlet turbulence level everywhere. Same mesh, pipe length, schemes and boundary conditions.
 Slug-start settings: damping 0.7 on turbulence, velocity and enthalpy from the first iteration, Courant number 0.2 to 3000 and 0.1 to 12000.

Read before using
- The A1 runs had the velocity and enthalpy damping only from iteration 6000. Switching it on moved their answer by 0.20 % (SA) and 0.11 % (SST) at most from -82 to +8 mm, and by up to 1.7 % in the two
  patches past the throat that had flickered. That bounds the effect of this difference between the two sets.
- This covers two starts, one run (262) and the coarse mesh. It does not cover the other JPL runs, the E5 cases, or the transition and Launder-Sharma models.
- A slug start needs about 12000 iterations here. At 8000 the flip and theta checks already passed while the heat flux was still up to 4 % off, so the energy balance is the check that matters.

Files: difference_262_<model>.csv (both starts at every wall face), wall_*, faces_* and summary_start_11000_12000.csv (test runs, same columns as A1), summary_start_7000_8000_FAILED.csv (first window, record only).
