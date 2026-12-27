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
            region = lambda y, x=m["X"]: "R" if x >= 1 else bree_class_analytic(x, y)                        # noqa: E731
            m["region"], m["region_total"] = region(m["Y"]), region(m["secondary"] / sy)
            for kind in ("primary_use", "range_use"):
                old = found.get((k, kind))
                if old is None or math.isnan(m[kind]) or m[kind] > old[kind]:                # NaN stays: nothing is larger
                    found[k, kind] = dict(m, governs="pressure" if kind == "primary_use" else "temperature")
            for name in ("region", "region_total"):
                if m[name] == "R":
                    found[k, name] = max(found.get((k, name), m), m, key=lambda q: q["X"] * q["secondary"])
    order = ("liner", "rib", "closeout")
    return dict(rows=[found[k, kind] for k in order for kind in ("primary_use", "range_use")], ratchets=[found[k, "region"] for k in order if (k, "region") in found],
                ratchets_total=[found[k, "region_total"] for k in order if (k, "region_total") in found],
                worst_primary=_worst(found[k, "primary_use"]["primary_use"] for k in order), worst_range=_worst(found[k, "range_use"]["range_use"] for k in order))


def _worst(values, pick=max):
    """Largest (or smallest) value. One that is no number makes the result no number: min and max alone would drop it."""
    values = list(values)
    return float("nan") if any(v is None or math.isnan(v) for v in values) else pick(values)


# ---------- wall thickness that passes ----------
def hoop_thickness(p, r_in, allow):
    """Wall of a cylinder of inner radius r_in with p (r_in + t/2) / t = allow. Infinite where the pressure is above twice the allowable stress."""
    if allow <= p / 2:
        return math.inf
    return p * r_in / (allow - 0.5 * p)


def sizing(secs, P, res, *, meop, factors, T_start):
    """Thinnest closeout by each criterion, against the given one, and the thinnest wall of each header that has a size. ok is None, with the
    reason, when there is nothing to compare or a strength is used outside its data."""
    from bsep_sim.structures.survival import circuit_meop
    P.take()
    f_proof, f_burst, f_line = factors
    sy0, rows = P.Sy(T_start), []
    cold, need = P.take(), {}
    for s in secs:
        r_in, su, own = s.r + s.t + s.h, P.Su(s.Tb), meop if s.meop is None else s.meop
        proof, burst = f_proof * own, f_burst * own
        for name, t in (("hoop at proof, first yield", hoop_thickness(proof, r_in, sy0)), ("hoop at burst", hoop_thickness(burst, r_in, su)),
                        ("panel between ribs at proof, first yield", s.l * math.sqrt(proof / (2 * sy0))),
                        ("panel between ribs at burst", s.l * math.sqrt(burst / (4 * su)))):
            if name not in need or math.isnan(t) or t > need[name][0]:
                need[name] = (t, s.x)
    given, hot = secs[0].t_co, P.take()
    for name, (t, x) in need.items():
        out = cold if "proof" in name else hot
        ok = None if math.isnan(t) else False if given < t else None if out else True
        why = "no result" if math.isnan(t) else "no wall holds this pressure: it is above twice the strength" if math.isinf(t) else _outside(out)
        rows.append(dict(part="closeout", criterion=name, needed=t if math.isfinite(t) else None, given=given, x=x, ok=ok, why=why))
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
            out = sorted({*cold, *P.take()})
            own = circuit_meop(res.config, c["cfg"].coolant)[0]
            t = max(f_proof * own * d / (2 * sy0), f_line * own * d / (2 * su))
            rows.append(dict(part=f"{side} header, circuit {ic + 1}", criterion="round tube at proof and burst", needed=t, given=wall, x=None,
                             ok=None if wall is None or (out and wall >= t) else bool(wall >= t), why="needs structures.header_wall" if wall is None else _outside(out)))
    return rows


# ---------- which checks ran ----------
def _row(name, status, value=None, limit="", why="", group=""):
    return dict(name=name, status=status, value=value, limit=limit, why=why, group=group)


