# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""What the pressure parts need, how their loads split, and which checks ran (docs/models/structures-checks.md). SI units.

Built on survival.py, which holds the sections, properties and factors:
  sizing()      the thinnest closeout and header wall that pass proof and burst
  load_split()  primary and secondary stress of each wall member while firing, with the limit that belongs to each kind
  checklist()   every pressure-part check as PASS, FAIL or NOT CHECKED. A check without its inputs or data is never a pass.

Primary stress carries the pressure. It does not relax, so it is held against collapse. Secondary stress comes from held-back thermal
expansion. It relaxes when the metal yields, so it cannot burst the wall, but it can yield it at every fire and make it ratchet.

Primary limit: an elastic-plastic rectangular section carries a membrane stress Pm and a bending stress Pb (elastic surface value)
up to (Pm / Sy)^2 + Pb / (1.5 Sy) = 1. The reference stress is Sy times the load over the load that reaches this limit.
Secondary limits: shakedown when the elastic stress range stays within the sum of the hot and cold yield strengths (Melan), and the
Bree diagram (Bree 1967) for ratcheting, with X the reference stress over yield and Y the through-wall thermal stress over yield."""
from __future__ import annotations

import math

from bsep_sim.structures import chamber_wall as cw

PASS, FAIL, NOT = "PASS", "FAIL", "NOT CHECKED"
REGIONS = dict(E="elastic", S="shakes down", P="yields each fire", R="ratchets")


# ---------- primary and secondary stress ----------
def reference_stress(pm, pb, sy):
    """Primary reference stress [Pa] of a rectangular section: sy / k, k the factor on the load at which the section is fully plastic,
    from k^2 (pm / sy)^2 + k pb / (1.5 sy) = 1."""
    a, b = (pm / sy) ** 2, abs(pb) / (1.5 * sy)
    if a == 0 and b == 0:
        return 0.0
    k = 1.0 / b if a < 1e-18 else (math.sqrt(b * b + 4 * a) - b) / (2 * a)
    return sy / k


def load_split(secs, P, p_amb, T_start):
    """[dict] one row for the worst station of each member and each kind of load, steady firing. Stresses in Pa, tension positive."""
    from bsep_sim.structures.cyclic import bree_class_analytic
    from bsep_sim.structures.survival import _alpha, ring_membrane
    sy0, found = P.Sy(T_start), {}
    for s in secs:
        dp, pg = s.pc - s.pg, max(s.pg - p_amb, 0.0)
        Tm = 0.5 * (s.Twg + s.Twc)
        E, nu = P.E(Tm), P.nu(Tm)
        e = (P.strain(Tm), P.strain(0.5 * (s.Twc + s.Tb)), P.strain(s.Tb))
        A = (s.t * (s.l + s.land), s.land * s.h, s.t_co * (s.l + s.land))
        mean = sum(a * x for a, x in zip(A, e)) / sum(A)
        ring = ring_membrane(dp, pg, s)
        Eb, nb = P.E(s.Tb), P.nu(s.Tb)
        r_o = s.r + s.t + s.h + 0.5 * s.t_co
        members = dict(
            liner=dict(T=s.Twg, pm=ring, pb=cw.ligament_bending(abs(dp), s.l, s.t)[0], gradient=cw.thermal_gradient_stress(E, _alpha(P, Tm), s.Twg - s.Twc, nu),
                       restraint=E / (1 - nu) * (mean - e[0])),
            rib=dict(T=s.Twc, pm=cw.rib_tension(abs(dp), s.l, s.land), pb=0.0, gradient=0.0, restraint=0.0),
            closeout=dict(T=s.Tb, pm=cw.thin_cylinder_hoop(max(s.pc - p_amb, 0.0), r_o, s.t_co), pb=cw.ligament_bending(max(s.pc - p_amb, 0.0), s.l, s.t_co)[0],
                          gradient=0.0, restraint=Eb / (1 - nb) * (mean - e[2])))
        for k, m in members.items():
            sy = P.Sy(m["T"])
            ref = reference_stress(m["pm"], m["pb"], sy)
            m.update(member=k, x=s.x, sy=sy, reference=ref, primary_use=ref / sy, secondary=abs(m["gradient"]) + abs(m["restraint"]))
            m["range_use"] = (m["secondary"] + ref) / (sy + sy0)
            m["X"], m["Y"] = ref / sy, abs(m["gradient"]) / sy
            m["region"] = "R" if m["X"] >= 1 else bree_class_analytic(m["X"], m["Y"])
            for kind in ("primary_use", "range_use"):
                if (k, kind) not in found or m[kind] > found[k, kind][kind]:
                    found[k, kind] = dict(m, governs="pressure" if kind == "primary_use" else "temperature")
            if m["region"] == "R":
                found[k, "ratchet"] = max(found.get((k, "ratchet"), m), m, key=lambda q: q["X"] * q["Y"])
    order = ("liner", "rib", "closeout")
    return dict(rows=[found[k, kind] for k in order for kind in ("primary_use", "range_use")], ratchets=[found[k, "ratchet"] for k in order if (k, "ratchet") in found],
                worst_primary=max(found[k, "primary_use"]["primary_use"] for k in order), worst_range=max(found[k, "range_use"]["range_use"] for k in order))


# ---------- wall thickness that passes ----------
def hoop_thickness(p, r_in, allow):
    """Wall of a cylinder of inner radius r_in with p (r_in + t/2) / t = allow."""
    if allow <= p / 2:
        raise ValueError("the pressure is above twice the allowable stress: no wall holds it")
    return p * r_in / (allow - 0.5 * p)


def sizing(secs, P, res, *, proof, burst, burst_line, T_start):
    """Thinnest closeout by each criterion, against the given one, and the thinnest wall of each header that has a size."""
    sy0, rows = P.Sy(T_start), []
    need = {}
    for s in secs:
        r_in, su = s.r + s.t + s.h, P.Su(s.Tb)
        for name, t in (("hoop at proof, first yield", hoop_thickness(proof, r_in, sy0)), ("hoop at burst", hoop_thickness(burst, r_in, su)),
                        ("panel between ribs at proof, first yield", s.l * math.sqrt(proof / (2 * sy0))),
                        ("panel between ribs at burst", s.l * math.sqrt(burst / (4 * su)))):
            if name not in need or t > need[name][0]:
                need[name] = (t, s.x)
    given = secs[0].t_co
    for name, (t, x) in need.items():
        rows.append(dict(part="closeout", criterion=name, needed=t, given=given, x=x, ok=bool(given >= t)))
    for ic, c in enumerate(res.circuits):
        m = c["cfg"].manifold
        for side in ("inlet", "outlet"):
            area = getattr(m, side + "_area", None) if m is not None else None
            if not area:
                continue
            d = math.sqrt(4 * area / math.pi)
            leg = c["legs"][0].arrays()
            su = P.Su(float(leg["T_b"][0 if side == "inlet" else -1]))
            wall = res.config.structures.header_wall
            t = max(proof * d / (2 * sy0), burst_line * d / (2 * su))
            rows.append(dict(part=f"{side} header, circuit {ic + 1}", criterion="round tube at proof and burst", needed=t, given=wall, x=None,
                             ok=None if wall is None else bool(wall >= t)))
    return rows


# ---------- which checks ran ----------
def _row(name, status, value=None, limit="", why="", group=""):
    return dict(name=name, status=status, value=value, limit=limit, why=why, group=group)


def _margin(name, ms, group, beyond=(), why=""):
    """A margin of safety. Negative fails whatever the data. A pass on properties beyond their data is not a pass."""
    if ms < 0:
        return _row(name, FAIL, ms, "margin at least 0", why, group)
    if beyond:
        return _row(name, NOT, ms, "margin at least 0", "strength is used beyond its data (" + ", ".join(beyond) + ")", group)
    return _row(name, PASS, ms, "margin at least 0", why, group)


def creep_row(creep):
    v = creep["liner_screen"]
    name, limit = "Creep rupture of the hot face", "life used below 1, with the spread of the tests"
    if v["fraction"] is None:
        return _row(name, NOT, None, limit, v["why"], "life")
    note = f"{v['why']}. " if v["why"] else ""
    if v["fraction"] >= 1:
        return _row(name, FAIL, v["fraction"], limit, note + "upper bound, with the thermal stress held at yield", "life")
    if not v["inside"]:
        return _row(name, NOT, v["fraction"], limit, v["why"], "life")
    if v["fraction"] * v["spread"] >= 1:
        return _row(name, FAIL, v["fraction"], limit, f"inside the spread of the tests, a factor of {v['spread']:.0f} on life", "life")
    return _row(name, PASS, v["fraction"], limit, "", "life")


def checklist(o, res, beyond=()):
    """Every pressure-part check of a survival result `o` as PASS, FAIL or NOT CHECKED."""
    s, pb, b = res.config.structures, o["proof_burst"], o["buckling"]
    jacket = {k: v for k, v in pb.items() if not k.endswith("_header")}
    rows = [_margin("Jacket and closeout at proof pressure", min(v["proof"]["MS"] for v in jacket.values()), "pressure"),
            _margin("Jacket and closeout at burst pressure", min(v["burst"]["MS"] for v in jacket.values()), "pressure", beyond)]
    for side in ("inlet", "outlet"):
        mine = [v for k, v in pb.items() if k.endswith(side + "_header")]
        if mine:
            rows.append(_margin(f"{side.capitalize()} manifold at proof and burst", min(min(v["proof"]["MS"], v["burst"]["MS"]) for v in mine), "pressure", beyond))
        else:
            rows.append(_row(f"{side.capitalize()} manifold at proof and burst", NOT, group="pressure", why="needs cooling.manifold and structures.header_wall"))
    for key, name in (("ligament_primary", "Liner buckling between the ribs"), ("ring_on_ties", "Liner buckling as a ring held by the ribs")):
        rows.append(_margin(name, min(d[key][0] for d in b.values()), "buckling"))
    ls = o["load_split"]
    rows.append(_row("Collapse of the wall while firing, pressure stress", PASS if ls["worst_primary"] < 1 and not beyond else NOT if ls["worst_primary"] < 1 else FAIL,
                     ls["worst_primary"], "below 1", "" if not beyond else "strength is used beyond its data (" + ", ".join(beyond) + ")", "wall"))
    rows.append(_row("Shakedown, thermal and pressure stress", (PASS if not beyond else NOT) if ls["worst_range"] <= 1 else FAIL, ls["worst_range"], "at most 1",
                     "" if ls["worst_range"] <= 1 else "the wall yields at every fire, so its life is set by fatigue", "wall"))
    rows.append(_row("Ratcheting, Bree diagram", FAIL if ls["ratchets"] else NOT if beyond else PASS, group="wall", limit="outside the ratchet region",
                     why="the restraint of the closeout is not in the Bree diagram" if not ls["ratchets"] else ", ".join(q["member"] for q in ls["ratchets"]) + " in the ratchet region"))
    rows.append(creep_row(o["creep"]))
    life, need = res.summary.get("min_life"), s.required_cycles or o["creep"]["n_fires"]
    rows.append(_row("Low-cycle fatigue", NOT, group="life", limit=f"at least {need:g} fires", why="no reduction of area or fatigue data for this material condition")
                if life is None or not math.isfinite(life) else _row("Low-cycle fatigue", PASS if life >= need else FAIL, life, f"at least {need:g} fires", group="life"))
    f = o["optional"].get("flange")
    rows.append(_margin("Flange bolts", f["MS_proof"], "joints") if f else _row("Flange bolts", NOT, group="joints", why="needs structures.flange"))
    ip = o["optional"].get("injector_plate")
    rows.append(_margin("Injector plate", ip["MS_yield"], "joints") if ip else _row("Injector plate", NOT, group="joints", why="needs structures.injector_plate"))
    rows.append(_row("Pressure surge when a valve closes", NOT, group="pressure", why="not in these checks: add the surge to structures.meop_g"))
    bad = [r["name"] for r in rows if r["status"] == FAIL]
    left = [r["name"] for r in rows if r["status"] == NOT]
    return dict(rows=rows, verdict=FAIL if bad else "INCOMPLETE" if left else PASS, failed=bad, not_checked=left)


# ---------- command line ----------
def add_cli(sub):
    c = sub.add_parser("checks", help="pressure-part checks of a cooled design: PASS, FAIL or NOT CHECKED, load split and wall sizing "
                                      "(docs/models/structures-checks.md)")
    c.add_argument("config")
    c.add_argument("-o", "--out", default=None, help="also write the result as JSON")


def run_cli(a):
    from bsep_sim.engine import analysis, io
    cfg = io.load(a.config)
    if cfg.structures is None or cfg.cooling is None:
        raise ValueError("the checks need a cooling circuit and a structures block")
    res = analysis.analyze(cfg.model_copy(update=dict(losses=None, transient=None)))
    o = getattr(res, "survival", None)
    if o is None:
        why = next((f for f in res.flags if f.startswith(("SURVIVAL", "STRUCTURES"))), "set structures.closeout_thickness, and meop_g or a feed block")
        print(f"NOT CHECKED: {why}")
        return 1
    print_cli(o)
    if a.out:
        import json
        from pathlib import Path

        from bsep_sim.report.document import _json_default
        Path(a.out).parent.mkdir(parents=True, exist_ok=True)
        Path(a.out).write_text(json.dumps({k: o[k] for k in ("checklist", "load_split", "sizing")}, indent=1, default=_json_default), encoding="utf-8")
        print(f"written to {a.out}")
    return 0


def print_cli(o):
    c = o["checklist"]
    print(f"\npressure parts: {c['verdict']}, MEOP {o['meop'] / 1e5:.1f} bar(g), proof {o['proof_pressure'] / 1e5:.1f}, burst {o['burst_pressure'] / 1e5:.1f}  (UNVALIDATED)")
    for r in c["rows"]:
        v = "" if r["value"] is None else f"{r['value']:.3g}"
        print(f"  {r['status']:11s} {r['name']:52s} {v:>9s}  {r['limit']}{'  (' + r['why'] + ')' if r['why'] else ''}")
    print("\nload split while firing, MPa (primary: pressure, secondary: held-back thermal expansion)")
    print("  member    governs      x mm   T K  membrane  bending  gradient  restraint  yield  primary/limit  range/limit  Bree")
    for r in o["load_split"]["rows"]:
        print(f"  {r['member']:9s} {r['governs']:11s} {r['x'] * 1e3:6.1f} {r['T']:5.0f} {r['pm'] / 1e6:9.1f} {r['pb'] / 1e6:8.1f} {r['gradient'] / 1e6:9.1f} "
              f"{r['restraint'] / 1e6:10.1f} {r['sy'] / 1e6:6.0f} {r['primary_use']:14.3f} {r['range_use']:12.3f}  {REGIONS[r['region']]}")
    print("\nwall thickness, mm")
    for r in o["sizing"]:
        given = "not given" if r["given"] is None else f"{r['given'] * 1e3:.2f}"
        print(f"  {r['part']:26s} {r['criterion']:42s} needs {r['needed'] * 1e3:.3f}, given {given}  "
              f"{NOT if r['ok'] is None else PASS if r['ok'] else FAIL}")
