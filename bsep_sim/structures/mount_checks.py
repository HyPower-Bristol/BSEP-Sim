# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Hand-formula strength checks of the mount (config `mount`) and the scalloped flange (`body.scallop`). UNVALIDATED: nothing here is compared with a test.

Factors: NASA JSC 65828 Rev. A, Table 3.3.1.2-1 (protoflight: yield 1.25, ultimate 1.4) with the 1.15 fitting factor of 3.3.1.11; pressure on the
flange takes the pressurised-component factors of its Table 3.3.1.6-1 (proof 1.5, burst 2.5), as structures/survival.py does.
Allowables: shear 0.55 and bearing 1.5 times the tensile value, the lowest of the approximations of NASA RP-1228 (Barrett 1990, Fastener Design Manual).
Formulas: lug net section, shear-out and bearing (RP-1228), beam bending and shear, Euler column with the Johnson parabola for short ones (Bruhn 1973,
ch. C2). Frame bolts: the largest size for an ISO 273 fine clearance hole, strengths from the design. Random vibration: Miles' equation (Miles 1954, J. Aero. Sci. 21) at 3 sigma.
Wall: the closeout as a clamped strip over one channel (CR-165585 eqs 19-20, as structures/chamber_wall.py).
Loads are statics, shared equally times mount.load_share. A missing input reads NOT CHECKED. Rows are [check, verdict, detail]. SI units unless named."""
import math

import numpy as np

from bsep_sim.cad import body, mounts
from bsep_sim.structures import chamber_wall as cw
from bsep_sim.structures.joints import EDGE

PASS, FAIL, NOT = "PASS", "FAIL", "NOT CHECKED"
FS_YIELD, FS_ULT, FITTING = 1.25, 1.4, 1.15
SHEAR, BEARING = 0.55, 1.5
G0 = 9.80665
CLEARANCE = dict(M3=3.2, M4=4.3, M5=5.3, M6=6.4, M8=8.4, M10=10.5, M12=13.0, M16=17.0)      # ISO 273 fine series hole, mm
SHELL = "no method here for the shell bending of a channelled wall under a local load"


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
        missing.append("the flange sizes (Structure, Bolted joint and face plate)")
    else:
        seal = s.flange.seal_diameter
    return p, seal, missing


def lug_loads(P, spec, F):
    """[(axial, radial, tangential)] N at each lug eye, the largest of each over the swing, and what is missing."""
    kind, g, n = spec["type"], mounts.layout(P, spec), spec["count"]
    F = F * spec["load_share"]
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


def vibration(spec):
    """(3 sigma force N of the random vibration by Miles' equation, names of what is missing). No vibration level given: (0, ())."""
    asd, fn, m = spec.get("vibration_asd"), spec.get("natural_frequency"), spec.get("engine_mass")
    if not asd:
        return 0.0, ()
    missing = tuple(f"mount.{k}" for k in ("natural_frequency", "engine_mass") if not spec.get(k))
    return (0.0 if missing else 3 * math.sqrt(math.pi / 2 * fn * spec["vibration_q"] * asd) * m * G0), missing


def closeout_under(P, name, p, u0, u1):
    """Bending of the closeout over the widest channel under a footprint from u0 to u1 mm that presses or pulls with p Pa: stress, Pa."""
    w = P["wall"]
    u = np.linspace(u0, u1, 50)
    return cw.ligament_bending(p, float(np.max(np.interp(u, w["z"], w["w"]))) / 1e3, float(w["clo"]) / 1e3)[0]


def wall_rows(P, name, p, u0, u1, printed, miss):
    """The part of the wall check that can be done (local bending between the channel ribs) and the part that cannot."""
    local = strength("", closeout_under(P, name, p, u0, u1), printed, 1.0, miss)
    detail = ", local bending only. The firing stress and the shell bending of the wall are not added"
    if local[1] == PASS:
        local = ["", NOT, local[2] + detail]
    return [[f"Closeout over the channels under the {name}", local[1], local[2]], [f"Chamber wall as a shell under the {name}", NOT, SHELL]]


def frame_bolt(bore):
    """(name, diameter mm, stress area m2) of the largest coarse bolt that passes a hole of `bore` m, or None."""
    from bsep_sim.structures.joints import PITCH, tensile_area
    fits = [k for k, d in CLEARANCE.items() if d <= bore * 1e3 + 0.05]
    if not fits:
        return None
    d = float(fits[-1][1:])
    return fits[-1], d, tensile_area(d / 1e3, PITCH[fits[-1]])


def vehicle_lug(spec, name, load, d, cheeks, no_load):
    """The vehicle's side of a pin joint, a lug of the same proportions as the engine's (edge distance and side width one pin diameter): shear-out governs."""
    t, mat = spec.get("vehicle_t"), (spec.get("vehicle_yield"), spec.get("vehicle_uts"))
    miss = tuple(f"mount.{k}" for k in ("vehicle_t", "vehicle_yield", "vehicle_uts") if not spec.get(k)) + tuple(no_load)
    if not (t and all(mat)):
        return row(name, None, missing=list(miss))
    return strength(name, load / (cheeks * d * t), mat, SHEAR, miss)


def check_mount(P, spec, cfg, thrust):
    """Rows for the Mounting page. thrust: N, before mount.load_factor and the vibration."""
    vib, no_vib = vibration(spec)
    out = _mount_rows(P, spec, cfg, thrust * spec["load_factor"] + vib)
    if no_vib:
        out = [[n, NOT, "needs " + ", ".join(no_vib)] if v == PASS else [n, v, d] for n, v, d in out]
    out.append(["Fatigue of the lugs, pins and wall", NOT, "no S-N data for the printed metal and no notch factor"])
    return out


def _mount_rows(P, spec, cfg, F):
    """Rows for the Mounting page. thrust: N, before mount.load_factor."""
    kind, g, share = spec["type"], mounts.layout(P, spec), spec["load_share"]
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
        lo, hi = mounts.limits(P, spec)
        u0, u1 = max(g["uc"] - 3 * g["reach"], lo), min(g["uc"] + 1.5 * bore * 1e3, hi)
        H, t, arm = (u1 - u0) / 1e3, 1.8 * web, g["reach"] / 1e3
        ecc = abs(g["uc"] - (u0 + u1) / 2) / 1e3
        normal = Pr / (H * t) + 6 * (Pa * arm + Pr * ecc) / (t * H ** 2) + 6 * Pt * arm / (H * t ** 2)
        out.append(strength("Lug root on the wall", math.hypot(normal, math.sqrt(3) * (Pa + Pt) / (H * t)), printed, 1.0, miss))
        d_pin = 0.96 * bore
        out.append(strength("Pin through the lug, double shear", eye / (2 * math.pi * d_pin ** 2 / 4), part if not no_part else None, SHEAR, no_part + no_load))
        clamp = spec["pin_clamp"]
        side = abs(Pt) + clamp
        face = strength("Lug seating face, bearing", side / mounts.face_area(P, spec), printed, 1.0, miss)
        if not side:
            face[2] = "no side load on it and no clamp given (mount.pin_clamp)"
        out.append(face)
        out += wall_rows(P, "lugs", normal, u0, u1, printed, miss)
        d_eye = bore if kind != "lugs" else d_pin
        if kind == "lugs":
            out.append(vehicle_lug(spec, "Vehicle bracket at each lug", eye, d_eye, 2, no_load))
    if kind in ("struts",) + mounts.TVC:
        force = loads[0] and math.hypot(*loads[0]) if kind == "struts" else spec.get("actuator_force")
        name = "Strut" if kind == "struts" else "Actuator rod"
        d, L = spec["rod_d"], mounts.link_length(P, spec) / 1e3
        miss = no_part + (() if force else ("mount.actuator_force",)) + (() if E else ("mount.part_E",))
        out.append(vehicle_lug(spec, "Vehicle bracket at the far end of each " + ("strut" if kind == "struts" else "actuator"), force or 0.0, bore, 2,
                               () if force else ("mount.actuator_force",)))
        sigma = (force or 0.0) / (math.pi * d ** 2 / 4)
        out.append(strength(name + ", direct stress", sigma, part if not no_part else None, 1.0, miss))
        margin = column(sigma, E, part[0], L, d / 4) if E and part[0] and sigma else None
        out.append(row(name + ", buckling", margin, f", {L * 1e3:.0f} mm between pins", miss))
    if kind == "plate":
        f, n = P["flange"], spec["count"]
        Ro = mounts.plate_radius(P, spec)
        arm = (Ro - bore * 1e3 - f["pcd"]) / 1e3
        b, t = min(1.8 * bore, 2 * math.pi * f["pcd"] / 1e3 / n), spec["plate_t"]
        out.append(strength("Thrust plate, bending out to a frame bolt", 6 * F * share / n * arm / (b * t ** 2), part if not no_part else None, 1.0, no_part))
        bolt = frame_bolt(bore)
        if bolt is None:
            out.append(row("Frame bolts, tension", None, "no metric bolt from M3 passes the hole"))
        else:
            size, d, area = bolt
            grade = (spec.get("bolt_proof"), spec.get("bolt_uts"))
            miss = tuple(f"mount.{k}" for k in ("bolt_proof", "bolt_uts") if not spec.get(k))
            got = (strength(f"Frame bolts ({size}), tension", F * share / n / area, grade) if not miss
                   else row(f"Frame bolts ({size}), tension", None, missing=list(miss)))
            got[2] += ", no preload or prying"
            out.append(got)
            tv, mat = spec.get("vehicle_t"), (spec.get("vehicle_yield"), spec.get("vehicle_uts"))
            miss = tuple(f"mount.{k}" for k in ("vehicle_t", "vehicle_yield", "vehicle_uts") if not spec.get(k))
            out.append(strength("Bulkhead, bolt head pulling through", F * share / n / (math.pi * 1.6 * d / 1e3 * tv), mat, SHEAR)
                       if tv and all(mat) else row("Bulkhead, bolt head pulling through", None, missing=list(miss)))
        out.append(["Bulkhead in bending", NOT, "its shape and supports are the vehicle's and are not in the design"])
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
                flange_bolts(P, cfg, side * spec["rise"], side, no_load, share),
                vehicle_lug(spec, "Vehicle yoke at the pivot, each cheek", R, d, 2, no_load)]
    if kind == "trunnion":
        d = spec["pivot_d"]
        act = spec.get("actuator_force")
        R = (F + (act or 0.0)) / 2 * share
        arm = 1.5 * d + 0.0045      # from the wall to the middle of the free end (cad/mounts.py)
        sigma, tau = 32 * R * arm / (math.pi * d ** 3), 16 * R / (3 * math.pi * d ** 2)
        miss = no_print + (() if act else ("mount.actuator_force",))
        out.append(strength("Trunnion pin, bending and shear at the wall", math.hypot(sigma, math.sqrt(3) * tau), printed, 1.0, miss))
        lo, hi = mounts.limits(P, spec)
        u0, u1 = max(g["pivot"] - 3 * d * 1e3, lo), min(g["pivot"] + 1.5 * d * 1e3, hi)
        H, t = (u1 - u0) / 1e3, 1.6 * d
        out += wall_rows(P, "pin webs", 6 * R * arm / (t * H ** 2), u0, u1, printed, miss)
        out.append(vehicle_lug(spec, "Vehicle bearing at each trunnion pin", R, d, 1, () if act else ("mount.actuator_force",)))
    return out


