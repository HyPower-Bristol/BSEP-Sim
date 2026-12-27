# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Injector face plate and propellant dome under feed pressure (docs/models/injector-plate.md). SI units.

Loads. The full pressure of the propellant behind a part acts on it with nothing on the other side: a leak test, the moment before
ignition, or a flame-out with the valves open. While firing the face plate carries only the injector pressure drop.

Face plate: a flat circular plate of radius a and thickness t under uniform pressure p, thin plate theory.
    clamped edge   sigma = 3 p a^2 / (4 t^2) at the edge,            w = p a^4 / (64 D)
    simple edge    sigma = 3 (3 + nu) p a^2 / (8 t^2) at the centre, w = (5 + nu) p a^4 / (64 (1 + nu) D),   D = E t^3 / (12 (1 - nu^2))
A real edge lies between the two. Without `edge` the worse one is used. The holes leave the share e of the metal between them, the
ligament efficiency, so the mean stress there is sigma / e by equilibrium.

Dome: a flat plate, or half an ellipsoid of radius a and height b (b = a is a hemisphere), thin shell membrane stresses.
    crown   p a^2 / (2 b t) both ways
    rim     p a / (2 t) along the meridian, p a (1 - a^2 / (2 b^2)) / t round the hoop
The stress intensity is the largest difference of two principal stresses (Tresca), with the pressure on the inside face as the third."""
from __future__ import annotations

import copy
import math

EDGES = ("clamped", "simple")
# from data/verification/injector_plate_calculix.csv, written by tools/validate_injector_plate.py:
THIN_PLATE, THIN_SHELL = 0.3, 0.1        # t / a compared with CalculiX. The plate stress is within 3 %
FLATTER, COVER = 0.7, 1.17               # domes lower than 0.7 of the radius also bend: the membrane stress reads up to 14.5 % low, 1 / 0.855


def flat_plate(p, a, t, E, nu, edge):
    """dict(stress, where, deflection) of a solid flat plate."""
    D = E * t ** 3 / (12.0 * (1.0 - nu * nu))
    if edge == "clamped":
        return dict(edge=edge, stress=3.0 * p * a * a / (4.0 * t * t), where="edge", deflection=p * a ** 4 / (64.0 * D))
    if edge == "simple":
        return dict(edge=edge, stress=3.0 * (3.0 + nu) * p * a * a / (8.0 * t * t), where="centre",
                    deflection=(5.0 + nu) * p * a ** 4 / (64.0 * (1.0 + nu) * D))
    raise ValueError(f"edge: one of {', '.join(EDGES)}")


def shell_dome(p, a, b, t):
    """dict(stress, where, crown, hoop, meridian) of half an ellipsoid. stress: the Tresca intensity on the inside face, times COVER for a dome
    lower than FLATTER of its radius."""
    crown, meridian, hoop = p * a * a / (2.0 * b * t), p * a / (2.0 * t), p * a * (1.0 - a * a / (2.0 * b * b)) / t
    top, rim = crown + p, max(meridian, hoop) - min(meridian, hoop, -p)
    return dict(stress=max(top, rim) * (COVER if b < FLATTER * a else 1.0), where="crown" if top >= rim else "rim", crown=crown, hoop=hoop, meridian=meridian)


def ligament(points, r_body, radius):
    """Smallest share of metal from centre to centre of two passages, for circles of radius r_body at `points`. One passage: the share it
    leaves on a diameter of the plate."""
    pairs = [math.dist(p, q) for i, p in enumerate(points) for q in points[i + 1:]]
    return min([1.0 - 2.0 * r_body / d for d in pairs] + [1.0 - r_body / radius])


def face_ligament(res, radius):
    """(ligament efficiency, reason) of the sized injector's face. The circle that holds each element counts as a hole, a lower bound."""
    from bsep_sim.injector import design, layout
    if res.config.injector is None:
        return None, "no injector element layout: give structures.injector_plate.ligament_efficiency"
    try:
        d = design.size(res)
        rows, el = d["geometry"]["elements"], d["geometry"]["element"]
        r_body = layout.body_radius(el) if "shape" in el["ox"] else max(layout.envelope_of(el[k]) for k in ("ox", "fuel"))
        e = ligament([(q["x_mm"] * 1e-3, q["y_mm"] * 1e-3) for q in rows], r_body * 1e-3, radius)
    except (ValueError, KeyError, TypeError) as err:
        return None, f"the injector gives no layout ({err})"
    return (e, "") if e > 0 else (None, "the elements touch, no metal is left between them")


