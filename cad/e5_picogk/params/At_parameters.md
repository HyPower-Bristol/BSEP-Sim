| Parameter | Value | Unit | Source | Note |
|---|---|---|---|---|
| channel count | 9 | - | BSEP | config cooling[0].n_channels |
| helix angle from axis | 65.0 | deg | BSEP | channels.csv; constant |
| channel normal width | 1.5 | mm | BSEP | channels.csv |
| channel height range | 1.50-3.00 | mm | BSEP | channels.csv |
| hot-wall (liner) thickness | 0.8 | mm | BSEP | channels.csv |
| closeout thickness | 1.0 | mm | BSEP | config structures.closeout_thickness; E4 STL 0.98 mm |
| corner fillet on channels | 0.2 | mm | ASSUMPTION | 3-D Abaqus sector result replaces it when it reports |
| contour, length, throat/chamber/exit diameters | 307.42; 16.43/36.73/49.47 | mm | BSEP | contour.csv |
| ring cross-section (swept) | 46.2 mm2 head, 46.0 mm2 nozzle end, height 15.6 / 15.2 mm | mm | DERIVED | area >= 1.12 x max(n w_n h_max, 6.4^2) = 45.9 mm2 (manifold-distribution.md asks 1.05; the extra covers the rounded apex and the blends); triangular section, flank and roof 50 deg from horizontal (self-supporting), rounded; wall 1.2 mm (76 bar basis is below the printable minimum) |
| channel entry into the ring | each helical channel continues into the ring along its own helix, blended (smooth-min 1.0 mm), no step | - | ASSUMPTION | answers the manifold-uniformity brief; CFD cross-check pending |
| ring land at the nozzle end / inlet-ring inner wall | z0 = 1.5 mm; liner held at the 0.8 mm nominal over both rings (the channel-ring blend is clamped at the channel floor) | mm | ASSUMPTION | the liner under the nozzle ring is the same 0.8 mm cylinder as along the channels; the 1 mm shell outside the ring supports it |
| inlet port | tube diameter 7.6 mm, tangential at 20 deg, rising 50 deg from horizontal, entering the ring along its tangent | mm | DERIVED | tube area = ring area (manifold study: one port each); self-supporting |
| outlet port | tube diameter 7.6 mm from the head ring along its tangent, rising to the flange face at r 26.17 mm, angle 0 deg | mm | DERIVED | internal transfer: ends at the flange face with an O-ring groove; the base plate carries a vertical feed and a radial gallery to the IPA plenum (E4 used ~28 x 2 mm pickups) |
| inlet fitting | 1/2 BSPP, tap 19.0 x 16, bore 12.0, boss R 11.5, tap edge >= 3 mm outside the exit-cone wall | mm | E4 CH s1, s3 | boss blended to the tube (smooth-min 3 mm); AEL J1 plumbing reuse is an ASSUMPTION |
| flange | circular disc R 39.5 mm, 8 mm thick, 45 deg underside gusset running to the rim (no flat land: a flat underside would be a horizontal bridge), chamfered rim, blended to the wall | mm | E4 STL y 0..8 | 6 stud holes M5 tapped blind (E4 tapped M5) with 6.5 mm clearance holes in the plates |
| flange bolt count, phase / PCD radius | 6, 30 deg / 31.0 | - | ASSUMPTION | E4 has 12 on PCD 158 for a 119.6 mm bore |
| machining stock | 0.3 mm on the flange face and the plug bore | mm | ASSUMPTION | E4 notes face seal as printed, bore H7: bore printed undersize and reamed |
| bore over the flange | chamber radius + 0.1 (printed 0.3 undersize) | mm | E4 CH s1 | piston-seal turn-to-size, 119.6 +0.1/-0 |
| sealing | O-ring groove (2.4 x 1.4) round the transfer port on the flange, round the IPA plenum on base-plate top, round the LOx pocket on mid-plate top, round each passage | mm | E4 INJ s5-s7 | local grooves; no groove crosses a transfer; PTFE for LOx. E4 five grooves on the plates |
| depowdering base thickness | 10.0 | mm | E4 CH s1-3 | drawing; STL shows 12.5. Sacrificial, wire-EDM cut at the exit plane; the machined-state render clips it |
| base holes | 6 x 5.5 | mm | E4 STL [8] | powder escape only through the base holes and the ring ports; the cut at z = 0 opens the channel ends |
| elements | 4 | - | BSEP | config injector.n_elements |
| element pitch-circle radius | 6.757 | mm | E4 INJ s14 x R_c | 0.368 x chamber radius (E4 22/59.8) |
| element angular phase | 0.0 | deg | ASSUMPTION |  |
| LOx nozzle R_n / inlets r_in x n / R_in | 2.088 / 0.791 x 2 / 2.088 | mm | BSEP | e5_injector_resize.csv |
| LOx vortex chamber R_vc, l_in, l_n | 2.879, 1.729, 9.121 | mm | BSEP | swirl.size rules, scaled as the resize |
| IPA nozzle R_n / inlets r_in x n / R_in | 3.123 / 0.598 x 3 / 3.123 | mm | BSEP | e5_injector_resize.csv |
| IPA vortex chamber R_vc, l_in, l_n | 3.721, 2.023, 7.048 | mm | BSEP | swirl.size rules, scaled as the resize |
| LOx post wall | 0.5 | mm | BSEP | config injector.t_post |
| vortex-chamber axial length | 4 r_in | mm | ASSUMPTION | BSEP leaves it undefined (lbar_s unused) |
| swirl inlet tilt | 0.0 | deg | BSEP | BSEP sizes tilt 0; E4 drilled 30 deg (machined) |
| plenum radius (IPA and LOx) | 12.978 | mm | ASSUMPTION |  |
| injector plug depth / plate flange thickness / top plate | 8.0 / 8 / 8 | mm | E4 flange_t; ASSUMPTION | E5 keeps the E4 three-plate stack: base, mid with LOx posts, top |
| injector bolting | the 6 flange bolts clamp chamber flange, base, mid and top plates | - | ASSUMPTION | E4 also uses 11 x M5 mid-plate holes |
| LOx inlet | 1/2 BSPP, hex boss, bore 12 | mm | ASSUMPTION | E4 3/4 BSPP is sized for 1.325 kg/s; E5 LOx is 0.47 kg/s |
| igniter port | 1/4 BSPP tap 11.4 x 11 on the top plate, passage 3.0 mm vertical at r 27.5, 180 deg, then ~46 deg in the chamber flange to the gas path at z = L - 0.7 | mm | E4 INJ s8 sizes; routing ASSUMPTION | E4 is 45 deg in the base plate; passage bore reduced from E4 4.5 so it fits the stack; full-diameter through plug and flange |
| chamber PT ports | 1.6 mm passages at r 27.5, 120 and 240 deg, then ~46 deg to the gas path | mm | E4 INJ s4; positions ASSUMPTION | tap 8.8 x 10 (1/8 BSPP) on the top plate |
| throat TC bosses | TC1 x -0.3 mm, 103.1 deg; TC2 x -10 mm, 227.8 deg; TC3 x +10 mm, 331.7 deg | - | throat-instrumentation.md | dry back-face TC in a rib: positions -0.3 / -10 (upstream) / +10 mm (downstream) from the throat, tip depth 0.80 mm; conical blended boss R 7 on the closeout, 1/8 BSPP tap 8.8 x 4.5; pilot 0.8 mm. E4 used 1.5 mm but the E5 rib is 1.16 mm at the throat, so a printed pilot cannot exceed about 0.8 mm: finish by EDM or use wet TCs |
| wall between neighbouring IPA vortex chambers | 2.11 | mm | DERIVED | pitch circle 0.368 R_c (E4 ratio); the E5 swirler IPA island wall is 0.8 mm |
