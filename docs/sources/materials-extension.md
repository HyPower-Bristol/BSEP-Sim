# Nozzle extension wall materials: sources, spans, gaps

Tables: `bsep_sim/tables/materials/`, the same layout as the [liner tables](materials-liners.md). Code: `bsep_sim/materials/extension.py`. Each row of a table names its source, page and reading method. Curves were read by eye from the page image, with the reading precision in the row. That precision is not a source-stated uncertainty.

No table comes from an extension that was built and tested here, so every use is **UNVALIDATED**.

| Name in the code | Material | Limit used | Basis of the limit |
|---|---|---|---|
| `C103` | niobium alloy C-103 sheet, recrystallised, bare | 1366 K | end of the held strength data |
| `Ti6Al4V` | titanium Ti-6Al-4V sheet, annealed | 811 K | end of the held strength data |
| `Graphite_ATJS` | moulded graphite ATJ-S | 2200 K | NASA SP-8115 p.50, see below |
| `CarbonCarbon` | 2-D woven carbon-carbon, uncoated | 2200 K | NASA SP-8115 p.50, see below |

## C-103

File `c103_wrought_recrystallised_Materion2024.csv`. Source: Materion, application note "Niobium C-103 Alloy for Space Exploration" and data sheets DS-AM-621 (plate and sheet) and DS-AM-622 (bar and rod), 2024. Vendor typical values.

- Density 8850 kg/m3, melting point 2350 +/- 50 C, conductivity at three temperatures, mean expansion at eleven, modulus at 20 and 1200 C.
- Strength at two temperatures only, 25 and 1093 C. Values between them are a straight line.
- One specific heat, 343 J/(kg K) at 100 C, used at every temperature.
- Emissivity of the bare smooth alloy, 0.28 at 800 C and 0.40 at 1200 C. **Conflict:** the data sheets print 0.23 at 1093 C. The application note is used because it states the quantity (total hemispherical) and the surface.
- Silicide coated: 0.70 at 800 C and 0.82 at 1200 C. It is not the default. Give `emissivity=0.70` for a coated wall.
- Missing: Poisson ratio. The buckling check uses zero, which gives the lowest load.

## Ti-6Al-4V

File `ti6al4v_wrought_annealed_NASA1972.csv`. Source: Muraca and Whittick, Materials Data Handbook Titanium 6Al-4V, NASA CR-123775, 1972 (NTRS 19720022814).

- Strength is the A-basis for annealed sheet up to 0.1875 in (yield 126 ksi, ultimate 134 ksi, Table 7.4111) times the percentage curves of Figs 7.4133 and 7.4134, for exposure up to 100 h.
- Modulus is the design value 16.0e3 ksi times the curve of Fig 7.232. Conductivity, specific heat and expansion are Figs 9.21 to 9.23.
- Missing: emissivity. The handbook has the heading and no value.

## ATJ-S graphite

File `graphite_atjs_MDAC1973_GE1972.csv`.

- Strength, modulus and density: Jortner, AD0773836 (1973), Tables II and V, and AD0736470 (1971), Tables XII and XVII. The across-grain tension values are used, which are the weaker ones, as the mean of four specimens at 70 F and at 2000 F.
- Conductivity and expansion: ATJ graphite, NASA CR-112082 (1972), Figs 26 and 20. ATJ is a lower density grade (1720 against 1850 kg/m3), so both are marked as borrowed.
- Specific heat: Table 4 of NASA TM-4787, a fit to graphitic materials in general.
- Missing: emissivity, and compressive strength above room temperature.

## Carbon-carbon

File `carbon_carbon_2d_fabric_ADA257459_TM4787.csv`.

- Strength, modulus, Poisson ratio and density: Heller, ADA257459 (1992), Tables 1 and 2, a 2-D woven plate for rocket nozzles. The fill direction is the weaker one (tension 5.64 ksi against 13.42 ksi in the warp) and is used for both wall directions.
- Conductivity through the thickness: a T-300 panel, NASA TM-4787 (1997) Table 4. In-plane expansion 0.56e-6 /K, same report p.2. Both are marked as borrowed. The report gives in-plane conductivity from 10 to 233 W/(m K) over its panels, so the grade matters.
- Emissivity 0.76: NASA TP-3293 (1992) p.6, the mean total normal value of a flown RCC inner surface, which the source finds equal to uncoated carbon-carbon.
- Missing: hot strength, interlaminar strength against temperature, and oxidation rate.

## Strength of the two carbon materials when hot

NASA SP-8115 (1975) p.50 states that the structural properties of carbon-carbon, like those of polycrystalline graphite, improve with temperature up to the 3500 to 4500 F range. The last measured value is therefore carried to 3500 F (2200 K) as a lower bound. These rows are named `_carried` in the tables.

## Checks on the reading

- The specific heat equation printed in NASA TM-4787 p.3 has the term 0.041618 T. It gives 43 J/(g K) at 1093 K, against 1.793 in the report's Table 4. With 0.0041618 T the equation returns all 14 rows of the table to the last digit. The table is used.
- The Ti-6Al-4V percentage curves were compared with the typical curves of Fig 7.4135 in the same handbook: 40 percent against 45 percent of the room-temperature yield at 1000 F.

## Documents that would close the gaps

- C-103 strength at temperatures between 300 and 1366 K and above, with Poisson ratio.
- Emissivity of oxidised titanium, oxidised IN718 and ATJ-S graphite. AD0275536 (Neel, 1962) measures ATJ heat capacity, expansion and conductivity to 5000 F, and its page images could not be opened.
- Hot tension and compression tests of one carbon-carbon grade, with its conductivity and expansion.
