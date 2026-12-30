# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""One-at-a-time what-if sensitivity of the current design (docs/models/sensitivity-presets.md).

For each chosen input: the config is perturbed by -step and +step (the step is an input and is reported), the needed tier is re-run and
the outputs read through `optimise.metrics`. Result: a table of central differences dOutput/dInput, the elasticity dlnY/dlnX, and the
output at the low and high step (tornado data).

This is a WHAT-IF sensitivity, NOT an uncertainty: the step is the caller's, no input here has a stated error, and the table says what the
model does for that step, nothing about how wrong an input may be. With `ranges=True` each input that has a range with a source (optimise/stated.py) is also moved to the
ends of that range, and only those inputs are in the tornado. The others are held and listed. Design semantics: the thrust target is held, so a change of Pc re-sizes
the throat (fixed hardware at another Pc is `bsep throttle`)."""
from __future__ import annotations

import copy
import math
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass, field

LABEL = ("WHAT-IF SENSITIVITY, no uncertainty stated: the change of each output for a stated one-at-a-time step of one input, all others held. "
         "The step is the caller's choice. No input here carries a measured or stated error.")

LABEL_RANGES = ("WHAT-IF SENSITIVITY, no uncertainty stated: the change of each output for one input at a time, all others held, for a small step and over the ranges that have a source.")

DEFAULT_OUTPUTS = ("isp_ideal_s", "isp_delivered_s", "thrust_delivered_N", "T_wg_max_K", "T_coolant_out_K", "jacket_dp_bar", "pressure_margin_bar", "min_sf_yield")
FALLBACK = {"thrust_delivered_N": "thrust_N"}
FAST_OK = {"isp_ideal_s", "thrust_N", "cstar_m_s", "tc_ideal_K", "mdot_kg_s", "mdot_fuel_kg_s", "mdot_ox_kg_s", "r_t_mm", "length_mm", "isp_div_s", "pe_over_psep"}


@dataclass(frozen=True)
class Input:
    name: str
    label: str
    unit: str
    path: str                      # dotted config path of the value, or the first of a group (station group: every station is scaled)
    group: str = ""                # "station3": scale chamber, throat, exit and the points of a Station3 by the same factor
    unit_scale: float = 1.0        # value in `unit` = config value x unit_scale
    integer: bool = False
    absolute_step: float | None = None     # default step in `unit` instead of the relative one
    note: str = ""


INPUTS = {i.name: i for i in (
    Input("pc", "Chamber pressure", "bar(abs)", "operating.pc", unit_scale=1e-5, note="thrust held, throat re-sized"),
    Input("of", "O/F mass ratio", "-", "operating.of"),
    Input("eta_cstar", "c* efficiency", "-", "operating.eta_cstar", note="an input value"),
    Input("thrust", "Thrust target", "N", "chamber.thrust"),
    Input("channel_width", "Channel width (all stations scaled, throat value shown)", "mm", "cooling.0.width", "station3", 1e3),
    Input("channel_height", "Channel height (all stations scaled, throat value shown)", "mm", "cooling.0.height", "station3", 1e3),
    Input("n_channels", "Channel count", "-", "cooling.0.n_channels", integer=True, absolute_step=1.0),
    Input("liner_thickness", "Liner thickness (all stations scaled, throat value shown)", "mm", "cooling.0.wall", "station3", 1e3),
    Input("roughness", "Channel roughness Ra", "um", "cooling.0.ra", unit_scale=1e6),
    Input("coolant_T_in", "Coolant inlet temperature", "K", "cooling.0.T_in"),
    Input("gas_scale", "Gas-side heat-load scale (multiplier on the held gas-side model)", "-", "gas_side.scale"),
    Input("delivery_pressure", "Fuel delivery pressure (feed limit, abs)", "bar(abs)", "feed.p_fuel_delivery", unit_scale=1e-5),
)}
# a wrong reading of these does not change a throat that is already cut
THROAT = ("pc", "of", "eta_cstar")
DEFAULT_INPUTS = ("pc", "of", "eta_cstar", "channel_width", "channel_height", "n_channels", "liner_thickness", "roughness", "coolant_T_in", "gas_scale", "delivery_pressure")


def _get(d, path):
    for s in path.split("."):
        d = d[int(s)] if isinstance(d, list) else d[s]
    return d


def _set(d, path, v):
    segs = path.split(".")
    for s in segs[:-1]:
        d = d[int(s)] if isinstance(d, list) else d[s]
    if isinstance(d, list):
        d[int(segs[-1])] = v
    else:
        d[segs[-1]] = v


def base_value(inp: Input, d: dict):
    """Config value of the input (throat value for a station group), or None with a reason in the second slot."""
    try:
        if inp.name == "gas_scale":
            return (d.get("gas_side") or {}).get("scale", 1.0), ""
        if inp.name == "roughness":
            k = d["cooling"][0]
            return (k["ra"], "") if k.get("ra") is not None else (None, "the cooling circuit has no Ra (it uses `roughness` in m); set cooling.0.ra")
        if inp.name == "thrust" and d["chamber"].get("thrust") is None:
            return None, "the chamber is sized from r_t. Thrust is an output"
        if inp.name == "delivery_pressure" and not d.get("feed"):
            return None, "no feed block"
        if inp.name == "coolant_T_in" and d["cooling"][0].get("T_in") is None:
            return None, "no coolant inlet temperature"
        v = _get(d, inp.path)
        return (v["throat"] if inp.group else v), ""
    except (KeyError, IndexError, TypeError):
        return None, "the config has no such block (no cooling block?)" if inp.path.startswith("cooling") else "not in this config"


def perturb(d: dict, inp: Input, x: float) -> dict:
    """Copy of config dict `d` with the input set to config value x (a station group: scaled so its throat value is x)."""
    d = copy.deepcopy(d)
    if inp.name == "gas_scale":
        d.setdefault("gas_side", {})
        d["gas_side"] = dict(d["gas_side"] or {}, scale=x)
        return d
    if inp.group:
        st = _get(d, inp.path)
        f = x / st["throat"]
        for k in ("chamber", "throat", "exit"):
            st[k] = st[k] * f
        if st.get("points"):
            st["points"] = [[p[0], p[1] * f] for p in st["points"]]
        return d
    _set(d, inp.path, int(round(x)) if inp.integer else x)
    return d


def held_throat(d: dict) -> dict:
    """The design with the throat that its thrust target gives, as a size. An error of the chamber pressure then moves the thrust of the finished engine
    and does not make a new throat for the same thrust."""
    if (d.get("chamber") or {}).get("thrust") is None or d["chamber"].get("contour_xr"):
        return d
    from bsep_sim.engine.analysis import analyze
    from bsep_sim.engine.config import EngineConfig
    bare = {**d, **{k: None for k in ("cooling", "losses", "structures", "transient", "injector", "injector_face", "feed", "film")}}
    r_t = float(analyze(EngineConfig.model_validate(bare), run_regen=False).contour.r_t)
    return {**d, "chamber": {**d["chamber"], "thrust": None, "r_t": r_t}}


INSIDE = 4             # points between the design and each end of a range
STATED = "stated in the design file, but "


def _inside(lo, hi, x0):
    """Both ends of a range first, then points between the design value and each end."""
    m = x0 if lo < x0 < hi else 0.5 * (lo + hi)
    return [lo, hi, *(lo + (m - lo) * i / (INSIDE + 1) for i in range(1, INSIDE + 1)), *(m + (hi - m) * i / (INSIDE + 1) for i in range(1, INSIDE + 1))]


def _peak(x, y):
    """Where a parabola through the highest sample and its neighbours has its top, or None when the highest one is an end or there is no bend. x rising."""
    i = int(max(range(len(y)), key=y.__getitem__))
    if i in (0, len(y) - 1):
        return None
    (a, b, c), (p, q, r) = x[i - 1:i + 2], y[i - 1:i + 2]
    n, d = (b - a) ** 2 * (q - r) - (b - c) ** 2 * (q - p), (b - a) * (q - r) - (b - c) * (q - p)
    t = b - 0.5 * n / d if d else b
    return t if a < t < c and abs(t - b) > 1e-6 * (c - a) else None


def parse_inputs(tokens, default_step):
    """['pc', 'n_channels=1', 'coolant_T_in=10'] -> [(Input, step)]; step: float relative (0.05), or ('abs', value in the input's unit)."""
    out = []
    for t in tokens or DEFAULT_INPUTS:
        for item in str(t).split(","):
            if not item:
                continue
            n, _, s = item.partition("=")
            if n not in INPUTS:
                raise ValueError(f"unknown input '{n}'; choose from {', '.join(INPUTS)}")
            out.append((INPUTS[n], parse_step(s) if s else (("abs", INPUTS[n].absolute_step) if INPUTS[n].absolute_step else default_step)))
    return out


def parse_step(s):
    if isinstance(s, tuple):
        return s
    if isinstance(s, (int, float)):
        v = float(s)
    elif str(s).strip().endswith("%"):
        v = float(str(s).strip()[:-1]) / 100.0
    else:
        return ("abs", float(s))
    if not 0 < v < 1:
        raise ValueError(f"step {s}: a relative step must be between 0 and 100 %")
    return v


@dataclass
class SensitivityResult:
    config_name: str
    tier: str
    ipa_table: bool
    outputs: dict                  # name -> dict(label, unit)
    base: dict                     # output -> value
    rows: list                     # one per (input, output)
    inputs: list                   # one per input: name, label, unit, x0, x_lo, x_hi, step_text
    skipped: list = field(default_factory=list)      # [(what, why)]
    notes: list = field(default_factory=list)
    label: str = LABEL
    seconds: float = 0.0
    ranges: list | None = None                       # inputs with a stated range (stated.Range as dict), None when not asked for
    held: list = field(default_factory=list)         # [(input, why it has no stated range)]
    unrun: list = field(default_factory=list)        # [(input, why its stated range could not be run)]

    def tornado(self, output, stated=False):
        """Rows of one output, widest first: over the step, or over the stated ranges."""
        if stated:
            r = [x for x in self.rows if x["output"] == output and x.get("r_swing") is not None and x["r_swing"] == x["r_swing"]]
            return sorted(r, key=lambda x: -x["r_swing"])
        r = [x for x in self.rows if x["output"] == output and x["swing"] == x["swing"]]
        return sorted(r, key=lambda x: -abs(x["swing"]))

    def to_dict(self):
        return dict(label=self.label, config=self.config_name, tier=self.tier, ipa_table=self.ipa_table, outputs=self.outputs, base=self.base,
                    inputs=self.inputs, rows=self.rows, ranges=self.ranges, held=self.held, unrun=self.unrun, skipped=self.skipped, notes=self.notes, seconds=self.seconds)


def _job(args):
    from bsep_sim import quiet
    quiet.known()
    d, regen, ipa, outs = args
    from bsep_sim.engine.analysis import analyze
    from bsep_sim.engine.config import EngineConfig
    from bsep_sim.optimise import metrics as mt
    try:
        res = analyze(EngineConfig.model_validate(d), run_regen=regen, ipa_table=ipa)
    except Exception as e:  # noqa: BLE001  a failed point is reported with its reason, never dropped
        txt = "; ".join(f"{'.'.join(map(str, x['loc'])) or 'config'}: {x['msg']}" for x in e.errors()) if hasattr(e, "errors") else (str(e).splitlines() or [""])[0]
        return None, f"{type(e).__name__}: {txt[:200]}"
    vals = {}
    for n in outs:
        try:
            vals[n] = mt.compute([n], res, {})[n]
        except Exception:  # noqa: BLE001
            vals[n] = float("nan")
    from bsep_sim.engine.analysis import SOOT_TEXT, jacket_dp_notes, soot_layer
    low = res.summary.get("coolant_not_checked_stations") if regen else 0
    low_K = 0.0
    if regen and res.circuits:                              # how far under a limit the march has to be for `judge` to clear the wall without its 2-D section
        from bsep_sim.heat import wall_section
        j = wall_section.judge(res, float("inf"), n=1)
        low_K = j.reach - j.T_run + wall_section.ESTIMATE_ERROR
    return dict(vals, _wall_low_K=low_K, _jacket_dp=jacket_dp_notes(res) if regen else [], _soot=[SOOT_TEXT] if regen and soot_layer(res.config) else [],
                _coolant=[(low, res.summary["coolant_stations"], res.summary["coolant_Re_min"])] if low else []), ""


def cautions(runs, outs):
    """What the models say against the results `outs` of all these runs of `_job`, taken out of their values: a soot layer, a jacket drop that reads low, and a coolant below the
    range of its correlation. Each once, with the number of runs."""
    from bsep_sim.optimise.evaluate import PRESSURE_METRICS, WALL_METRICS, marched, of
    runs = [r for r in runs if r]
    soot, drop, cool = ([q for q in (r.pop(k, None) for r in runs) if q] for k in ("_soot", "_jacket_dp", "_coolant"))
    part = lambda q: "" if len(q) == len(runs) else f" This holds for {len(q)} of {len(runs)} runs."          # noqa: E731
    dot = lambda s: s if s.endswith(".") else s + "."          # noqa: E731
    out = []
    if soot and any(of(o, WALL_METRICS) for o in outs):
        out.append(dot(soot[0][0]) + part(soot) if part(soot) else soot[0][0])
    if drop and any(of(o, PRESSURE_METRICS) for o in outs):
        out.append(dot(drop[0][0]) + part(drop) if part(drop) else drop[0][0])
    if cool and any(marched(o) for o in outs):
        n, of_, re = max(q[0][0] for q in cool), cool[0][0][1], min(q[0][2] for q in cool)
        out.append(f"Coolant side NOT CHECKED at up to {n:.0f} of {of_:.0f} stations, Reynolds number down to {re:.0f}, so the results of the cooling march are not checked." + part(cool))
    return out


def _run(jobs, workers, progress=None):
    results = []
    if workers <= 1 or len(jobs) == 1:
        for j in jobs:
            results.append(_job(j))
            if progress:
                progress(len(results), len(jobs))
    else:
        with ProcessPoolExecutor(max_workers=min(workers, len(jobs))) as ex:
            for r in ex.map(_job, jobs):
                results.append(r)
                if progress:
                    progress(len(results), len(jobs))
    return results


def prepare(c, outputs=None, stations=None):
    """-> (config dict without the parts that no output reads, outputs, their labels, whether a march is needed, tier in words, what is skipped, notes)"""
    from bsep_sim.optimise import metrics as mt
    base = c.model_dump(mode="json")
    skipped, notes = [], []
    outs, meta = [], {}
    for n in (outputs or DEFAULT_OUTPUTS):
        m = mt.get(n)
        why = mt.why_not(m, base, {})
        if why and outputs is None and n in FALLBACK:
            skipped.append((n, why + f". Using {FALLBACK[n]}"))
            m = mt.get(FALLBACK[n])
            n, why = m.name, mt.why_not(m, base, {})
        if why:
            skipped.append((n, why))
            continue
        if n not in outs:
            outs.append(n)
            meta[n] = dict(label=m.label, unit=m.unit)
    if not outs:
        raise ValueError("no output can be computed from this config: " + "; ".join(f"{a}: {b}" for a, b in skipped))
    if not any(n.startswith("summary:") for n in outs):                 # parts of the analysis that no output reads are left out
        needs = {k for n in outs for k in mt.get(n).needs}
        base.update({k: None for k in ("losses", "structures") if k not in needs})
    if stations and base.get("cooling"):
        for k in base["cooling"]:
            k["n_stations"] = int(stations)
        notes.append(f"Run with {int(stations)} cooling stations.")
    regen = not all(n in FAST_OK for n in outs)
    tier = "full analysis (cooling march)" if regen else "fast (no cooling march)"
    return base, outs, meta, regen, tier, skipped, notes


def sensitivity(cfg, inputs=None, step=0.05, outputs=None, ipa_table=False, workers=4, progress=None, ranges=False, stations=None) -> SensitivityResult:
    """cfg: EngineConfig (or dict). inputs: names or 'name=step' strings (default DEFAULT_INPUTS); step: relative default (0.05) or '5%'.
    outputs: metric names (default DEFAULT_OUTPUTS, those the config can supply). workers: processes (1 = in this process).
    ranges: also run the ends of every stated range. stations: cooling stations of every run (default the design's own)."""
    import time
    from bsep_sim.engine.config import EngineConfig
    t0 = time.time()
    c = cfg if isinstance(cfg, EngineConfig) else EngineConfig.model_validate(cfg)
    base, outs, meta, regen, tier, skipped, notes = prepare(c, outputs, stations)
    sel = []
    for inp, st in parse_inputs(inputs, parse_step(step)):
        x0, why = base_value(inp, base)
        if x0 is None:
            skipped.append((inp.name, why))
            continue
        if isinstance(st, tuple):
            dx = st[1] / inp.unit_scale
            if inp.integer:
                dx = max(1.0, round(dx))
            lo, hi = x0 - dx, x0 + dx
            text = f"+-{st[1]:g} {inp.unit}"
        else:
            lo, hi = x0 * (1 - st), x0 * (1 + st)
            text = f"+-{100 * st:g} %"
        if lo <= 0:
            skipped.append((inp.name, f"step {text} takes the value to {lo * inp.unit_scale:g} {inp.unit}"))
            continue
        if inp.integer:
            lo, hi = round(lo), round(hi)
            if lo < 1:
                skipped.append((inp.name, "the low step takes the channel count below 1"))
                continue
        sel.append(dict(inp=inp, x0=x0, lo=lo, hi=hi, text=text))
    names = {s["inp"].name for s in sel}
    if not sel:
        raise ValueError("no input can be perturbed: " + "; ".join(f"{a}: {b}" for a, b in skipped))
    jobs = [(base, regen, ipa_table, outs)]
    for s in sel:
        jobs += [(perturb(base, s["inp"], s["lo"]), regen, ipa_table, outs), (perturb(base, s["inp"], s["hi"]), regen, ipa_table, outs)]
    spans, held, cut, unrun = [], [], None, []
    if ranges:
        from bsep_sim.optimise.stated import stated_ranges
        have, none = stated_ranges(c)
        held = [(n, w) for n, w in none.items() if n in names]
        asked = {i.name for i, _ in parse_inputs(inputs, parse_step(step))}
        lost = dict(skipped)
        unrun = [(n, w) for n, w in none.items() if w.startswith(STATED)] + [(n, f"the small step of this input could not be made ({lost.get(n, 'not in this run')})") for n in have if n in asked - names]
        for s in sel:
            r = have.get(s["inp"].name)
            if r is None:
                continue
            if r.lo <= 0:
                held.append((r.input, f"its stated range starts at {r.lo:g} {s['inp'].unit}"))
                unrun.append(held[-1])
                continue
            spans.append((s, r, None))
            if r.kind == "measurement" and r.input in THROAT:
                cut = cut or held_throat(base)
            start = cut if r.kind == "measurement" and r.input in THROAT else base
            spans[-1] = (s, r, start)
            jobs += [(perturb(start, s["inp"], x / s["inp"].unit_scale), regen, ipa_table, outs) for x in _inside(r.lo, r.hi, s["x0"] * s["inp"].unit_scale)]
    results = _run(jobs, workers, progress)
    b, why = results[0]
    if b is None:
        raise ValueError(f"the base design does not run: {why}")
    rows, ins = [], []
    for i, s in enumerate(sel):
        inp = s["inp"]
        (ylo, wlo), (yhi, whi) = results[1 + 2 * i], results[2 + 2 * i]
        k = inp.unit_scale
        ins.append(dict(name=inp.name, label=inp.label, unit=inp.unit, x0=s["x0"] * k, x_lo=s["lo"] * k, x_hi=s["hi"] * k, step=s["text"], note=inp.note,
                        failed=[w for w in (wlo and f"low step: {wlo}", whi and f"high step: {whi}") if w]))
        for o in outs:
            y0 = b[o]
            a, z = (ylo or {}).get(o, math.nan), (yhi or {}).get(o, math.nan)
            if a == a and z == z:
                dydx, basis = (z - a) / ((s["hi"] - s["lo"]) * k), "central"
            elif z == z and y0 == y0:
                dydx, basis = (z - y0) / ((s["hi"] - s["x0"]) * k), "forward (low step failed)"
            elif a == a and y0 == y0:
                dydx, basis = (y0 - a) / ((s["x0"] - s["lo"]) * k), "backward (high step failed)"
            else:
                dydx, basis = math.nan, "none"
            el = dydx * s["x0"] * k / y0 if (dydx == dydx and y0 not in (0.0,) and y0 == y0) else math.nan
            rows.append(dict(input=inp.name, input_label=inp.label, input_unit=inp.unit, x0=s["x0"] * k, x_lo=s["lo"] * k, x_hi=s["hi"] * k, step=s["text"],
                             output=o, output_label=meta[o]["label"], output_unit=meta[o]["unit"], y0=y0, y_lo=a, y_hi=z, dydx=dydx, elasticity=el,
                             swing=(z - a) if a == a and z == z else math.nan, curvature=(z - 2 * y0 + a) if a == a and z == z else math.nan, basis=basis))
    k, at = 2 * INSIDE + 2, 1 + 2 * len(sel)
    seen, more = [], []                                     # samples of each range, then the tops and bottoms that lie between two of them
    for j, (s, r, start) in enumerate(spans):
        x0 = s["x0"] * s["inp"].unit_scale
        pts = [*zip(_inside(r.lo, r.hi, x0), results[at + j * k:at + (j + 1) * k]), *([(x0, (b, ""))] if start is base or start is cut else [])]
        seen.append(pts)
        good = sorted(((x, v) for x, (v, _) in pts if v is not None), key=lambda q: q[0])
        for o in outs:
            for sign in (1, -1):
                y = [sign * v[o] for _, v in good]
                if len(y) > 2 and all(q == q for q in y) and max(y) - min(y) > 1e-9 * max(abs(max(y)), 1e-9):
                    t = _peak([x for x, _ in good], y)
                    if t is not None:
                        more.append((j, t))
    more = sorted({(j, round(t, 9)) for j, t in more})
    extra = _run([(perturb(spans[j][2], spans[j][0]["inp"], t / spans[j][0]["inp"].unit_scale), regen, ipa_table, outs) for j, t in more], workers) if more else []
    for (j, t), v in zip(more, extra):
        seen[j].append((t, v))
    for (s, r, _), pts in zip(spans, seen):
        ins[sel.index(s)]["failed"] += [f"{'low end' if x == r.lo else 'high end' if x == r.hi else f'{x:.4g} inside'} of the range: {w}" for x, (_, w) in pts if w]
        for x in rows:
            if x["input"] == r.input:
                o = x["output"]
                y = [(p, (v or {}).get(o, math.nan)) for p, (v, _) in pts]
                whole = all(q == q for _, q in y)
                lo, hi = (min(y, key=lambda q: q[1]), max(y, key=lambda q: q[1])) if whole else ((math.nan, math.nan),) * 2
                x.update(r_lo=r.lo, r_hi=r.hi, ry_lo=y[0][1], ry_hi=y[1][1], ry_min=lo[1], ry_min_at=lo[0], ry_max=hi[1], ry_max_at=hi[0], r_kind=r.kind, r_source=r.source, r_swing=hi[1] - lo[1])
    notes += cautions([v for v, _ in [*results, *extra]], outs)
    if ipa_table:
        notes.append("IPA property table used. The wall differs by about 0.1 K from the direct properties.")
    if "pc" in [s["inp"].name for s in sel]:
        notes.append("Pc: the thrust target is held, so the throat is re-sized. Channel dimensions stay as built. The gas-side ratio table is carried by x/r_t and is "
                     "extrapolated away from the Pc it was run for. For fixed hardware at another Pc use `bsep throttle`.")
    return SensitivityResult(c.name, tier, ipa_table, meta, b, rows, ins, skipped, notes, seconds=time.time() - t0, ranges=[dict(r.to_dict(), label=s["inp"].label, unit=s["inp"].unit) for s, r, _ in spans] if ranges else None, held=held, unrun=unrun, label=LABEL_RANGES if ranges else LABEL)
