---
facts:
  Gives: Problems from books and reports with the answer that the source prints, worked again by the software
  features: [L16]
  Known error: Every answer is within the band shown beside it
  Not covered: These check single equations. A comparison with a fire or a test is on the [validation pages](../verification/index.md)
  Used in: "Results tab, Worked examples. `bsep examples`"
  Code: "`bsep_sim/validation/examples.py`, tests in `tests/test_examples.py`"
---
# Worked examples

Each example gives the numbers of a published problem, the formula, the answer of the source and the answer of the software. Work one through by hand to learn a formula, then run it to compare.

```bash
bsep examples              # the list, with a verdict for each
bsep examples venturi      # one example in full
bsep examples --csv all.csv
```

In the app, open **Worked examples** on the Results tab. The examples do not use the design on screen.

<figure markdown>
![The list of worked examples with one opened](../img/app/worked-examples.webp)
<figcaption>Worked examples in the app. A click opens the numbers and the steps.</figcaption>
</figure>

The band is the largest difference that counts as agreement. It follows from the digits the source prints or from how well its chart can be read. Where a source rounds its steps, the band is chosen as a share of the answer, and the example says which. Units are those of the source.

<!-- examples: written by python -m bsep_sim.validation.examples docs -->

## Combustion

<a id="mixture"></a>
### Best mixture ratio of LOx and IPA

At which mixture ratio does LOx with isopropyl alcohol give the highest vacuum specific impulse?

| Given | |
|---|---|
| chamber pressure | 10.34 bar |
| area ratio | 40 |
| enthalpy of formation of IPA | −317 kJ/mol |

There is no hand calculation for chemical equilibrium. Run the equilibrium code over the mixture ratio and take the highest value.

\[
I_{sp} = \frac{u_e}{g_0} + \frac{p_e A_e}{\dot m g_0}
\]

| Answer | Printed | BSEP-Sim | Band |
|---|---:|---:|---:|
| mixture ratio of the highest vacuum Isp | 2.03 | 2.030 | ±0.005 |
| vacuum Isp there | 344.7 s | 344.43 s | ±0.5 |
| chamber temperature | 3,266 K | 3,260 K | ±15 |

Source: [@burkhardt2004evaluation], Table 8. The source used an earlier version of CEA.

Run it with `bsep examples mixture`. The [model page](thermochem-cea.md) has the full method.

## Nozzle

<a id="expansion"></a>
### Expansion of air to Mach 2.5

Air expands without loss through a nozzle whose exit is 2.637 times the throat area. What are the Mach number, pressure, temperature and turning angle at the exit?

| Given | |
|---|---|
| area over throat area | 2.637 |
| ratio of specific heats | 1.4 |

Find the supersonic Mach number that belongs to the area ratio, then put it into the isentropic relations.

\[
\frac{A}{A^*} = \frac{1}{M}\left[\frac{2}{\gamma+1}\left(1+\frac{\gamma-1}{2}M^2\right)\right]^{\frac{\gamma+1}{2(\gamma-1)}}, \qquad \frac{T}{T_0} = \frac{1}{1+0.2\,M^2}, \qquad \frac{p}{p_0} = \left(\frac{T}{T_0}\right)^{3.5}
\]

| Answer | Printed | BSEP-Sim | Band |
|---|---:|---:|---:|
| Mach number | 2.50 | 2.500 | ±0.005 |
| p / p₀ | 0.05853 | 0.058517 | ±5 × 10⁻⁵ |
| T / T₀ | 0.4444 | 0.44442 | ±0.0003 |
| Prandtl-Meyer angle | 39.124° | 39.1262° | ±0.02 |

Source: [@ames1953equations], Table II, page 635.

Run it with `bsep examples expansion`. The [model page](nozzle-moc.md) has the full method.

<a id="pitot"></a>
### Pressure at a probe in a supersonic jet

A probe that faces air at Mach 2.5 has a shock in front of it. What is the static pressure ahead of the shock over the pressure that the probe reads?

| Given | |
|---|---|
| Mach number | 2.5 |
| ratio of specific heats | 1.4 |

The probe reads the stagnation pressure behind a normal shock. Put the Mach number into the Rayleigh relation.

