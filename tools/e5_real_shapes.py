# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""E5 spiral-angle choice with printable channel shapes and measured LPBF roughness (docs/e5/printable-channels.md).

Shapes (vertical build): the down-facing channel wall lies 90 - helix deg from the build plate. Below 45 deg it needs a gable of
acos(cos 45 / sin helix) to bring both facets to 45 deg. Area-preserving gable, 0.2 mm corner fillets.
Roughness: Ra measured by CT on LPBF IN718 channels (Snyder et al. 2016 Table 2): 45 deg build 16.3 um, horizontal teardrop 13.5 um,
vertical 8.4 um. ks from Stimpson et al. 2016 Eq 9. Their channels are 0.5-1.3 mm; E5's are 1.5-2.0 mm.
Coolant h: smooth Dittus-Boelter = no credit for roughness (base). 'DS' = Dipprey-Sabersky 1963 sand-grain form as given by
Ceglie 2026 (primary not held), a sensitivity only: their sand grains, and Pr 1.2-5.9 against 10-40 here.
Gas side: 2.3x basis; clean-gas CFD SST and SA (tools/compare_gas_side.py); each with and without a 30 um PDMS layer.
Grid 100 stations. Writes data/e5/e5_real_shapes.csv."""
import math
import sys
import warnings
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tools")]
warnings.filterwarnings("ignore")
import pandas as pd  # noqa: E402

MANIFOLD = 1.67      # bar, predicted real-ring loss (data/e5/e5_feed_budget.csv), not in the march


def gable(helix):
    s = math.sin(math.radians(helix))
    return 0.0 if 90 - helix >= 45 else math.degrees(math.acos(math.cos(math.radians(45)) / s))


def shapes():
    out = [("65 rectangle, smooth (old baseline)", 65, 1, 0.0, 0.0, None)]
    for hx, p in ((65, 1), (60, 1), (55, 1), (50, 1), (45, 1), (40, 1), (30, 1), (30, 2), (40, 2)):
        g = gable(hx)
        out.append((f"{hx} deg, {p}-pass, {'teardrop' if g else 'square, filleted'}", hx, p, g, 0.2e-3, 13.5e-6 if g else 16.3e-6))
    out += [("65 deg, 1-pass, teardrop, Ra 8.4 um", 65, 1, gable(65), 0.2e-3, 8.4e-6), ("30 deg, 1-pass, square, Ra 8.4 um", 30, 1, 0.0, 0.2e-3, 8.4e-6)]
    return out


def run(job):
    (name, hx, p, g, r, ra), gas, pdms, hc = job
    import compare_gas_side as cg
    import e5_layout_report as lr
    import e5_stage_d_highpc as sd
    from bsep_sim.engine.analysis import analyze
    from bsep_sim.engine.config import EngineConfig
    from bsep_sim.heat import regen
    db = getattr(regen, "_h_db0", regen.h_dittus_boelter)
    regen._h_db0 = db
    regen.BartzGas, scale = cg._BG, 0.247 if gas == "2.3x" else 1.0
    if gas in ("SST", "SA"):
        h = pd.read_csv(cg.D / "results/h_g_T0_basis.csv").dropna()
        x = h.x_mm.to_numpy() / 1e3
        k = x >= x.min() + 5e-3
        cg.CFDGas.table = (x[k], (cg.FLOW * h[f"h_W_m2K_G2_{gas}"]).to_numpy()[k], h.T_wall_K.to_numpy()[k])
        regen.BartzGas = cg.CFDGas

    def h_ds(c):
        e = max(0.0, 18 * ra / c["Dh"] - 0.05) if ra else 0.0
        if e == 0:
            return db(c)
        cf = regen.colebrook(c["Re"], e) / 8
        st = cf / (1 + math.sqrt(cf) * (5.19 * (c["Re"] * math.sqrt(cf) * e) ** 0.2 * c["Pr"] ** 0.44 - 8.48))
        return max(st * c["Re"] * c["Pr"] * c["bulk"].k / c["Dh"], db(c))
    regen.h_dittus_boelter = h_ds if hc == "DS" else db
    d = sd.make_config(**{**lr.BASE, "helix": float(hx), "passes": p})
    d["structures"] = None
    c = d["cooling"][0]
    c.update(ra=ra, roof_gable_deg=g, corner_fillet=r, n_stations=100)
    if pdms:
        d["deposit"] = dict(thickness=30e-6, conductivity=0.62)
    row = dict(shape=name, helix=hx, passes=p, n_channels=c["n_channels"], gable_deg=g, ra_um=1e6 * (ra or 0), gas=gas, pdms=pdms, h=hc)
    try:
        s = analyze(EngineConfig.model_validate(d), gas_scale=scale)
        q = s.circuits[0]
        dp = (q["p_in"] - q["p_out"]) / 1e5
        m = float(s.summary["fuel_p_margin"]) / 1e5 - MANIFOLD
        row.update(T_wg_max=float(s.summary["T_wg_max"]), T_wc_max=float(s.summary["T_wc_max"]), dp_bar=dp, T_out=float(q["T_out"]), margin_81=m, margin_91=m + 10)
    except (RuntimeError, ValueError) as e:
        row["error"] = str(e)[:100]
    return row


def main():
    jobs = [(s, g, p, "DB") for s in shapes() for g in ("2.3x", "SST", "SA") for p in (False, True)]
    jobs += [(s, g, False, "DS") for s in shapes()[1:] for g in ("2.3x", "SA")]
    with ProcessPoolExecutor(6) as ex:
        d = pd.DataFrame(list(ex.map(run, jobs)))
    d.to_csv(ROOT / "data/e5/e5_real_shapes.csv", index=False)
    b = d[d.h == "DB"].copy()
    b["k"] = b.gas + b.pdms.map({False: "", True: "+P"})
    order = [s[0] for s in shapes()]
    print(b.pivot_table(index="shape", columns="k", values="T_wg_max").reindex(order).round(0).to_string())
    o = b[~b.pdms].pivot_table(index="shape", columns="gas", values=["dp_bar", "margin_81", "margin_91"]).reindex(order)
    print(o.round(1).to_string())
    e = d[d.h == "DS"].pivot_table(index="shape", columns="gas", values="T_wg_max").reindex(order)
    print("with Dipprey-Sabersky credit"); print(e.round(0).to_string())
    if "error" in d:
        print(d[d.error.notna()][["shape", "gas", "pdms", "h", "error"]].to_string())


if __name__ == "__main__":
    main()