def _outside(props):
    return ", ".join(props) + " used outside the data" if props else ""


def status(ok, beyond=(), blank=(), value=0.0):
    """(PASS, FAIL or NOT CHECKED, reason). ok compares value with its limit. A result that is no finite number, a blank input and a pass on properties outside
    their data are NOT CHECKED. A failure on properties outside their data stays a failure: above the data strength only falls."""
    if blank:
        return NOT, "not given: " + ", ".join(blank)
    if value is None or not math.isfinite(value):
        return NOT, "no result"
    if not ok:
        return FAIL, ""
    return (NOT, _outside(beyond)) if beyond else (PASS, "")


def _judge(name, value, ok, limit, group, beyond=(), blank=(), why=""):
    st, reason = status(ok, beyond, blank, value)
    return _row(name, st, None if value is None or not math.isfinite(value) else value, limit, ". ".join(q for q in (reason, why if st != NOT else "") if q), group)


def _margin(name, ms, group, beyond=(), blank=(), why=""):
    return _judge(name, ms, ms is not None and ms >= 0, "margin at least 0", group, beyond, blank, why)


def creep_row(creep):
    v = creep["liner_screen"]
    name, limit = "Creep rupture of the hot face", "life used below 1, with the spread of the tests"
    f = v["fraction"]
    if f is None or not math.isfinite(f):
        return _row(name, NOT, None, limit, v["why"] or "no result", "life")
    if creep.get("blank"):
        return _row(name, NOT, f, limit, "not given: " + ", ".join(creep["blank"]) + f". Shown for {creep['n_fires']} fires of {creep['burn_time']:g} s", "life")
    if f >= 1:
        return _row(name, FAIL, f, limit, (f"{v['why']}. " if v["why"] else "") + "upper bound, with the thermal stress held at yield", "life")
    if not v["inside"]:
        return _row(name, NOT, f, limit, v["why"], "life")
    if f * v["spread"] >= 1:
        return _row(name, FAIL, f, limit, f"inside the spread of the tests, a factor of {v['spread']:.0f} on life", "life")
    return _row(name, PASS, f, limit, "", "life")


FATIGUE = "Low-cycle fatigue"
LCF_TOP = 1033.0        # K, the hottest fatigue test held for IN718 (docs/sources/structures/in718-failure-data-2026-12-16.md)


def fires_needed(s):
    """Fires the design must survive: the larger of required_cycles and n_fires. None when both are blank."""
    given = [v for v in (s.required_cycles, s.n_fires) if v is not None]
    return max(given) if given else None


def fatigue_row(res):
    """The one verdict on low-cycle fatigue. The check list, the engine flags, the report, the datasheet and the pages all read it."""
    s, sm, name = res.config.structures, res.summary, FATIGUE
    if s is None:
        return _row(name, NOT, why="the fatigue check needs a structures block", group="life")
    T = sm.get("structures_T_hot_max", sm.get("T_wg_max"))          # with the heat that spreads sideways in the wall, where the wall screen counts it
    life, need, liner = sm.get("min_life"), fires_needed(s), str(res.config.liner)
    limit = "" if need is None else f"at least {need:g} fires"
    no = lambda why, v=life: _row(name, NOT, v, limit, why, "life")                                          # noqa: E731
    if life is None or not math.isfinite(life):
        return no("no reduction of area or fatigue data for this material condition", None)
    if need is None:
        return no("not given: structures.required_cycles or structures.n_fires")
    if s.printed != "wrought":
        return no("no fatigue data are held for printed IN718, the wrought life is shown")
    if not liner.startswith("IN718"):
        return no(f"no fatigue test is held for {liner}, the life is an estimate from its tensile data")
    if life < need:
        return _row(name, FAIL, life, limit, group="life")
    if T is None or T > LCF_TOP:
        return no("the hot-wall temperature is not known" if T is None else f"the hot wall is {T:.0f} K, above the hottest fatigue test, {LCF_TOP:.0f} K")
    if sm.get("structures_beyond_data"):
        return no("strength, modulus or expansion used outside the data")
    return _row(name, PASS, life, limit, group="life")


