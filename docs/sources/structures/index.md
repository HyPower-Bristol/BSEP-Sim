# Structures sources -- Phase 0b index

Data CSVs: data/extracted/structures/ (`data/extracted/structures/`). Image-checked column: yes = equations/tables compared with page image.

| Source | Items extracted | Pages | Image-checked |
|---|---|---|---|
| [19770024295](19770024295.md) Quentmeyer | Cu-alloy chamber cycles-to-failure (22 cylinders), correlations | PDF 9 (Table I) | yes |
| [19790012166](19790012166.md) Hannum TM-79112 | deformation vs cycles | PDF 9 | yes |
| [19810011648](19810011648.md) Hannum/Price TP-1834 | throat dimensions, thermal effects | PDF 18 | table yes, text numbers no |
| [19820013379](19820013379.md) Porowski/O'Donnell CR-165585 | ratcheting/thinning/instability/LCF life equations, worked examples | PDF 15-60 | equations yes |
| [19840011404](19840011404.md) CR-168261 | creep extension, Norton constants | PDF app B | yes |
| [19730023075](19730023075.md) BOPACE | SSME liner 3-cycle FE results | PDF 70-71 | no |
| [19780018230](19780018230.md) | ceramic-coated cylinder lives, thermal analysis | PDF 10 | yes |
| [19920013202](19920013202.md) | O2 test methods, IN718 promoted combustion 6.9 MPa, friction Pv | PDF 5, 7 | yes |
| [20100021068](20100021068.md) | promoted combustion, IN718 2.8/2.1 MPa new criterion | PDF 7 | yes |
| [20120015993](20120015993.md) | IN718 O2 burn rates/thresholds (secondary) | PDF 5, 13 | yes |
| [20180006945](20180006945.md) | AM IN718 particle impact (poster, no thresholds) | PDF 1 | n/a |
| [20160006998](20160006998.md) | SLM IN718 HCF surface knockdown | PDF 4-10 | partly |
| [20180006088](20180006088.md), [20170008950](20170008950.md), [20190030435](20190030435.md) | AM chamber hot-fire experience | see pages | partly |
| [19720024270](rupture-tests-2026-12-22.md) Wilson, [19980201213](rupture-tests-2026-12-22.md) Walter, [20020070630](rupture-tests-2026-12-22.md) Ellis | rupture tests of IN718 sheet, NARloy-Z and GRCop-84 | see page | yes |
| [19710019929](19710019929.md) Huzel and Huang | tubular wall stress equations | PDF 116-120 | yes |
| BAM Zenodo 14617176 (web, CC BY 4.0) | E, G vs T for LPBF IN718 (3 orientations, HT per sheet) and wrought IN718, 24-800 C | xlsx | n/a |

## Missing
See [MISSING.md](MISSING.md). Principal gap: no IN718 chamber life or LOX-side ignition threshold of printed metal. Creep rupture from 427 to 760 °C is in [in718-failure-data-2026-12-16](in718-failure-data-2026-12-16.md).

## Key conflicts (both values retained, none resolved)
- IN718 promoted-combustion threshold: 6.9 MPa (1000 psia) [19920013202, 15 cm burn criterion] vs lowest burn 2.8 MPa (400 psia)/highest no-burn 2.1 MPa (300 psia) [20100021068, 3 cm criterion] vs 500 psi [20120015993, criterion unstated].
- CR-165585 NARloy-Z life 835 vs 833 cycles; fatigue table 5.9 pct vs Fig A-4 ~6.3 pct at 100 cycles; Eq 30 variable-definition erratum.
- TP-1834 original wall 0.899 vs 0.889 mm. Quentmeyer correlation units unstated (deg R inferred; 947 R vs 925 R).
- 19780018230 text layer reads Pc 0.14 MN/m2 vs 600 psia = 4.14 MN/m2.

## Applicability notes (as the sources state)
All cyclic-chamber life data are Cu alloys, H2/O2, 4.14 MN/m2; the life methods are mechanism analogues only. Sources say IN718 is flammable in GOX under the 3 cm criterion above 2.8 MPa lowest burn; AM material sheds silt and AM IN718 powder is highly flammable (poster); particle-impact ignition of IN718 was observed in supersonic GOX tests at 1300-4000 psia with Al particles (poster). No source tests LOX-cooled IN718 channels.
Web dataset provenance: data/extracted/structures/BAM_IN718_zenodo14617176/ (`data/extracted/structures/BAM_IN718_zenodo14617176/`) (xlsx and coversheet as downloaded; CSV conversion BAM_IN718_zenodo14617176_E_G_vs_T.csv). Citation: Rehmer et al., DOI 10.5281/zenodo.14617176, CC BY 4.0. Observation (cover sheet): vertical-build E is lowest, horizontal about 23 pct higher.

## Other notes in this folder

- [in718-above-1255K](in718-above-1255K.md): IN718 strength and melting above 1255 K: source notes
- [in718-high-temperature](in718-high-temperature.md): IN718 properties above 1033 K (760 C): source notes
- [zirconia-chamber-coatings](zirconia-chamber-coatings.md): Zirconia coatings on fired rocket chambers: source notes
