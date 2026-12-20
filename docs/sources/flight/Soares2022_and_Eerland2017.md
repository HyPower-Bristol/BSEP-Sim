# Soares et al. 2022 (RocketPy, SciPy) and Eerland, Box, Sobester 2017 (Cambridge Rocketry Simulator)

Both are short software papers; they contain architecture and workflow, no derivation of the equations of motion. Checked against page images: no, text layer only (born-digital PDFs); no numeric tables were extracted from either.

## Soares et al., Proc. 21st Python in Science Conf. (SciPy 2022), doi:10.25080/majora-212e5952-020
`data/literature/flight/Soares2022_RocketPy_SciPy.pdf`, 9 pages, CC Attribution licence stated on p. 1. Extracted facts (PDF text layer):
- Integration uses SciPy's LSODA (switches Adams/BDF), because an unstable or fast-varying rocket may make the system stiff; flight divided into phases (rail, 6-DOF powered/coast, parachute) each with its own derivative function; events (parachute trigger, rail departure, apogee) create new phases; "overshootable time nodes" let the integrator skip trigger-check nodes when no event fires.
- Inputs: thrust curve, propulsive mass, inertia, nozzle geometry (pp. 5-6 of the paper); Monte Carlo: input parameters as (mean, std) tuples drawn from normal distributions via a generator, dispersion ellipses at 1, 2, 3 sigma for apogee and landing point (Fig. 5), apogee distribution (Fig. 6), sample size and numbers not extracted.
- States that validation against true apogee and maximum velocity is "very hard to obtain or simply not available", so unit tests, dimensional checks using the `numericalunits` library and acceptance tests are used instead. **This confirms RocketPy publishes no blind apogee-accuracy dataset in this paper; the survey's accuracy percentages (0.45 percent, 1 percent, 8.08 percent) come from other documents and remain secondary.**
- The equations are referred to the 2021 JAE paper [CSA+21]; see RocketPy-EoM-v0.md for the documentation derivation.

## Eerland, Box, Sobester, J. Open Research Software 5(1), 2017, doi:10.5334/jors.137
`data/literature/flight/Eerland2017_JORS_CRS.pdf`, 6 pages, CC BY 4.0 per the journal. Three components (C++ 6-DOF core with RKF45 integrator, Monte Carlo wrapper, visualisation); Monte Carlo propagates uncertainty in rocket dynamics and atmosphere to landing-position confidence bounds (Fig. 4 shows 25 Monte Carlo landings); physics model cites Box, Bishop and Hunt (JAE 2011), whose PDF could not be downloaded (see MISSING.md). No equations or flight data in this paper. Notes that RockSim Pro shows landing confidence bounds but is available only to US citizens.
