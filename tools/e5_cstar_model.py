# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""E5 predicted eta_c* (bsep_sim.injector.cstar_model) next to the input 0.94, its sensitivities, and the single-element
vaporisation hand check.

Config: configs/e5_60bar_2kN_design.yaml (read only). Writes data/e5/e5_cstar_model.csv. Run: python tools/e5_cstar_model.py
Sensitivities: L* 1.0-1.4 m, element count, E_m, and a drop-size multiplier (the vaporisation term is saturated at the
Lefebvre SMD, so L* only matters for a coarser spray: the x8 rows show where). max_drop_scale is the inverse design
number: the SMD multiplier at which eta_vap falls to 0.99 at L* 1.2 m.
Hand check: for each propellant of the E5 element and E4 Fire 3, the 95 % vaporisation length from a closed form
    L95 = u0 t95,  t95 = (1 - 0.05^(2/3)) D0^2 / K,   K = 8 k/(rho_l cp) ln(1+B) (1 + 0.3 Re^0.5 Pr^(1/3))
(D^2 law, drop keeps its injection speed u0 because the drag relaxation time rho_l D^2/(18 mu) is much longer than the drop life;
Re at the injection slip speed u0 and at Re = 0 bracket the answer) against the model's L95 from the droplet integration.
"""
import csv
import math
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))
from bsep_sim.engine.analysis import analyze  # noqa: E402
from bsep_sim.engine.config import EngineConfig  # noqa: E402
from bsep_sim.injector import cstar_model as cm  # noqa: E402

CFG = ROOT / "configs" / "e5_60bar_2kN_design.yaml"
OUT = ROOT / "data" / "e5" / "e5_cstar_model.csv"


def hand_L95(liq, gas, D0, u0):
    """(L95 at Re=0, L95 at Re of the injection slip speed) from the closed form [m]."""
    t_fac = 1.0 - 0.05 ** (2.0 / 3.0)
    B = gas.cp * (gas.T - liq.T_s) / liq.h_eff
    K0 = 8.0 * gas.k / (liq.rho * gas.cp) * math.log1p(B)
    re0 = gas.rho * u0 * D0 / gas.mu
    K1 = K0 * (1.0 + 0.3 * math.sqrt(re0) * gas.pr ** (1.0 / 3.0))
    tau = liq.rho * D0 ** 2 / (18.0 * gas.mu)
    return dict(L95_re0=u0 * t_fac * D0 ** 2 / K0, L95_slip=u0 * t_fac * D0 ** 2 / K1, B=B, K0=K0, K1=K1, Re0=re0, tau_over_life=tau / (D0 ** 2 / K1))


def main():
    res = analyze(EngineConfig.model_validate(yaml.safe_load(CFG.read_text())))
    base = cm.predict_engine(res)
    rows = []

    def add(group, label, p, extra=None):
        rows.append(dict(group=group, label=label, eta_cstar=p.eta_cstar, eta_vap=p.eta_vap, eta_mix=p.eta_mix, Em=p.Em,
                         L_star=p.L_star, n_elements=p.n_elements, smd_ox_um=p.smd_ox * 1e6, smd_fuel_um=p.smd_fuel * 1e6,
                         L95_ox_mm=(p.L95_ox * 1e3 if p.L95_ox else ""), L95_fuel_mm=(p.L95_fuel * 1e3 if p.L95_fuel else ""),
                         L_eff_mm=p.L_eff * 1e3, eta_input=p.eta_input, **(extra or {})))

    add("base", "design (L* 1.2 m, 4 elements, E_m 0.945)", base)
    for ls in (1.0, 1.1, 1.2, 1.3, 1.4):
        add("L*", f"L* {ls:g} m", cm.predict_engine(res, l_star=ls))
        add("L* x8 drops", f"L* {ls:g} m, SMD x8", cm.predict_engine(res, l_star=ls, drop_scale=8.0))
    for n in (3, 4, 5, 6, 8, 12):
        try:
            add("elements", f"{n} elements", cm.predict_engine(res, n_elements=n))
        except Exception as e:  # noqa: BLE001
            print(f"n={n}: {e}")
    for Em in (0.6, 0.7, 0.8, 0.9, 0.945, 1.0):
        add("E_m", f"E_m {Em:g}", cm.predict_engine(res, Em=Em))
    for s in (1, 2, 4, 6, 8, 10, 20):
        add("SMD scale", f"SMD x{s}", cm.predict_engine(res, drop_scale=s))
    lim99 = cm.max_drop_scale(res, 0.99)
    lim95 = cm.max_drop_scale(res, 0.95)
    with open(OUT, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)

    print("E5 design:", {k: (round(v, 5) if isinstance(v, float) else v) for k, v in base.as_dict().items() if k != "flags"})
    for r in rows:
        print(f"{r['group']:12s}{r['label']:42s} eta {r['eta_cstar']:.4f} vap {r['eta_vap']:.4f} mix {r['eta_mix']:.4f} "
              f"SMD {r['smd_ox_um']:.1f}/{r['smd_fuel_um']:.1f} um")
    print(f"max SMD multiplier for eta_vap >= 0.99: {lim99}; >= 0.95: {lim95}")

    # ---- hand check
    fl, gi, go, mo, mf = cm.element_geometries(res)
    from bsep_sim.injector import swirl as sw
    o = res.config.operating
    gas = cm.chamber_gas(res)
    ox = cm.liquid_lox(fl["T_ox"], o.pc + fl["dp_ox"], o.pc)
    fu = cm.liquid_ipa(fl["T_fuel"], o.pc + fl["dp_fuel"], o.pc)
    ri = sw.analyze(gi, fl["rho_ox"], fl["dp_ox"], fl["mu_ox"], model="friction")
    rf = sw.analyze(go, fl["rho_fuel"], fl["dp_fuel"], fl["mu_fuel"], model="friction")
    print("\nHAND CHECK (95 % vaporisation length, mm): bracket [Re=0 form, slip-Re form] vs droplet integration")
    A_c, L_eff = cm._contour_lengths(res.contour)
    cases = []
    for name, liq, r, dp, key in (("E5 LOx", ox, ri, fl["dp_ox"], "ox"), ("E5 IPA", fu, rf, fl["dp_fuel"], "fuel")):
        D = cm.smd_lefebvre(r.film_thickness, r.half_angle_exit_deg, liq.sigma, liq.mu, liq.rho, gas.rho, dp)
        u0 = math.sqrt(2 * dp / liq.rho) * math.cos(math.radians(r.half_angle_exit_deg))
        h = hand_L95(liq, gas, D, u0)
        cases.append((name, liq, D, u0, h, getattr(base, "L95_" + key)))
    for name, liq, D, u0, h, Lm in cases:
        print(f"{name}: D {D*1e6:.1f} um u0 {u0:.1f} m/s B {h['B']:.1f} Re0 {h['Re0']:.0f} tau/life {h['tau_over_life']:.1f}  "
              f"hand {h['L95_slip']*1e3:.2f}-{h['L95_re0']*1e3:.2f} mm  model {Lm*1e3 if Lm else float('nan'):.2f} mm")

    import validate_injector_cstar_e4 as v4
    import e4_regen_case as e4c
    con = e4c.geometry()[0]
    r3 = v4.rows()["Fire 3"]
    p3, _, _ = v4.predict_fire(r3, con=con)
    print(f"E4 Fire 3 model L95 ox {p3.L95_ox*1e3:.1f} fuel {p3.L95_fuel*1e3:.1f} mm (hand check for E4 is in tests)")


if __name__ == "__main__":
    main()