def flange_bolts(P, cfg, moment, shear, no_load, share=1.0):
    """The flange screws under the side load of the gimbal (moment N m, shear N) on top of the pressure end load: linear tension plus shear."""
    name = "Flange screws, pressure and side load"
    p, seal, missing = pressure(cfg)
    n, r = int(P["flange"]["n"]), P["flange"]["pcd"] / 1e3
    fl = cfg.structures.flange if cfg.structures else None
    if fl is None:
        return row(name, None, missing=missing + list(no_load))
    s = cfg.structures
    end = (p or 0.0) * math.pi * seal ** 2 / 4 + (fl.gasket_load or 0.0)
    pull = share * 2 * moment / (n * r)
    shear = share * shear
    worst = math.inf
    for f_p, f_m, allow in ((s.proof_factor or 1.5, FS_YIELD, fl.bolt_proof_strength), (s.burst_factor or 2.5, FS_ULT, fl.bolt_uts)):
        use = (f_p * end / fl.n_bolts + f_m * FITTING * pull + f_m * FITTING * shear / n / SHEAR) / (allow * fl.bolt_stress_area)
        worst = min(worst, 1 / use - 1 if use else math.inf)
    gasket = () if fl.gasket_load is not None else ("structures.flange.gasket_load",)
    return row(name, worst, "", tuple(missing) + tuple(no_load) + gasket)


