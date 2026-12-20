# E5 PicoGK option A: audit vs Engine 4 CAD

!!! note "Status, 2026-12-17"
    This audit is of PicoGK option A, an earlier layout. Its verdict stands for that file; the final design with split channels has no CAD yet (GitHub issue tracker, item F).

Read-only audit. Scratch scripts and data in the same folder.

## Verdict
Contour and channel geometry are precise (better than E4). Everything around the chamber is not E4 level: the injector/chamber interface is not sealable or assemblable, the inlet tap breaches the nozzle wall, meshes are not watertight, and the overhang situation is far outside E4 print experience. Do not print this.

## CRITICAL

C1. Inlet 1/2 BSPP tap breaches the nozzle wall.
- Tap bore R9.5, 16 deep, on a tangent boss at r~29, reaches ~19.8 mm from the axis. Wall there is the exit cone (r_hot 21.7 at z=14).
- Section z=14 (s_z14.png, s_z14z.png): C-shaped broken wall. Rays from axis find no wall at 41-48 deg for z 11-18; through-gap 6.3 deg (~2.3 mm) at z=14. Span z 10.5-18.5.
- Outer-ring area drops 2630 -> 714-874 mm2 over z 10.5-18. Hot gas path vents to ambient and the coolant channels open to atmosphere. The render E5_A_manifold_inlet.png shows the channel guts through the open tap.
- Fix: move boss axis radially out so tap edge >= r_outer + 3 mm at boss z, raise above the cone, or go axial/radial with standoff.

