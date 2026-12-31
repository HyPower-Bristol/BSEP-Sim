# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Bolted joints of the chamber: bolts, flange ring, separation and O-ring, and the bolts and thickness that would fit (docs/models/structures-joints.md). SI units.

Joint model of NASA TM-106943 (Chambers 1995), with its equation numbers:
  preload       nominal 0.65 of the bolt's yield load (Eq 3) or T/(K D) from a torque (Eq 1), +- 25 % for a hand torque wrench on a lubricated bolt, less 5 % of the
                smallest value for relaxation (Eqs 11 to 16), nut factor 0.11 to 0.15 lubricated
  stiffness     bolt K_b = A E_b/L on the nominal diameter (Eq 32), clamped plates K_j as two cones, phi = K_b/(K_b + K_j) (Eq 29). The report takes 45 degree
                cones (Eq 33), which read 1.6 to 1.7 times a finite-element solution. 30 degree cones (Shigley) read 1.1 to 1.2 times it. A stiffness that is too
                high makes the bolt load too small, so the bolts use 30 degrees. Separation and heat use 45, the unsafe side for them
  bolt load     P_b = P_max + SF n phi P (Eq 17), and at least SF P, which is what the bolt carries once the plates have parted
  separation    P_min >= 1.4 (1 - n phi) P, 1.4 for pressure joints (Eq 68), plus the load that a gasket needs
  temperature   preload change K_b K_j/(K_b + K_j) L (e_flange - e_bolt) (Eq 10, with the thermal strains of both)
The pressure load is p pi/4 D_seal^2, the end load of a closed vessel. It is an upper value for a joint in front of an open nozzle.
Factors on the pressure: proof 1.5 against yield, burst 2.5 against ultimate (NASA JSC 65828, as in survival.py).
Flange ring: flat free ring under the bolt load at the bolt circle. The end load pulls on it at the bore, where the wall is, and the rest of the bolt load presses at the seal.
Exact plate solution for each (`ring_stress`, derived on the page).
O-ring: squeeze 8 to 32 % (NASA SP-8119, section 2.5.1.1.1), groove fill below 100 % because rubber does not compress.