\[
\frac{p_1}{p_{02}} = \left[\frac{2\gamma M^2-(\gamma-1)}{\gamma+1}\right]^{\frac{1}{\gamma-1}}\left[\frac{\gamma+1}{2}M^2\right]^{-\frac{\gamma}{\gamma-1}}
\]

| Answer | Printed | BSEP-Sim | Band |
|---|---:|---:|---:|
| p₁ / stagnation pressure behind the shock | 0.1173 | 0.11729 | ±5 × 10⁻⁵ |

Source: [@ames1953equations], Table II, page 635.

Run it with `bsep examples pitot`. The [model page](exhaust-loads.md) has the full method.

<a id="deflector"></a>
### Exhaust of a Saturn C-1 engine on its deflector

The exhaust leaves at Mach 3.12 and strikes a flame deflector at 30 degrees. What are the Mach number, pressure and temperature behind the shock?

| Given | |
|---|---|
| Mach number | 3.12 |
| angle | 30° |
| ratio of specific heats | 1.2 |
| exit pressure | 9.3 psia |
| exit temperature | 3,260 °R |

Solve the relation between turn and shock angle for the weaker shock. The part of the flow square to the shock then obeys the normal-shock relations.

\[
\tan\theta = 2\cot\beta\,\frac{M^2\sin^2\beta-1}{M^2(\gamma+\cos 2\beta)+2}, \qquad \frac{p_2}{p_1} = 1+\frac{2\gamma}{\gamma+1}\left(M^2\sin^2\beta-1\right)
\]

| Answer | Read from the figure | BSEP-Sim | Band |
|---|---:|---:|---:|
| Mach number behind the shock | 1.87 | 1.875 | ±0.02 |
| static pressure | 50.5 psia | 49.62 psia | ±1.5 |
| static temperature | 4,750 °R | 4,760 °R | ±48 |

Source: [@evans1963deflector], Figs. 8 to 10, marked points. The source marks these points on charts, and the bands of 1 to 3 % are how well they can be read.

Run it with `bsep examples deflector`. The [model page](exhaust-loads.md) has the full method.

<a id="bell"></a>
### Rao's two bell nozzles

Two nozzles of least length for their thrust are given by area ratio and length. What exit Mach number do they reach at the lip?

| Given | |
|---|---|
| ratio of specific heats | 1.23 |
| throat arcs | 1.5 and 0.45 throat radii |
| nozzle A | area ratio 19.36, length 8.19 throat radii |
| nozzle B | area ratio 4.973, length 2.94 throat radii |

Follow the characteristics from the throat, and pick the control surface on which Rao's condition holds and the mass flow closes.

\[
\frac{W\cos(\theta-\alpha)}{\cos\alpha} = \text{const}, \qquad y\,\rho\,W^2\sin^2\theta\tan\alpha = \text{const}
\]

| Answer | Printed | BSEP-Sim | Band |
|---|---:|---:|---:|
| exit Mach number, nozzle A | 3.50 | 3.497 | ±0.006 |
| exit Mach number, nozzle B | 2.60 | 2.601 | ±0.006 |

Source: [@rao1958exhaust], Nozzles A and B, with their tables. Rao chose the Mach number and found the shape. Here the shape is given and the Mach number has to come out.

Run it with `bsep examples bell`. The [model page](nozzle-moc.md) has the full method.

## Cooling

<a id="bartz"></a>
### Heat transfer coefficient at a throat

What is the gas-side coefficient at the throat of a LOx and RP-1 engine of 24.9 in throat diameter, before the correction for the wall temperature?

| Given | |
|---|---|
| chamber pressure | 1,000 psia |
| c* | 5,660 ft/s |
| throat diameter | 24.9 in |
| radius of the throat wall | 11.71 in |
| viscosity | 4.18 × 10⁻⁶ lb/(in s) |
| heat capacity | 0.485 Btu/(lb °F) |
| Prandtl number | 0.816 |

Work out the four factors of the Bartz equation, which the source prints as 0.01366, 0.046, 4.02 and 1.078, and multiply them.

\[
h_g = \frac{0.026}{D_t^{0.2}}\left(\frac{\mu^{0.2}c_p}{Pr^{0.6}}\right)\left(\frac{p_c\,g}{c^*}\right)^{0.8}\left(\frac{D_t}{R}\right)^{0.1}\sigma
\]

