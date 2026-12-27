# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Cold-flow test reduction: measured against design CdA of each injector circuit, with tares (docs/models/injector-cold-flow.md).

A test is a table of points, one row each. The `kind` of a row is
  zero   no flow: the reading of the pressure and thrust channels at rest, taken off every other point of its circuit
  line   flow through the supply line without the injector: gives the line loss K mdot^2 / rho between sensor and injector
  test   flow through the injector
CdA = mdot / sqrt(2 rho dp), dp after both tares. The value used is the least-squares fit through the origin of mdot against
sqrt(2 rho dp). No uncertainty is made up: the scatter of the points is shown as scatter, and an instrument part appears only
when the table gives instrument uncertainties."""
from __future__ import annotations

import csv
import io
import math
from pathlib import Path

import numpy as np

from bsep_sim.textio import dump_json

KINDS, CIRCUITS = ("zero", "line", "test"), ("ox", "fuel")
NUMBERS = ("mdot_kg_s", "mass_kg", "tare_kg", "time_s", "p_up_bar", "p_down_bar", "T_C", "thrust_N", "u_mdot_kg_s", "u_mass_kg",
           "u_time_s", "u_p_bar")
COLUMNS = ("circuit", "kind", *NUMBERS)
# readings outside these are typing or unit errors: (lowest, highest)
RANGE = dict(mdot_kg_s=(1e-6, 1e4), mass_kg=(1e-4, 1e5), tare_kg=(0.0, 1e5), time_s=(1e-3, 1e6), p_up_bar=(-1.02, 5e3), p_down_bar=(-1.02, 5e3),
             T_C=(-200.0, 200.0), thrust_N=(-1e7, 1e7), u_mdot_kg_s=(0.0, 1e4), u_mass_kg=(0.0, 1e5), u_time_s=(0.0, 1e6), u_p_bar=(0.0, 5e3))
REST_BAR = 0.5                  # flag a zero reading above this
FLUIDS = ("WATER", "IPA", "ETHANOL", "LOX", "RP1")
P_AMBIENT = 1.01325e5           # Pa, for the cavitation number of a test that discharges to the room
OFFSET_PART = 0.02              # flag a leftover pressure offset above this part of the lowest pressure drop
BAND = (0.5, 2.0)               # measured over design CdA that is used without asking
# largest difference between the two circuits' measured over design CdA with the right labels: 7.7 and 8.1 % against the size with friction, 14.4 and
# 14.8 % against the size without it. One injector (Engine 4, coaxial swirl), its two scored fires, with an inlet length that no drawing gives:
# data/validation/injector_swirl_e4_cda.csv
PAIR_FRICTION, PAIR_PLAIN = 0.08105, 0.14767
PAIR_FROM = "one coaxial swirl injector in two fires, inlet length assumed"
CARRY = 1.0                     # propellant CdA over water CdA, the held model factor of engine/hardware.py


def read_points(text):
    """[dict] from CSV text with a header of COLUMNS names. Lines that start with # are comments."""
    lines = [q for q in text.splitlines() if q.strip() and not q.lstrip().startswith("#")]
    if len(lines) < 2:
        raise ValueError("cold-flow table: a header and at least one row are needed")
    rows = csv.DictReader(io.StringIO("\n".join(lines)), skipinitialspace=True)
    names = [str(q).strip() for q in rows.fieldnames]
    twice = sorted({q for q in names if q and names.count(q) > 1})
    if twice:
        raise ValueError(f"cold-flow table: column {', '.join(twice)} is there twice")
    rows.fieldnames = names = [q or f"blank {i}" for i, q in enumerate(names)]           # a spreadsheet can leave trailing commas
    blank = [q for q in names if q.startswith("blank ")]
    bad = [q for q in names if q not in COLUMNS and q not in blank]
    if bad:
        raise ValueError(f"cold-flow table: unknown column {', '.join(bad)}. Known: {', '.join(COLUMNS)}")
    out = []
    for i, r in enumerate(rows, 2):
        if not any(str(v).strip(" ,[]'") for v in r.values() if v is not None):
            continue                                                                       # an empty spreadsheet row
        if any(str(r[q] or "").strip() for q in blank):
            raise ValueError(f"cold-flow table, line {i}: a value stands in a column without a name")
        if any(str(q).strip() for q in r.pop(None, [])) or any(v is None for v in r.values()):
            raise ValueError(f"cold-flow table, line {i}: the number of cells does not match the header")
        p = dict(line=i, circuit=(r.get("circuit") or "").strip().lower(), kind=(r.get("kind") or "test").strip().lower())
        if p["circuit"] not in CIRCUITS or p["kind"] not in KINDS:
            raise ValueError(f"cold-flow table, line {i}: circuit is ox or fuel, kind is zero, line or test")
        for k in NUMBERS:
            v = (r.get(k) or "").strip()
            try:
                p[k] = float(v) if v else None
            except ValueError:
                raise ValueError(f"cold-flow table, line {i}: {k} is not a number: {v}") from None
            if p[k] is not None and not math.isfinite(p[k]):
                raise ValueError(f"cold-flow table, line {i}: {k} is not a finite number")
            if p[k] is not None and not RANGE[k][0] <= p[k] <= RANGE[k][1]:
                raise ValueError(f"cold-flow table, line {i}: {k} {p[k]:g} is outside {RANGE[k][0]:g} to {RANGE[k][1]:g}. Pressures are gauge, in bar")
        out.append(p)
    return out