Not modelled: prying and rotation of the flange, shear, bending and fatigue of the bolts, uneven heating, leak rate, creep. UNVALIDATED: no joint test is held."""
from __future__ import annotations

import math

PRELOAD_FRACTION, PRELOAD_SPREAD, RELAXATION = 0.65, 0.25, 0.05
NUT_FACTOR = (0.11, 0.15)
SF_SEPARATION = 1.4
SQUEEZE = (0.08, 0.32)
EDGE = 1.5                      # smallest distance from a hole centre to the edge of a clamped part over the bolt diameter, NASA-STD-5020 (2012) page 20 and A.5: a condition there for a joint of low fatigue risk that opens before its bolts break
HEAD = 1.5                      # bearing diameter of a typical aerospace bolt head over its nominal diameter, TM-106943 page 13
PITCH = {"M3": 0.5e-3, "M4": 0.7e-3, "M5": 0.8e-3, "M6": 1.0e-3, "M8": 1.25e-3, "M10": 1.5e-3, "M12": 1.75e-3, "M16": 2.0e-3}      # coarse sizes of ISO 4014, 4017 and 4762, checked against the tables of the open part library bd_warehouse 0.4.0
PASS, FAIL, NOT = "PASS", "FAIL", "NOT CHECKED"


def tensile_area(d, pitch, k=0.9743):
    """Tensile stress area of a thread: pi/4 (d - 0.9743 p)^2, TM-106943 Eq 4. Printed for inch threads. Metric threads have a rounder root and about 1 % more area, so this is the safe side."""
    return math.pi / 4.0 * (d - k * pitch) ** 2


def joint_stiffness(E, d, L, angle=45.0):
    """Clamped plates of one bolt, two cones from a head of 1.5 d: NASA/TM-20250005284 Eq F.27, twice in series. 45 degrees is Eq 33 of TM-106943. 30 is "the popular value" (page 20
    of TM-20250005284, which gives 21.8 to 36 degrees for measured joints)."""
    a = math.tan(math.radians(angle))
    return math.pi * E * d * a / (2.0 * math.log(5.0 * (a * L + 0.5 * d) / (a * L + 2.5 * d)))


def stiffness_factor(Eb, Ej, d, L, angle=45.0):
    """(phi, K_b, K_j)."""
    kb, kj = math.pi / 4.0 * d * d * Eb / L, joint_stiffness(Ej, d, L, angle)
    return kb / (kb + kj), kb, kj


def preload(nominal, spread=PRELOAD_SPREAD, relaxation=RELAXATION):
    """(smallest, largest) preload of one bolt for a nominal value, Eqs 11 to 16: P_min = P (1 - u) - r P_min."""
    return nominal * (1.0 - spread) / (1.0 + relaxation), nominal * (1.0 + spread)


def torque_preload(T, d, spread=PRELOAD_SPREAD, relaxation=RELAXATION, nut=NUT_FACTOR):
    """(smallest, largest) preload for a torque, with the nut factor at the end that is worse for each."""
    return preload(T / (nut[1] * d), spread, relaxation)[0], preload(T / (nut[0] * d), spread, relaxation)[1]


def ring_stress(W, d_bc, d_reaction, d_in, d_out, h, nu=0.3):
    """Hoop bending stress at the bore of a flat ring, free at both edges, with the load W on the bolt circle and its reaction on the seal circle. Thin plate, exact:
    s = 3 W/(2 pi h^2) (1 + nu) [2 K^2/(K^2 - 1) ln(r2/r1) + (1 - nu)/(1 + nu) (r2^2 - r1^2)/(r_o^2 - r_i^2)] with K = r_o/r_i. Bolts between the seal and the rim."""
    a, b, r1, r2 = 0.5 * d_in, 0.5 * d_out, *sorted((0.5 * d_reaction, 0.5 * d_bc))
    return 3.0 * W / (2.0 * math.pi * h * h) * (2.0 * (1.0 + nu) * b * b * math.log(r2 / r1) + (1.0 - nu) * (r2 * r2 - r1 * r1)) / (b * b - a * a)


def flange_stress(W, end, d_bc, d_seal, d_in, d_out, h):
    """`ring_stress` for the bolt load W with the end load taken at the bore, the longest arm it can have, and W - end at the seal."""
    return ring_stress(end, d_bc, d_in, d_in, d_out, h) + ring_stress(W - end, d_bc, d_seal, d_in, d_out, h)


def ring_thickness(W, end, d_bc, d_seal, d_in, d_out, allow):
    """Thickness at which `flange_stress` equals `allow`."""
    return math.sqrt(flange_stress(W, end, d_bc, d_seal, d_in, d_out, 1.0) / allow)


def _row(id, label, status, margin=None, value=None, limit=None, unit="", why=""):
    return dict(id=id, label=label, status=status, margin=margin, value=value, limit=limit, unit=unit, why=why)


def _ms(id, label, limit, value, unit, why=""):
    m = limit / value - 1.0 if value > 0 else math.inf
    return _row(id, label, PASS if m >= 0 else FAIL, m, value, limit, unit, why)


def _strain(cfg, name, T, T0):
    """Free thermal strain from T0 to T of a named material or an IN718 condition."""
    from bsep_sim.materials import registry
    from bsep_sim.nozzle.extension_structure import expansion
    m = registry.get(name)
    return expansion(m, T) - expansion(m, T0)


def check(j, *, p, Sy, Eb, Ej, n=None, bolt=None, t=None, proof=1.5, burst=2.5, dstrain=None, hot="", warm=(1.0, 1.0, "")):
    """One joint at gauge pressure p. j: config Joint. Sy(T): flange yield. dstrain: thermal strain of the flange less that of the bolt, None = not given.
    warm: (yield, tensile strength) of the bolt material at T_bolt over those when cold, and why they are not known. n, bolt, t replace the joint's own values (sizing). -> dict(values, rows)."""
    n, bolt = n or j.n_bolts, bolt or j.bolt
    d, A = float(bolt[1:]) * 1e-3, tensile_area(float(bolt[1:]) * 1e-3, PITCH[bolt])
    t1 = t or j.thickness
    L = t1 + (j.mate_thickness or t1)
    phi, kb, kj = stiffness_factor(Eb, Ej, d, L)
    phi_bolt = stiffness_factor(Eb, Ej, d, L, 30.0)[0]
    lo, hi = torque_preload(j.torque, d, j.preload_spread) if j.torque else preload(j.preload_fraction * j.bolt_yield * A, j.preload_spread)
    cold = (lo, hi)
    if dstrain is not None:
        dP = kb * kj / (kb + kj) * L * dstrain
        lo, hi = lo + min(dP, 0.0), hi + max(dP, 0.0)
    F = p * math.pi / 4.0 * j.seal_diameter ** 2 / n
    q, qs = j.load_plane * phi_bolt, j.load_plane * phi
    rows, y, u = [], warm[0] * j.bolt_yield * A, warm[1] * j.bolt_uts * A
    rows.append(_ms("bolt_yield", "Bolt, yield at proof pressure", y, max(hi + proof * q * F, proof * F), "N"))
    rows.append(_ms("bolt_ultimate", "Bolt, ultimate at burst pressure", u, max(hi + burst * q * F, burst * F), "N"))
    if warm[2]:
        for r in rows:
            if r["status"] == PASS:
                r.update(status=NOT, why=warm[2])
    need = SF_SEPARATION * (1.0 - qs) * F
    if j.gasket_load is None:
        short = lo < need
        rows.append(_row("separation", "Joint stays closed", FAIL if short else NOT, lo / need - 1.0 if short else None, need, lo, "N",
                         "" if short else "the seal load is not given (gasket_load, 0 for an O-ring in a groove)"))
    else:
        rows.append(_ms("separation", "Joint stays closed", max(lo, 0.0), need + j.gasket_load / n, "N", "" if lo > 0 else "the bolts are slack when hot"))
    rows.append(_row("temperature", "Preload change when hot", PASS if dstrain is not None else NOT, why="" if dstrain is not None else "T_flange and T_bolt are not given, so the margins are those of a cold joint"))
    if hot:
        rows[-1].update(status=NOT, why=hot)
    W = n * max(hi + proof * q * F, proof * F)
    s = flange_stress(W, n * proof * F, j.bolt_circle, j.seal_diameter, j.bore, j.outer_diameter, min(t1, j.mate_thickness or t1))
    rows.append(_ms("flange", "Flange ring, yield at proof pressure", Sy, s, "Pa") if Sy else _row("flange", "Flange ring, yield at proof pressure", NOT, value=s, unit="Pa", why="no yield strength is held for the flange at its temperature"))
    rows.append(_ms("spacing", "Bolt heads fit round the circle", math.pi * j.bolt_circle, n * HEAD * d, "m"))
    edge = min(j.outer_diameter - j.bolt_circle, j.bolt_circle - j.seal_diameter)
    rows.append(_ms("edge", "Bolt heads fit between seal and rim", edge, HEAD * d, "m"))
    rows.append(_ms("rim", "Bolt holes clear of the rim", 0.5 * (j.outer_diameter - j.bolt_circle) * (1.0 + 1e-9), EDGE * d, "m"))
    return dict(rows=rows + o_ring(j), bolt=bolt, n=n, d=d, area=A, thickness=t1, grip=L, phi=phi, phi_bolt=phi_bolt, kb=kb, kj=kj, preload_min=lo, preload_max=hi, preload_cold=cold, load_per_bolt=F, end_load=F * n,
                clamp_load=W, end_load_proof=n * proof * F, ring_stress=s, need=need)