def feed_pressure(cfg, side):
    """(pressure [Pa gauge], where it comes from) behind a part: structures.meop_g, or the delivery pressure of the propellant `side`, or
    the higher of the two deliveries when the side is not given."""
    s, f = cfg.structures, cfg.feed
    if s.meop_g is not None:
        return s.meop_g, "structures.meop_g"
    if f is None:
        raise ValueError("needs structures.meop_g or a feed block")
    p, key = max((getattr(f, f"p_{k}_delivery"), k) for k in ((side,) if side else ("ox", "fuel")))
    return p - cfg.operating.p_amb, f"feed.p_{key}_delivery - ambient"


def _part(block, path, cfg, factors, T_start, stress, thin, power, side):
    """One part: stress at proof against yield and at burst against tensile strength, both at the part's temperature. stress(p, P, T) gives
    dict(stress, where, ...) at pressure p. power: how the stress falls with thickness."""
    from bsep_sim.structures.survival import Props
    blank = [f"{path}.{k}" for k in ("T", "material") if getattr(block, k) is None]
    T, material = block.T if block.T is not None else T_start, block.material or cfg.liner
    out = dict(MS=None, MS_burst=None, beyond=[], blank=blank, why="", T=T, material=material, thickness=block.thickness, radius=block.radius)
    try:
        p, basis = feed_pressure(cfg, side)
        P = Props(cfg.model_copy(update=dict(liner=material, structures=cfg.structures.model_copy(update=dict(printed="wrought")))))
        sy, su = P.Sy(T), P.Su(T)
        proof, burst = (stress(f * p, P, T) for f in factors)
    except ValueError as e:                                 # a part without strength data must not stop the other checks
        return dict(out, why=str(e))
    need = max((proof["stress"] / sy) ** (1 / power), (burst["stress"] / su) ** (1 / power)) * block.thickness
    if cfg.structures.printed != "wrought" and material == cfg.liner:
        out["why"] = "the strength is that of wrought metal and the engine is printed"
    if block.thickness / block.radius > thin:
        out["why"] = f"thickness over radius {block.thickness / block.radius:.2f} is above {thin:g}, the end of the range checked against CalculiX"
    return dict(out, pressure=p, basis=basis, proof=proof, burst=burst, Sy=sy, Su=su, MS=sy / proof["stress"] - 1, MS_burst=su / burst["stress"] - 1, beyond=P.take(), needed=need)


def assess(res, factors, T_start):
    """{"injector_plate": part, "injector_dome": part} for the blocks the design has. MS is None when there is no result, and `why` then
    holds the reason. A `why` beside a margin means that a pass is not to be believed."""
    cfg, s, out = res.config, res.config.structures, {}
    ip, dome = s.injector_plate, s.injector_dome
    if ip is not None:
        e, why = (ip.ligament_efficiency, "") if ip.ligament_efficiency is not None else face_ligament(res, ip.radius)

        def face(p, P, T):
            q = max((flat_plate(p, ip.radius, ip.thickness, P.E(T), P.nu(T), k) for k in ((ip.edge,) if ip.edge else EDGES)), key=lambda r: r["stress"])
            return dict(q, solid=q["stress"], stress=q["stress"] / (e or 1.0))
        out["injector_plate"] = r = _part(ip, "structures.injector_plate", cfg, factors, T_start, face, THIN_PLATE, 2, ip.behind)
        r.update(ligament=e, ligament_source="structures.injector_plate.ligament_efficiency" if ip.ligament_efficiency is not None else "the element layout, one circle for each element")
        if e is None and r["MS"] is not None:
            r["why"] = why + ". Shown for a plate without holes"
        f = cfg.feed
        if f is not None:                                   # while firing
            dp = max(f.dp_inj_over_pc_ox if k == "ox" else f.dp_inj_over_pc_fuel for k in ((ip.behind,) if ip.behind else ("ox", "fuel"))) * cfg.operating.pc
            if r["MS"] is not None:
                r["running"] = dict(pressure=dp, stress=r["proof"]["stress"] * dp / (factors[0] * r["pressure"]))
    if dome is not None:
        def shell(p, P, T):
            if dome.height is None:
                return max((flat_plate(p, dome.radius, dome.thickness, P.E(T), P.nu(T), k) for k in EDGES), key=lambda r: r["stress"])
            return shell_dome(p, dome.radius, dome.height, dome.thickness)
        flat = dome.height is None
        out["injector_dome"] = _part(dome, "structures.injector_dome", cfg, factors, T_start, shell, THIN_PLATE if flat else THIN_SHELL, 2 if flat else 1, dome.behind)
    return out


