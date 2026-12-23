---
stage: combustion
facts:
  Decides: Propellants, chamber pressure, mixture ratio and thrust
  Gives: Specific impulse, propellant flow, throat size and gas temperature
  Command line: "`bsep run`, `bsep sweep`"
  Theory: "[Ideal performance (CEA)](../models/thermochem-cea.md), [Delivered Isp losses](../models/nozzle-losses.md)"
moved:
  set-the-operating-point: [inputs]
  plot-a-result-over-one-input: [curves]
---
# Combustion

This stage sets the operating point. Everything else in the design follows from it, so changes here recalculate every stage.

<figure markdown>
![The Combustion stage of the demo engine](../img/app/combustion.webp)
<figcaption>The Combustion stage with the demo engine. The branches on the left open one task at a time.</figcaption>
</figure>

| Branch | Use it to |
|---|---|
| :app-propellants: | read the data of each fuel and oxidiser, and compare pairs |
| :app-operating_point: | set thrust, chamber pressure and mixture ratio |
| :app-gas: | see the gas along the engine, over the mixture ratio, and what it is made of |
| :app-comb_sweeps: | plot any result over one input |
| :app-window: | see how far the mixture ratio can go with your cooling jacket |

## Compare propellants

Open :app-pairs:. The page works out the best mixture ratio of each pair at your chamber pressure and area ratio, and lists them with the best one on top. A few seconds later it adds what your cooling jacket allows.

<figure markdown>
![Six propellant pairs with their best mixture ratio, specific impulse and density, and a curve for each](../img/app/combustion-pairs.webp)
<figcaption>Six pairs at 40 bar and area ratio 6. The demo engine uses LOx and IPA.</figcaption>
</figure>

| Column | What it tells you |
|---|---|
| O/F | the mixture ratio with the highest value of the result chosen above the table |
| I<sub>sp</sub> sea level, vacuum | with the c\* efficiency of the design. Nozzle losses are left out, so the value is higher than the delivered one |
| T<sub>c</sub> | the gas temperature at that mixture ratio. A hot gas is harder to cool |
| Density I<sub>sp</sub> | specific impulse times density. A high value needs smaller tanks |
| O/F with this jacket | the highest of seven mixture ratios at which the wall and the pressures keep their limits, with the specific impulse and the hot wall there |

Methane gives 16 s more than IPA here, and the jacket of the demo engine can take it at its best mixture ratio. It has to be kept at 112 K, and its density is lower. The two pairs with nitrous oxide are the worst in performance, and they need no cold oxidiser. The table does not weigh cost, storage or safety. :app-fuel: and :app-oxidiser: have the density, boiling point and critical point of each one.

**Use** takes a pair into your design with the mixture ratio that your jacket allows. The line **Use also sets** says what else it changes.

| It sets | Because |
|---|---|
| the coolant and its inlet temperature | the new fuel is the one that flows through the jacket |
| the temperature of nitrous oxide, 288 K | its density and pressure depend on it. To use another value, change `operating.ox_T` in the design file |
| 24 plain holes a side in place of the swirl elements | the swirl model covers LOx with IPA or ethanol only |

Look at the Structure, Injector and Feed stages afterwards. The channels stay as they were, and they were chosen for the old fuel. Ctrl+Z brings the old pair back.

## Set the operating point

Open :app-operating_point:. The chart shows where the design stands on the curve of specific impulse.

<figure markdown>
![Specific impulse against mixture ratio with the design and the best point marked](../img/app/combustion-point.webp){width=520}
<figcaption>The demo engine at 1.2. The best mixture ratio for performance is 1.90, where the wall would be about 180 K over its limit.</figcaption>
</figure>

1. Set the thrust, the chamber pressure and the c\* efficiency.
2. Press **Find the best O/F the wall allows**. The software runs your cooling jacket over a range of mixture ratios, which takes about 15 s.
3. The button then names the answer, 1.32 for the demo engine. Press it again to take that value, or type a lower one. At 1.32 the wall is only 5 K under its limit.

For an engine without a jacket the button takes the best mixture ratio for performance.

| Input | Config field | Demo engine | Notes |
|---|---|---|---|
| Thrust | `chamber.thrust` | 3000 N | Ideal thrust at the ambient pressure, used to size the throat. Delivered thrust is lower |
| Chamber pressure, p<sub>c</sub> | `operating.pc` | 40 bar(abs) | At the injector end. In Pa in the config file |
| Mixture ratio, O/F | `operating.of` | 1.2 | LOx mass flow divided by fuel mass flow |
| c\* efficiency | `operating.eta_cstar` | 0.93 | Measured c\* divided by ideal. An assumption until a fire gives it |
| Fuel | `operating.fuel` | IPA | IPA, ethanol, methane or RP-1. The app warns where cooling with the fuel is unvalidated |
| Oxidiser | `operating.oxidizer` | LOx | LOx or nitrous oxide. For nitrous oxide the app takes a tank temperature of 288 K |
| Fuel inlet T | `operating.fuel_T` | 293.15 K | Temperature of the fuel used for its enthalpy |

### Choosing the c\* efficiency

This one number has a large effect. It scales the specific impulse directly, and its square scales the gas temperature that heats the wall. On the demo engine:

| c\* efficiency | Isp delivered | Hot wall, peak |
|---|---|---|
| 0.90 | 218.8 s | 1,112 K |
| 0.93 | 226.0 s | 1,164 K |
| 0.96 | 233.3 s | 1,215 K |