def _flow(p):
    """(mass flow, its relative instrument uncertainty or None) of a flow meter or of a weighed catch."""
    where = f"cold-flow table, line {p['line']}: "
    if p["mdot_kg_s"] is not None:
        if p["mass_kg"] is not None:
            raise ValueError(where + "give mdot_kg_s or mass_kg, one of the two")
        m, u = p["mdot_kg_s"], p["u_mdot_kg_s"]
        if m <= 0:
            raise ValueError(where + "mdot_kg_s must be above 0")
        return m, None if u is None else u / m
    if p["mass_kg"] is None or p["time_s"] is None or p["time_s"] <= 0:
        raise ValueError(where + "needs mdot_kg_s, or mass_kg with time_s")
    caught = p["mass_kg"] - (p["tare_kg"] or 0.0)
    if caught <= 0:
        raise ValueError(where + "the caught mass after the tare is not above 0")
    um, ut = p["u_mass_kg"], p["u_time_s"]
    # the catch and the empty vessel are two weighings
    u = None if um is None or ut is None else math.hypot(um * (math.sqrt(2) if p["tare_kg"] else 1) / caught, ut / p["time_s"])
    return caught / p["time_s"], u


def reduce_circuit(points, density, T_default=293.15):
    """Measured CdA of one circuit. density(T) [kg/m3] of the test fluid."""
    zero = [p for p in points if p["kind"] == "zero"]
    flags = []

    def rest(key):
        v = [p[key] for p in zero if p[key] is not None]
        return float(np.mean(v)) if v else 0.0
    p0, d0, f0 = rest("p_up_bar"), rest("p_down_bar"), rest("thrust_N")
    if not zero:
        flags.append("no zero row: the pressure sensors are taken to read 0 without flow")
    elif max(abs(p0), abs(d0)) > REST_BAR:
        flags.append(f"the zero reading is {p0 if abs(p0) >= abs(d0) else d0:+.2f} bar: check the sensor and the units")

    def state(p):
        if p["p_up_bar"] is None:
            raise ValueError(f"cold-flow table, line {p['line']}: p_up_bar is missing")
        T = T_default if p["T_C"] is None else p["T_C"] + 273.15
        dp = (p["p_up_bar"] - p0) - ((p["p_down_bar"] - d0) if p["p_down_bar"] is not None else 0.0)
        m, u = _flow(p)
        return m, u, dp * 1e5, density(T), T
    line = [state(p) for p in points if p["kind"] == "line"]
    k_line = 0.0
    if line:
        x, y = np.array([[m * m / rho, dp] for m, _, dp, rho, _ in line]).T
        k_line = float(x @ y / (x @ x))
        if k_line <= 0:
            raise ValueError("cold-flow table: the line rows show no pressure loss")
    else:
        flags.append("no line row: the loss between the pressure sensor and the injector is part of the result")
    rows = []
    for p in points:
        if p["kind"] != "test":
            continue
        m, um, raw, rho, T = state(p)
        loss = k_line * m * m / rho
        dp = raw - loss
        if dp <= 0:
            raise ValueError(f"cold-flow table, line {p['line']}: no pressure drop is left after the tares")
        up = p["u_p_bar"]
        n_p = 1 + (p["p_down_bar"] is not None)
        rel = None if um is None or up is None else math.hypot(um, 0.5 * up * 1e5 * math.sqrt(n_p) / dp)
        rows.append(dict(line=p["line"], mdot=m, dp_raw_bar=raw * 1e-5, dp_line_bar=loss * 1e-5, dp_bar=dp * 1e-5, T=T, rho=rho,
                         cda_mm2=m / math.sqrt(2 * rho * dp) * 1e6, instrument_pct=None if rel is None else rel * 100,
                         p_down_bar=0.0 if p["p_down_bar"] is None else p["p_down_bar"] - d0,
                         thrust_change_N=None if p["thrust_N"] is None else p["thrust_N"] - f0))
    if not rows:
        raise ValueError("cold-flow table: a circuit has no test row")
    m, dp, rho = (np.array([r[k] for r in rows]) for k in ("mdot", "dp_bar", "rho"))
    x = np.sqrt(2 * rho * dp * 1e5)
    cda = float(x @ m / (x @ x))
    for r, q in zip(rows, m / (cda * x) - 1):
        r["residual_pct"] = round(float(q) * 100, 6) + 0.0
    each = np.array([r["cda_mm2"] for r in rows])
    offset = None
    if len(rows) >= 3 and np.ptp(dp) > 0.2 * dp.max():                 # mdot^2 / (2 rho) = CdA^2 (dp - offset)
        a, b = np.polyfit(dp, m * m / (2 * rho) * 1e-5, 1)
        offset = float(-b / a) if a > 0 else None
        if offset is not None and abs(offset) > OFFSET_PART * dp.min():
            flags.append(f"the points fit best with a pressure offset of {offset:+.3f} bar: check the zero reading and the line loss")
    if len(rows) < 3:
        flags.append("fewer than 3 test points: no check of the scatter or of a leftover pressure offset")
    return dict(points=rows, n=len(rows), cda_mm2=cda * 1e6, scatter_pct=float(each.std(ddof=1) / each.mean() * 100) if len(rows) > 1 else None,
                zero_up_bar=p0, zero_down_bar=d0, line_loss=k_line, offset_bar=offset, dp_mean_bar=float(dp.mean()),
                T_mean=float(np.mean([r["T"] for r in rows])), flags=flags)


