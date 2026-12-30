# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Server tasks of the Vehicle stage: the flight (with the thrust history of the current engine design), the vehicle file import, the
spread for uncertain inputs and the engine for the highest apogee. Everything is computed by bsep_sim.flight."""
from __future__ import annotations

import math

import numpy as np

from bsep_sim import quiet
from bsep_sim.server import inputs


def _config(d):
    from pydantic import ValidationError
    from bsep_sim.flight.config import FlightConfig
    try:
        return FlightConfig.model_validate(d or {})
    except ValidationError as e:
        raise inputs.InputError([dict(path=".".join(str(a) for a in x["loc"]) or "flight", message=x["msg"].removeprefix("Value error, ")) for x in e.errors()]) from e


def _bad(path, message):
    return inputs.InputError([dict(path=path, message=message)])


def _finite(v):
    try:
        return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(float(v))
    except OverflowError:                       # an integer too long for a float
        return False


def _number(p, k, lo=0.0, path=None):
    v = p.get(k)
    if not _finite(v) or not v > lo:
        raise _bad(path or k, f"give a number above {lo:g}")
    return float(v)


def _ullage(p, path="ullage"):
    v = p.get("ullage")
    if not _finite(v) or not 0 <= v < 1:
        raise _bad(path, "give the ullage share, a number from 0 up to 1")
    return float(v)


def engine_history(cfg, p, ctx):
    """History of params.thrust: {mode: steady | transient | schedule, burn, rows: [[t, Pc bar, O/F?], ...]} on the current design."""
    from bsep_sim.flight import engine_history as eh
    mode = p.get("mode")
    if mode not in ("steady", "transient", "schedule"):
        raise _bad("thrust.mode", "steady, transient or schedule")
    res = eh.analysed(cfg)          # the cached march of the live server carries neither the losses nor the transient block
    try:
        if mode == "schedule":
            rows = p.get("rows")
            if not isinstance(rows, list) or len(rows) < 2 or not all(isinstance(r, list) and len(r) in (2, 3) and all(_finite(x) for x in r) for r in rows):
                raise _bad("thrust.rows", "at least two rows of time and chamber pressure")
            if len({len(r) for r in rows}) > 1:
                raise _bad("thrust.rows", "give O/F in every row or in none")
            c = list(zip(*rows))
            return eh.schedule(res, c[0], np.asarray(c[1]) * 1e5, c[2] if len(c) > 2 else None)
        if mode == "transient" and cfg.transient is not None and cfg.transient.profile == "table":
            return eh.transient(res)
        burn = _number(p, "burn", path="thrust.burn")
        return eh.steady(res, burn) if mode == "steady" else eh.transient(res, burn=burn)
    except ValueError as e:
        if isinstance(e, inputs.InputError):
            raise
        raise _bad("thrust", str(e)) from e


def _vehicle(cfg, p, ctx):
    """(flight config, thrust history or None) of a task. params.flight = flight config. params.thrust (optional) = the thrust history of the
    current engine design, with ullage to size the tanks for it."""
    from bsep_sim.flight import engine_history as eh
    fc, h = _config(p.get("flight")), None
    th = p.get("thrust")
    if th is not None and not isinstance(th, dict):
        raise _bad("thrust", "thrust must be an object with a mode")
    if th:
        ull = None if th.get("ullage") is None else _ullage(th, "thrust.ullage")
        ctx.progress(0.1, "engine thrust history")
        h = engine_history(cfg, th, ctx)
        try:
            fc = eh.apply(fc, h, ullage=ull)
        except ValueError as e:
            raise _bad("flight", str(e)) from e
    return fc, h


def flight(cfg, p, ctx):
    """Vehicle flight to apogee and down, with the params of _vehicle."""
    quiet.known()
    from bsep_sim.flight.config import never_lifted, simulate_flight
    fc, h = _vehicle(cfg, p, ctx)
    ctx.progress(0.3, "flight")
    try:
        f = simulate_flight(fc)
        if stuck := never_lifted(fc, f):
            raise ValueError(stuck)
    except (ValueError, RuntimeError) as e:
        raise _bad("flight", str(e)) from e
    tr, dg = f.trajectory, f.diagnostics
    down = np.hypot(tr.pos[:, 0], tr.pos[:, 1])
    step = max(1, len(tr.t) // 500)
    e = fc.engine
    used = {} if fc.grain is not None else {"ox": e.mdot * e.of / (1 + e.of) * e.burn_time, "fuel": e.mdot / (1 + e.of) * e.burn_time}
    if e.history is not None:
        used = {"ox": np.trapezoid(e.history.mdot_ox, e.history.t), "fuel": np.trapezoid(e.history.mdot_fuel, e.history.t)}
    tanks = None if fc.grain is not None else {k: dict(mass=t.mass or used[k], length=t.length, radius=t.radius, volume=np.pi * t.radius ** 2 * t.length)
                                               for k, t in (("ox", fc.ox_tank), ("fuel", fc.fuel_tank))}
    out = dict(task="flight", summary=f.summary, flags=f.flags + (h.flags if h else []), t=tr.t[::step], altitude=tr.pos[::step, 2], downrange=down[::step],
               mach=np.asarray(dg["mach"])[::step], q=np.asarray(dg["q"])[::step], mass=np.asarray(dg["mass"])[::step], thrust=np.asarray(dg["thrust"])[::step],
               acceleration=dg["acceleration"][::step], margin=dg["margin"][::step],
               events=f.events, checks=f.checks, dropped=f.dropped, tanks=tanks)
    if h is not None:
        s = max(1, len(h.t) // 500)
        out["history"] = dict(source=h.source, impulse=h.impulse, m_ox=h.m_ox, m_fuel=h.m_fuel, t=h.t[::s], thrust=h.thrust[::s], pc=None if h.pc is None else h.pc[::s])
    if f.descent is not None:
        d, s = f.descent, max(1, len(f.descent.t) // 300)
        out["descent"] = dict(t=d.t[::s], altitude=d.pos[::s, 2], downrange=np.hypot(d.pos[::s, 0], d.pos[::s, 1]), rate=-d.vel[::s, 2], devices=d.devices, landing=d.landing)
    return out


def flight_apogee(cfg, p, ctx):
    """O/F, Pc and area ratio for the highest apogee. params: flight, of / pc_bar / eps = [low, high] or absent, sigma_over_rho, ullage."""
    quiet.known()
    from bsep_sim.engine.analysis import analyze
    from bsep_sim.engine.config import EngineConfig
    from bsep_sim.flight import apogee as ap
    from bsep_sim.optimise import Study, StudySpec
    from bsep_sim.server.tier3 import Stopper, study_payload
    fc = _config(p.get("flight"))
    rng = {}
    for k in ("of", "pc_bar", "eps"):
        v = p.get(k)
        if v is None:
            continue
        if not isinstance(v, list) or len(v) != 2 or not all(_finite(x) for x in v) or not 0 < v[0] < v[1]:
            raise _bad(k, "a low and a higher value above zero")
        rng[k] = tuple(v)
    par = dict(ullage=_ullage(p) if "ullage" in p else 0.05)
    ratio = _number(p, "tank_p_over_pc") if "tank_p_over_pc" in p else 1.5
    if p.get("sigma_over_rho") is not None:
        par.update(sigma_over_rho=_number(p, "sigma_over_rho"), tank_p_over_pc=ratio)
    try:
        spec = StudySpec.model_validate(ap.study(cfg.model_dump(mode="json"), fc.model_dump(mode="json"), rng.get("of"), tuple(1e5 * x for x in rng["pc_bar"]) if "pc_bar" in rng else None,
                                                 rng.get("eps"), params=par, method=dict(popsize=5, maxiter=8, refine_evals=20)))
        ctx.own_progress()

        def prog(d):
            b = d.get("best")
            ctx.progress(None, f"{d.get('done', 0)} engines" + (f", best {-b:,.0f} m" if isinstance(b, float) else ""))
            ctx.check()
        now = None
        try:
            now = ap.evaluate(analyze(EngineConfig.model_validate(spec.base_dict())), spec.metric_params["apogee_m"])
        except ValueError as e:
            now = dict(error=str(e))
        stop = Stopper(ctx)
        r = Study(spec, workers=1, progress=prog, cancel=stop).run()
        r.info["stopped_by"] = stop.why
    except ValueError as e:
        raise _bad("apogee", str(e)[:400]) from e
    pay = study_payload(r)
    b = r.best
    vs = [dict(path=v.path, label=v.label, unit=v.unit, scale=v.scale, low=v.low, high=v.high, best=None if b is None else float(b[v.path])) for v in spec.variables]
    pay.pop("configs", None)
    return dict(task="flight_apogee", now=now, variables=vs, best=None if b is None else {m: float(b[f"{m}@base"]) for m in (*ap.METRICS, "thrust_N", "pe_over_psep")},
                n=len(r.designs), study=pay)


def flight_spread(cfg, p, ctx):
    """Spread of the flight for uncertain inputs. The params of _vehicle, sd = {input of dispersion.VARIED: standard deviation}, n, seed."""
    quiet.known()
    from bsep_sim.flight import dispersion as dp
    from bsep_sim.flight.config import layout_flags, simulate_flight
    sd, n, seed = p.get("sd"), p.get("n", 50), p.get("seed", 1)
    if not isinstance(sd, dict) or not sd:
        raise _bad("sd", "give the standard deviation of at least one input")
    for k in sd:
        if k not in dp.VARIED:
            raise _bad(f"sd.{k}", "not an input that can be varied")
    sd = {k: _number(sd, k, path=f"sd.{k}") for k in sd}
    for k, lo, hi, v in (("n", 10, 1000, n), ("seed", 0, 2 ** 31, seed)):
        if not isinstance(v, int) or isinstance(v, bool) or not lo <= v <= hi:
            raise _bad(k, f"a whole number from {lo} to {hi}")
    fc, h = _vehicle(cfg, p, ctx)

    def tick(i):
        ctx.check()
        ctx.progress(i / n, f"flight {i + 1} of {n}")
    ctx.own_progress()
    try:                                                # the faults and notes of the vehicle itself, as on the flight page
        notes = simulate_flight(fc, rtol=1e-6).flags
    except (ValueError, RuntimeError) as e:
        notes = [*layout_flags(fc), f"the flight without errors did not work out: {e}"]
    r = dp.flight_spread(fc, sd, n, seed, tick)
    if r.n_ok < 3:
        raise _bad("flight", f"only {r.n_ok} of {n} flights worked out: {r.failures[0][1] if r.failures else ''}"[:400])
    x, y = (r.outputs[k][np.isfinite(r.outputs[k])] for k in ("landing_east_m", "landing_north_m"))
    e = dp.landing_ellipse(x, y, 2.0)
    return dict(task="flight_spread", n=n, ok=r.n_ok, stats={k: r.stats(k) for k in r.outputs}, east=x, north=y,
                ellipse=dict(east=e["center"][0], north=e["center"][1], a=e["semi_axes"][0], b=e["semi_axes"][1], angle=e["major_axis_angle_rad"]),
                failures=sorted({m.split(": ", 1)[-1] for _, m in r.failures})[:5], flags=notes + (h.flags if h else []), dropped=len(fc.boosters))


def _own_file(raw, is_json=False):
    """A flight config saved from the app or written for `bsep flight` (YAML or JSON)."""
    import json

    import yaml
    if len(raw) > 2_000_000:
        raise _bad("file", "the file is larger than 2 MB")
    try:
        text = raw.decode("utf-8")
        if not is_json and any(isinstance(x, yaml.AliasToken) for x in yaml.scan(text)):             # aliases can unpack to far more than the file
            raise _bad("file", "YAML aliases are not read")
        d = json.loads(text) if is_json else yaml.safe_load(text)
    except inputs.InputError:
        raise
    except (yaml.YAMLError, ValueError, RecursionError) as e:
        raise _bad("file", "the file could not be read as YAML or JSON") from e
    if not isinstance(d, dict) or "body" not in d:
        raise _bad("file", "not a vehicle file: it has no body")
    return _config(d)


def import_vehicle(body: dict) -> dict:
    """{name, data: base64 of the file, flight: the current flight config} -> the flight config with the airframe of the file, and notes.
    A flight config of our own (.yaml, .yml, .json) is taken whole."""
    import base64
    import binascii
    from bsep_sim.flight import vehicle_import as vi
    if not isinstance(body.get("data"), str):
        raise _bad("data", "send the file")
    try:
        raw = base64.b64decode(body["data"], validate=True)
    except (binascii.Error, ValueError) as e:
        raise _bad("data", "the file did not arrive whole") from e
    name = str(body.get("name") or "").lower()
    if name.endswith((".yaml", ".yml", ".json")):
        out = _own_file(raw, name.endswith(".json"))
        return dict(config=out.model_dump(mode="json"), notes=[], source="a saved vehicle", whole=True, name=out.name, stages=[out.name] + [s.name for s in out.boosters])
    base = _config(body.get("flight"))
    try:
        imp = vi.loads(raw, str(body.get("name") or "file"))
        d, notes = vi.merge(imp, base.model_dump(mode="json"))
    except (ValueError, KeyError, TypeError, AttributeError, OSError) as e:
        raise _bad("file", str(e) if isinstance(e, ValueError) else f"the file could not be read ({type(e).__name__})") from e
    out = _config(d)
    return dict(config=out.model_dump(mode="json"), notes=notes, source=imp.source, name=imp.name, stages=[s.name for s in imp.stages])


TASKS = dict(flight=flight, flight_spread=flight_spread, flight_apogee=flight_apogee)
DESCRIPTIONS = {"flight": "vehicle flight to apogee and down, with the engine's thrust history", "flight_spread": "spread of the flight and of the landing point for uncertain inputs",
                "flight_apogee": "O/F, Pc and area ratio for the highest apogee"}
