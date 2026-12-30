# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Hand-formula strength checks of the mount (config `mount`) and the scalloped flange (`body.scallop`). UNVALIDATED: nothing here is compared with a test.

Factors: NASA JSC 65828 Rev. A, Table 3.3.1.2-1 (protoflight: yield 1.25, ultimate 1.4) with the 1.15 fitting factor of 3.3.1.11; pressure on the
flange takes the pressurised-component factors of its Table 3.3.1.6-1 (proof 1.5, burst 2.5), as structures/survival.py does.
Allowables: shear 0.55 and bearing 1.5 times the tensile value, the lowest of the approximations of NASA RP-1228 (Barrett 1990, Fastener Design Manual).
Formulas: lug net section, shear-out and bearing (RP-1228), beam bending and shear, Euler column with the Johnson parabola for short ones (Bruhn 1973,
ch. C2). Loads are statics only and shared as the page says. A missing input reads NOT CHECKED. Rows are [check, verdict, detail]. SI units unless named."""
import math

import numpy as np

from bsep_sim.cad import body, mounts

PASS, FAIL, NOT = "PASS", "FAIL", "NOT CHECKED"
FS_YIELD, FS_ULT, FITTING = 1.25, 1.4, 1.15
SHEAR, BEARING = 0.55, 1.5


def row(name, margin, detail="", missing=()):
    """One verdict. With inputs missing a failure still shows, but nothing passes."""
    if margin is not None and margin < 0:
        return [name, FAIL, f"margin {margin:.2f}{detail}"]
    if missing:
        return [name, NOT, "needs " + ", ".join(missing)]
    if margin is None:
        return [name, NOT, detail]
    return [name, PASS, ("margin over 100" if margin > 100 else f"margin {margin:.2f}") + detail]


def strength(name, stress, mat, kind=1.0, missing=()):
    """Margin of a limit stress against mat = (yield, ultimate), Pa. kind: 1 normal, SHEAR or BEARING."""
    if mat is None or None in mat:
        return row(name, None, missing=list(missing))
    if stress <= 0:
        return row(name, math.inf, missing=missing)
    margin = min(kind * mat[0] / (FS_YIELD * FITTING * stress), kind * mat[1] / (FS_ULT * FITTING * stress)) - 1
    return row(name, margin, f", {stress / 1e6:.0f} MPa at limit load", missing)


def column(sigma, E, Fy, L, r_gyration):
    """Margin of a pin-ended column under compressive limit stress sigma: Euler, or Johnson's parabola where it is short."""
    slender = L / r_gyration
    crit = math.pi ** 2 * E / slender ** 2 if slender >= math.sqrt(2 * math.pi ** 2 * E / Fy) else Fy - (Fy * slender / (2 * math.pi)) ** 2 / E
    return crit / (FS_ULT * FITTING * sigma) - 1


def printed_material(cfg, T):
    """(yield, ultimate) of the printed body at T, Pa, or None where T is blank or outside the data."""
    from bsep_sim.engine.config import Structures
    from bsep_sim.structures.survival import Props
    if T is None:
        return None
    cfg = cfg if cfg.structures else cfg.model_copy(update=dict(structures=Structures()))
    try:
        P = Props(cfg, cfg.structures.printed)
        got = P.Sy(T), P.Su(T)
        return None if P.take() else got
    except ValueError:
        return None


def pressure(cfg):
    """(flange pressure Pa gauge, seal diameter m) or (None, None) and the names of what is missing."""
    from bsep_sim.structures.survival import circuit_meop
    s = cfg.structures
    p, seal, missing = None, None, []
    try:
        p = circuit_meop(cfg, cfg.cooling[0].coolant)[0]
    except (ValueError, AttributeError, TypeError):
        missing.append("structures.meop_g or a feed block")
    if s is None or s.flange is None:
        missing.append("structures.flange (design file)")
    else:
        seal = s.flange.seal_diameter
    return p, seal, missing


def lug_loads(P, spec, F):
    """[(axial, radial, tangential)] N at each lug eye, the largest of each over the swing, and what is missing."""
    kind, g, n = spec["type"], mounts.layout(P, spec), spec["count"]
    if kind == "lugs":
        return [(F / n, 0.0, 0.0)], ()
    if kind == "struts":
        top = -P["flange"]["t"] - spec["rise"] * 1e3
        R = max(spec["frame_radius"] * 1e3, P["flange"]["R"] + spec["rod_d"] * 500)
        return [(F / n, F / n * abs(R - g["eye"]) / (g["uc"] - top), 0.0)], ()
    if kind not in mounts.TVC:
        return [], ()
    act = spec.get("actuator_force")
    out = [tuple((act or 0.0) * np.max(np.abs(mounts.actuator_directions(P, spec)), axis=0))]
    return out, () if act else ("mount.actuator_force",)


