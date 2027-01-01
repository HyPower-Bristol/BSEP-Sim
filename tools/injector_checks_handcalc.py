# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Independent hand calculations of the element-count scan, the pressure-drop trade and the effect of a cold fuel
(docs/models/injector-checks.md). The hand side imports nothing from bsep_sim: it holds its own swirl equations, its own
friction iteration, its own chug gains, published IPA densities and its own solution of the pressure balance. main() runs
BSEP-Sim on the same cases and prints both.

    python tools/injector_checks_handcalc.py"""
from __future__ import annotations

import math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
COUNTS = (3, 6, 12)
DROPS = ((0.20, 0.20), (0.30, 0.25))                               # ox, fuel injector pressure drop over chamber pressure
# Liquid 2-propanol, kg/m3. Kerscher et al. 2024 Table S1 at 0.1 MPa. Moreau et al. 2021 Table 3 at 293.15 K gives the
# rise with pressure, 786.48 at 0.1 MPa and 790.53 at 5 MPa, used at every temperature.
RHO_1ATM = {278.15: 797.37, 283.15: 793.33, 293.15: 785.10}
HOLES = {"unlike_doublet": (1, 1), "unlike_triplet": (2, 1), "showerhead": (3, 2)}          # oxidiser and fuel holes of one element
CD, POST_WALL = 0.7, 0.5e-3
RHO_PER_PA = (790.53 - 786.48) / 4.9e6


def bisect(f, lo, hi, n=200):
    """Root of a function that changes sign once between lo and hi."""
    up = f(hi) > 0
    for _ in range(n):
        mid = 0.5 * (lo + hi)
        if (f(mid) > 0) == up:
            hi = mid
        else:
            lo = mid
    return 0.5 * (lo + hi)


# --- swirl element (Abramovich) ------------------------------------------------------------------------------------------

def cd_of(phi):
    return math.sqrt(phi ** 3 / (2 - phi))


def inner(mdot, dp, rho, cone_deg, n_in, arm):
    """(nozzle radius, inlet radius) [mm] of a swirl nozzle with a given inviscid cone angle: tan^2 = 2(1 - phi)/phi."""
    phi = 2 / (2 + math.tan(math.radians(cone_deg / 2)) ** 2)
    r = math.sqrt(mdot / (math.pi * cd_of(phi) * math.sqrt(2 * rho * dp)))
    k = math.sqrt(2) * (1 - phi) / phi ** 1.5                      # arm r^2 / (n_in r_in^2)
    return 1e3 * r, 1e3 * r * math.sqrt(arm / (n_in * k))


def outer(mdot, dp, rho, core, n_in, arm):
    """Same for the outer nozzle whose air core just clears the post of radius core [m]: core^2 = (1 - phi) r^2."""
    phi = bisect(lambda p: cd_of(p) * math.pi * core ** 2 / (1 - p) * math.sqrt(2 * rho * dp) - mdot, 1e-6, 1 - 1e-9)
    r = core / math.sqrt(1 - phi)
    k = math.sqrt(2) * (1 - phi) / phi ** 1.5
    return 1e3 * r, 1e3 * r * math.sqrt(arm / (n_in * k))


def flow_with_friction(r, r_in, arm, l_in, n_in, rho, mu, dp):
    """Flow [kg/s] of a swirl nozzle [m] with smooth-pipe friction in the inlets (docs/models/injector-swirl.md, friction model)."""
    big = arm * r
    m = 0.2 * math.pi * r * r * math.sqrt(2 * rho * dp)
    for _ in range(400):
        re = 2 * m / (math.pi * math.sqrt(n_in) * r_in * mu)
        lam = 0.3164 * re ** -0.25 if re <= 1e5 else bisect(lambda x: 1 - math.sqrt(x) * (2 * math.log10(re * math.sqrt(x)) - 0.8), 0.1, 1e-4)
        k = big * r / (n_in * r_in ** 2 + 0.5 * lam * big * (big - r))
        phi = bisect(lambda p: k * k * p ** 3 - 2 * (1 - p) ** 2, 1e-9, 1.0)
        entry = 90 - math.degrees(math.atan((big + r_in) / l_in))
        loss = 0.9 - 0.4 * (entry - 30) / 60 + lam * l_in / (2 * r_in)
        k0 = big * r / (n_in * r_in ** 2)
        m = math.pi * r * r * math.sqrt(2 * rho * dp) / math.sqrt(1 / cd_of(phi) ** 2 + loss * (k0 / arm) ** 2)
    return m


# --- plain holes and the coaxial annulus -----------------------------------------------------------------------------------

def hole(mdot, dp, rho, holes):
    """Diameter [mm] of each of `holes` equal holes: m = Cd A sqrt(2 rho dp)."""
    return 1e3 * math.sqrt(4 * mdot / (holes * math.pi * CD * math.sqrt(2 * rho * dp)))


def annulus(mdot, dp, rho, inside):
    """Outer diameter [mm] of an annulus round a post of outer diameter `inside` [mm]."""
    return math.sqrt(inside ** 2 + hole(mdot, dp, rho, 1) ** 2)


# --- chug gains and feed (Wenzel and Szuch 1965, equations 23 to 29) ---------------------------------------------------------

def gain_sum(x_ox, x_fuel, of, slope):
    """|dPc/dWo dWo/dPc| + |dPc/dWf dWf/dPc| for flows that vary with the square root of the drop. slope = d ln c*/d ln O/F."""
    return abs((of / (1 + of) + slope) / (2 * x_ox)) + abs((1 / (1 + of) - slope) / (2 * x_fuel))


def slope_of(c_minus, c_plus, step):
    return math.log(c_plus / c_minus) / math.log((1 + step) / (1 - step))


# --- fixed hardware on fixed delivery pressures ------------------------------------------------------------------------------

def balance(p_fuel, p_ox, cda_fuel, cda_ox, rho_fuel, rho_ox, line, throat, eta, cstar):
    """(pc, fuel flow, ox flow): both flows from the pressure drops at a trial pc, then pc from what the throat passes."""
    def flows(pc):
        mf = math.sqrt((p_fuel - pc) / (1 / (2 * rho_fuel * cda_fuel ** 2) + line))
        return mf, cda_ox * math.sqrt(2 * rho_ox * (p_ox - pc))

    def surplus(pc):
        mf, mo = flows(pc)
        return pc * throat - (mf + mo) * eta * cstar(mo / mf)
    pc = bisect(surplus, 0.3 * p_ox, 0.999 * p_ox, 60)
    return (pc, *flows(pc))


# --- comparison ----------------------------------------------------------------------------------------------------------

def scan_rows():
    """[(case, quantity, hand, BSEP-Sim)] of the element-count scan at both pressure drops, with Cd, chug gain and feed margin."""
    from bsep_sim.engine import analysis, io
    from bsep_sim.injector import design
    from bsep_sim.thermochem import cea
    base, rows = io.load(ROOT / "tests/data/designs-before-alpha-2/demo_3kN_40bar.yaml"), []
    base = base.model_copy(update=dict(losses=None, structures=None, transient=None))
    for xo, xf in DROPS:
        cfg = base.model_copy(update=dict(feed=base.feed.model_copy(update=dict(dp_inj_over_pc_ox=xo, dp_inj_over_pc_fuel=xf))))
        res, j, o = analysis.analyze(cfg), cfg.injector, cfg.operating
        case = f"drop {xo:g} and {xf:g} Pc"
        c = [cea.performance(o.pc, o.of * (1 + s), cfg.chamber.eps, o.ipa_dfh_source, frozen=o.frozen, fuel_T=o.fuel_T,
                             **o.prop).cstar for s in (-0.02, 0.02)]
        for n, d in design.element_count_scan(res, COUNTS).items():
            fl, (a, b), who = d["fluids"], d["elements"], f"{case}, {n} elements"
            mo, mf = res.mdot_ox / n, res.mdot_fuel / n
            ri, si = inner(mo, xo * o.pc, fl["rho_ox"], j.cone_ox_deg, j.n_inlets_ox, j.rbar_in_ox)
            rf, sf = outer(mf, xf * o.pc, fl["rho_fuel"], ri * 1e-3 + j.t_post, j.n_inlets_fuel, j.rbar_in_fuel)
            rows += [(who, "LOx nozzle radius, mm", ri, a["R_n_mm"]), (who, "LOx inlet radius, mm", si, a["r_in_mm"]),
                     (who, "fuel nozzle radius, mm", rf, b["R_n_mm"]), (who, "fuel inlet radius, mm", sf, b["r_in_mm"])]
            for side, g, dens, visc, x, want, arm in (("LOx", d["resized"][0], fl["rho_ox"], fl["mu_ox"], xo, mo, j.rbar_in_ox),
                                                      ("fuel", d["resized"][1], fl["rho_fuel"], fl["mu_fuel"], xf, mf, j.rbar_in_fuel)):
                got = flow_with_friction(g["R_n_mm"] / 1e3, g["r_in_mm"] / 1e3, arm, g["l_in_mm"] / 1e3, g["n_inlets"], dens, visc, x * o.pc)
                cd = got / (math.pi * (g["R_n_mm"] / 1e3) ** 2 * math.sqrt(2 * dens * x * o.pc))
                rows += [(who, f"{side} flow through the final size, g/s", 1e3 * got, 1e3 * want),
                         (who, f"{side} discharge coefficient", cd, g["Cd_friction"])]
        jac = res.circuits[0]["p_in"] - res.circuits[0]["p_out"]
        f = cfg.feed
        rows += [(case, "chug gain sum", gain_sum(xo, xf, o.of, slope_of(*c, 0.02)), d["chug"]["gain_sum"]),
                 (case, "fuel feed margin, bar", (f.p_fuel_delivery - o.pc * (1 + xf) - jac - f.dp_lines_fuel) / 1e5, res.summary["fuel_p_margin"] / 1e5),
                 (case, "LOx feed margin, bar", (f.p_ox_delivery - o.pc * (1 + xo) - f.dp_lines_ox) / 1e5, res.summary["ox_p_margin"] / 1e5)]
    return rows


def type_scan_rows():
    """[(case, quantity, hand, BSEP-Sim)] of the element-count scan with drilled holes and with a shear coaxial element."""
    from bsep_sim.engine import analysis, io
    from bsep_sim.engine.config import EngineConfig
    from bsep_sim.injector import design
    base, rows = io.load(ROOT / "tests/data/designs-before-alpha-2/demo_3kN_40bar.yaml"), []
    base = base.model_copy(update=dict(losses=None, structures=None, transient=None))
    res, pc = analysis.analyze(base), base.operating.pc
    cd = dict(cd_ox=CD, cd_fuel=CD)
    blocks = {k: dict(type=k, element=dict(cd, n_holes_ox=a, n_holes_fuel=b) if k == "showerhead" else dict(cd, outer="ox") if k == "unlike_triplet" else cd) for k, (a, b) in HOLES.items()}
    blocks["shear_coax"] = dict(type="shear_coax", element=cd, layout=dict(post_wall=POST_WALL))
    for kind, block in blocks.items():
        inj = EngineConfig.model_validate(dict(base.model_dump(), injector=dict(block, n_elements=6))).injector
        for n, d in design.element_count_scan(res, COUNTS, inj).items():
            fl, e, who = d["fluids"], d["geometry"]["element"], f"{kind}, {n} elements"
            ox, fu = ((m / n, x * pc, fl["rho_" + k]) for m, x, k in ((res.mdot_ox, base.feed.dp_inj_over_pc_ox, "ox"), (res.mdot_fuel, base.feed.dp_inj_over_pc_fuel, "fuel")))
            if kind == "shear_coax":
                bore = hole(*ox, 1)
                rows += [(who, "LOx bore, mm", bore, e["ox"]["hole_d_mm"]), (who, "fuel annulus outer diameter, mm", annulus(*fu, bore + 2e3 * POST_WALL), e["fuel"]["outer_d_mm"])]
            else:
                rows += [(who, "LOx hole, mm", hole(*ox, HOLES[kind][0]), e["ox"]["hole_d_mm"]), (who, "fuel hole, mm", hole(*fu, HOLES[kind][1]), e["fuel"]["hole_d_mm"])]
    return rows


def cold_fuel_rows(temperatures=(283.15, 293.15)):
    """[(case, quantity, hand, BSEP-Sim)]: the demo engine without its cooling jacket, 60 bar fuel and 50 bar LOx delivery. The last temperature is
    the one that the changes are taken from."""
    from bsep_sim.engine import io
    from bsep_sim.engine.config import EngineConfig
    from bsep_sim.engine.hardware import freeze
    from bsep_sim.engine.offdesign import FireSetting, predict_fire
    from bsep_sim.thermochem import cea
    d = io.load(ROOT / "tests/data/designs-before-alpha-2/demo_3kN_40bar.yaml").model_dump()
    for k in ("cooling", "structures", "transient", "losses", "limits"):
        d.pop(k)
    hw = freeze(EngineConfig.model_validate(d))
    des, o, eps = hw.design, hw.config.operating, hw.config.chamber.eps
    pf, po, eta = 60e5, 50e5, 0.93
    cda_f = des.mdot_fuel / math.sqrt(2 * (RHO_1ATM[293.15] + RHO_PER_PA * 48e5) * 0.2 * des.pc)
    cda_o = des.mdot_ox / math.sqrt(2 * des.rho_ox_inj * 0.2 * des.pc)
    hand, sim, rows = {}, {}, []
    for T in temperatures:
        rho = RHO_1ATM[T]

        def cs(of, T=T):
            return cea.performance(41.4e5, of, eps, o.ipa_dfh_source, frozen=o.frozen, fuel_T=T).cstar
        hand[T] = balance(pf, po, cda_f, cda_o, rho + RHO_PER_PA * 48e5, des.rho_ox_inj, des.dp_lines_fuel / des.mdot_fuel ** 2,
                          math.pi * hw.r_t ** 2, eta, cs)
        p = predict_fire(hw, FireSetting(p_fuel_delivery=pf, p_ox_delivery=po, eta_cstar=eta, fuel_T=T), fast=True).performance
        sim[T] = (p["pc"], p["mdot_fuel"], p["mdot_ox"])
        for i, (q, u) in enumerate((("chamber pressure, bar", 1e-5), ("fuel flow, g/s", 1e3), ("LOx flow, g/s", 1e3))):
            rows.append((f"fuel at {T - 273.15:.0f} C", q, hand[T][i] * u, float(sim[T][i]) * u))
        rows.append((f"fuel at {T - 273.15:.0f} C", "O/F", hand[T][2] / hand[T][1], float(sim[T][2] / sim[T][1])))
    warm = temperatures[-1]
    for T in temperatures[:-1]:
        for q, f in (("change of fuel flow, %", lambda x: x[1]), ("change of O/F, %", lambda x: x[2] / x[1])):
            rows.append((f"{warm - 273.15:.0f} C to {T - 273.15:.0f} C", q, *(100 * (f(x[T]) / f(x[warm]) - 1) for x in (hand, sim))))
    return rows


def main():
    for title, rows in (("Element-count scan and pressure-drop trade", scan_rows()), ("Element-count scan of other elements", type_scan_rows()), ("Cold fuel", cold_fuel_rows())):
        print(f"\n{title}\n{'case':34s} {'quantity':42s} {'hand':>10s} {'BSEP-Sim':>10s}")
        for case, q, h, s in rows:
            print(f"{case:34s} {q:42s} {h:10.4f} {s:10.4f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
