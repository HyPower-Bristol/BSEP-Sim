| Parameter | Value | Unit | Source | Note |
|---|---|---|---|---|
| channel count | 18 | - | BSEP | config cooling[0].n_channels |
| helix angle from axis | 29.999999999999996 | deg | BSEP | channels.csv; constant |
| channel normal width | 1.5 | mm | BSEP | channels.csv |
| channel height range | 1.50-3.00 | mm | BSEP | channels.csv |
| hot-wall (liner) thickness | 0.8 | mm | BSEP | channels.csv |
| closeout thickness | 1.0 | mm | BSEP | config structures.closeout_thickness; E4 STL 0.98 mm |
| corner fillet on channels | 0.2 | mm | ASSUMPTION | 3-D Abaqus sector result replaces it when it reports |
| contour, length, throat/chamber/exit diameters | 264.48; 16.43/40.81/49.47 | mm | BSEP | contour.csv |
| ring header side (square) | 7.93 | mm | DERIVED | sqrt(n x w_n x h_max) = 9.000 rounded up; manifold-distribution.md |
| ring land at the nozzle end | 1.0 | mm | ASSUMPTION | solid below the inlet ring |
| inlet / outlet port angle | 20 / 0 | deg | ASSUMPTION | inlet 20 deg as the manifold CFD blind case; outlet opposite the igniter |
| outlet transfer port bore | 7.22 | mm | DERIVED | area = ring section (manifold study: one port each); E4 used ~28 x 2 mm pickups |
| inlet boss thread / bore | 1/2 BSPP, tap 19.0 x 16, bore 12.0 | mm | E4 CH s1, s3 | AEL J1 plumbing reuse is an ASSUMPTION |
| inlet boss radius, axis height | 11.5, z = 11.0 | mm | ASSUMPTION | boss clear of the depowdering base; standpipe 5 mm radius to the ring |
| flange thickness | 8.0 | mm | E4 STL y 0..8 |  |
| flange lobe radius, bolt hole | 7.5, 6.5 | mm | E4 INJ s5 | convex R 7.5, hole 6.5 |
| flange bolt count, phase | 6, 30 deg | - | ASSUMPTION | E4 has 12 on PCD 158 for a 119.6 mm bore |
| flange waist radius / bolt PCD radius | 36.0 / 39.0 | mm | ASSUMPTION | waist = ring outer + 1.5; PCD = waist + 3.0 |
| bore over the flange | chamber radius + 0.1 | mm | E4 CH s1 | piston-seal turn-to-size, 119.6 +0.1/-0 |
| depowdering base thickness | 10.0 | mm | E4 CH s1-3 | drawing; STL shows 12.5. Sacrificial, wire-EDM cut at the exit plane; the machined-state render clips it |
| base holes | 6 x 5.5 | mm | E4 STL [8] | powder escape only through the base holes and the ring ports; the cut at z = 0 opens the channel ends |
| elements | 4 | - | BSEP | config injector.n_elements |
| element pitch-circle radius | 7.506 | mm | E4 INJ s14 x R_c | 0.368 x chamber radius (E4 22/59.8) |
| element angular phase | 0.0 | deg | ASSUMPTION |  |
| LOx nozzle R_n / inlets r_in x n / R_in | 2.088 / 0.791 x 2 / 2.088 | mm | BSEP | e5_injector_resize.csv |
| LOx vortex chamber R_vc, l_in, l_n | 2.879, 1.729, 9.121 | mm | BSEP | swirl.size rules, scaled as the resize |
| IPA nozzle R_n / inlets r_in x n / R_in | 3.123 / 0.598 x 3 / 3.123 | mm | BSEP | e5_injector_resize.csv |
| IPA vortex chamber R_vc, l_in, l_n | 3.721, 2.023, 7.048 | mm | BSEP | swirl.size rules, scaled as the resize |
| LOx post wall | 0.5 | mm | BSEP | config injector.t_post |
| vortex-chamber axial length | 4 r_in | mm | ASSUMPTION | BSEP leaves it undefined (lbar_s unused) |
| swirl inlet tilt | 0.0 | deg | BSEP | BSEP sizes tilt 0; E4 drilled 30 deg (machined) |
| plenum radius (IPA and LOx) | 13.727 | mm | ASSUMPTION |  |
| injector plug depth / plate flange thickness / top plate | 8.0 / 8 / 8 | mm | E4 flange_t; ASSUMPTION | E5 keeps the E4 three-plate stack: base, mid with LOx posts, top |
| injector bolting | the 6 flange bolts clamp chamber flange, base, mid and top plates | - | ASSUMPTION | E4 also uses 11 x M5 mid-plate holes |
| LOx inlet | 1/2 BSPP, hex boss, bore 12 | mm | ASSUMPTION | E4 3/4 BSPP is sized for 1.325 kg/s; E5 LOx is 0.47 kg/s |
| igniter port | 1/4 BSPP tap 11.4 x 11, passage 4.5, axial from the top plate at r 19, 180 deg | mm | E4 INJ s8 sizes; axial routing ASSUMPTION | E4 is 45 deg in the base plate; E5 stack needs a clear path past the chamber flange |
| throat TC bosses | TC1 x -0.3 mm, 106.6 deg; TC2 x -10 mm, 215.5 deg; TC3 x +10 mm, 335.8 deg | - | throat-instrumentation.md | dry back-face TC in a rib: positions -0.3 / -10 (upstream) / +10 mm (downstream) from the throat, tip depth 0.80 mm; conical blended boss R 7 on the closeout, 1/8 BSPP tap 8.8 x 4.5; pilot 0.8 mm. E4 used 1.5 mm but the E5 rib is 1.16 mm at the throat, so a printed pilot cannot exceed about 0.8 mm: finish by EDM or use wet TCs |
| wall between neighbouring IPA vortex chambers | 3.17 | mm | DERIVED | pitch circle 0.368 R_c (E4 ratio); the E5 swirler IPA island wall is 0.8 mm |
| coolant legs | 2 | - | BSEP | interleaved legs, channel k in leg k mod legs; leg 0 flows nozzle -> injector, alternating |
| ring headers (outer rings on the closeout, round pickups into the channel ends) | outlet nozzle end legs [1] depth 5.42 x height 14.92 mm, area 45.88 mm2, z 1.0-15.9; inlet nozzle end legs [0] depth 5.42 x height 14.92 mm, area 45.88 mm2, z 17.4-32.3; turn head end legs [0, 1] depth 7.93 x height 20.89 mm, area 90.72 mm2, z 242.6-263.5 | mm | ASSUMPTION | no E4 precedent for turnaround manifolds; trapezoid cavity, 50 deg floor and roof (self-supporting), shell 1.0 mm limit + design margin, area >= 1.12 x max(n_served x w_n x h_max, 6.4^2); pickup diameter = channel normal width |
| fuel return to the injector | external line from the nozzle-end outlet boss (1/2 BSPP) to a 1/4 BSPP boss on the chamber flange rim | - | ASSUMPTION | not modelled; its pressure drop is outside the BSEP jacket drop |
| 1/8 BSPP ports modelled | chamber PT, face TC: 60/300 deg, r 19, passage 2 mm, tap 8.8 x 10 | mm | E4 INJ s4; positions ASSUMPTION | fuel-manifold PT/TC (E4 has both) not modelled |