def factor_row(o):
    """Proof and burst factors. Below 1 the test would load the part less than it runs. Below the standard is allowed and said."""
    f, std = (o["proof_factor"], o["burst_factor"]), o["standard_factors"]
    low = [f"{n} {v:g} is below the {q:g} of {o['standard']}" for n, v, q in zip(("proof", "burst"), f, std) if v < q]
    return _row("Proof and burst factors", PASS if min(f) >= 1 else FAIL, min(f), f"at least 1, {std[0]:g} and {std[1]:g} in the standard", ", ".join(low), "pressure")


SUPPLY = "Maximum expected pressure covers the supply"
BELOW_SUPPLY = "the maximum expected pressure is below the supply pressure"
# the rows whose load is the maximum expected pressure
AT_MEOP = ("Jacket and closeout at proof pressure", "Jacket and closeout at burst pressure", "Inlet manifold at proof and burst", "Outlet manifold at proof and burst",
           "Liner buckling between the ribs", "Liner buckling as a ring held by the ribs", "Flange bolts at proof and burst", "Flange stays closed at proof pressure", "Injector plate at proof pressure")


def shut(o):
    """True where a closed valve can put more on the jacket than the pressure margins are worked out for (survival.supply_check)."""
    return o["supply"] is not None and o["supply"]["status"] == NOT


def supply_row(o):
    """The maximum expected pressure against the supply with a valve closed behind the jacket. ASSUMED where it rests on a relief valve."""
    s = o["supply"]
    if s is None:
        return _row(SUPPLY, NOT, o["meop"] / 1e5, group="pressure", why="needs a feed block, with a propellant tank that feeds the jacket")
    return _row(SUPPLY, s["status"], o["meop"] / 1e5, f"at least {s['supply'] / 1e5:.1f} bar(g), the {s['side']} supply with a valve closed behind the jacket", s["why"], "pressure")


