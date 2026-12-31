# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Design macros: named moves that change several config fields together. Variable path "@helix.angle" = macro `helix`,
parameter `angle`; fixed parameters go in the spec's `macros:` block. Register more with @macro(...). A macro gets the
design dict (edited in place), its parameters and a context that can build the contour (for r_t and wall radii)."""
from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

REQUIRED = object()
MACROS = {}


@dataclass
class Macro:
    name: str
    label: str
    order: int
    params: dict          # name -> (default or REQUIRED, label, unit)
    fn: object


def macro(name, label, order, params):
    def reg(fn):
        MACROS[name] = Macro(name, label, order, params, fn)
        return fn
    return reg


class Ctx:
    def __init__(self, d):
        self.d, self._con = d, None

    @property
    def contour(self):
        if self._con is None:
            from bsep_sim.engine.analysis import analyze
            from bsep_sim.engine.config import EngineConfig
            self._con = analyze(EngineConfig.model_validate({**self.d, "cooling": None, "losses": None, "structures": None}), run_regen=False).contour
        return self._con


def _circuit(d, p):
    try:
        return d["cooling"][int(p["circuit"])]
    except (KeyError, IndexError, TypeError):
        raise ValueError("macro needs a cooling circuit (cooling.<circuit>)") from None


def _n_legs(k):
    return {"single": 1, "up_and_back": 2}.get(k.get("layout", "single"), k.get("passes", 3))


def gable_deg(helix, overhang=45.0):
    """Roof gable that brings both facets of a vertically built channel to the overhang limit."""
    s = math.sin(math.radians(helix))
    return 0.0 if 90 - helix >= overhang else math.degrees(math.acos(math.cos(math.radians(overhang)) / s))


@macro("helix", "Channel helix angle with its consequences", 1,
       {"angle": (REQUIRED, "Helix angle", "deg"), "min_rib": (REQUIRED, "Minimum rib at the throat (normal to the channel)", "m"),
        "true_width": (None, "True (normal) channel width. The default is the config's at the throat", "m"),
        "overhang_deg": (45.0, "Printable overhang limit for the roof gable", "deg"), "circuit": (0, "Cooling circuit", "")})
def helix(d, p, ctx):
    k = _circuit(d, p)
    old = math.cos(math.radians(k.get("helix_deg", 0.0)))
    w_n = p["true_width"] or k["width"]["throat"] * old
    a = math.radians(p["angle"])
    w = w_n / math.cos(a)
    k["helix_deg"], k["helix_points"] = float(p["angle"]), None
    for s in ("chamber", "throat", "exit"):
        k["width"][s] = w
    if k["width"].get("points"):
        k["width"]["points"] = [[x, w] for x, _ in k["width"]["points"]]
    legs = _n_legs(k)
    n = int(2 * math.pi * (ctx.contour.r_t + k["wall"]["throat"]) * math.cos(a) / (w_n + p["min_rib"])) // legs * legs
    if n < legs:
        raise ValueError(f"helix {p['angle']:.1f} deg: no channel fits at the throat with a rib of {p['min_rib'] * 1e3:.2f} mm")
    k["n_channels"] = n
    k["roof_gable_deg"] = gable_deg(p["angle"], p["overhang_deg"])


@macro("height_profile", "Channel height profile: pinched at the throat, open away from it", 2,
       {"h_throat": (REQUIRED, "Height over the throat plateau", "m"), "h_far": (REQUIRED, "Height away from the throat", "m"),
        "a": (REQUIRED, "Plateau start, x / r_t (< 0)", ""), "b": (REQUIRED, "Plateau end, x / r_t", ""),
        "ramp": (1.2, "Ramp length either side, x / r_t", ""), "x_start": (-40.0, "Profile start, x / r_t", ""), "circuit": (0, "Cooling circuit", "")})
def height_profile(d, p, ctx):
    a, b, r = p["a"], p["b"], p["ramp"]
    if not (p["x_start"] < a - r and a < b):
        raise ValueError(f"height profile needs x_start < a - ramp and a < b (a {a:.2f}, b {b:.2f}, ramp {r:.2f})")
    _circuit(d, p)["height"]["points"] = [[p["x_start"], p["h_far"]], [a - r, p["h_far"]], [a, p["h_throat"]], [b, p["h_throat"]], [b + r, p["h_far"]]]


@macro("split", "Channel split positions from a minimum rib", 3,
       {"min_rib": (REQUIRED, "Minimum rib after the split (normal)", "m"), "margin": (0.0, "Extra distance from the throat, x / r_t", ""),
        "circuit": (0, "Cooling circuit", "")})
def split(d, p, ctx):
    k = _circuit(d, p)
    con, a = ctx.contour, math.radians(k.get("helix_deg", 0.0))
    w_n = k["width"]["throat"] * math.cos(a)
    from bsep_sim.engine.analysis import build_channels
    from bsep_sim.engine.config import EngineConfig
    v = EngineConfig.model_validate(d).cooling[int(p["circuit"] or 0)]
    ch, xs = build_channels(v, con), np.union1d(np.linspace(con.x_injector, con.x_exit, 1201), 0.0)
    # the rib after the split with the width and wall of each place, a channel is wider away from the throat
    rib = np.array([math.pi * (con.radius(x) + ch.wall(x)) * math.cos(a) / k["n_channels"] - ch.width(x) * math.cos(a) for x in xs]) - p["min_rib"]
    i0 = int(np.searchsorted(xs, 0.0))
    if rib[i0] >= 0:
        raise ValueError("the throat rib already allows a split: use more channels")
    lo, hi = np.flatnonzero(rib[:i0 + 1] < 0)[0], i0 + np.flatnonzero(rib[i0:] < 0)[-1]      # the outermost places on each side where it is too thin
    x1 = con.x_injector if lo == 0 else float(np.interp(0.0, rib[[lo, lo - 1]], xs[[lo, lo - 1]]))
    x2 = con.x_exit if hi == len(xs) - 1 else float(np.interp(0.0, rib[[hi, hi + 1]], xs[[hi, hi + 1]]))
    k["split_outside"] = (x1 / con.r_t - p["margin"], x2 / con.r_t + p["margin"])


@macro("finish_ra", "Channel surface finish", 4, {"ra_um": (REQUIRED, "Arithmetic roughness Ra", "um"), "circuit": (0, "Cooling circuit", "")})
def finish_ra(d, p, ctx):
    _circuit(d, p)["ra"] = p["ra_um"] * 1e-6


@macro("extension", "Bolt-on nozzle extension on the config's own nozzle", 0,
       {"eps": (None, "Area ratio at the new exit (must exceed the config's)", ""),
        "length": (None, "Added length in place of an area ratio (conical, parabola)", "m"),
        "shape": ("conical", "conical | parabola | bell", ""),
        "alpha_deg": (None, "Conical half-angle (None = tangent to the exit angle)", "deg"),
        "theta_e_deg": (None, "Bell: new exit wall angle", "deg"),
        "length_fraction": (0.5, "Bell: length between the tangent cone (0) and a cone at the exit angle (1)", "")})
def extension(d, p, ctx):
    """Replace the config's nozzle by the same nozzle plus an extension (bsep_sim.nozzle.extension): the throat is frozen at the
    config's own (thrust-sized at the config's area ratio), the extended contour becomes an imported contour with its divergence
    efficiency given, and the cooling channels are frozen by axial position. Thrust, Isp and separation then follow the extension.
    Variables: @extension.eps, @extension.length, @extension.alpha_deg, @extension.theta_e_deg, @extension.length_fraction."""
    from bsep_sim.engine.config import EngineConfig
    from bsep_sim.nozzle import extension as ex
    con = ctx.contour
    cfg = EngineConfig.model_validate(d)
    ch = ex.NozzleChange(kind="extend", shape=p["shape"], eps=p["eps"], length=p["length"], alpha_deg=p["alpha_deg"],
                         theta_e_deg=p["theta_e_deg"], length_fraction=p["length_fraction"], cooling="radiation", emissivity=0.85)
    geo = ex.extend_geometry(con, ch, p["eps"])
    from bsep_sim.nozzle import performance as pf
    lam0 = 0.5 * (1.0 + math.cos(ex.exit_angle(con)))
    if cfg.chamber.divergent == "parabola" and not cfg.chamber.contour_xr:
        try:
            lam0 = pf.divergence_efficiency_sp125(cfg.chamber.l_frac, cfg.chamber.eps)
        except ValueError:
            pass
    lam, _ = ex.lambda_for(lam0, ex.exit_angle(con), geo.theta_end)
    cfg2 = ex.config_with_contour(cfg.model_copy(update=dict(chamber=cfg.chamber.model_copy(update=dict(thrust=None, r_t=con.r_t)))),
                                  con.r_t, geo.contour, lam=lam)
    d.clear()
    d.update(cfg2.model_dump())
    ctx._con = None


def apply_macros(d, fixed, values):
    """fixed: spec.macros {name: {param: value}}; values: {"name.param": value} from variables."""
    names = {*fixed, *(k.partition(".")[0] for k in values)}
    ctx = Ctx(d)
    for name in sorted(names, key=lambda n: MACROS[n].order):
        m = MACROS[name]
        p = {k: v[0] for k, v in m.params.items()}
        p.update(fixed.get(name, {}))
        p.update({k.partition(".")[2]: v for k, v in values.items() if k.partition(".")[0] == name})
        miss = [k for k, v in p.items() if v is REQUIRED]
        if miss:
            raise ValueError(f"macro {name}: missing parameter(s) {miss}")
        m.fn(d, p, ctx)


def check_macros(fixed, var_paths):
    for name, params in fixed.items():
        if name not in MACROS:
            raise ValueError(f"macros: unknown macro '{name}'; available: {sorted(MACROS)}")
        bad = set(params) - set(MACROS[name].params)
        if bad:
            raise ValueError(f"macros.{name}: unknown parameter(s) {sorted(bad)}. It has {sorted(MACROS[name].params)}")
    used = {*fixed, *(v[1:].partition(".")[0] for v in var_paths if v.startswith("@"))}
    for name in used:
        have = set(fixed.get(name, {})) | {v[1:].partition(".")[2] for v in var_paths if v.startswith(f"@{name}.")}
        miss = [k for k, v in MACROS[name].params.items() if v[0] is REQUIRED and k not in have]
        if miss:
            raise ValueError(f"macro {name} needs {miss}: give them in `macros.{name}` or as variables")


def list_macros():
    return [dict(name=m.name, label=m.label, params=[dict(name=k, default=None if v[0] is REQUIRED else v[0], required=v[0] is REQUIRED, label=v[1], unit=v[2])
                                                     for k, v in m.params.items()]) for m in sorted(MACROS.values(), key=lambda m: m.order)]
