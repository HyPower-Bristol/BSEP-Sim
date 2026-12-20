JPL nozzle (TR 32-415 geometry), hold-out runs 268, 290 and 298, SA and k-omega SST. Part A2, 17 December 2026, coarse mesh, Pr_t 0.85.
Blind: no measured heat flux or Bartz number was used here. Nothing is averaged between models or tuned to these runs.

STATUS: ALL SIX RUNS PASS THE AGREED CHECKS.

 Check                                                 268 SA    268 SST   290 SA    290 SST   298 SA    298 SST   
 Flip: worst wall face, change per iteration, %        0.0003    0.0002    0.0001    0.0001    0.0001    0.0001    (limit 2 % for 99 % of faces)
 Flip: turbulence variable, 99.9 % of cells, %         0.006     0.002     0.003     0.002     0.003     0.001     (limit 2 %)
 Theta at the station over printed                     1.082     1.053     1.064     1.059     1.061     1.056     (limit 0.90 to 1.10)
 Exit balance, complete sum, % of wall heat            +0.54     +0.71     +0.62     +0.60     +0.77     +0.60     (limit 3 %)
 Largest q change between averaging halves, %          0.14      0.12      0.03      0.01      0.07      0.03      (reported)
 Mass flow over ideal 1-D                              1.011     1.011     1.013     1.012     1.013     1.013     (reported)
 Mass flow over measured (from your run table)         1.027     1.027     1.054     1.053     1.046     1.045     (reported)

Further detail
 Shape factor at the station                           0.503     0.502     0.335     0.366     0.317     0.347     
   incompressible form                                 1.346     1.374     1.400     1.458     1.372     1.419     
 Exit balance, flow-carried heat only, last column, %  +0.04     +0.22     +0.15     +0.14     +0.33     +0.16     
 Axial diffusion at exit, heat, % of wall heat         +0.007    +0.007    -0.001    +0.002    +0.001    +0.004    
 Axial diffusion at exit, work, % of wall heat         -0.019    -0.014    -0.028    -0.018    -0.023    -0.015    
 Total wall heat, kW (approach pipe and nozzle)        82.12     79.01     54.73     51.41     91.83     87.25     
 Mass flow, kg/s                                       2.4032    2.4028    1.0335    1.0330    1.7244    1.7238    
 Largest first-cell y+                                 0.15      0.14      0.09      0.08      0.11      0.10      
 Approach pipe length, m                               0.8006    0.7343    0.5223    0.4438    0.6118    0.5288    

Wall heat flux, kW/m2
 Region or station                                     268 SA    268 SST   290 SA    290 SST   298 SA    298 SST   
 Convergent mean, -69 to -16 mm                        333.3     228.5     421.9     296.8     485.2     326.8     
 Throat mean, -16 to +9 mm                             384.2     269.9     524.3     357.4     499.1     317.7     
 Divergent mean, +9 to exit                            332.9     263.0     308.0     226.7     432.8     329.5     
 -57 mm                                                312.5     233.3     293.2     223.5     412.1     307.7     
 -40 mm                                                311.4     210.2     416.6     296.3     519.8     356.3     
 -22 mm                                                399.3     240.0     637.4     402.8     577.2     324.9     
 -7 mm                                                 350.0     234.2     554.5     378.1     475.3     287.2     
 throat                                                412.0     303.7     495.8     341.9     512.6     342.2     
 +8 mm                                                 415.3     312.0     430.6     297.5     501.7     347.6     
 +23 mm                                                357.1     279.2     334.5     239.9     466.4     349.0     
 +46 mm                                                305.9     247.2     286.1     222.5     428.2     343.4     

Settings, frozen before these runs: same mesh rules, schemes and damping as the final A1 runs. Damping 0.7 on the turbulence variables and on velocity and enthalpy from the first iteration,
 Courant number 0.2 to iteration 3000 and 0.1 to 8000, averages over 7000 to 8000. One difference from A1: there the velocity and enthalpy damping was only switched on at 6000.
Approach pipe length: set only so that a separate pipe run with the same model reaches the printed theta at the station. It was not adjusted after the nozzle run.

Starting field of each run
 Approach pipe: the developed flow from that run and model's own pipe calculation (268 SA from pipe 268 SA, and so on).
 Nozzle: the older converged 262 SA nozzle flow (nozzle_a2c4/262_SAb), scaled to each run's p0 and T0. The same starting nozzle flow was used for SA and SST.

Read before using
- The contour is the ideal 30 degree cone with arcs. The printed JPL areas are 1 to 6 % larger between about -75 and -10 mm (Mac session). By a 1-D estimate this makes the heat flux here
  about 1 to 4 % too high from -60 to -10 mm, for both models alike. It is a one-sided bias. Nothing has been corrected for it.
- Computed mass flow is 2.7 % (268), 5.3 to 5.4 % (290) and 4.5 to 4.6 % (298) above the measured value, and 1.1 to 1.3 % above the 1-D ideal in all six. A1 was 2.4 to 2.8 % above measured.
- The outlet has no ambient pressure, so these runs cannot show separation caused by the surroundings.
- Whether the answer depends on the starting field is being tested on run 262 only, and that test has not finished. Mesh dependence is not tested.

Files: wall_<run>_<model>.csv (your 81 stations: q_wall, T_w, p/p_t, y+, scatter, averages of both halves), faces_<run>_<model>.csv (every wall face: x, radius, p_wall in Pa, p_wall/p0, q_wall, T_w,
 y+, change per iteration, flip pass or fail), summary_A2.csv. p0 is 1,038,350 Pa (268), 518,486 Pa (290), 868,739 Pa (298); T0 is 824.4 K (268), 1105.0 K (290), 1115.0 K (298).
 x = 0 at the throat. Heat flux is positive into the wall.