NAMES = {"injector_plate": "Injector plate", "injector_dome": "Propellant dome"}


def rows(parts):
    """The check rows of both parts, PASS, FAIL or NOT CHECKED."""
    from bsep_sim.structures import checks as ck
    out = []
    for key, name in NAMES.items():
        r = parts.get(key)
        for what, k in (("proof", "MS"), ("burst", "MS_burst")):
            label = f"{name} at {what} pressure"
            if r is None:
                out.append(ck._row(label, ck.NOT, group="joints", why=f"needs structures.{key}"))
            elif r[k] is None:
                out.append(ck._row(label, ck.NOT, group="joints", why=r["why"]))
            else:
                q = ck._margin(label, r[k], "joints", r["beyond"], r["blank"] if r[k] >= 0 else ())          # no material brings a negative margin back
                out.append(dict(q, status=ck.NOT, why=r["why"]) if q["status"] == ck.PASS and r["why"] else q)
    return out


def task(cfg, p, ctx):
    """Server task 'injector_plate': stress of the face plate and the dome, with the check rows."""
    from bsep_sim.engine import analysis
    from bsep_sim.structures.survival import FACTORS
    s = cfg.structures
    if s is None or (s.injector_plate is None and s.injector_dome is None):
        raise ValueError("no face plate or dome in the design: give its radius and thickness")
    bare = cfg.model_copy(update=dict(losses=None, transient=None, structures=None))
    if cfg.cooling is None:
        res = analysis.analyze(bare)
    else:
        from bsep_sim.server.tier3 import _res
        res = _res(bare, ctx)                               # the march the page already has, for the temperature of the fuel in the holes
    res = copy.copy(res)
    res.config = cfg
    f = (s.proof_factor or FACTORS["component"][0], s.burst_factor or FACTORS["component"][1])
    parts = assess(res, f, s.T_start)
    return dict(task="injector_plate", parts=parts, rows=rows(parts), proof_factor=f[0], burst_factor=f[1])


TASKS = {"injector_plate": task}
DESCRIPTIONS = {"injector_plate": "stress of the injector face plate and the propellant dome under feed pressure"}


def print_cli(parts):
    print("\ninjector parts, MPa")
    for key, r in parts.items():
        if r["MS"] is None:
            print(f"  {NAMES[key]:16s} NOT CHECKED: {r['why']}")
            continue
        print(f"  {NAMES[key]:16s} {r['pressure'] / 1e5:.1f} bar(g) from {r['basis']}, {r['material']} at {r['T']:.0f} K: proof {r['proof']['stress'] / 1e6:.0f} at the {r['proof']['where']} "
              f"against yield {r['Sy'] / 1e6:.0f}, burst {r['burst']['stress'] / 1e6:.0f} against {r['Su'] / 1e6:.0f}, thickness {r['thickness'] * 1e3:.2f} mm, needed {r['needed'] * 1e3:.2f} mm"
              + (f", metal between the holes {r['ligament']:.2f}" if r.get("ligament") else ""))