def _warm(registry, name, T, T0):
    """(yield, tensile strength) of a bolt material at T over those at T0, at most 1, and why they are not known. The strengths given for a bolt are those of a cold bolt."""
    if T is None:
        return 1.0, 1.0, ""
    try:
        m = registry.get(name)
        return (*(min(m.value(q, T) / m.value(q, T0), 1.0) for q in ("yield", "uts")), "")
    except (registry.NoData, ValueError) as e:
        return 1.0, 1.0, f"the strength of the {name} bolt at {T:.0f} K is not known: {e}"


def o_ring(j):
    """Squeeze, groove fill and temperature of the O-ring."""
    o = j.o_ring
    if o is None:
        return [_row("seal", "Seal", NOT, why="no O-ring groove is given")]
    s, fill = 1.0 - o.groove_depth / o.section, math.pi / 4.0 * o.section ** 2 / (o.groove_depth * o.groove_width)
    ok = SQUEEZE[0] <= s <= SQUEEZE[1]
    rows = [_row("squeeze", "O-ring squeeze", PASS if ok else FAIL, min(s / SQUEEZE[0], SQUEEZE[1] / s if s > 0 else 0.0) - 1.0, s, SQUEEZE[0] if s < SQUEEZE[0] else SQUEEZE[1], "-", "range 8 to 32 %"),
            _ms("fill", "O-ring fits its groove", 1.0, fill, "-")]
    T, lim = j.T_seal or j.T_flange, o.T_max
    rows.append(_row("seal_T", "O-ring temperature", NOT, why="give T_seal (or T_flange) and the o_ring T_max of its supplier") if T is None or lim is None else _ms("seal_T", "O-ring temperature", lim, T, "K"))
    return rows


def status(rows):
    s = [r["status"] for r in rows]
    return FAIL if FAIL in s else NOT if NOT in s else PASS


