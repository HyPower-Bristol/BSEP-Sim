# Data features against independent answers

Five features of the data area were compared with an answer that their own code does not give. All five failed the first comparison. The table keeps those results beside the ones after the fix.

Demo engine results in the text of this page are for its [design before alpha 2](../index.md#the-demo-engine-before-alpha-2), at a mixture ratio of 1.2.

Tests: `tests/test_data_checks.py`. All records are made up, except the densities of 2-propanol and the four published fires of the Bristol engine E4.

| Feature | Independent answer | First result | After the fix |
|---|---|---|---|
| R01 open a stand file, list channels, units, sample rates | what was written to the file, the raw bytes on disk, a second reader | **failed:** no sample rates were given | agrees |
| R05 compare a fire with the prediction | CEA run with a fuel card typed into the test, and the made-up fire's own numbers | **failed:** thrust 2760 N for a fire of 2880 N, the zero of the load cell (−120 N) was left in | 2880 N, chamber pressure within 0.3 % |
| R06 heat-load factor from the coolant rise | a separate march with three resistances per station | **failed:** a rise of 200 K was called matched at 190 K, a rise of 11.1 K at 11.8 K | factors of 0.3, 0.6 and 1.3 come back as 0.308, 0.618 and 1.261 |
| R07 CdA from a fire or a cold flow | the area the fire was made with, measured density of 2-propanol | **failed:** fuel CdA 19.10 mm² for 18.00 mm², the density was taken at the predicted fuel temperature | 18.0 mm² within 0.5 % |
| R13 reduce a whole campaign | known fires, and plain means of the raw channels | **failed:** one file that cannot be read stopped the run and nothing was written | every fire within 0.3 %, a bad file is listed with the reason |

## What each check does

**R01.** Three channels with 1000, 40 and uneven samples per second are written, and the list has to give them back. The values are compared with the bytes read from the file without the HDF5 library. A file of 12 compressed channels with 62 062 samples was also read once with `pyfive` 1.3.1, a reader written separately: same channels, units, values and rates. The rate comes from the first and last time and the number of samples, so a long file is not loaded. "Uneven" is judged on the first 5000 samples.

**R05.** Chamber pressure from \( \eta\, c^* \dot m / A_t \), with \(c^*\) from CEA and a card for liquid 2-propanol from its heat of formation. The delivered thrust has to lie below the ideal one by less than 4 %. Each residual is predicted minus measured, and in percent of the measured value.

**R06.** The demo engine without silica layer and gas radiation. The check takes the contour and one march at factor 1 from the program, which sets the level of both film coefficients. How the heat flux changes with the factor is worked out separately: Bartz's correction for the wall temperature, the liner with a conductivity that follows its temperature, and the coolant film. The two agree within 3 % between factors 0.1 and 1.5. The test allows 5 %.

The factor scales convection. Radiation stays and the silica layer sits in series, so the rise does not follow the factor in proportion, and on the demo engine radiation alone gives about 8 K. A measured rise below that has no factor. The result then says NOT CHECKED.

**R07.** The made-up fire has 18.0 and 16.0 mm², fuel at 330 K. The density of 2-propanol is a line through the measured values near 5 MPa in `data/extracted/props`. For E4 the flow of each side is worked out from chamber pressure, throat area and c\*, which no injector pressure enters. With the measured pressure drop it gives the reported CdA of all eight circuits within 1 %. The c\* itself comes from the flowmeters, so this shows that the record is consistent and does not show that the meters are right.

**R13.** Three made-up fires, one cold flow and one test that is not ready for reduction.

## What changes for older results

- A CdA of the fuel side inferred from an earlier fire was too high when the coolant rise was over-predicted, by about 6 % at a third of the predicted rise.
- The thrust residual of an AEL file held the zero reading of the load cell.
- A heat-load factor far from 1 may not have been matched. Run the comparison again.

## Not checked

No fire of a team was used: the stand files are not in the repository. The heat-load factor has no measured counterpart, so R06 shows that the inversion is right and does not show that the cooling model is.
