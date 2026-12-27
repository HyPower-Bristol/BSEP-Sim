# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Quantity states for the core design set: thrust, throat diameter, chamber pressure, O/F, total flow, area ratio, exit
pressure. Each quantity is `fixed | solve | range | target | limit`:

  fixed   a given input, held
  target  a value the design must hit; some other quantity is set to `solve` to meet it (held like fixed, but a
          target with nothing to solve is reported)
  solve   unknown: the server finds it from the others
  range   swept between min and max (value = the point shown live); held at `value` in the live loop
  limit   not an input: checked against min / max after the calculation

The core set sits on four degrees of freedom (pc, O/F, area ratio, size). Pinned values (fixed, target, range) must
number exactly four, counting every quantity named; direct ones (pc, O/F, eps, d_t) pin a degree of freedom, derived
ones (thrust, total flow, exit pressure) add an equation that the unpinned degrees of freedom must satisfy. The
calculation is the same chain as engine.analysis.analyze (CEA c* and Cf_amb, delivered c* = eta_c* c*), so a resolved
design reproduces the target when `analyze` is run on the patch. Not supported with a film block.
"""
from __future__ import annotations

import math

import numpy as np
from scipy.optimize import brentq, least_squares

from bsep_sim.thermochem import cea

G0 = 9.80665
STATES = ("fixed", "solve", "range", "target", "limit")
CORE = {
    "thrust": dict(label="Sea-level thrust", unit="N", path="chamber.thrust"),
    "d_t": dict(label="Throat diameter", unit="m", path="chamber.r_t"),
    "pc": dict(label="Chamber pressure", unit="Pa", path="operating.pc"),
    "of": dict(label="O/F mass ratio", unit="", path="operating.of"),
    "mdot": dict(label="Total propellant flow", unit="kg/s", path=None),
    "eps": dict(label="Nozzle area ratio", unit="", path="chamber.eps"),
    "pe": dict(label="Nozzle exit pressure", unit="Pa", path=None),
}
BASE = ("pc", "of", "eps", "size")       # degrees of freedom
SIZE_FAMILY = ("thrust", "d_t", "mdot")
EPS_FAMILY = ("eps", "pe")
SUGGEST = {"pc": ["pc", "or thrust, d_t and total flow in pairs"], "of": ["of"], "eps": ["eps", "pe"],
           "size": ["thrust", "d_t", "mdot"]}
BASE_NAME = {"pc": "chamber pressure", "of": "O/F", "eps": "area ratio", "size": "engine size"}


class StateError(ValueError):
    """Under- or over-determined state set. `.fields` names the quantities involved (config paths in `.paths`)."""

    def __init__(self, msg, fields=()):
        super().__init__(msg)
        self.fields = list(fields)
        self.paths = [CORE[f]["path"] for f in fields if f in CORE and CORE[f]["path"]]


def _chain(o, pc, of, eps, r_t):
    p = cea.performance(pc, of, eps, o["ipa_dfh_source"], frozen=o["frozen"], p_amb_pa=o["p_amb"], fuel_T=o["fuel_T"],
                        **o["expansion"], **o["prop"])
    cstar = o["eta_cstar"] * p.cstar
    isp = cstar * p.cf_amb / G0
    mdot = pc * math.pi * r_t ** 2 / cstar
    return dict(pc=pc, of=of, eps=eps, d_t=2 * r_t, mdot=mdot, thrust=mdot * isp * G0, cstar=cstar, isp_sl=isp, perf=p)


def _pe(o, pc, of, eps):
    from bsep_sim.nozzle import performance
    return pc / performance.pc_over_pe(pc, of, eps, o["ipa_dfh_source"], o["frozen"], o["prop"], **o["expansion"], fuel_T=o["fuel_T"])


def _opts(cfg):
    from bsep_sim.nozzle.performance import expansion_of
    o = cfg.operating
    return dict(expansion=expansion_of(cfg), ipa_dfh_source=o.ipa_dfh_source, frozen=o.frozen, p_amb=o.p_amb, fuel_T=o.fuel_T, prop=o.prop,
                eta_cstar=o.eta_cstar)


def _implicit(cfg):
    o, c = cfg.operating, cfg.chamber
    r_t = c.r_t
    return dict(pc=o.pc, of=o.of, eps=c.eps, thrust=c.thrust, d_t=None if r_t is None else 2 * r_t)


def parse(cfg, quantities):
    """-> {name: dict(state, value, min, max, n)} for the seven core quantities, implicit states filled in from cfg."""
    quantities = quantities or {}
    bad = set(quantities) - set(CORE)
    if bad:
        raise StateError(f"unknown quantity {sorted(bad)}. The core set is {sorted(CORE)}", sorted(bad))
    imp = _implicit(cfg)
    out = {}
    for n, q in quantities.items():
        if not isinstance(q, dict):
            q = dict(state="fixed", value=q)
        s = q.get("state", "fixed")
        if s not in STATES:
            raise StateError(f"{n}: state must be one of {', '.join(STATES)}, got {s!r}", [n])
        out[n] = dict(q, state=s)
    fam_given = lambda fam: any(n in out and out[n]["state"] in ("fixed", "target", "range") for n in fam)
    for n in CORE:
        if n in out:
            continue
        if n in SIZE_FAMILY and fam_given(SIZE_FAMILY):
            continue
        if n in EPS_FAMILY and fam_given(EPS_FAMILY):
            continue
        if imp.get(n) is not None:
            out[n] = dict(state="fixed", value=imp[n], implicit=True)
    for n, q in out.items():
        if q["state"] in ("fixed", "target"):
            if q.get("value") is None:
                if imp.get(n) is None:
                    raise StateError(f"{n}: state {q['state']} needs a value", [n])
                q["value"] = imp[n]
        if q["state"] == "range":
            lo, hi = q.get("min"), q.get("max")
            if lo is None or hi is None or not lo < hi:
                raise StateError(f"{n}: range needs min < max", [n])
            q.setdefault("n", 15)
            if q.get("value") is None:
                q["value"] = 0.5 * (lo + hi)
        if q["state"] in ("fixed", "target", "range") and not (isinstance(q["value"], (int, float)) and q["value"] > 0
                                                                and math.isfinite(q["value"])):
            raise StateError(f"{n}: value must be a positive number, got {q['value']!r}", [n])
    return out


def _count(st):
    pinned = [n for n, q in st.items() if q["state"] in ("fixed", "target", "range")]
    direct = {"pc": "pc", "of": "of", "eps": "eps", "d_t": "size"}
    fixed_base = {direct[n] for n in pinned if n in direct}
    unknown = [b for b in BASE if b not in fixed_base]
    eqs = [n for n in pinned if n not in direct]
    return pinned, unknown, eqs


def check(st):
    """Raise StateError with a plain message when the pinned set does not match the four degrees of freedom."""
    pinned, unknown, eqs = _count(st)
    names = ", ".join(pinned) or "nothing"
    if len(eqs) > len(unknown):
        both = [n for n in EPS_FAMILY if n in pinned]
        extra = ""
        if len(both) == 2:
            extra = " Area ratio and exit pressure both fixed: set one of them to solve."
        elif sum(n in pinned for n in SIZE_FAMILY) > 1 and "pc" in pinned:
            extra = " Thrust, throat diameter, total flow and chamber pressure are linked: set one to solve."
        vals = ", ".join(f"{CORE[n]['label'].lower()} {st[n]['value']:.5g}{(' ' + CORE[n]['unit']) if CORE[n]['unit'] else ''}" for n in pinned)
        raise StateError(f"{vals} cannot all hold: {len(pinned)} values are fixed for 4 degrees of freedom (chamber pressure, O/F, "
                         f"area ratio, engine size). Free one of: {', '.join(pinned)}." + extra, pinned)
    if len(eqs) < len(unknown):
        miss = [BASE_NAME[u] for u in unknown]
        opts = {u: SUGGEST[u] for u in unknown}
        hint = "; ".join(f"{BASE_NAME[u]}: fix {' or '.join(v)}" for u, v in opts.items())
        raise StateError(f"{len(unknown)} free ({', '.join(miss)}) but only {len(eqs)} target/fixed equation(s) from the pinned values "
                         f"({names}): under-determined. {hint}.", [n for u in unknown for n in SUGGEST[u] if n in CORE])
    for n, q in st.items():
        if q["state"] == "target" and not any(m for m, r in st.items() if r["state"] == "solve"):
            raise StateError(f"{n} is a target but no quantity is set to solve, so nothing can move to meet it. Set one quantity to solve, "
                             f"or turn the target into fixed.", [n])
    return unknown, eqs


def _initial(cfg, st):
    imp = _implicit(cfg)
    g = dict(pc=imp["pc"] or 6e6, of=imp["of"] or 1.5, eps=imp["eps"] or 8.0)
    g["r_t"] = (imp["d_t"] / 2) if imp["d_t"] else 0.01
    for n in ("pc", "of", "eps"):
        if n in st and st[n]["state"] in ("fixed", "target", "range"):
            g[n] = st[n]["value"]
    if "d_t" in st and st["d_t"]["state"] in ("fixed", "target", "range"):
        g["r_t"] = st["d_t"]["value"] / 2
    return g


def solve(cfg, quantities=None):
    """-> dict(values, states, patch, unknown, equations, solved). Raises StateError when not square."""
    if cfg.film is not None and quantities:
        raise StateError("quantity states are not available together with a film block (film changes c* and Isp); "
                         "edit the fields directly", [])
    st = parse(cfg, quantities)
    unknown, eqs = check(st)
    o = _opts(cfg)
    g = _initial(cfg, st)
    val = lambda n: st[n]["value"]
    sol = dict(g)
    if unknown:
        # closed forms for the two common cases, else Newton in log space
        if unknown == ["size"] and len(eqs) == 1:
            c = _chain(o, g["pc"], g["of"], g["eps"], 1.0)
            n = eqs[0]
            if n == "mdot":
                sol["r_t"] = math.sqrt(val("mdot") / c["mdot"])
            elif n == "thrust":
                sol["r_t"] = math.sqrt(val("thrust") / c["thrust"])
            else:   # exit pressure does not depend on size
                raise StateError("exit pressure cannot set the engine size", ["pe"])
        elif unknown == ["eps"] and eqs == ["pe"]:
            f = lambda e: _pe(o, g["pc"], g["of"], e) - val("pe")
            try:
                sol["eps"] = brentq(f, 1.05, 400.0, xtol=1e-10, rtol=1e-12)
            except ValueError as e:
                raise StateError(f"no area ratio between 1.05 and 400 gives exit pressure {val('pe'):.4g} Pa at this "
                                 f"pc and O/F", ["pe"]) from e
        else:
            keys = [u if u != "size" else "r_t" for u in unknown]
            lo = dict(pc=1e5, of=0.3, eps=1.05, r_t=1e-4)
            hi = dict(pc=3e7, of=10.0, eps=400.0, r_t=1.0)
            if "r_t" in keys:       # start the size from the first size equation at the starting pc, O/F, eps
                n0 = next((n for n in eqs if n in ("thrust", "mdot")), None)
                if n0:
                    c0 = _chain(o, g["pc"], g["of"], g["eps"], 1.0)
                    g["r_t"] = min(max(math.sqrt(val(n0) / c0[n0]), lo["r_t"] * 1.01), hi["r_t"] * 0.99)

            def resid(x):
                s = dict(g)
                s.update(dict(zip(keys, np.exp(x))))
                c = _chain(o, s["pc"], s["of"], s["eps"], s["r_t"])
                c["pe"] = _pe(o, s["pc"], s["of"], s["eps"]) if "pe" in eqs else None
                return [c[n] / val(n) - 1.0 for n in eqs]

            r = least_squares(resid, np.log([g[k] for k in keys]), bounds=(np.log([lo[k] for k in keys]), np.log([hi[k] for k in keys])),
                              xtol=1e-14, ftol=1e-14, gtol=1e-14, diff_step=1e-4)       # CEA output is quantised: no tiny FD steps
            if max(abs(r.fun)) > 1e-6:          # CEA's own area-ratio iteration limits pe to about 1e-7
                raise StateError("the pinned values have no solution inside the bounds (pc 1-300 bar, O/F 0.3-10, eps 1.05-400); "
                                 "loosen one of them: " + ", ".join(eqs), eqs)
            sol.update(dict(zip(keys, np.exp(r.x))))
    c = _chain(o, sol["pc"], sol["of"], sol["eps"], sol["r_t"])
    c["pe"] = _pe(o, sol["pc"], sol["of"], sol["eps"])
    values = {n: c[n] for n in CORE}
    thrust_pinned = "thrust" in st and st["thrust"]["state"] in ("fixed", "target", "range")
    patch = {"operating.pc": sol["pc"], "operating.of": sol["of"], "chamber.eps": sol["eps"]}
    if thrust_pinned:
        patch.update({"chamber.thrust": val("thrust"), "chamber.r_t": None})
    else:
        patch.update({"chamber.thrust": None, "chamber.r_t": sol["r_t"]})
    limits = []
    for n, q in st.items():
        if q["state"] == "limit":
            v, lo, hi = values[n], q.get("min"), q.get("max")
            ok = (lo is None or v >= lo) and (hi is None or v <= hi)
            limits.append(dict(quantity=n, value=v, min=lo, max=hi, ok=bool(ok),
                               message=None if ok else f"{CORE[n]['label']} {v:.5g} {CORE[n]['unit']} outside "
                                                      f"[{lo if lo is not None else '-'}, {hi if hi is not None else '-'}]"))
    return dict(values=values, states={n: dict(state=q["state"], implicit=bool(q.get("implicit"))) for n, q in st.items()},
                patch=patch, unknown=unknown, equations=eqs,
                solved={n: values[n] for n in CORE if n in st and st[n]["state"] == "solve"}, limits=limits)


def range_sweep(cfg, quantities):
    """Points of every `range` quantity (one at a time, the others as stated): list of dict(quantity, x, rows)."""
    st = parse(cfg, quantities)
    out = []
    for n, q in st.items():
        if q["state"] != "range":
            continue
        xs = np.linspace(q["min"], q["max"], int(q["n"]))
        rows = []
        for x in xs:
            qq = {k: dict(v) for k, v in quantities.items()}
            qq[n] = dict(qq.get(n, {}), state="fixed", value=float(x))
            try:
                r = solve(cfg, qq)
                rows.append(dict(x=float(x), **{k: r["values"][k] for k in CORE}, isp_sl=_isp(cfg, r["patch"], r["values"]),
                                 ok=True))
            except (StateError, ValueError, RuntimeError) as e:
                rows.append(dict(x=float(x), ok=False, error=str(e)))
        out.append(dict(quantity=n, label=CORE[n]["label"], unit=CORE[n]["unit"], rows=rows))
    return out


def _isp(cfg, patch, values):
    o = _opts(cfg)
    return _chain(o, patch["operating.pc"], patch["operating.of"], patch["chamber.eps"],
                  values["d_t"] / 2)["isp_sl"]
