---
stage: vehicle
facts:
  Gives: The airframe of an OpenRocket or RASAero file as a flight design
  features: [F06]
  Known error: "Against OpenRocket: top speed within 1.7 %, apogee within 3.9 %"
  Not covered: UNVALIDATED on files saved by RASAero itself. Motors in the file are not taken
  Used in: "[Vehicle stage](../guide/vehicle.md), `bsep vehicle`"
  Code: "`bsep_sim/flight/vehicle_import.py`, tests in `tests/test_vehicle_import.py`"
---
# Vehicle files from OpenRocket and RASAero

A vehicle file gives the airframe, and where it holds them the dry masses and the parachutes. The engine, its tanks, the launch and the limits come from the flight config it is put into. The motors in the file are not taken. Anything that has no counterpart here is left out and named in the notes.

## What is read

| | OpenRocket `.ork` | RASAero II `.CDX1` |
|---|---|---|
| nose, tubes, transitions | yes. Curved transitions are taken as cones | yes |
| fins | trapezoidal. Free-form and elliptical fins become the trapezoid of equal span, area and centroid | yes |
| surface roughness | from the finish names, averaged over the body area | from the finish name |
| dry mass, centre of gravity, inertia | from the material and shape of every part, with the overrides in the file | not in the file. The launch mass with motor is shown in the notes |
| parachutes and streamers | diameter, drag coefficient, event, altitude and delay of the default configuration | diameter, drag coefficient, event and altitude |
| lower stages | body, fins, mass, separation delay | body, fins, separation delay |
| launch site | no | altitude, rail length and angle |

Left out: motors, pods, parallel stages, tube fins, fin cant, fin sets of fewer than three fins, launch lug and rail button drag, drag overrides, RASAero fin cans and nose tip radius.

Dry lumps of the base config named `engine` or `tanks` are kept beside the imported airframe, because the file knows nothing of them. Lower stages are taken when the base config has a `boosters` entry for each one, which gives its engine and propellant. Otherwise only the top stage is used.

The tanks and the engine and tank dry masses keep the stations of the base config, and its parachutes are kept when the file has none. The notes say when this happens.

A file is refused when it has a document type or entities, unpacks to more than 20 MB, has more than 300 000 elements or nests them more than 200 deep, or when the nose has no length or aft radius.

A sudden change of body radius becomes a cone 1 mm long, because the aerodynamic model needs a continuous body.

## Where the formats come from

- OpenRocket: the published core library, version 24.12 (Maven Central, `info.openrocket:core:24.12`, sources). Element names, axial position methods (`position/AxialMethod`), finish roughness (`ExternalComponent.Finish`), nose shapes (`Transition.Shape`), fin volume by section (`FinSet.CrossSection`), and the drag coefficients it uses for `auto` (0.8 for a parachute, 0.6 for a streamer).
- RASAero: there is no published format description. The tag names, the units (inches, pounds, feet, miles per hour, degrees) and the meaning of the fin location (leading edge ahead of the aft end of its tube) are those of the RASAero reader in OpenRocket. No file saved by RASAero itself was available, so the reader is checked on a file written by hand. **UNVALIDATED** on real files.

<a id="against-openrocket"></a>

## Against OpenRocket

An `.ork` file saved with its simulations holds OpenRocket's own thrust, mass, centre of pressure and altitude against time. For eight of the example rockets that come with OpenRocket, the airframe was imported, given the same thrust and motor mass, and flown here from the same rod in calm air. OpenRocket's runs have a 2 m/s wind.

| Quantity | Flights | Mean difference | Largest |
|---|---|---|---|
| dry mass | 32 | none at its printed 1 g | 0.8 g |
| centre of pressure at top speed | 26 | +0.4 % | 2.0 % |
| top speed | 26 | +0.3 % | 1.7 % |
| apogee | 15 | +0.5 % | 3.9 % |
| landing speed | 26 | -0.3 % | 0.8 % |

The apogee row counts only flights whose parachute opened at or after apogee. One of them is a two-stage rocket, 673.7 m here against 675.0 m, with its two parachutes.

The eighth rocket is not in the lower four rows. Its body steps from 28.3 to 25.0 mm radius and back. Taken as short cones, the steps add a drag coefficient of 0.13 to 0.26 here and about 0.02 in OpenRocket, and the apogee comes out 2 to 18 percent lower. The size of the drag of such a step was not checked against a measurement, so treat a vehicle with steps with care.

The comparison is made by `tools/validate_vehicle_import.py`, with its results in `data/validation/flight_openrocket_cross_code.csv`.

Both codes use the drag method of [@niskanen2013openrocket]. The comparison checks the import, the masses, the equations of motion, staging and descent. It does not test the drag method against real flights.

## References

<!-- references -->