def check_mount(P, spec, cfg, thrust):
    """Rows for the Mounting page. thrust: N, before mount.load_factor."""
    kind, g = spec["type"], mounts.layout(P, spec)
    F = thrust * spec["load_factor"]
    T_print = spec.get("temperature")
    printed = printed_material(cfg, T_print)
    no_print = () if printed else ("mount.temperature inside the material data",)
    part = (spec.get("part_yield"), spec.get("part_uts"))
    no_part = tuple(f"mount.{k}" for k in ("part_yield", "part_uts") if not spec.get(k))
    E = spec.get("part_E")
    bore, web = spec["bore"], spec["lug_t"]
    out = []
    loads, no_load = lug_loads(P, spec, F)
    if loads:
        Pa, Pr, Pt = loads[0]
        eye = math.hypot(Pa, Pr, Pt)
        miss = no_print + no_load
        out += [strength("Lug eye, net tension", eye / (bore * web), printed, 1.0, miss),
                strength("Lug eye, shear-out", eye / (bore * web), printed, SHEAR, miss),
                strength("Lug eye, bearing", eye / (bore * web), printed, BEARING, miss)]
        lo, hi = body.limits(P)
        u0, u1 = max(g["uc"] - 3 * g["reach"], lo), min(g["uc"] + 1.5 * bore * 1e3, hi)
        H, t, arm = (u1 - u0) / 1e3, 1.8 * web, g["reach"] / 1e3
        ecc = abs(g["uc"] - (u0 + u1) / 2) / 1e3
        normal = Pr / (H * t) + 6 * (Pa * arm + Pr * ecc) / (t * H ** 2) + 6 * Pt * arm / (H * t ** 2)
        out.append(strength("Lug root on the wall", math.hypot(normal, math.sqrt(3) * (Pa + Pt) / (H * t)), printed, 1.0, miss))
        d_pin = 0.96 * bore
        out.append(strength("Pin through the lug, double shear", eye / (2 * math.pi * d_pin ** 2 / 4), part if not no_part else None, SHEAR, no_part + no_load))
        out.append(["Chamber wall under the lugs", NOT, "no method here for a point load on the channel closeout"])
    if kind in ("struts",) + mounts.TVC:
        force = loads[0] and math.hypot(*loads[0]) if kind == "struts" else spec.get("actuator_force")
        name = "Strut" if kind == "struts" else "Actuator rod"
        d, L = spec["rod_d"], mounts.link_length(P, spec) / 1e3
        miss = no_part + (() if force else ("mount.actuator_force",)) + (() if E else ("mount.part_E",))
        sigma = (force or 0.0) / (math.pi * d ** 2 / 4)
        out.append(strength(name + ", direct stress", sigma, part if not no_part else None, 1.0, miss))
        margin = column(sigma, E, part[0], L, d / 4) if E and part[0] and sigma else None
        out.append(row(name + ", buckling", margin, f", {L * 1e3:.0f} mm between pins", miss))
    if kind == "plate":
        f, n = P["flange"], spec["count"]
        Ro = mounts.plate_radius(P, spec)
        arm = (Ro - bore * 1e3 - f["pcd"]) / 1e3
        b, t = min(1.8 * bore, 2 * math.pi * f["pcd"] / 1e3 / n), spec["plate_t"]
        out.append(strength("Thrust plate, bending out to a frame bolt", 6 * F / n * arm / (b * t ** 2), part if not no_part else None, 1.0, no_part))
        out.append(["Frame bolts and the bulkhead", NOT, "vehicle parts with no defined size or grade"])
    if kind == "gimbal":
        f, T, d = P["flange"], spec["plate_t"], spec["pivot_d"]
        arm_r = max(T / 2, 0.003)
        h, a = spec["rise"] - T / 2, f["pcd"] / 1e3
        lean, length = math.atan2(a, h), math.hypot(a, h)
        s = math.radians(spec["swing"])
        act = spec.get("actuator_force")
        side = F * math.sin(math.atan(math.sqrt(2) * math.tan(s))) + (act or 0.0)
        leg = F / (4 * math.cos(lean)) + side / (2 * math.sin(lean))
        no_load = () if act else ("mount.actuator_force",)
        sigma = leg / (math.pi * arm_r ** 2)
        mat = part if not no_part else None
        out.append(strength("Pivot head leg, direct stress", sigma, mat, 1.0, no_part + no_load))
        margin = column(sigma, E, part[0], length, arm_r / 2) if E and part[0] else None
        out.append(row("Pivot head leg, buckling", margin, "", no_part + no_load + (() if E else ("mount.part_E",))))
        R = math.hypot(F, side)
        boss = 2.4 * d      # length of the boss round the pin
        out += [strength("Pivot pin, double shear", R / (2 * math.pi * d ** 2 / 4), mat, SHEAR, no_part + no_load),
                strength("Pivot pin, bending", 32 * (R * boss / 8) / (math.pi * d ** 3), mat, 1.0, no_part + no_load),
                strength("Pivot boss, bearing", R / (d * boss), mat, BEARING, no_part + no_load),
                flange_bolts(P, cfg, side * spec["rise"], side, no_load)]
    if kind == "trunnion":
        d = spec["pivot_d"]
        act = spec.get("actuator_force")
        R = (F + (act or 0.0)) / 2
        arm = 1.5 * d + 0.0045      # from the wall to the middle of the free end (cad/mounts.py)
        sigma, tau = 32 * R * arm / (math.pi * d ** 3), 16 * R / (3 * math.pi * d ** 2)
        miss = no_print + (() if act else ("mount.actuator_force",))
        out.append(strength("Trunnion pin, bending and shear at the wall", math.hypot(sigma, math.sqrt(3) * tau), printed, 1.0, miss))
        out.append(["Chamber wall under the pins", NOT, "no method here for a point load on the channel closeout"])
    return out