| Answer | Printed | BSEP-Sim | Band |
|---|---:|---:|---:|
| coefficient before the correction factor σ | 0.0027 Btu/(in² s °F) | 0.00273 Btu/(in² s °F) | ±5 × 10⁻⁵ |

Source: [@huzel1967design], Sample calculation 4-3, engine A-1. The source prints two figures, so the band is half of the last one.

Run it with `bsep examples bartz`. The [model page](heat-gas-side.md) has the full method.

<a id="ablative"></a>
### Char depth of an ablative chamber

How deep does the char reach in a silica phenolic wall after 410 s?

| Given | |
|---|---|
| time | 410 s |
| chamber pressure | 100 psia |
| gas temperature | 5,060 °R |

The depth grows with the square root of time. Put the constants of the material into the equation of the source.

\[
a = c\left[\frac{2kt}{R_r R_v C_p \rho}\ln\left(1+\frac{R_r R_v C_p (T_{aw}-T_d)}{L_p}\right)\right]^{0.5}\left(\frac{p}{100}\right)^{0.4}
\]

| Answer | Printed | BSEP-Sim | Band |
|---|---:|---:|---:|
| char depth | 0.828 in | 0.8256 in | ±0.004 |

Source: [@huzel1967design], Sample calculation 4-6. The printed steps give 0.825 in, and the printed answer is 0.828 in.

Run it with `bsep examples ablative`. The [model page](heat-uncooled.md) has the full method.

## Structure

<a id="liner"></a>
### Life of a copper chamber liner

The liner of a copper chamber bulges and thins a little in every fire. After how many fires does it tear?

| Given | |
|---|---|
| channel | 0.0664 in wide |
| liner | 0.035 in thick |
| rib | 0.05 in |
| pressure across the liner | 547 psi |
| temperature drop in the liner | 200 °F |
| yield strength | 9,000 psi |

Work out the bulge of one cycle from the plastic strain. The liner tears when it has thinned to the critical thickness.

\[
N = \frac{2H - t_{cr}}{\Delta t}
\]

| Answer | Printed | BSEP-Sim | Band |
|---|---:|---:|---:|
| thinning in one fire | 0.0001263 in | 0.00012630 in | ±1.3 × 10⁻⁶ |
| thickness at tearing | 0.02194 in | 0.021941 in | ±5 × 10⁻⁵ |
| fires to tearing | 103 | 103 | ±1 |

Source: [@porowski1981development], Appendix A, example I. The bands of the thinning and of the number of fires are chosen as 1 % of the answer.

Run it with `bsep examples liner`. The [model page](structures-chamber.md) has the full method.

## Injector

<a id="impinging"></a>
### Holes of a large impinging injector

1,400 holes for LOx and 1,400 for fuel share the flow at a pressure drop of 200 psi. How large are they, how fast are the jets and what is their momentum ratio?

| Given | |
|---|---|
| LOx | 1,941 lb/s at 71.38 lb/ft³ |
| fuel | 827 lb/s at 50.45 lb/ft³ |
| pressure drop | 200 psi |
| discharge coefficient | 0.75 |

The flow equation gives the area. Divide it by the number of holes. The speed is flow over density and area.

\[
A = \frac{\dot m}{C_d\sqrt{2\rho\,\Delta p}}, \qquad V = \frac{\dot m}{\rho A}, \qquad R_m = \frac{\dot m_o V_o}{\dot m_f V_f}
\]

| Answer | Printed | BSEP-Sim | Band |
|---|---:|---:|---:|
| LOx area | 32.4 in² | 32.40 in² | ±0.1 |
| LOx hole | 0.172 in | 0.1717 in | ±0.0005 |
| LOx jet speed | 121 ft/s | 121 ft/s | ±0.5 |
| fuel area | 16.4 in² | 16.42 in² | ±0.1 |
| fuel hole | 0.122 in | 0.1222 in | ±0.0005 |
| fuel jet speed | 144 ft/s | 144 ft/s | ±0.5 |
| momentum ratio | 1.97 | 1.973 | ±0.01 |

Source: [@huzel1967design], Sample calculation 4-8, engine A-1.