def size(j, **kw):
    """For every bolt size the smallest number of bolts, in steps of 2 from 4, and the thickness that pass. -> rows. A size that cannot is listed with the check that stops it."""
    out = []
    for bolt in PITCH:
        d = float(bolt[1:]) * 1e-3
        best, why = None, ""
        for n in range(4, int(math.pi * j.bolt_circle / (HEAD * d)) + 1, 2):
            t = j.thickness or 2.0 * d
            for _ in range(30):                                  # the grip changes the stiffness, the stiffness the bolt load, the load the thickness
                r = check(j, n=n, bolt=bolt, t=t, **kw)
                t_new = max(ring_thickness(r["clamp_load"], r["end_load_proof"], j.bolt_circle, j.seal_diameter, j.bore, j.outer_diameter, kw["Sy"]), 1e-4)
                done, t = abs(t_new - t) < 1e-7, t_new
                if done:
                    break
            t *= 1.0 + 1e-4
            r = check(j, n=n, bolt=bolt, t=t, **kw)
            bad = [x for x in r["rows"] if x["status"] == FAIL and x["id"] not in ("squeeze", "fill", "seal_T")]
            if not bad:
                best = r
                break
            why = bad[0]["label"]
            if bad[0]["id"] in ("edge", "rim"):
                break
        out.append(dict(bolt=bolt, n=best["n"], thickness=best["thickness"], clamp_load=best["clamp_load"], why="") if best else
                   dict(bolt=bolt, n=None, thickness=None, clamp_load=None, why=why or "fewer than 4 bolts fit"))
    return out


def of(res):
    """Every joint of an analysed engine: [dict(name, status, rows, sizes, ...)]. Empty when the config has none."""
    from bsep_sim.materials import registry
    from bsep_sim.structures import survival as sv
    cfg = res.config
    s = cfg.structures
    if s is None or not s.joints:
        return []
    amb, out = cfg.operating.p_amb, []
    try:
        P = sv.Props(cfg, s.printed)
    except ValueError:                                                # a liner without strength data
        P = None
    f = sv.FACTORS["component"]
    kw0 = dict(proof=s.proof_factor or f[0], burst=s.burst_factor or f[1])
    for j in s.joints:
        q = [] if s.meop_g is None else [(s.meop_g, "structures.meop_g")]
        q += [] if cfg.feed is None else [(cfg.feed.p_fuel_delivery - amb, "fuel delivery pressure"), (cfg.feed.p_ox_delivery - amb, "oxidiser delivery pressure")]
        p, basis = max(q) if q else (None, "")          # a given maximum below what the feed can deliver does not count
        if j.pressure is not None:
            basis = "given for this joint" + (f", below the {p / 1e5:.0f} bar gauge of the {basis}" if p is not None and j.pressure < p else "")
            p = j.pressure
        if p is None:
            out.append(dict(name=j.label, status=NOT, rows=[_row("pressure", "Pressure", NOT, why="give pressure, structures.meop_g or a feed block")], sizes=[], pressure=None, basis=basis))
            continue
        Tf, Tb, ds, hot = j.T_flange or s.T_start, j.T_bolt or s.T_start, None, ""
        if j.T_flange is not None and j.T_bolt is not None:
            try:
                ds = _strain(cfg, cfg.liner, Tf, s.T_start) - _strain(cfg, j.bolt_material, Tb, s.T_start)
            except (registry.NoData, ValueError) as e:
                hot = str(e)
        warm = _warm(registry, j.bolt_material, j.T_bolt, s.T_start)
        take = P.take if P is not None else list
        take()
        gone, held = [], {}
        for k, name, get in (("Eb", f"modulus of the {j.bolt_material} bolt at {Tb:.0f} K", lambda: registry.get(j.bolt_material).E(Tb)), ("Ej", f"modulus of the flange at {Tf:.0f} K", lambda: P.E(Tf)),
                             ("Sy", f"yield strength of the flange at {Tf:.0f} K", lambda: P.Sy(Tf))):
            try:
                held[k] = get()
                out_of = take()
            except (ValueError, KeyError, TypeError, AttributeError):
                held[k], out_of = None, [name]
            if out_of or not held[k]:
                held[k] = None
                gone.append(name)
        if held["Eb"] is None or held["Ej"] is None:                  # without a stiffness no bolt load can be found, and the engine goes on
            rows = [_row("data", "Bolts and flange", NOT, why="no data are held for the " + " and the ".join(gone))] + o_ring(j)
            out.append(dict(name=j.label, pressure=p, basis=basis, sizes=[], Sy=held["Sy"], T_flange=Tf, T_bolt=Tb, rows=rows, status=status(rows)))
            continue
        kw = dict(kw0, p=p, dstrain=ds, hot=hot, warm=warm, **held)
        low = [f"{k} factor {kw0[k]:g}" for k in ("proof", "burst") if kw0[k] < 1.0]
        sizes = size(j, **kw) if held["Sy"] and not low else []
        r = dict(name=j.label, pressure=p, basis=basis, sizes=sizes, Sy=kw["Sy"], T_flange=Tf, T_bolt=Tb)
        if j.n_bolts and j.bolt and j.thickness:
            r.update(check(j, **kw))
        else:
            r["rows"] = [_row("joint", "Joint", NOT, why="give bolt, n_bolts and thickness to check a joint")]
        first = next((q for q in sizes if q["n"]), None)              # what is still open for the sizes listed: checks that did not run, and the O-ring, which no size changes
        r["sizes_open"] = [q["label"] for q in check(j, n=first["n"], bolt=first["bolt"], t=first["thickness"], **kw)["rows"] if q["status"] != PASS] if first else []
        if low:
            r["rows"] = r["rows"] + [_row("factors", "Proof and burst factors", FAIL, min(kw0["proof"], kw0["burst"]) - 1.0, min(kw0["proof"], kw0["burst"]), 1.0, "-", ", ".join(low) + ": below 1 the test would load the joint less than it runs")]
        r["status"] = status(r["rows"])
        out.append(r)
    return out