def bolt_edge(f, depth):
    """Least distance from a bolt hole's centre to the scalloped rim against 1.5 diameters (joints.EDGE). The hole is taken for the bolt, the safe side."""
    a = np.linspace(-math.pi / f["n"], math.pi / f["n"], 2001)
    r = f["R"] - depth * (1.0 - np.cos(f["n"] * a)) / 2.0                 # body_shapes.notch_sdf
    e = float(np.hypot(r * np.cos(a) - f["pcd"], r * np.sin(a)).min()) / f["bolt_d"]
    return ["Bolt holes to the edge of the flange", PASS if e >= EDGE - 1e-6 else FAIL, f"{e:.2f} hole diameters, at least {EDGE:g} (NASA-STD-5020)"]


def check_body(P, spec, cfg, thrust=None):
    """Rows for the Body features page: the scalloped flange under pressure and the ribs under an axial load (body.rib_load, or the thrust N)."""
    out = []
    if spec.get("scallop"):
        out.append(bolt_edge(P["flange"], body.scallop_depth(P, spec)))
        name = "Scalloped flange, bending at the seal"
        p, seal, missing = pressure(cfg)
        mat = printed_material(cfg, spec.get("temperature"))
        missing += [] if mat else ["body.temperature inside the material data"]
        f = P["flange"]
        margin = None
        if seal is not None:
            r, pcd, t, n = seal / 2, f["pcd"] / 1e3, f["t"] / 1e3, int(f["n"])
            if (f["R"] - body.scallop_depth(P, spec)) / 1e3 < r:
                return out + [[name, FAIL, "the scallops cut inside the seal"]] + ribs_row(spec, cfg, thrust)
            if r >= pcd:
                return out + [[name, NOT, "the seal is not inside the bolt circle"]] + ribs_row(spec, cfg, thrust)
            if p is not None and mat:
                s = cfg.structures
                sigma = 6 * (p * math.pi * r ** 2 / n) * (pcd - r) / (2 * math.pi * r / n * t ** 2)      # one bolt's share as a cantilever to the seal
                margin = min(mat[0] / ((s.proof_factor or 1.5) * FITTING * sigma), mat[1] / ((s.burst_factor or 2.5) * FITTING * sigma)) - 1
        out.append(row(name, margin, "", missing))
    return out + ribs_row(spec, cfg, thrust)