def flange_bolts(P, cfg, moment, shear, no_load):
    """The flange screws under the side load of the gimbal (moment N m, shear N) on top of the pressure end load: linear tension plus shear."""
    name = "Flange screws, pressure and side load"
    p, seal, missing = pressure(cfg)
    n, r = int(P["flange"]["n"]), P["flange"]["pcd"] / 1e3
    fl = cfg.structures.flange if cfg.structures else None
    if fl is None:
        return row(name, None, missing=missing + list(no_load))
    s = cfg.structures
    end = (p or 0.0) * math.pi * seal ** 2 / 4 + (fl.gasket_load or 0.0)
    pull = 2 * moment / (n * r)
    worst = math.inf
    for f_p, f_m, allow in ((s.proof_factor or 1.5, FS_YIELD, fl.bolt_proof_strength), (s.burst_factor or 2.5, FS_ULT, fl.bolt_uts)):
        use = (f_p * end / fl.n_bolts + f_m * FITTING * pull + f_m * FITTING * shear / n / SHEAR) / (allow * fl.bolt_stress_area)
        worst = min(worst, 1 / use - 1 if use else math.inf)
    gasket = () if fl.gasket_load is not None else ("structures.flange.gasket_load",)
    return row(name, worst, "", tuple(missing) + tuple(no_load) + gasket)


def check_body(P, spec, cfg):
    """Rows for the Body features page: the scalloped flange under pressure, and what is not checked."""
    out = []
    if spec.get("scallop"):
        name = "Scalloped flange, bending at the seal"
        p, seal, missing = pressure(cfg)
        mat = printed_material(cfg, spec.get("temperature"))
        missing += [] if mat else ["body.temperature inside the material data"]
        f = P["flange"]
        margin = None
        if seal is not None:
            r, pcd, t, n = seal / 2, f["pcd"] / 1e3, f["t"] / 1e3, int(f["n"])
            if (f["R"] - body.scallop_depth(P, spec)) / 1e3 < r:
                return [[name, FAIL, "the scallops cut inside the seal"]] + ribs_row(spec)
            if r >= pcd:
                return [[name, NOT, "the seal is not inside the bolt circle"]] + ribs_row(spec)
            if p is not None and mat:
                s = cfg.structures
                sigma = 6 * (p * math.pi * r ** 2 / n) * (pcd - r) / (2 * math.pi * r / n * t ** 2)      # one bolt's share as a cantilever to the seal
                margin = min(mat[0] / ((s.proof_factor or 1.5) * FITTING * sigma), mat[1] / ((s.burst_factor or 2.5) * FITTING * sigma)) - 1
        out.append(row(name, margin, "", missing))
    return out + ribs_row(spec)


def ribs_row(spec):
    return [["Outside ribs", NOT, "no load is defined for them"]] if spec.get("ribs") else []
