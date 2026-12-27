# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Chamber-wall heat flux near the injector, from a chamber measured with LOx/ethanol and GOx/ethanol (docs/models/heat-injector-face.md, "Head-end wall"). SI units.

Bartz has no information about the injector. NASA CR-171714 Vol II (NTRS 19840003250) measured the wall flux of one water-cooled chamber with LOx/ethanol
and two injectors at 13 to 26 bar, and with gaseous oxygen and ethanol at 10 to 21 bar. The gaseous-oxygen runs read highest next to the injector. The ratio of measured to Bartz 1957 flux at its four stations upstream of the convergent is carried to the engine by
distance from the injector over chamber diameter. It multiplies the convection of the march's own gas side, and the heat then passes the same silica, coating,
film and radiation models as in the march, at the metal temperature of the march. The values are read off data/validation/bartz_aerojet_ethanol_residuals.csv (measured/predicted), which
tests/test_heat_head_end.py checks. A negative measured flux (heat leaving the calorimeter) counts as zero.
"""
from __future__ import annotations

import copy

import numpy as np

STATIONS_IN = (0.5, 2.0, 4.0, 6.0)          # printed distance from the injector face, stations R, A-3, A-2, A-1
CHAMBER_D_IN = 3.40
X_OVER_D = tuple(v / CHAMBER_D_IN for v in STATIONS_IN)
# (lowest, median, highest) measured over Bartz at R, A-3, A-2, A-1
RATIO = {
    "triplet": ((0.68, 0.93, 1.06), (1.03, 1.06, 1.12), (0.96, 1.03, 1.17), (0.97, 1.03, 1.06)),          # EDM OFO triplet, 4 runs
    "platelet": ((0.00, 0.00, 0.06), (0.00, 0.10, 0.36), (0.20, 0.36, 0.45), (0.51, 0.58, 0.70)),         # pre-atomised platelet triplet, 6 runs
    "gox": ((1.06, 1.09, 1.32), (0.59, 0.72, 0.91), (0.76, 0.88, 1.09), (0.82, 0.89, 1.15)),              # gaseous oxygen/ethanol in the same chamber, 6 runs
}


def ratio(x_over_d, injector):
    """(lowest, median, highest) measured over Bartz at x/D from the injector, linear between the stations and held beyond the first and last."""
    t = np.array(RATIO[injector])
    return tuple(np.interp(x_over_d, X_OVER_D, t[:, j]) for j in range(3))


def cylinder_end(con, tol=0.01):
    """End of the cylinder, m: the wall from the injector on stays within `tol` of the radius there. It needs no named segments, so it holds for an imported contour too."""
    x, r = np.asarray(con.x, float), np.asarray(con.r, float)
    r0 = float(con.radius(con.x_injector))
    i = np.nonzero(x >= con.x_injector - 1e-12)[0]
    off = np.nonzero(np.abs(r[i] / r0 - 1.0) > tol)[0]
    if not len(off):
        return float(x[i[-1]])
    if off[0] == 0:
        return float(con.x_injector)
    j = i[off[0]]                                   # the wall crosses the band between points j-1 and j
    lim = r0 * (1.0 + tol * np.sign(r[j] - r0))
    return float(x[j - 1] + (lim - r[j - 1]) / (r[j] - r[j - 1]) * (x[j] - x[j - 1]))


class _Scaled:
    """The innermost gas side with its convective flux times f(x)."""

    def __init__(self, gas, f):
        self.gas, self.f = gas, f

    def __getattr__(self, k):
        if k.startswith("__") or "gas" not in self.__dict__:
            raise AttributeError(k)
        return getattr(self.__dict__["gas"], k)

    def q(self, x, t_wg):
        q, flag = self.gas.q(x, t_wg)
        return self.f(x) * q, flag

    def t_drive(self, x):
        return self.gas.t_drive(x)


def through_layers(gas, f):
    """The gas side of a march with the convection of its innermost model times f(x). Coating, radiation, silica, film and roughness stay as they are."""
    inner = next((k for k in ("gas", "base") if k in gas.__dict__), None)
    if inner is None:
        return _Scaled(gas, f)
    g = copy.copy(gas)
    setattr(g, inner, through_layers(getattr(gas, inner), f))
    if inner == "base" and g.model is not None:                 # the length of a liquid film follows from the convection under it
        m = g.model = copy.copy(g.model)
        m.h_fn, m.flags = g._h, []
        m._grid(len(m.xs))
    return g


def _stations(res, end):
    """(circuit, x, q, T_wg) of the circuit with the most stations between the injector and `end`, each sorted by x."""
    x0 = res.contour.x_injector
    best = None
    for c in res.circuits:
        a = c["legs"][0].arrays()
        o = np.argsort(a["x"])
        o = o[(a["x"][o] >= x0 - 1e-9) & (a["x"][o] <= end + 1e-9)]
        if best is None or len(o) > len(best[1]):
            best = (c, a["x"][o], a["q"][o], a["T_wg"][o])
    return best


def run(res):
    """Wall flux near the injector of an analysed, jacket-cooled engine: res.head_end, summary keys head_*, one flag. A jacket that does not reach this
    wall gives a flag that says NOT CHECKED and no numbers."""
    con, cfg = res.contour, res.config
    if cfg.cooling is None:
        res.flags.append("WALL NEAR INJECTOR: NOT CHECKED. The check sets measured ratios on the heat flux of a cooling march, and this design has no cooling block")
        return None
    x0, D = con.x_injector, 2.0 * float(con.radius(con.x_injector))
    end = min(x0 + X_OVER_D[-1] * D, float(con.segments[0][2]) if con.segments and con.segments[0][0] == "cylinder" else cylinder_end(con))
    c, x, q, T = _stations(res, end)
    if len(x) < 2:
        res.flags.append(f"WALL NEAR INJECTOR: NOT CHECKED. The jacket has fewer than two stations on the first {(end - x0) * 1e3:.0f} mm from the injector, the part of the cylinder that the data cover")
        return None
    s = (x - x0) / D
    area = 2.0 * np.pi * con.radius(x)
    heat = lambda f: float(np.trapezoid(f * area, x))          # noqa: E731

    def band(injector, j):
        g = through_layers(res.gas, lambda v: float(ratio((v - x0) / D, injector)[j]))
        return np.array([g.q(float(v), float(t))[0] for v, t in zip(x, T)])

    out = dict(x=x, x_over_d=s, q_march=q, T_wg=T, bands={k: [band(k, j) for j in range(3)] for k in RATIO})
    Q0, Q = heat(q), float(c["Q"])
    S = res.summary
    S.update(head_x_end_mm=float(x[-1] * 1e3), head_x_over_d_start=float(s[0]), head_x_over_d_end=float(s[-1]), head_q_march=float(np.mean(q)), head_heat_share=Q0 / Q)
    for k, b in out["bands"].items():
        S.update({f"head_{k}_q_low": float(np.mean(b[0])), f"head_{k}_q_mid": float(np.mean(b[1])), f"head_{k}_q_high": float(np.mean(b[2])), f"head_{k}_Q_change_mid": (heat(b[1]) - Q0) / Q})
    top = np.max([b[2] for b in out["bands"].values()], axis=0)
    i = int(np.argmax(top / np.maximum(q, 1.0)))
    S.update(head_worst_q=float(top[i]), head_worst_over_march=float(top[i] / q[i]), head_worst_x_mm=float(x[i] * 1e3))
    res.head_end = out
    lo, hi = (pick(S[f"head_{k}_q_{e}"] for k in RATIO) / 1e6 for pick, e in ((min, "low"), (max, "high")))
    late = "" if s[0] < 0.01 else f". The wall upstream of {s[0]:.2f} diameters, where the injectors differ most, has no jacket and is not covered"
    label = getattr(res, "gas_side_label", "Bartz as published")
    other = "" if label == "Bartz as published" and cfg.gas_side_constant == "bartz_1957" else (
        f". The ratios were measured against Bartz 1957 and are taken here times the gas side of the march ({label}{', constant 0.0225' if cfg.gas_side_constant == 'bartz_1965' else ''})")
    res.flags.append(f"WALL NEAR INJECTOR: from {s[0]:.2f} to {s[-1]:.2f} chamber diameters from the injector the march takes {S['head_q_march'] / 1e6:.2f} MW/m2 ({Q0 / Q:.0%} of the jacket heat). A chamber measured with LOx/ethanol and GOx/ethanol "
                     f"carried over gives {lo:.2f} to {hi:.2f} MW/m2 on average, set by the injector and the state of the oxygen, and up to {S['head_worst_over_march']:.2f} times the march ({S['head_worst_q'] / 1e6:.2f} MW/m2) at x = {S['head_worst_x_mm']:.0f} mm: the wall near the injector is UNVALIDATED for this injector{late}{other} (docs/models/heat-injector-face.md)")
    return out