A high value flatters the performance and is hard on the wall. Use the value you hope for when you check the cooling, and a lower one when you check the thrust. The [injector efficiency model](../models/injector-cstar-model.md) was far too high on both fires it could be scored against, so do not use it to choose this input.

## Results

| Result | Meaning |
|---|---|
| Isp delivered, sea level | the value to quote, after all modelled losses |
| Isp with c\* eff., 1-D | ideal value times the c\* efficiency |
| Isp ideal, sea level | complete combustion and a loss-free nozzle |
| c\* delivered | ideal c\* times its efficiency |
| T<sub>c</sub> ideal | equilibrium chamber temperature before the efficiency is applied |
| ṁ, Fuel ṁ, LOx ṁ | propellant flows |
| Thrust, delivered | thrust after the losses, with the throat sized on the ideal value |
| Hot wall against its limit | margin from the Cooling stage, repeated here because the mixture ratio drives it |

**Isp, where it goes** splits the difference between ideal and delivered into combustion, nozzle divergence, boundary layer and reaction rates.

## Look at the gas

:app-gas: has three pages. The first follows temperature, pressure and Mach number through the engine. The second shows the chamber temperature, γ, molar mass and ideal c\* over the mixture ratio. The third lists the share of each molecule in the chamber, at the throat and at the exit.

The chamber of the demo engine is at 2,550 K, before the c\* efficiency is applied.

## Plot a result over one input

:app-comb_sweeps: starts with three curves: over the mixture ratio, over the chamber pressure, and over the mixture ratio at four pressures. **New sweep** adds one of your own.

<figure markdown>
![Specific impulse against mixture ratio at four chamber pressures](../img/app/combustion-sweep.webp)
<figcaption>Specific impulse against mixture ratio at four chamber pressures, with the demo engine marked. The dashed line is ideal and the solid lines include the c\* efficiency.</figcaption>
</figure>

The thrust is held and the throat is sized again at each point, so a point on a sweep is another engine. The [throttle map](../models/engine-throttle.md) keeps the engine as built.

## Find how far the mixture ratio can go

The curve of specific impulse knows nothing about the wall. :app-window: draws what the button above worked out, or press **Run the jacket curves** there. The part where the wall is over its limit is shaded.

<figure markdown>
![Hot wall, coolant temperature and spare pressure over the mixture ratio](../img/app/combustion-window.webp)
<figcaption>The demo engine. The wall reaches its limit just above a mixture ratio of 1.3.</figcaption>
</figure>

**Apply best point** copies the best point inside the limits into the design. Leave room below it, because the wall there is right at its limit.

## Checks and what to do

| You see | Cause | What to do |
|---|---|---|
| Amber triangle, "Check: Throat Cd 0.9946 is not validated" | part of the result is unvalidated | read the list under **Warnings** on the Results tab. Changing inputs does not clear it |
| Needs input | a field is empty or was rejected | the field is red with the reason under it |
| "CEA returned no solution" | the mixture is too lean or too rich to burn | move O/F towards the range of the sweep |
| Hot wall over its limit | gas too hot, or too little fuel for the jacket | see below |

### When the hot wall is over its limit

The mixture ratio is the strongest control on this stage. Lowering it cools the gas and raises the fuel flow through the jacket.

| O/F | Isp delivered | Hot wall, peak | Δp jacket |
|---|---|---|---|
| 1.0 | 208.5 s | 981 K | 10.2 bar |
| 1.2 | 226.0 s | 1,164 K | 7.4 bar |
| 1.4 | 238.1 s | 1,298 K | 5.7 bar |

Lowering the chamber pressure also helps, by less. At 30 bar the wall is at 1,115 K and the specific impulse falls to 218.1 s. Low pressure brings its own risk with IPA, which can boil in the jacket below 47.6 bar. If performance matters more than simplicity, look at the channels first. [Cooling](cooling.md#when-a-check-fails) lists what each change buys.

## More for this stage

| To | Use | Details |
|---|---|---|
| compare propellant pairs from the command line | `bsep propellants` | [Propellants](../models/propellants.md#comparing-pairs) |
| use a propellant that is not in the list | `operating.user_fuel` or `user_oxidizer` in the design file, and `USER` as its name | [Your own propellant](../models/propellants.md#user-defined-propellants) |
| add water to the fuel | `operating.fuel_water`. Performance only | [Fuel with water](../models/propellants.md#water-blends-fuel_water) |
| see the gas composition, or stop the reactions at an area ratio | `bsep gas`, `operating.freeze_eps` | [Expansion of the gas](../models/thermochem-expansion.md) |
| include the pressure lost in a narrow chamber | `operating.finite_area` | [Expansion of the gas](../models/thermochem-expansion.md) |
| run the same engine at other pressures | `bsep throttle` | [Throttling](../models/engine-throttle.md) |
| compare the design with rules of thumb | `bsep rules` | [Rules of thumb](../models/rules-of-thumb.md) |

## Command line

```bash
bsep check configs/demo_3kN_40bar.yaml     # validate the file
bsep run configs/demo_3kN_40bar.yaml       # all stages, writes runs/demo_3kN_40bar/
bsep sweep configs/demo_3kN_40bar.yaml --of 1.0:2.0:6 --pc 20:40:3 --eps 4 6 8   # ideal performance grid
```

```yaml
operating:
  pc: 4.0e6          # chamber pressure, Pa
  of: 1.2            # oxidiser to fuel mass ratio
  eta_cstar: 0.93    # assumed c* efficiency
chamber:
  thrust: 3000.0     # ideal thrust at ambient pressure, N
  eps: 6.0           # area ratio
```