Run it with `bsep examples impinging`. The [model page](injector-orifice.md) has the full method.

<a id="swirl"></a>
### Sheets of a coaxial swirl element

Two swirl nozzles sit one inside the other. How wide are the two cones, and how far back must the inner one sit for the sheets to meet inside?

| Given | |
|---|---|
| inner nozzle | radius 1.75 mm, 8 inlets of 0.74 mm radius at 2.45 mm |
| outer nozzle | radius 3.75 mm, 4 inlets of 0.43 mm radius at 3.25 mm |
| fluid | water |

The geometry gives the characteristic A of each nozzle, A gives the filled share of the nozzle, and that gives the angle at the exit.

\[
A = \frac{R_{in}R_n}{n\,r_{in}^2}, \qquad \tan\alpha_e = \frac{\sqrt 2\,A\,\varphi_e}{\sqrt{2-\varphi_e}}, \qquad \varphi_e = \frac{\varphi}{\sqrt{3-2\varphi}}
\]

| Answer | Printed | BSEP-Sim | Band |
|---|---:|---:|---:|
| recess at which the sheets meet inside | 3.6 mm | 3.61 mm | ±0.03 |
| recess number at 4.5 mm | 1.25 | 1.245 | ±0.01 |

| Answer | Read from the figure | BSEP-Sim | Band |
|---|---:|---:|---:|
| outer sheet, full angle | 121.4° | 121.42° | ±0.2 |
| inner sheet, full angle | 57.9° | 57.93° | ±0.4 |

Source: [@yoon2018swirl], Element 1, lines of Fig. 7a and the recess in the text. The two angles are read from lines in the figure, where half a point of the drawing is 0.18° and 0.42°. The recess values are printed.

Run it with `bsep examples swirl`. The [model page](injector-coax-swirl.md) has the full method.

## Feed

<a id="bottle"></a>
### Helium bottle for a tank

How much helium must be stored at 4,500 psia to push 10.65 lb of it into the tanks and lines and end at 400 psia?

| Given | |
|---|---|
| helium needed | 10.65 lb, and 0.182 lb left in the lines |
| pressure | 4,500 to 400 psia |
| temperature at the start | 500 °R, up to 560 °R |
| expansion | without heat from outside, exponent 1.67 |
| reserve | 2 % |

The gas left in the bottle cools as it expands. A mass balance between start and end gives the volume.

\[
T_2 = T_1\left(\frac{p_2}{p_1}\right)^{\frac{n-1}{n}}, \qquad \frac{p_1V}{RT_1} - \frac{p_2V}{RT_2} = m
\]

| Answer | Printed | BSEP-Sim | Band |
|---|---:|---:|---:|
| gas temperature at the end | 191 °R | 189 °R | ±1.9 |
| smallest bottle | 4.2 ft³ | 4.22 ft³ | ±0.05 |
| helium with 2 % reserve | 14.45 lb | 14.438 lb | ±0.15 |
| bottle volume | 4.82 ft³ | 4.820 ft³ | ±0.05 |

Source: [@huzel1967design], Sample calculation 5-2, case b. The source rounds every step, so the bands are chosen as 1 % of the answer.

Run it with `bsep examples bottle`. The [model page](feed-system.md) has the full method.

<a id="venturi"></a>
### LOx through a venturi

A venturi narrows from 6 in to 3 in. It shows 22.5 psi between inlet and throat. How much LOx flows?

| Given | |
|---|---|
| diameters | 6 in and 3 in |
| pressure difference | 22.5 psi |
| flow coefficient | 0.92 |
| density | 71.38 lb/ft³ |

Bernoulli between inlet and throat, with the speed at the inlet taken from continuity.

\[
\dot m = C\,A_2\sqrt{\frac{2\rho\,\Delta p}{1-(d_2/d_1)^4}}
\]

| Answer | Printed | BSEP-Sim | Band |
|---|---:|---:|---:|
| LOx flow | 180.2 lb/s | 179.93 lb/s | ±0.55 |

Source: [@huzel1967design], Sample calculation 7-1. The band is chosen as 0.3 % of the answer, for the rounded steps of the source.

Run it with `bsep examples venturi`. The [model page](feed-system.md) has the full method.