def flags(joints):
    out = []
    for j in joints:
        bad = [r for r in j["rows"] if r["status"] == FAIL]
        gone = [r for r in j["rows"] if r["status"] == NOT]
        if bad:
            out.append(f"JOINT {j['name']}: FAIL, " + ", ".join(f"{r['label'].lower()} margin {r['margin']:+.2f}" for r in bad))
        if gone:
            out.append(f"JOINT {j['name']}: NOT CHECKED, " + ", ".join(f"{r['label'].lower()} ({r['why']})" for r in gone))
    return out


def add_cli(sub):
    from bsep_sim.cli import STRICT
    p = sub.add_parser("joints", help="bolts, flange thickness, joint separation and O-ring of the chamber joints (docs/models/structures-joints.md)")
    p.add_argument("config", help="design file with a structures.joints list")
    p.add_argument("-o", "--out", default=None, help="also write the checks as CSV")
    p.add_argument("--strict", action="store_true", help=STRICT)


def run_cli(a, cfg):
    from bsep_sim.engine.analysis import analyze
    if cfg.structures is None or not cfg.structures.joints:
        from bsep_sim.engine.io import ConfigError
        raise ConfigError("the design has no structures.joints list")
    out = of(analyze(cfg.model_copy(update=dict(transient=None, losses=None)), run_regen=False))
    for j in out:
        print(f"\n{j['name']}: {j['status']}" + ("" if j["pressure"] is None else f"\n  pressure {j['pressure'] / 1e5:.1f} bar gauge ({j['basis']})"))
        if "phi" in j:
            print(f"  {j['n']} x {j['bolt']}, preload {j['preload_min'] / 1e3:.2f} to {j['preload_max'] / 1e3:.2f} kN a bolt, pressure load {j['load_per_bolt'] / 1e3:.2f} kN a bolt, {100 * j['phi_bolt']:.0f} % of it on the bolt if it acts under the head")
        for r in j["rows"]:
            print(f"  {r['status']:<12} {r['label']:<38} " + (f"margin {r['margin']:+.2f}" if r["margin"] is not None else r["why"]))
        if any(s["n"] for s in j["sizes"]):
            print(("  smallest that passes:  " if not j["sizes_open"] else f"  smallest for bolts and flange, still open: {', '.join(j['sizes_open']).lower()}:  ") + ", ".join(f"{s['n']} x {s['bolt']} with {1e3 * s['thickness']:.1f} mm" for s in j["sizes"] if s["n"]))
    print("\nUNVALIDATED: no joint test is held")
    if a.out:
        import csv
        from pathlib import Path
        Path(a.out).parent.mkdir(parents=True, exist_ok=True)
        with open(a.out, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["joint", "check", "status", "margin", "value", "limit", "unit", "why"])
            w.writerows([j["name"], r["label"], r["status"], r["margin"], r["value"], r["limit"], r["unit"], r["why"]] for j in out for r in j["rows"])
        print(f"written to {a.out}")
    from bsep_sim.cli import verdict_code
    return verdict_code(*([f"{j['name']}: {r['label']}" for j in out for r in j["rows"] if r["status"] == s] for s in (FAIL, NOT)), a.strict)
