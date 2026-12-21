# thornock-brown1972 - Thornock and Brown, "An experimental study of compressible flow through convergent-conical nozzles, including a comparison with theoretical results", J. Basic Eng. (Trans. ASME) 94(4), Dec 1972, pp. 926-930

ASME Paper 71-WA/FE-3 (presented Nov 28-Dec 2, 1971, received June 23, 1971). Thornock: Boeing Co., Seattle; Brown: Virginia Polytechnic Institute. Held: `data/external/library/thornock-brown1972/thornock_brown1972_jbe.pdf`, 5 PDF pp. = printed pp. 926-930 (discussions and closure not retrieved). Publisher copyright, internal use only; prose summarised. Extraction 2026-12-11; values checked against 130-400 dpi page renders: yes. Data: `data/extracted/nozzle/thornock_brown1972_Fig1_choked_cd_figure_digitised.csv`. Feeds `cd_model_comparison_measured.csv` (rows TB15, TB25, TB40, TBref; none scored).

## Test articles (p927 col 1, Nomenclature p926)
Three convergent-conical nozzles of cone half-angle 15, 25, 40 deg: a convergent truncated cone preceded by a constant-diameter approach section; exit (throat) diameter 3.0 in. (throat radius 1.5 in.), approach diameter 5.79 in. There is no circular-arc throat: the cone ends at the exit plane. Hence no throat radius of curvature, no R = rc/rt, and the sonic line lies near the nozzle lip and downstream of the exit plane near the centreline (p928). Reference nozzle (p927 col 2): convergent, circular-arc wall of radius 5.449 in., exit and approach diameters the same as the cones, so rc/rt = 5.449/1.5 = 3.633 (derived, not printed), exit-plane wall angle zero.

## Gas and conditions
Unheated air, k = 1.4 (Nomenclature p926), exhausting to atmosphere; pressure ratios Pt/P_inf 1.4 to 7.0 (p927). Reynolds number: NOT STATED (an extractor estimate for 3.0-in. exit, 2-7 atm is of order 1e6; not from the paper). Stagnation conditions: 11-tube total-head rake and a chromel-alumel thermocouple in the approach section.

## How Cd was measured (p927)
Cd = actual mass flow / ideal one-dimensional mass flow of a nozzle of the same throat area and pressure ratio (p928 col 1). Mass flow with an orifice or an ASME long-radius flow nozzle in the supply pipe; thrust by a strain-gauge load cell; static pressure by strain-gauge transducers via indexing valves. Calibration: the metering system was checked with the reference nozzle, whose Cd is taken as 0.993 for pressure ratios above 2.0 from Smith and Matz (1962, J. Basic Eng. 84(4), Ref 5; not held). The measured value was 1.008 (above 1, so the flow measurement was mis-calibrated); all measured mass flows were multiplied by 0.993/1.008 (p927 col 2). The 0.993 is therefore an assumed calibration value cited from another paper, not a measurement of this paper. Splitter-plate effect (used for sonic-line and throat static-pressure traverses): at most 0.5 percent decrease in Cd, no measurable wall-pressure change (p927). No uncertainty of Cd is stated.

## Measured Cd (Fig 1, p927; CSV figure-digitised, +-0.001 in Cd)
Cd decreases with increasing cone angle and, for pressure ratios below the choked ratio, increases with pressure ratio; above the "choked pressure ratio" Cd is constant (p928). For conical nozzles the choked ratio exceeds the critical value (1.89 for air) and rises with angle: about 3.0 (15 deg), 3.95 (25 deg), 5.9 (40 deg), read from the dashed line in Fig 1. Digitised choked-region mean (n points, SD): 15 deg 0.968 (9, 0.0035); 25 deg 0.948 (5, 0.0027); 40 deg 0.922 (3, 0.0004). Paper's analysis (drawn plateau, theory): 0.974, 0.951, 0.924. Individual points and calibration in the CSV. Thrust coefficient (Fig 2) not extracted.

## Viscous / boundary-layer correction
None applied or discussed. The theory is inviscid and adiabatic, perfect gas, tangent-gas approximation, with an experimentally determined "match Mach number" chosen so the calculated and measured sonic lines agree at the choked pressure ratio (p928, Appendix p929-930). Cd from the theory is the sonic-line integral Cd = (2/R^2) integral over S of y (sin(theta) dx - cos(theta) dy) with R the throat (exit) radius (Appendix p930). The paper reports theory and data in reasonable agreement; there is no statement of a boundary-layer displacement correction.

## Hall reference (p927)
For the reference nozzle the measured sonic-line position agreed excellently with the sonic line predicted by Hall's (1962) theoretical solution (Ref 4); no Cd comparison with Hall is made. The conical nozzles are outside Hall's series (no wall curvature at the throat).

## Use for the nozzle Cd comparison
None of the cone data or the reference value scores Hall Eq 92 or KL Eqs 13-14: R undefined for the cones; the reference 0.993 is a cited calibration value, not a measurement, of a nozzle whose equivalence to the Smith-Matz nozzle is not stated. Hall/KL13/KL14 at R = 3.633, gamma 1.4: 0.99830 / 0.99846 / 0.99859 (all within 0.0003 of each other; 0.993 is 0.0053-0.0056 lower, the expected sign for a boundary-layer displacement). Rows TB15/TB25/TB40/TBref are listed with scores_inviscid_forms = 0.

## Validity / limits
Air only, 3.0-in. exit diameter, one approach ratio (5.79/3.0); the authors name wider angle, pressure-ratio and approach-diameter ranges as future work (p929).

## Transcription doubts
- Fig 1 digitised by eye on a clean 400 dpi render; overlapping circles at 15 deg, Pt/P = 3.5 (three points) and 4.0 (two points).
- Choked ratios (3.0, 3.95, 5.9) read from the dashed curve crossings, not printed.
- Whether the plotted Cd is the calibrated (0.993/1.008) mass flow: the text says the factor was used in the remainder of the tests (p927), so yes.
- Reynolds number and its effect: not stated.