C2. Injector seal geometry non-functional.
- Chamber face-seal groove (r=21.97, 2.4 wide, 1.4 deep) crosses the 10 mm transfer slot (open to flange top), so the O-ring bridges an open slot.
- Slot opens into the piston bore over the plug O-ring groove (w 3..5.4): piston O-ring interrupted.
- Base plate at the slot: plug neck. Section w 7.75-8.0 shows the base plate void spanning x=12.9..13 (IPA plenum edge) opening to the slot region.
- No face-seal grooves on any plate interface (base/mid/top). E4 has piston, outer chamber-base (D132.63), bot-mid fuel manifold (D94.53), mid-plate (Ra<=0.4/0.8 um) and swirl-element seals, PTFE for LOx.
- Fix: O-ring grooves on every wetted interface, seal-face stock, slot relocated away from grooves (use discrete pickup holes like E4's ~28 x D2).

C3. Igniter and PT passages blocked.
- D4.5 igniter passage at r=19 straddles plug edge (r=18.37) and flange bore. Below w=8 only a segment inside the plug remains: ~5.1 mm2 (equiv D2.6) vs 15.9 nominal. Rays at r=19.0 show chamber flange solid up to the face at w=8.0, so there is no matching hole in the chamber flange: the passage is dead-ended.
- Chamber PT/face-TC D2 passages at r=19: ~0.37 mm slivers (~0.38 mm2).
- Voxel connectivity: filling igniter and PT passages isolates them from every other void; with the passages as built they only reach the main void through the sliver along the plug OD.
- Fix: move passages to r where both plug and flange have full-diameter holes, or put them through the base plate only with a chamber-side flange hole.

C4. Overhangs and flat roofs.
- Ring headers: 6.4 mm flat roofs, 360 deg. Down-facing <10 deg non-channel area 4,398 mm2 (z -11..-0.5 1397; -0.5..1.5 1161; 1.5..8 889; 300..316 817).
- Channel roofs ~25 deg from horizontal: ~15,300 mm2 in the 20-30 deg bins (~30% of channel surface 51.2k mm2).
- Down-facing <45 deg: 23,139 mm2 (14.4%); <30 deg: 20,404 mm2 (12.7%). Channel 16,491, non-channel 6,648.
- E4 channel roofs print at ~56 deg. 6.4 mm flat bridges are unprintable and internal supports are unremovable.
- Fix: 45 deg diamond/teardrop ring section; steeper helix or shaped channel roofs; tap bores teardrop.

C5. Meshes not watertight.
- Chamber: 5,082 non-manifold edges concentrated at z~0 (base/chamber interface), mean 1.17 mm, max 11.6 mm. 9 shells: main 1,799,934 faces plus 8 floating fragments (32/12/4/4/4/4/4/2 faces); all fragments sub-0.06 mm, volume ~0 (voxel debris near z 4.5-13 at r~25-28 and one 2.6 mm sliver at z~53, TC1 pilot region). Harmless but flags the same pilot-region marginality.
- Base plate 212 boundary edges; mid 334; top 367 boundary + 884 non-manifold.
- Cause: plate Bounds e = WaistR+LobeR+2 = 37.57 < lobe tip 38.57; +/-y lobes clipped 0.6-1 mm (plate bbox y +/-37.95 vs chamber +/-38.57), left open.
- checks.json watertight=false for every body (generator already knows).
- Fix: bounds >= pcd+lobeR+margin; repair/union pass; fail the build on non-watertight.

## MAJOR

M1. No mounting interface. E5 flange: 6 x D6.5 on PCD 62.13, OD ~77. E4: 12 x D6.5 on PCD 158, OD 173. The E4 STL does contain the AEL stand plate (10 mm, y 20.5..30.5, 407 x 418, central bore ~D175, 6 x D6.2 on r=79) plus L-bracket and two 280 mm rods, so docs/e5/picogk-build.md saying the AEL interface is not in the E4 files is wrong. E5 does not bolt to anything.
M2. Flange gusset: 45 deg cone under the flange cuts the bolt holes; walls to outside shrink 3.75 (L-0.5) -> 2.25 (L-2) -> 1.22 (L-4), holes gone by L-6 (breakout as the cone shrinks past the lobe). No nut/bolt-head seat or spot-face; no thread concept.
M3. TC positions x=0,-5,+5 mm (z 52.8/57.8/47.8, ang 108.3/206.3/326.2) vs docs/e5/throat-instrumentation.md: -0.3 mm, ~10 mm upstream, ~10 mm downstream, 0.80 mm tip depth. Throat-plane section shows ~14 mm wide boss blocks reaching r~24 vs closeout outer 11.5. TC1 section (tc_TC1.png): D8.8 tap bottoms at u=12.0 flat; 0.4 mm pilot slit ends ~0.1 mm short of the liner back face (floor r 9.014); sub-voxel (2.7 vox at 0.15 mm), not LPBF printable (EDM needed). E4 used 1.5 mm pilots leaving 0.96-1.0 mm. Tap roofs flat (no teardrop). Closeout min 0.19 mm near TC3/z~45; channel count drops to 8 at z=19 and z=49 (inlet and TC interference).
M3b. Pilot sits on rib centre, 1.16 mm rib, tight.
M4. IPA annulus gap 0.535 mm (R_n 3.123 vs post OD 2.588) with 0.05 mm radial clearance at the island roof: eccentricity sensitive. LOx post wall 0.5 mm x ~11 mm tall in 316L is aggressive (E4 ~1.15 mm). LOx nozzle straight length 11.24 vs BSEP rule 9.12. Swirl inlet tilt 0 vs E4 30 deg.
M5. Missing vs E4: fuel manifold PT/TC ports, Ox PT/TC ports on top plate, 45 deg ports with copper-washer spot faces (D15.5/D19.5), many-pickup fuel transfer, 3/4 BSPP hex LOx boss (E5 round R11.5, 1/2 BSPP), embossed labels, TC IDs, wire-EDM witness, thread modelling beyond bores, M5 holes, any tolerance/finish/GD&T (E4: ISO 2768 fH, H7/h7, flatness 0.05, perp 0.025, Ra 0.4/0.8/3.2).
M6. Depowder base: E5 6 x D5.5 at r~31, ring r 26.7-35.1; holes lead nowhere internal; powder removal relies on inlet bore and outlet slot. E4 ring r 54.9-67, 12.5 thick.
M7. Machining allowance: bore Rb = rh+0.1 nominal, no stock on seal faces or bores (E4: "leave as printed, hand sanded" on face seal, bore D119.6 +0.10/-0).
M8. Inlet boss: flat tangent block (E4's is blended).
M9. Thin features: ring inner liner at the exit is a free-standing 0.8 mm cylinder (r~24.4) over a 6.4 mm cavity (E5_A_manifold_section_exit.png); closeout/liner local thickness not measured with ray-thickness (job killed by timeout).

## MINOR
- Doc/config drift: runs/e5_picogk_A/config.yaml passes: 2 vs A.json passes 1; picogk-build.md "199.65 mm long" (section 1) vs 307.42 mm (option A table); A.json mtime 22:32 newer than the A STLs (21:58-22:01) so STLs may predate the params.
- ael-sequence.md says jacket holds 17 mL (channels only). Measured channels-only 24.9 mL (z 9..298, 9 channels); channels plus both rings 42.3 mL. Doc is low by ~32% for channels.
- docs claim "nearly but not fully watertight": it is not watertight.
- E5 delivered tessellation 1.8M faces per body (0.12 mm mean edge) vs E4 ~3 mm edges; fine, but file sizes are large. Decimation changed volume -0.0014%.
- E4 liner has local thickness <0.5 mm on 6% of surface and 0.29 mm at 1 percentile (thin skin, STL aliasing/isogrid); E5 liner min 0.793 mm. E5 better.
- Printed mass 1.558 kg (190.3 cm3).

## Good (one line each)
- Contour fidelity: area-equivalent bore radius vs contour.csv max 3.3 um, RMS 1.2 um (575 slices, z 7.5-300); throat D 16.429 vs 16.428; ripple -5.9..+7.3 um.
- Channels: 9 everywhere except z=19, 49; height mean +0.0045 mm; helix 64.94 deg vs 65; liner min 0.7934 (mean 0.8003); closeout 0.999 min away from features.
- Void network connected, no trapped powder pockets (only sub-0.03 mm3 voxel specks).
- Injector orifice dims match e5_injector_resize.csv: LOx nozzle R 2.087, post OD R 2.587, IPA nozzle R 3.122.
- Plate volumes vs voxel agree within 1.4%; no inter-plate overlap.

## Feature parity E4 vs E5

| Feature | E4 | E5 | Status |
|---|---|---|---|
| Contour accuracy | coarse STL, sag 0.06 mm | 3.3 um max | better |
| Liner | 0.70-0.93 (design 0.8), thin spots | min 0.793 | better |
| Channels | 48, 2 mm, 34 deg | 9, 1.5-3.0 mm, 65 deg | different, spec ok |
| Channel roof angle | ~56 deg | ~25 deg | worse (critical) |
| Closeout | ~1.0 | 1.0 (0.19 near TC3) | worse locally |
| Manifold | isogrid shell | box rings, flat roofs | worse |
| Inlet | blended boss, 1/2 BSPP | tangent block, breaches wall | worse (critical) |
| Mount flange | D173, 12 x D6.5 PCD158 to AEL plate | 6 x D6.5 PCD62, no AEL mate | missing |
| Injector seals | PTFE/VMQ, 5 grooves | none | missing (critical) |
| Igniter/PT ports | 1/4 and 1/8 BSPP, 45 deg, spot-faced | blocked slivers | worse (critical) |
| LOx inlet | 3/4 BSPP hex | 1/2 round | worse |
| TCs | wet and dry, 1.5 mm pilots, positions in drawings | 3 dry, 0.4 mm pilot, wrong positions | worse |
| Depowder base | wire-EDM, 12.5 thick | 6 holes, nowhere to go | worse |
| Tolerances/finish | full GD&T | none | missing |
| Mesh | watertight liner | not watertight | worse |
| Injector stack height | 98.5 | 37.7 | smaller |

## Precision
See "Good" above plus: throat area -2.7%, chamber -1.4%, nozzle -2.0% (checks.json); normal-area ratio 0.987 mean (0.9956 vs fillet-corrected, 1.3% deficit at throat).

## Could not check
- Self-intersections at 1.8M faces (no efficient check).
- Local wall thickness by ray casting (killed, too slow).
- E4 as-built vs CAD (drawings say subject to measurement report).
- The AEL interface limits were not read; no structural FEA.
- Vortex chamber and tangential inlet radii vs CSV (only inlet cross-sections measured).
- Full IPA/LOx separation in the stack: probing with caps showed one connected void containing LOx and IPA volumes (no seals), so isolation was not testable meaningfully.
- Rib normal width at throat vs 1.16 mm.
- Renders overhang, manifold_section_head, throat_section not viewed.


**Resolution note, 13 Dec 2026:** the jacket-volume finding (17 mL in `ael-sequence.md` against 24.9 mL channels-only / 42.3 mL with the old rings) is resolved: `ael-sequence.md` now uses the coolant body measured on the final generator, 46.1 mL for A-t and 45.9 mL for A. The finding above is left as written.