def checklist(o, res):
    """Every pressure-part check of a survival result `o` as PASS, FAIL or NOT CHECKED."""
    pb, b, by = o["proof_burst"], o["buckling"], o["beyond"]
    worst = lambda rows, k: _worst((v[k]["MS"] for v in rows), min)                                          # noqa: E731
    jacket = [v for k, v in pb.items() if not k.endswith("_header")]
    run = o["running_pressure"]
    rows = [_judge("Maximum expected pressure covers the running jacket", (o["running_meop"] if math.isfinite(run) else run) / 1e5, o["running_meop"] >= run, f"at least {run / 1e5:.1f} bar(g)", "pressure"),
            factor_row(o),
            _margin("Jacket and closeout at proof pressure", worst(jacket, "proof"), "pressure", by["proof"]),
            _margin("Jacket and closeout at burst pressure", worst(jacket, "burst"), "pressure", by["burst"])]
    for side in ("inlet", "outlet"):
        mine = [v for k, v in pb.items() if k.endswith(side + "_header")]
        name = f"{side.capitalize()} manifold at proof and burst"
        ms = _worst([worst(mine, "proof"), worst(mine, "burst")], min) if mine else None
        if len(mine) < len(res.circuits) and not (ms is not None and ms < 0):
            rows.append(_row(name, NOT, ms, "margin at least 0" if mine else "", "needs cooling.manifold on every circuit and structures.header_wall", "pressure"))
        else:
            rows.append(_margin(name, ms, "pressure", sorted({*by["proof"], *by["header"]})))
    for key, name in (("ligament_primary", "Liner buckling between the ribs"), ("ring_on_ties", "Liner buckling as a ring held by the ribs")):
        rows.append(_margin(name, _worst((d[key][0] for d in b.values()), min), "buckling", by["buckling"]))
    ls = o["load_split"]
    rows.insert(1, supply_row(o))
    rows.append(_judge("Collapse of the wall while firing, pressure stress", ls["worst_primary"], ls["worst_primary"] < 1, "below 1", "wall", by["wall"]))
    rows.append(_judge("Shakedown, thermal and pressure stress", ls["worst_range"], ls["worst_range"] <= 1, "at most 1", "wall", by["wall"],
                       why="" if ls["worst_range"] <= 1 else "the wall yields at every fire, so its life is set by fatigue"))
    name, limit = "Ratcheting, Bree diagram", "0 members in the ratchet region"
    members = lambda q: ", ".join(r["member"] for r in q)                                                    # noqa: E731
    if ls["ratchets"]:
        rows.append(_row(name, FAIL, len(ls["ratchets"]), limit, members(ls["ratchets"]) + " in the ratchet region", "wall"))
    elif ls["ratchets_total"]:
        rows.append(_row(name, NOT, None, limit, members(ls["ratchets_total"]) + " in the ratchet region once the restraint of the closeout is added, which the diagram does not cover", "wall"))
    else:
        st, why = status(True, by["wall"], value=_worst([ls["worst_primary"], ls["worst_range"]]))
        rows.append(_row(name, st, 0 if st == PASS else None, limit, why or "also with the restraint of the closeout added to the wall gradient", "wall"))
    rows += [creep_row(o["creep"]), fatigue_row(res)]
    f = o["joints"].get("flange")
    if f:
        rows.append(_margin("Flange bolts at proof and burst", f["MS"], "joints", blank=f["blank"] if f["MS"] >= 0 else (), why="the preload is above the proof strength of the bolts" if f["overtightened"] else ""))
        gone = f["blank"] + (["structures.flange.preload_stress"] if f["separation"] is None else [])
        rows.append(_margin("Flange stays closed at proof pressure", f["separation"], "joints", blank=gone))
    else:
        rows += [_row(n, NOT, group="joints", why="needs structures.flange") for n in ("Flange bolts at proof and burst", "Flange stays closed at proof pressure")]
    ip = o["joints"].get("injector_plate")
    if ip is None:
        rows.append(_row("Injector plate at proof pressure", NOT, group="joints", why="needs structures.injector_plate"))
    elif ip["MS"] is None:
        rows.append(_row("Injector plate at proof pressure", NOT, group="joints", why=ip["why"]))
    else:
        rows.append(_margin("Injector plate at proof pressure", ip["MS"], "joints", ip["beyond"], ip["blank"] if ip["MS"] >= 0 else ()))          # no material brings a negative margin back
    bare = uncooled(res)
    if bare:
        rows.append(_row("Wall outside the cooling jacket", NOT, group="wall", why="no check covers x " + ", ".join(f"{a * 1e3:.0f} to {b * 1e3:.0f} mm" for a, b in bare)))
    rows = [dict(r, status=NOT, why=BELOW_SUPPLY) if r["status"] == PASS and shut(o) and r["name"] in AT_MEOP else r for r in rows]
    rows += own_rows(res)
    rows.append(_row("Pressure surge when a valve closes", NOT, group="pressure", why="not in these checks: add the surge to structures.meop_g"))
    return summarise(rows)


def own_rows(res):
    """Checks that a design asks for with a block of its own: every joint, the flaw and the print distortion. A block that is given is never silent."""
    from bsep_sim.structures import crack, joints
    s, rows = res.config.structures, []
    if s is None:
        return rows
    for j in getattr(res, "joints", None) or joints.of(res):
        bad, gone = ([r["label"].lower() for r in j["rows"] if r["status"] == k] for k in (FAIL, NOT))
        known = [r["margin"] for r in j["rows"] if r["status"] != NOT and r["margin"] is not None]
        rows.append(_row(f"Joint, {j['name']}", j["status"], min(known) if known and j["status"] != NOT else None, "every margin at least 0", ", ".join(bad or gone), "joints"))
    if s.flaw is not None:
        name, limit = "Flaw in the hot wall", "survives the fires"
        if not getattr(res, "structures", None):
            rows.append(_row(name, NOT, None, limit, "the wall stress screen has no result", "life"))
        else:
            f = crack.assess(res)
            n = f.get("fires")
            rows.append(_row(name, f["status"], n if n is not None and math.isfinite(n) else None, f"at least {f['n_fires']} fires" if n is not None else limit, f["why"], "life"))
    if s.print_strain is not None:
        rows.append(_row("Print distortion", NOT, group="wall", why="not run here, it takes about 40 s: bsep printstrain"))
    return rows