def _design(out, key, flashing):
    """(design CdA [m2], design flow, design drop [Pa], flow area [m2], density) of a sized injector's circuit. The design CdA
    passes the design flow at the design drop. For a flashing propellant that relation fails, so it is Cd times area there."""
    fl, i = out["fluids"], CIRCUITS.index(key)
    row, rho, dp = out["elements"][i], fl["rho_" + key], fl["dp_" + key]
    built = out["resized"][i] if out.get("resized") else row
    if row.get("A_total_mm2"):
        area, m = row["A_total_mm2"] * 1e-6, row["mdot"]
        if flashing:
            return row["Cd"] * area, m, dp, area, rho
    else:
        area, m = math.pi * (built["R_n_mm"] * 1e-3) ** 2 * out["n_elements"], row["mdot_element"] * out["n_elements"]
    return m / math.sqrt(2 * rho * dp), m, dp, area, rho


def _cavitation(row, points, fluid):
    """Flag of a round hole whose cold flow can cavitate where the engine's would not, or None."""
    from bsep_sim.injector import plain_orifice as po
    if fluid != "WATER" or not (row.get("passage") == "round" or "passage" not in row and row.get("n_holes")):
        return None
    import CoolProp.CoolProp as CP
    k = min(po.cavitation_number((p["dp_bar"] + p["p_down_bar"]) * 1e5 + P_AMBIENT, p["p_down_bar"] * 1e5 + P_AMBIENT,
                                 CP.PropsSI("P", "T", p["T"], "Q", 0, "Water")) for p in points)
    if k >= po.K_INCEPTION_SHARP:
        return None
    return (f"cavitation number down to {k:.2f}, below {po.K_INCEPTION_SHARP}: square-edged holes can cavitate in this test and pass less than at "
            "chamber pressure. A back pressure on the outlet avoids it")


