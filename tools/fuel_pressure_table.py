# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""What moves when the fuel enthalpy is taken at the pressure ahead of the injector in place of 1 atm (operating.fuel_p: injector).

    python tools/fuel_pressure_table.py            # the tables of docs/models/thermochem-cea.md

Every engine with a baseline and the public E4-like engine run both ways, then the demo engine with hotter fuel, then two published cases."""
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tools")]
import regression_baselines as rb  # noqa: E402

DFH = "chao_rossini_1965"
PSI = 6894.757293168
KEYS = ("isp", "cstar", "T_wg", "mdot")


def run(cfg, **operating):
    """(sea-level Isp delivered or with c* efficiency s, ideal c* m/s, hottest wall K, flow kg/s) of a config."""
    from bsep_sim.engine import analysis
    c = type(cfg).model_validate({**cfg.model_dump(), "operating": {**cfg.operating.model_dump(), **operating}})
    r = analysis.analyze(c)
    s = r.summary
    return dict(isp=s.get("isp_sl_delivered", s["isp_sl"]), cstar=r.perf.cstar, T_wg=s.get("T_wg_max", math.nan), mdot=r.mdot, h=r.perf.h_fuel_J_mol)


def row(name, T, a, b):
    d = [b[k] - a[k] for k in KEYS]
    wall = "no jacket" if math.isnan(a["T_wg"]) else f"{a['T_wg']:.1f} | {d[2]:+.1f}"
    wall = wall if "|" in wall else wall + " | "
    return f"| {name} | {T:g} | {a['isp']:.2f} | {d[0]:+.2f} | {a['cstar']:.1f} | {d[1]:+.1f} | {wall} | {100 * d[3] / a['mdot']:+.2f} |"


HEAD = "| {} | Fuel at, K | Isp, s | change | c\\*, m/s | change | Hot wall, K | change | Flow, % |\n|---|---:|---:|---:|---:|---:|---:|---:|---:|"


def engines():
    from bsep_sim.engine import io
    out = [HEAD.format("Engine")]
    for p in [*rb.configs(), ROOT / "configs/e4_like.yaml"]:
        c = io.load(p)
        if c.operating.fuel == "RP1":
            out.append(f"| `{p.stem}` | {c.operating.fuel_T:g} | the RP-1 enthalpy has no pressure term | | | | | | |")
            continue
        out.append(row(f"`{p.stem}`", c.operating.fuel_T, run(c), run(c, fuel_p="injector")))
    return out


def hot(name="demo_3kN_40bar", temps=(293.15, 350.0, 400.0, 450.0, 470.0, 480.0, 500.0), **op):
    from bsep_sim.engine import io
    c = io.load(ROOT / f"tests/data/designs-before-alpha-2/{name}.yaml")
    out = [HEAD.format("Fuel")]
    for T in temps:
        b = run(c, fuel_T=T, fuel_p="injector", **op)
        try:
            out.append(row(op.get("fuel", c.operating.fuel), T, run(c, fuel_T=T, **op), b))
        except ValueError as e:
            out.append(f"| {op.get('fuel', c.operating.fuel)} | {T:g} | stops: {str(e).split('. operating')[0]} | {b['isp']:.2f} | | {b['cstar']:.1f} | | | |")
    return out


def published():
    """Burkhardt and others, Table 8: LOx with liquid IPA at -317 kJ/mol, 10.34 bar, area ratio 40, vacuum Isp 344.7 s at O/F 2.03. NASA CR-171884 Table VI:
    LOx/methane torch at 150 psia, O/F 1.8, methane at -260 F, ideal c* 5631 ft/s."""
    from bsep_sim.thermochem import cea
    out = ["| Published case | Printed | Fuel at 1 atm | Fuel at its own pressure |", "|---|---:|---:|---:|"]
    a, b = (cea.performance(10.34e5, 2.03, 40.0, DFH, fuel_T=298.15, fuel=f).isp_vac for f in ("IPA", "IPA:p=x1.2"))
    out.append(f"| LOx and IPA, vacuum Isp [@burkhardt2004evaluation] | 344.7 s | {a:.2f} s | {b:.2f} s |")
    T = (-260.0 + 459.67) / 1.8
    a, b = (cea.performance(150 * PSI, 1.8, 2.0, DFH, fuel_T=T, fuel=f).cstar / 0.3048 for f in ("METHANE", "METHANE:p=x1.2"))
    out.append(f"| LOx and methane torch, c\\* [@lawver1985ignition] | 5,631 ft/s | {a:,.0f} ft/s | {b:,.0f} ft/s |")
    h = lambda p: cea.methane_card_enthalpy(200.0, p) / cea.CH4_M / 1e3          # noqa: E731
    out.append(f"| Methane at 200 K: fall of its enthalpy from the ideal gas to 60 bar [@johnson1972tables] | {(799.12 - 310.26) * 0.51826:.1f} kJ/kg | "
               f"{h(1.0) - h(cea.P_ATM):.1f} kJ/kg | {h(1.0) - h(60e5):.1f} kJ/kg |")
    return out


if __name__ == "__main__":
    from bsep_sim import quiet
    quiet.known()
    for part in (engines, hot, lambda: hot("example_2kN_30bar_n2o_ethanol", (293.15, 350.0, 400.0, 450.0)), published):
        print("\n".join(part()) + "\n")
