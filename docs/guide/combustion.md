---
stage: combustion
facts:
  Decides: Propellants, chamber pressure, mixture ratio and thrust
  Gives: Specific impulse, propellant flow, throat size and gas temperature
  Command line: "`bsep run`, `bsep sweep`"
  Theory: "[Ideal performance (CEA)](../models/thermochem-cea.md), [Delivered Isp losses](../models/nozzle-losses.md)"
---
# Combustion

This stage sets the operating point. Everything else in the design follows from it, so changes here recalculate every stage.

<figure markdown>
![The Combustion stage of the demo engine](../img/app/combustion.webp)
<figcaption>The Combustion stage with the demo engine.</figcaption>
</figure>

## Inputs

| Input | Config field | Demo engine | Notes |
|---|---|---|---|
| Thrust | `chamber.thrust` | 3000 N | Ideal thrust at the ambient pressure, used to size the throat. Delivered thrust is lower |
| Chamber pressure, p<sub>c</sub> | `operating.pc` | 40 bar(abs) | At the injector end. In Pa in the config file |
| Mixture ratio, O/F | `operating.of` | 1.2 | LOx mass flow divided by fuel mass flow |
| c\* efficiency | `operating.eta_cstar` | 0.93 | Measured c\* divided by ideal. An assumption until a fire gives it |
| Fuel | `operating.fuel` | IPA | IPA, ethanol, methane or RP-1. The app warns where cooling with the fuel is unvalidated |
| Oxidiser | `operating.oxidizer` | LOx | LOx or nitrous oxide. Nitrous oxide needs its tank temperature |
| Fuel inlet T | `operating.fuel_T` | 293.15 K | Temperature of the fuel used for its enthalpy |

### The pages of this stage

Each branch of the model tree has its own inputs, picture and main action.

| Branch | What it shows | Main action |
|---|---|---|
| Propellants: Fuel, Oxidiser | density, boiling and critical point, heat capacity and viscosity of every held propellant | goes to the comparison |
| Propellants: Compare pairs | the held pairs at this pressure and area ratio, each at its best mixture ratio, and a button that takes one | compares every pair |
| Operating point | where the design lies on the curve of specific impulse, and where the losses go | sets the best mixture ratio |
| Gas properties | the gas along the engine, over the mixture ratio, and its composition | saves the values |
| Sweeps | one input over a range. You can add, copy and rename sweeps | new sweep |
| Operating window | the mixture ratios this cooling jacket allows, and a button that takes the best of them | runs the jacket curves |

### Choosing the c\* efficiency

This one number has a large effect. It scales the specific impulse directly, and its square scales the gas temperature that heats the wall. On the demo engine:

| c\* efficiency | Isp delivered | Hot wall, peak |
|---|---|---|
| 0.90 | 218.8 s | 1,112 K |
| 0.93 | 226.0 s | 1,164 K |
| 0.96 | 233.3 s | 1,215 K |

A high value flatters the performance and is hard on the wall. Use the value you hope for when you check the cooling, and a lower one when you check the thrust. The [injector efficiency model](../models/injector-cstar-model.md) predicted 0.976 to 0.992 for four fires of Engine 4 that measured 0.61 to 0.73, so do not use it to choose this input.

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

### Curves

<figure markdown>
![Specific impulse against mixture ratio at four chamber pressures](../img/app/combustion-sweep.webp)
<figcaption>Specific impulse against mixture ratio, with the demo engine marked.</figcaption>
</figure>

**Isp, O/F sweep** shows the specific impulse at four chamber pressures. The dashed line is ideal and the solid lines include the c\* efficiency.

**With this cooling jacket** runs the cooling march across the mixture ratio with the hardware fixed, and shades the part where the wall is over its limit. It takes about 15 s and answers the question that the first curve cannot, which is how far you can move towards the best mixture ratio before the wall fails. **Apply best point** copies the result into the design.

## Checks and what to do

| You see | Cause | What to do |
|---|---|---|
| Amber triangle, "Flag" | part of the result is unvalidated | read the list under **Warnings** on the Results tab. Changing inputs does not clear it |
| Needs input | a field is empty or was rejected | the field is red with the reason under it. Nitrous oxide needs an oxidiser temperature |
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

## Command line

```bash
bsep check configs/demo_3kN_40bar.yaml     # validate the file
bsep run configs/demo_3kN_40bar.yaml       # all stages, writes runs/demo_3kN_40bar/
bsep sweep configs/demo_3kN_40bar.yaml     # ideal performance grid over O/F, pressure and area ratio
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
