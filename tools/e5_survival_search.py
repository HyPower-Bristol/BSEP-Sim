# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Search for the coolest 60 bar E5 wall on clean burnt gas (docs/e5/survival-60bar.md): channel height profile, channel angle profile,
contraction, throat radius, thrust, channel finish. Fixed: IN718, 0.8 mm liner, 1.5 mm true channel width, channel height >= h_min,
rib >= 1.1 mm normal at the throat, 2 kN unless stated, L* 1.2 m, 90 bar(g) IPA, no film.
Pressure limit: 91 - 72 (Pc + injector) - 1.67 manifold - 1.5 x jacket dP - 1.48 injector-Cd allowance >= 0.
IPA properties come from a table of the same model for speed (checked against the direct model in main)."""
import math
import sys
import warnings
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tools")]
warnings.filterwarnings("ignore")
import numpy as np  # noqa: E402
TAB = {"SST": "data/gas_side/clean_gas_SST_2026-12-14.csv", "SA": "data/gas_side/clean_gas_SA_2026-12-14.csv",
       "JPLmed": "data/gas_side/jpl_matched_median_2026-12-16.csv", "JPLmax": "data/gas_side/jpl_matched_highest_2026-12-16.csv"}
MANIFOLD, CD_ALLOW, RIB = 1.67, 1.48, 1.1e-3


class TableIPA:
    """regen.IPACoolant on a 5 K x 5 bar grid, bilinear; wall states above the grid are clamped (Dittus-Boelter does not use them)."""
    T, p, A = np.arange(285.0, 601.0, 5.0), np.arange(60.0, 111.0, 5.0) * 1e5, None
    flags, extrapolated_calls = set(), 0

    def __init__(self):
        if TableIPA.A is None:
            from bsep_sim.heat import regen
            c = (getattr(regen, "_IPA0", None) or regen.IPACoolant)()
            TableIPA.A = np.array([[[getattr(s, k) for k in ("rho", "h", "cp", "mu", "k")] for s in (c.state_Tp(float(t), float(q)) for t in self.T)]
                                   for q in self.p])

    def _iso(self, p):
        i = min(max(int((p - self.p[0]) // 5e5), 0), len(self.p) - 2)
        a = (p - self.p[i]) / 5e5
        return (1 - a) * self.A[i] + a * self.A[i + 1]

    def _st(self, T, p, B):
        from types import SimpleNamespace
        j = min(max(int((T - 285.0) // 5.0), 0), len(self.T) - 2)
        b = min((T - self.T[j]) / 5.0, 1.0)
        v = (1 - b) * B[j] + b * B[j + 1]
        return SimpleNamespace(T=T, p=p, **dict(zip(("rho", "h", "cp", "mu", "k"), map(float, v))))

    def state_Tp(self, T, p):
        return self._st(T, p, self._iso(p))

    def state_ph(self, p, h):
        B = self._iso(p)
        if not B[0, 1] <= h <= B[-1, 1]:
            raise ValueError("coolant leaves the property table")
        return self._st(float(np.interp(h, B[:, 1], self.T)), p, B)


def config(hx, hts, *, n=None, cr=5.0, r1=4.0, conv=30.0, thrust=2000.0, of=1.5, ra=None, um=0.0, gas="SA", scale=1.0, stations=100, l_star=1.2, pc=60,
           wall=0.8e-3, w_n=1.5e-3, p_del=90.0, split=None, liner="IN718_wrought_Haynes"):
    """hx: angle or [(x/r_t, deg)]; hts: [(x/r_t, m)]."""
    import e5_layout_report as lr
    import e5_real_shapes as rs
    import e5_stage_d_highpc as sd
    hp = hx if isinstance(hx, list) else [(-40.0, float(hx)), (10.0, float(hx))]
    h0 = float(np.interp(0.0, *zip(*hp)))
    d = sd.make_config(**{**lr.BASE, "pc_bar": pc, "of": of, "helix": h0, "passes": 1, "thrust": thrust, "contraction": cr, "l_star": l_star, "wall": wall, "w_n": w_n})
    d["structures"] = None
    d["liner"] = liner
    d["chamber"].update(r1_over_rt=r1, theta_conv_deg=conv)
    c = d["cooling"][0]
    g = rs.gable(max(a for _, a in hp))
    xs = np.linspace(hp[0][0], hp[-1][0], 60)
    c.update(ra=(13.5e-6 if g else 16.3e-6) if ra is None else ra, roof_gable_deg=g, corner_fillet=0.2e-3, n_stations=stations)
    c["height"]["points"] = [list(map(float, p)) for p in hts]
    c["width"]["points"] = [[float(x), w_n / math.cos(math.radians(float(np.interp(x, *zip(*hp)))))] for x in xs]
    if isinstance(hx, list):
        c["helix_points"] = [list(map(float, p)) for p in hx]
    if split:
        c["split_outside"] = [float(v) for v in split]
    if n:
        c["n_channels"] = n
    d["feed"]["p_fuel_delivery"] = p_del * 1e5 + 101325
    d["gas_side"] = dict(scale=scale, ratio_table=TAB.get(gas)) if gas != "2.3x" else dict(scale=0.247)
    if um:
        d["deposit"] = dict(thickness=um * 1e-6, conductivity=0.62)
    return d


def run(d, fast=True):
    from bsep_sim.engine.analysis import analyze
    from bsep_sim.engine.config import EngineConfig
    from bsep_sim.heat import regen
    if not hasattr(regen, "_IPA0"):
        regen._IPA0 = regen.IPACoolant
    regen.IPACoolant = TableIPA if fast else regen._IPA0
    try:
        r = analyze(EngineConfig.model_validate(d))
    finally:
        regen.IPACoolant = regen._IPA0
    q = r.circuits[0]
    a = q["legs"][0].arrays()
    dp = (q["p_in"] - q["p_out"]) / 1e5
    i = int(a["T_wg"].argmax())
    rib = min(q["channels"].section(float(x), float(r.contour.radius(x)))[4] for x in a["x"])
    p_need = d["operating"]["pc"] / 1e5 * 1.2
    return dict(T=float(a["T_wg"][i]), x_mm=1e3 * float(a["x"][i]), Twc=float(a["T_wc"].max()), Tout=float(q["T_out"]), dp=dp, rib_mm=1e3 * rib,
                margin=d["feed"]["p_fuel_delivery"] / 1e5 - p_need - dp - MANIFOLD,
                stress=d["feed"]["p_fuel_delivery"] / 1e5 - p_need - 1.5 * dp - MANIFOLD - CD_ALLOW,
                isp=float(r.summary["isp_sl_div"]), n=q["channels"].n, rt=r.contour.r_t, Q=float(q["Q"]) / 1e3, arr=a, vmax=float(a["velocity"].max()))


def wall2d(d, xs_mm, fast=True):
    """2-D conduction (tools/verify_wall2d.py, cooled 1.0 mm closeout) hot-wall maximum at each station: [(x, 1-D T_wg, 2-D max over channel, over rib)].
    Planar cell: it leaves out the cylindrical spreading of the 1-D liner, so it reads up to about 16 K high at the throat."""
    import verify_wall2d as w2
    from bsep_sim.engine.analysis import analyze
    from bsep_sim.engine.config import EngineConfig
    from bsep_sim.heat import regen
    if not hasattr(regen, "_IPA0"):
        regen._IPA0 = regen.IPACoolant
    regen.IPACoolant = TableIPA if fast else regen._IPA0
    try:
        r = analyze(EngineConfig.model_validate(d))
    finally:
        regen.IPACoolant = regen._IPA0
    q = r.circuits[0]
    a, ch, out = q["legs"][0].arrays(), q["channels"], []
    for xm in xs_mm:
        i = int(abs(a["x"] - xm * 1e-3).argmin())
        x = float(a["x"][i])
        w, h, t, _, b, *_ = ch.section(x, float(r.contour.radius(x)))
        o, *_ = w2.solve_cell(r.gas, x, r.liner.conductivity, w, b, t, h, float(a["h_c"][i]), float(a["T_b"][i]), 1.0e-3)
        out.append((round(1e3 * x, 1), round(float(a["T_wg"][i])), round(o["T_wg_at_channel"]), round(o["T_wg_at_rib"]), round(1e3 * b, 2)))
    return out


def show(tag, r):
    print(f"{tag:46s} T {r['T']:.0f} at {r['x_mm']:.0f} mm  Twc {r['Twc']:.0f}  Tout {r['Tout']:.0f}  dp {r['dp']:.1f}  stress margin {r['stress']:+.1f}  "
          f"n {r['n']}  rib {r['rib_mm']:.2f}  Isp {r['isp']:.1f}  Q {r['Q']:.0f} kW  v {r['vmax']:.0f}", flush=True)


if __name__ == "__main__":
    import time
    base = [(-40, 3e-3), (-6, 3e-3), (0, 1.5e-3), (5, 3e-3)]
    for g in ("SA",):
        d = config(58, base, gas=g)
        for f in (True, False):
            t = time.time(); r = run(d, f); show(f"58 deg linear-in-x heights {g} fast={f} {time.time() - t:.1f}s", r)