def _refusals(circuits, oxidizer):
    """Why the measured coefficients should not go into a design unasked.

    BAND: the largest held error of the swirl model is 27 % in Cd and a hole's Cd is known within about 20 %, so a real test lies
    well inside a factor of 2. The usual slips lie outside it: pound for kilogram is 2.2, psi for bar is 3.8 in CdA, one element
    for three or more is at least 3."""
    out = []
    for k, r in circuits.items():
        if not BAND[0] <= r["ratio"] <= BAND[1]:
            out.append(f"{k}: the measured CdA is {r['ratio']:.3g} times the design, outside {BAND[0]:g} to {BAND[1]:g}. Check the units, the "
                       "circuit and the number of elements flowed")
        elif r["cd"] > 1:
            out.append(f"{k}: the discharge coefficient {r['cd']:.2f} is above 1")
    if oxidizer == "N2O" and "ox" in circuits:
        out.append("ox: a coefficient measured without flashing is no measurement of N2O flow")
    return out


def pair_limit(out):
    """(largest difference to expect between two rightly labelled circuits, words that say what it rests on) for a sized injector.

    The smaller value holds where the friction model gives the design flow at the design drop in both circuits. No pair is held for holes."""
    rows = out["resized"] if len(out.get("resized") or []) == 2 else out["elements"]
    need = [r["dp_friction_bar"] / r["dp_design_bar"] for r in rows if r.get("dp_friction_bar") and r.get("dp_design_bar")]
    if len(need) == 2 and all(abs(q - 1) <= 0.02 for q in need):
        return PAIR_FRICTION, PAIR_FROM
    return PAIR_PLAIN, PAIR_FROM + (", against the size without friction" if len(need) == 2 else ". Nothing is held for this kind of element")


def swap_check(circuits, limit=PAIR_FRICTION, basis=PAIR_FROM):
    """dict(state, text): could ox and fuel be swapped? None for one circuit.

    An error common to both circuits (meter, density) cancels in the quotient of the two ratios. The labels as given leave the difference `seen`,
    swapped labels leave twice the design difference minus `seen`. An order fits when what it leaves is within `limit`.
    ok: only the order given fits. swapped: only the other one, or neither and the other one is closer, for designs far enough apart to tell.
    not checked: everything else."""
    if len(circuits) < 2:
        return None
    a, b = circuits["ox"], circuits["fuel"]
    apart, seen = math.log(b["design_cda_mm2"] / a["design_cda_mm2"]), math.log(a["ratio"] / b["ratio"])
    given, other, most = abs(seen), abs(2 * apart - seen), math.log1p(limit)
    pct = lambda v: f"{100 * math.expm1(v):.1f} %"          # noqa: E731
    found = f"the {pct(most)} found between two rightly labelled circuits ({basis})"
    if given <= most < other:
        return dict(state="ok", text="")
    if other < given and given > most and 2 * abs(apart) > most:
        return dict(state="swapped", text=f"ox is {a['ratio']:.3g} and fuel {b['ratio']:.3g} times the design, and the two fit better the other way round: "
                    f"check that ox and fuel are not swapped. This check can be wrong. The designs differ by {pct(abs(apart))}, so with the right "
                    "labels the same readings come from an injector whose circuits are that far off by themselves. If you know the labels are right, say how as the reason")
    if given <= most:
        return dict(state="not checked", text=f"swapped circuits: NOT CHECKED. The labels as given leave a difference of {pct(given)} and swapped ones {pct(other)}, "
                    f"both within {found}. Check the labels at the stand")
    why = f"the designs differ by only {pct(abs(apart))}, too little to tell a swap" if other < given else "swapped labels fit no better"
    return dict(state="not checked", text=f"swapped circuits: NOT CHECKED. The two circuits are {pct(given)} apart, more than {found}, and {why}. Check the readings and the labels")