def ribs_row(spec, cfg, thrust):
    """The ribs as short struts that carry the whole axial load by themselves. Nothing defines a load for them, so it is an input."""
    ribs = spec.get("ribs")
    if not ribs:
        return []
    load = spec.get("rib_load") or thrust
    mat = printed_material(cfg, spec.get("temperature"))
    missing = [] if mat else ["body.temperature inside the material data"]
    if not load:
        missing.append("body.rib_load")
    stress = (load or 0.0) / (ribs["count"] * ribs["height"] * ribs["width"])
    got = strength("Outside ribs, direct stress", stress, mat, 1.0, missing) if mat and load else row("", None, missing=missing)
    detail = got[2] + (f", all {load:.0f} N on the ribs" if load else "")
    return [["Outside ribs, direct stress", got[1], detail], ["Outside ribs, bending along the contour and at their ends", NOT, "they follow a curved wall and no method here takes that"]]


def check_engraving(P, spec, cfg):
    """Rows for the Engraving page: the closeout that is left under cut marks, holding the coolant pressure. Raised marks add metal and are not counted."""
    from bsep_sim.structures.survival import circuit_meop
    cuts = [m for m in spec["marks"] if m["on"] and m["mode"] == "cut"]
    if not cuts:
        return []
    out, wall = [], [m for m in cuts if m["place"] != "flange"]
    if len(wall) < len(cuts):
        out.append(["Flange with marks cut in its edge", NOT, "no method here for a groove in the flange rim"])
    if not wall:
        return out
    name = "Closeout under the deepest cut, coolant pressure"
    w, depth = P["wall"], max(m["depth"] for m in wall)
    left = float(w["clo"]) / 1e3 - depth
    if left <= 0:
        return out + [[name, FAIL, "the cut goes through the closeout into the channels"]]
    missing = []
    try:
        p = circuit_meop(cfg, cfg.cooling[0].coolant)[0]
    except (ValueError, AttributeError, TypeError):
        p, missing = None, ["structures.meop_g or a feed block"]
    mat = printed_material(cfg, spec.get("temperature"))
    missing += [] if mat else ["engraving.temperature inside the material data"]
    if p is None or not mat:
        return out + [row(name, None, missing=missing)]
    sigma = max(cw.ligament_bending(p, c / 1e3, left)[0] + cw.thin_cylinder_hoop(p, r / 1e3, left) for c, r in zip(w["w"], w["ro"]))
    s = cfg.structures
    margin = min(mat[0] / ((s and s.proof_factor or 1.5) * FITTING * sigma), mat[1] / ((s and s.burst_factor or 2.5) * FITTING * sigma)) - 1
    out.append(row(name, margin, f", {left * 1e3:.2f} mm left"))
    out.append(["Cut marks, thermal stress and the notch at the groove", NOT, "no method here for them"])
    return out