<a id="valve"></a>
### LOx through a butterfly valve

LOx passes an open butterfly valve at 101.6 ft/s. How much pressure is lost?

| Given | |
|---|---|
| speed | 101.6 ft/s |
| density | 71.38 lb/ft³ |
| loss coefficient | 0.31, fully open |

The loss is a share of the dynamic pressure.

\[
\Delta p = K\,\frac{\rho V^2}{2}
\]

| Answer | Printed | BSEP-Sim | Band |
|---|---:|---:|---:|
| pressure drop | 24.6 psi | 24.65 psi | ±0.12 |

Source: [@huzel1967design], Sample calculation 7-2. The band is chosen as 0.5 % of the answer, for the rounded steps of the source.

Run it with `bsep examples valve`. The [model page](feed-system.md) has the full method.

<a id="chill"></a>
### Cooling down a nitrogen line

Liquid nitrogen at 75 psig enters a warm copper line of 200 ft. After how long does liquid leave the end?

| Given | |
|---|---|
| line | 0.625 in inside, 0.75 in outside, 200 ft |
| friction factor | 0.0158 |
| driving pressure | 75 psig |
| wall at the start | 300 K |
| heat of the wall over heat that warms the gas | 73.7 |

A cold front moves along the line. The heat of the wall behind it makes the gas that has to leave ahead of it, and friction limits how fast.

\[
\frac{dt}{dx} = \frac{m' + \rho_g A}{\dot m_{gas}(x)}, \qquad m' = \frac{Q'_{wall} - \rho_l A\,\Delta h_{sub}}{\Delta h_{warm}}
\]

| Answer | Printed | BSEP-Sim | Band |
|---|---:|---:|---:|
| time to cool the line | 84.2 s | 83.66 s | ±0.84 |

Source: [@steward1967cooldown], The worked example, 200 ft line. The ambient pressure is taken as 12 psia for the altitude of the laboratory. The source gives gauge pressures. The band is chosen as 1 % of the answer.

Run it with `bsep examples chill`. The [model page](sequence.md) has the full method.

## Vehicle

<a id="atmosphere"></a>
### Standard atmosphere at 11 and 20 km

What are the pressure and density of the air at 11 km and 20 km?

| Given | |
|---|---|
| pressure at sea level | 1,013.25 mbar |
| temperature at sea level | 288.15 K |
| lapse | −6.5 K/km up to 11 km, then constant to 20 km |

Integrate the hydrostatic equation through the layer with falling temperature, then through the one with constant temperature.

\[
\frac{p_{11}}{p_0} = \left(\frac{T_{11}}{T_0}\right)^{\frac{g_0}{R L}}, \qquad \frac{p_{20}}{p_{11}} = \exp\left(-\frac{g_0\,\Delta h}{R\,T_{11}}\right)
\]

| Answer | Printed | BSEP-Sim | Band |
|---|---:|---:|---:|
| pressure at 11 km | 226.32 mbar | 226.319 mbar | ±0.02 |
| pressure at 20 km | 54.748 mbar | 54.7483 mbar | ±0.005 |
| density at 20 km | 0.088035 kg/m³ | 0.0880342 kg/m³ | ±1 × 10⁻⁵ |

Source: [@coesa1976standard], Table I, geopotential altitude.

Run it with `bsep examples atmosphere`. The [model page](flight.md) has the full method.

<a id="fin"></a>
### Flutter of a fin

What is the stiffness term X of a fin of aspect ratio 2 and 4 % thickness?

| Given | |
|---|---|
| aspect ratio of one panel | 2 |
| thickness over chord | 0.04 |

Put both numbers into Eq. 19 of the source.

\[
X = \frac{39.3\,A^3}{(t/c)^3\,(A+2)}
\]

| Answer | Printed | BSEP-Sim | Band |
|---|---:|---:|---:|
| X of his Eq. 19 | 1,250,000 psi | 1,228,125 psi | ±37500 |

Source: [@martin1958flutter], The worked example on page 6. The source gives about 1.25 million psi for this example, and the band is chosen as 3 % of it.

Run it with `bsep examples fin`. The [model page](flight.md) has the full method.

<!-- examples: written by python -m bsep_sim.validation.examples docs -->

## References

<!-- references -->