def compare(out, points, oxidizer="LOX", fluid="WATER", source="cold-flow test"):
    """The measured CdA of each circuit in `points` beside the design's (`out` of design.size), with what it means at the design flow."""
    from bsep_sim.engine.hardware import density
    flags, circuits = [], {}
    for key in CIRCUITS:
        mine = [p for p in points if p["circuit"] == key]
        if not mine:
            continue
        r = reduce_circuit(mine, lambda T: density(fluid, T, 5e5))
        flashing = key == "ox" and oxidizer == "N2O"
        cda, m, dp, area, rho = (float(q) for q in _design(out, key, flashing))
        got = r["cda_mm2"] * 1e-6 * CARRY
        r.update(design_cda_mm2=cda * 1e6, ratio=got / cda, area_mm2=area * 1e6, cd=got / area, design_cd=cda / area, mdot_design=m, dp_design_bar=dp * 1e-5)
        if flashing:
            r["flags"].append("N2O flashes in the hole: a cold-flow CdA in another fluid gives its area and entry loss, and no pressure drop for N2O")
        else:
            need = (m / got) ** 2 / (2 * rho)
            r.update(dp_at_design_flow_bar=need * 1e-5, flow_at_design_dp_pct=(got / cda - 1) * 100)
        if r["cd"] > 1:
            r["flags"].append("the measured discharge coefficient is above 1 on the design's flow area: check the area, the flow and the pressure drop")
        r["flags"] += [q for q in [_cavitation(out["elements"][CIRCUITS.index(key)], r["points"], fluid)] if q]
        circuits[key] = r
        flags += [f"{key}: {f}" for f in r["flags"]]
    if not circuits:
        raise ValueError("cold-flow table: no rows")
    shift = circuits["ox"]["ratio"] / circuits["fuel"]["ratio"] if len(circuits) == 2 and oxidizer != "N2O" else None
    flags.append("a cold-flow CdA is used for the propellant unchanged. Reynolds number, back pressure and cavitation of the hot flow are UNVALIDATED")
    refused = _refusals(circuits, oxidizer)
    swap = swap_check(circuits, *pair_limit(out))
    if swap and swap["state"] == "swapped":
        refused.append(swap["text"])
    elif swap and swap["text"]:
        flags.append(swap["text"])
    flags += [f"NOT USED IN THE DESIGN without your confirmation. {q}" for q in refused]
    good = {k: float(f"{r['cd']:.4g}") for k, r in circuits.items() if 1e-3 <= r["cd"] <= 1}
    external = dict(source=source, measured_fluid=fluid, **{k: dict(cd=v) for k, v in good.items()}) if good else None
    as_built = {f"cda_{k}": dict(value=float(f"{r['cda_mm2'] * 1e-6:.5g}"), kind="measured", fluid=fluid, T=round(r["T_mean"], 2),
                                 dp=round(r["dp_mean_bar"] * 1e5), source=source) for k, r in circuits.items()}
    return dict(task="cold_flow_reduction", fluid=fluid, source=source, circuits=circuits, of_shift=shift, external=external, refused=refused, swap=swap and swap["state"], band=list(BAND), as_built=as_built, flags=flags)


def run(cfg, text, fluid="WATER", source="cold-flow test"):
    """Reduce a table of points against the injector of a config."""
    from bsep_sim.engine import analysis
    from bsep_sim.injector import design
    fluid = str(fluid).upper()
    if fluid not in FLUIDS:
        raise ValueError(f"cold-flow fluid: one of {', '.join(FLUIDS)}")
    if cfg.injector is None and cfg.orifice_injector is None:
        raise ValueError("no injector block in the config")
    points = read_points(text)
    res = analysis.analyze(cfg.model_copy(update=dict(losses=None, structures=None, transient=None)))
    return compare(design.size(res), points, cfg.operating.oxidizer, fluid, source)


def print_cli(d):
    for key, r in d["circuits"].items():
        print(f"\n{key}: {r['n']} test points in {d['fluid'].lower()}, zero reading {r['zero_up_bar']:.3f} bar")
        print("    flow kg/s   sensor dp bar   line loss bar   injector dp bar   CdA mm2   from fit %   instrument %")
        for p in r["points"]:
            ins = "-" if p["instrument_pct"] is None else f"{p['instrument_pct']:.2f}"
            print(f"  {p['mdot']:11.4f} {p['dp_raw_bar']:15.3f} {p['dp_line_bar']:15.3f} {p['dp_bar']:17.3f} {p['cda_mm2']:9.3f} {p['residual_pct']:12.2f} {ins:>14s}")
        scatter = "" if r["scatter_pct"] is None else f", scatter {r['scatter_pct']:.2f} % (standard deviation of the points)"
        print(f"  measured CdA {r['cda_mm2']:.3f} mm2, design {r['design_cda_mm2']:.3f} mm2, ratio {r['ratio']:.3f}{scatter}")
        print(f"  discharge coefficient {r['cd']:.4f} on {r['area_mm2']:.3f} mm2, design {r['design_cd']:.4f}")
        if "dp_at_design_flow_bar" in r:
            print(f"  pressure drop at the design flow {r['dp_at_design_flow_bar']:.2f} bar, design {r['dp_design_bar']:.2f} bar")
    if d["of_shift"] is not None:
        print(f"\nO/F at the design pressure drops: x{d['of_shift']:.3f}")