def check_manifold(P, spec, cfg):
    """Rows for the Fuel outlet page: the shell of the built-in manifold (cad/collector.py section) under the coolant MEOP. P: the CAD parameters,
    None for the topology version, which has no CAD part. Each flat side is a strip over its width with at most the pinned moment p l^2/8 (no corner
    moment raises it), plus the pull of the pressure on the sides next to it, p H / 2 t."""
    from bsep_sim.cad.collector import ROOF
    from bsep_sim.structures.survival import circuit_meop
    name = "Manifold shell, coolant pressure"
    if spec["version"] == "topology":
        return [[name, NOT, "the topology-optimised surface has no CAD part and no method here takes its shape"]]
    missing = []
    try:
        p = circuit_meop(cfg, cfg.cooling[0].coolant)[0]
    except (ValueError, AttributeError, TypeError):
        p, missing = None, ["structures.meop_g or a feed block"]
    mat = printed_material(cfg, spec.get("temperature"))
    missing += [] if mat else ["collector.temperature inside the material data"]
    if p is None or not mat:
        return [row(name, None, missing=missing)]
    m = P["manifold"]
    s, t, tan = max(m["side"], m["side_end"]), m["wall"], math.tan(math.radians(ROOF))
    span, H = max(s, s / math.cos(math.radians(ROOF))), s * (1 + tan / 2)      # the roof is the widest side, the face on the chamber the tallest
    sigma = 0.75 * p * (span / t) ** 2 + p * H / (2 * t)
    s_ = cfg.structures
    margin = min(mat[0] / ((s_ and s_.proof_factor or 1.5) * FITTING * sigma), mat[1] / ((s_ and s_.burst_factor or 2.5) * FITTING * sigma)) - 1
    return [row(name, margin, f", roof {span:.1f} mm wide, wall {t:.1f} mm"),
            ["Chamber wall inside the ring, and the holes of the transfer passages", NOT, "no method here for them"]]