def uncooled(res):
    """[(x0, x1)] parts of the contour, m, longer than 2 % of it that no circuit cools."""
    spans = sorted((float(a.min()), float(a.max())) for c in res.circuits for leg in c["legs"] for a in [leg.arrays()["x"]])
    x0, x1 = float(res.contour.x[0]), float(res.contour.x[-1])
    out, at = [], x0
    for a, b in [*spans, (x1, x1)]:
        if a - at > 0.02 * (x1 - x0):
            out.append((at, a))
        at = max(at, b)
    return out


def summarise(rows):
    bad = [r["name"] for r in rows if r["status"] == FAIL]
    left = [r["name"] for r in rows if r["status"] == NOT]
    return dict(rows=rows, verdict=FAIL if bad else "INCOMPLETE" if left else PASS, failed=bad, not_checked=left)


def said(row):
    """A row in one phrase: its name, value and what was wanted."""
    v = "" if row["value"] is None else f" {row['value']:.3g}"
    return row["name"][0].lower() + row["name"][1:] + v + (f" ({row['limit']})" if row["limit"] else "")


def of(res):
    """The check list of an engine result, or the reason why there is none."""
    o = getattr(res, "survival", None)
    if o is not None:
        return o["checklist"]
    return not_run(why_none(res), res)


def why_none(res):
    """Why an engine result has no pressure-part checks: the input that is missing, or what stopped them."""
    s = res.config.structures
    if s is None or not getattr(res, "circuits", None):
        return "the checks need a cooling circuit and a structures block"
    if s.closeout_thickness is None:
        return "not given: structures.closeout_thickness"
    stopped = next((f for f in res.flags if f.startswith("SURVIVAL: not assessed")), None)
    if stopped:
        return stopped.removeprefix("SURVIVAL: ")
    if not res.summary.get("structures_ok"):
        return next((f.removeprefix("STRUCTURES: ") for f in res.flags if f.startswith("STRUCTURES: no ")), "the wall stress screen has no result for this liner")
    return "not given: structures.meop_g or a feed block"


def not_run(why, res=None):
    """The check list of a design whose pressure-part checks could not run at all. The checks it asks for itself are still in it."""
    out = summarise([_row("Pressure-part checks", NOT, why=why)] + (own_rows(res) if res is not None else []))
    return out if out["failed"] else dict(out, verdict=NOT)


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
        why = why_none(res)
        print(f"pressure parts: NOT CHECKED: {why}")
        o = dict(checklist=not_run(why, res), load_split=None, sizing=None)
        for r in o["checklist"]["rows"][1:]:
            print(f"  {r['status']:11s} {r['name']}{'  (' + r['why'] + ')' if r['why'] else ''}")
    else:
        print_cli(o)
    if a.out:
        import json
        from pathlib import Path

        from bsep_sim.report.document import _json_default
        Path(a.out).parent.mkdir(parents=True, exist_ok=True)
        Path(a.out).write_text(json.dumps({k: o[k] for k in ("checklist", "load_split", "sizing")}, indent=1, default=_json_default), encoding="utf-8")
        print(f"written to {a.out}")
    return 1 if o["checklist"]["verdict"] == NOT else 3 if o["checklist"]["verdict"] == FAIL else 0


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
        needs = "no result" if r["needed"] is None else f"{r['needed'] * 1e3:.3f}"
        print(f"  {r['part']:26s} {r['criterion']:42s} needs {needs}, given {given}  "
              f"{NOT if r['ok'] is None else PASS if r['ok'] else FAIL}{'  (' + r['why'] + ')' if r['why'] else ''}")