def add_cli(sub):
    c = sub.add_parser("coldflow", help="cold-flow test points to measured CdA, against the design (docs/models/injector-cold-flow.md)")
    c.add_argument("config")
    c.add_argument("points", help="CSV of zero, line and test points")
    c.add_argument("--fluid", default="WATER", help=", ".join(FLUIDS))
    c.add_argument("--source", default=None, help="name of the test, carried into the results (default: the file name)")
    c.add_argument("-o", "--out", default=None, help="JSON path (default runs/<name>_coldflow.json)")
    c.add_argument("--write-config", default=None, help="also write the config with the measured discharge coefficients to this YAML file")
    c.add_argument("--accept", default=None, metavar="REASON", help="use the coefficients although a check refuses them. The reason is recorded")


def run_cli(a):
    from bsep_sim.engine import io as eio
    cfg = eio.load(a.config)
    try:
        text = Path(a.points).read_text(encoding="utf-8-sig")
    except (OSError, UnicodeDecodeError) as e:
        raise ValueError(f"cannot read the cold-flow table {a.points}: {e}") from None
    d = run(cfg, text, a.fluid, a.source or Path(a.points).name)
    print_cli(d)
    for f in d["flags"]:
        print(f"  ! {f}")
    out = Path(a.out or f"runs/{cfg.name}_coldflow.json")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(dump_json(d, indent=1), encoding="utf-8")
    print(f"\nwritten to {out}")
    if a.write_config:
        import yaml
        new = with_measured(cfg, d, a.accept)
        Path(a.write_config).write_text(yaml.safe_dump(new.model_dump(mode="json", exclude_unset=True), sort_keys=False), encoding="utf-8")
        print(f"config with the measured values: {a.write_config}")
    return 0


def with_measured(cfg, d, accept=None):
    """The config with the measured discharge coefficients in it. Other values of a finished injector stay. A result that the checks
    refuse goes in only with a reason, `accept`, which is recorded in the source text."""
    from bsep_sim.injector import external
    if d["external"] is None:
        raise ValueError("no usable discharge coefficient was measured")
    source, accept = d["external"]["source"], (accept or "").strip()
    if d["refused"]:
        if not accept:
            raise ValueError("the measured values were not put into the design: " + ". ".join(d["refused"])
                             + ". To use them all the same, give the reason (--accept)")
        source += f" (accepted against the check: {accept})"
    measured = {k: d["external"][k] for k in CIRCUITS if k in d["external"]}
    raw = cfg.model_dump(mode="json", exclude_unset=True)
    if raw.get("injector"):
        raw["injector"]["external"] = external.merged(raw["injector"].get("external"), source, d["external"]["measured_fluid"], measured)
    else:
        for k, v in measured.items():
            raw["orifice_injector"]["cd_" + k] = v["cd"]
        raw["orifice_injector"]["cd_source"] = f"{source}, {' and '.join(measured)}, {d['external']['measured_fluid']}"
    return type(cfg).model_validate(raw)


def task(cfg, p, ctx):
    """Server task 'cold_flow_reduction': params points (CSV text), fluid, source, and accept (the reason for using refused values).
    `injector` in the result is the block to put into the design, None while the checks refuse it."""
    from bsep_sim.server import inputs
    text = p.get("points")
    if not isinstance(text, str) or not 0 < len(text) <= 200_000:
        raise inputs.InputError([dict(path="points", message="a CSV table of up to 200 kB")])
    try:
        d = run(cfg, text, p.get("fluid") or "WATER", str(p.get("source") or "cold-flow test")[:200])
        accept = str(p.get("accept") or "").strip()[:200]
        d["injector"] = None
        if d["external"] is not None and (accept or not d["refused"]):
            new = with_measured(cfg, d, accept).model_dump(mode="json", exclude_unset=True)
            key = "injector" if new.get("injector") else "orifice_injector"
            d["injector"] = dict(path=key + (".external" if key == "injector" else ""), value=new[key]["external"] if key == "injector" else new[key])
        return d
    except ValueError as e:
        raise inputs.InputError([dict(path="points", message=str(e))]) from e


TASKS = dict(cold_flow_reduction=task)
DESCRIPTIONS = dict(cold_flow_reduction="cold-flow test points to measured CdA of each circuit, against the design")
