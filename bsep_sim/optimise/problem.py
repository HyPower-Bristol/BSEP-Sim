# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Fixed / solved / range / target / limit for any quantity (docs/models/optimise.md).

  Problem(cfg, {"thrust": 2000, "pc": {"state": "solve"}, "d_t": 0.016, ...}, objective=None).solve()

States per quantity: fixed (a number), solve (unknown, bounds optional), range (min, max), target (an equation, tol), limit (min and/or max).
Values are SI (pressures in Pa, d_t in m) as in bsep_sim.server.quantities. Names: the core sizing set (pc, of, eps, d_t, eta_cstar, p_amb as
variables; thrust, mdot, mdot_fuel, mdot_ox, isp, cstar, cf, pe as results), any dotted config path as a variable, any optimiser metric
(`list_metrics`) as a result. Core-only problems run on the 2 ms CEA chain; anything else runs the full analysis per point.

Counting: unknowns = variables set to solve plus the core degrees of freedom (pc, of, eps, size) nobody pinned; equations = fixed or target
values on results. Equal: root solve (scipy). More equations: over-determined, named. More unknowns: needs an objective (optimiser) or says
what to fix. Ranges: swept (no objective) or searched (objective). Every failure is a StateError with a plain message.
"""
from __future__ import annotations

import itertools
import math

import numpy as np

from bsep_sim.optimise import sweeps
from bsep_sim.optimise.spec import Constraint, Method, Objective, StudySpec, Variable

G0 = 9.80665
STATES = ("fixed", "solve", "range", "target", "limit")
VARS = {"pc": ("pc", "operating.pc", "Chamber pressure", "Pa", (1e5, 5e7)), "of": ("of", "operating.of", "O/F mass ratio", "", (0.3, 6.0)),
        "eps": ("eps", "chamber.eps", "Nozzle area ratio", "", (1.05, 400.0)), "d_t": ("size", "chamber.r_t", "Throat diameter", "m", (2e-4, 2.0)),
        "eta_cstar": ("eta", "operating.eta_cstar", "c* efficiency", "", (0.3, 1.05)), "p_amb": ("pamb", "operating.p_amb", "Ambient pressure", "Pa", (1.0, 2e5))}
RESULTS = {"thrust": ("Sea-level thrust", "N"), "mdot": ("Total propellant flow", "kg/s"), "mdot_fuel": ("Fuel flow", "kg/s"), "mdot_ox": ("Oxidiser flow", "kg/s"),
           "isp": ("Sea-level Isp (ideal 1-D, with c* efficiency)", "s"), "cstar": ("Delivered c*", "m/s"), "cf": ("Thrust coefficient at ambient", "-"),
           "pe": ("Nozzle exit pressure", "Pa")}
DEPS = {"pe": {"pc", "of", "eps"}, "cf": {"pc", "of", "eps", "p_amb"}, "cstar": {"pc", "of", "eta_cstar"}, "isp": {"pc", "of", "eps", "eta_cstar", "p_amb"},
        "thrust": set(VARS) - {"eta_cstar"}, "mdot": {"pc", "of", "d_t", "eta_cstar"}, "mdot_fuel": {"pc", "of", "d_t", "eta_cstar"}, "mdot_ox": {"pc", "of", "d_t", "eta_cstar"}}
PRIORITY = ("size", "pc", "of", "eps", "eta", "pamb")
CORE_DOF = ("pc", "of", "eps", "size")
NAME = {"pc": "chamber pressure", "of": "O/F", "eps": "area ratio", "size": "engine size", "eta": "c* efficiency", "pamb": "ambient pressure"}
FIX = {"pc": "pc", "of": "of", "eps": "eps or pe", "size": "thrust, d_t or total flow"}


class StateError(ValueError):
    """The state set cannot be solved as given. `.fields`: the quantities involved."""

    def __init__(self, msg, fields=()):
        super().__init__(msg)
        self.fields = list(fields)


def _norm(q):
    q = dict(q) if isinstance(q, dict) else dict(state="fixed", value=q)
    q.setdefault("state", "fixed")
    if q["state"] not in STATES:
        raise StateError(f"state must be one of {', '.join(STATES)}, got {q['state']!r}")
    return q


def chain(cfg, pc, of, eps, r_t, eta, pa):
    """The sizing chain of engine.analysis.analyze on CEA: every core quantity from the six variables."""
    p, pe = sweeps._cea(cfg, pc, of, eps, cfg.operating.frozen, pa)
    cs = eta * p.cstar
    mdot = pc * math.pi * r_t ** 2 / cs
    isp = cs * p.cf_amb / G0
    return dict(pc=pc, of=of, eps=eps, d_t=2 * r_t, eta_cstar=eta, p_amb=pa, mdot=mdot, thrust=mdot * isp * G0, mdot_fuel=mdot / (1 + of), mdot_ox=mdot * of / (1 + of),
                isp=isp, cstar=cs, cf=float(p.cf_amb), pe=pe)


class _Chain:
    """picklable evaluator for the optimiser: core variables in, every core quantity out; `eq` unknowns are solved inside."""

    def __init__(self, prob, solved):
        self.prob, self.solved = prob, solved

    def __call__(self, v):
        pr = self.prob
        x = dict(pr.fixed_values)
        x.update(v)
        if self.solved:
            x = pr._root_chain(x, self.solved)
        return pr._eval_chain(x)


class Problem:
    def __init__(self, cfg, quantities=None, objective=None, strict=False, ipa_table=True, method=None, extra=None):
        from bsep_sim.engine import io
        from bsep_sim.engine.config import EngineConfig
        self.cfg = cfg if isinstance(cfg, EngineConfig) else io.load(cfg) if isinstance(cfg, str) else EngineConfig.model_validate(cfg)
        self.q = {n: _norm(q) for n, q in (quantities or {}).items()}
        self.objective, self.strict, self.ipa_table, self.method, self.extra = objective, strict, ipa_table, method or {}, extra or {}
        self.metric_names = self._classify()
        self._dof()

    # -- classification and counting -------------------------------------------------------------------------------------
    def _classify(self):
        from bsep_sim.optimise import metrics as mt
        from bsep_sim.optimise.spec import check_path
        self.kind = {}
        for n, q in self.q.items():
            if n in VARS:
                self.kind[n] = "var"
            elif n in RESULTS:
                self.kind[n] = "result"
            elif n in mt.METRICS or n.startswith("summary:"):
                self.kind[n] = "metric"
            elif n.startswith("@") or check_path(n) is None:
                self.kind[n] = "path"
            else:
                raise StateError(f"unknown quantity '{n}': not a core quantity {sorted([*VARS, *RESULTS])}, a metric or a config path", [n])
            s = q["state"]
            if s in ("fixed", "target") and q.get("value") is None and n not in self._implicit():
                raise StateError(f"{n}: state {s} needs a value", [n])
            if s == "range" and self.kind[n] in ("result", "metric"):
                raise StateError(f"{n}: a range on a result is not supported. Give a target or a limit, or put the range on an input", [n])
            if s == "range" and not (q.get("min") is not None and q.get("max") is not None and q["min"] < q["max"]):
                raise StateError(f"{n}: range needs min < max", [n])
            if s == "limit" and q.get("min") is None and q.get("max") is None:
                raise StateError(f"{n}: limit needs min and/or max", [n])
            if s == "solve" and self.kind[n] == "path" and (q.get("min") is None or q.get("max") is None):
                raise StateError(f"{n}: a config path to solve for needs min and max", [n])
        return [n for n, k in self.kind.items() if k == "metric"]

    def _implicit(self):
        o, c = self.cfg.operating, self.cfg.chamber
        return dict(pc=o.pc, of=o.of, eps=c.eps, eta_cstar=o.eta_cstar, p_amb=o.p_amb, thrust=c.thrust, d_t=None if c.r_t is None else 2 * c.r_t)

    def _pinned(self, n):
        q = self.q.get(n)
        return q is not None and q["state"] in ("fixed", "target", "range") and self.kind[n] == "var"

    def _dof(self):
        imp = self._implicit()
        fam = lambda *ns: any(n in self.q and self.q[n]["state"] in ("fixed", "target", "range") for n in ns)  # noqa: E731
        self.values0 = {}
        for n in ("pc", "of", "eps", "eta_cstar", "p_amb"):
            q = self.q.get(n)
            if q and q["state"] in ("fixed", "target", "range"):
                self.values0[n] = q.get("value", 0.5 * (q["min"] + q["max"]) if q["state"] == "range" else imp[n])
            elif not q or q["state"] == "limit":
                if n in ("eta_cstar", "p_amb") or not self.strict:
                    self.values0[n] = imp[n]
        size_given = fam("thrust", "d_t", "mdot", "mdot_fuel", "mdot_ox")
        fam("eps", "pe")
        if "eps" in self.values0 and fam("pe") and "eps" not in self.q:
            del self.values0["eps"]
        eqs = [n for n, q in self.q.items() if self.kind[n] in ("result", "metric") and q["state"] in ("fixed", "target")]
        stated = any(self.q.get(n, {}).get("state", "limit") != "limit" for n in ("thrust", "d_t"))      # a limit gives no size
        if not self.strict and not size_given and not stated:
            if imp["thrust"] is not None:
                eqs.append("thrust")
                self.q["thrust"] = dict(self.q.get("thrust") or dict(state="fixed", implicit=True), value=imp["thrust"])
                self.kind["thrust"] = "result"
            elif imp["d_t"] is not None:
                self.values0["d_t"] = imp["d_t"]
        if "d_t" in self.q and self.q["d_t"]["state"] in ("fixed", "target", "range"):
            self.values0["d_t"] = self.q["d_t"].get("value", imp["d_t"] or 0.5 * (self.q["d_t"].get("min", 0) + self.q["d_t"].get("max", 0)))
        self.eq = eqs
        solve_vars = [n for n, q in self.q.items() if q["state"] == "solve" and self.kind[n] in ("var", "path")]
        unpinned = [d for d in CORE_DOF if not any(VARS[n][0] == d and n in self.values0 for n in VARS)]
        self.unknown = list(dict.fromkeys(solve_vars + [next(n for n in VARS if VARS[n][0] == d) for d in unpinned if not any(VARS[n][0] == d and n in solve_vars for n in VARS)]))
        self.ranges = [n for n, q in self.q.items() if q["state"] == "range"]
        self.limits = [n for n, q in self.q.items() if q["state"] == "limit"]
        self.pure_core = all(self.kind[n] in ("var", "result") for n in self.q)
        self.pure_core &= self.objective is None or self.objective["metric"] in RESULTS
        self.fixed_values = dict(self.values0)

    def dof(self):
        """{mode, unknown, equations, ranges, limits, ok, message}: what the state set amounts to, with the plain message when it does not work."""
        nu, ne = len(self.unknown), len(self.eq)
        d = dict(unknown=self.unknown, equations=self.eq, ranges=self.ranges, limits=self.limits, n_unknown=nu, n_equations=ne, ok=True, message="", mode="")
        try:
            d["mode"] = self._mode()
        except StateError as e:
            d.update(ok=False, message=str(e), mode="error", fields=e.fields)
        return d

    def _mode(self):
        nu, ne, obj = len(self.unknown), len(self.eq), self.objective
        if ne > nu:
            raise StateError(self._over())
        if nu > ne:
            if obj is None:
                raise StateError(self._under())
            return "pareto" if isinstance(obj, list) and len(obj) > 1 else "optimise"
        if self.ranges:
            return "optimise" if obj else "sweep"
        return "solve" if nu else "evaluate"

    def _over(self):
        st = lambda n: f"{n} {self.q[n].get('value'):.5g}" if self.q.get(n, {}).get("value") is not None else n  # noqa: E731
        names = ", ".join(f"{n} {self.values0[n]:.5g}" if n in self.values0 else st(n) for n in [*self.values0, *self.eq])
        if {"thrust", "mdot"} <= set(self.eq) and self.unknown == ["d_t"] and all(n in self.values0 for n in ("pc", "of", "eps")):
            try:
                f, m = self.q["thrust"]["value"], self.q["mdot"]["value"]
                eta = self.values0.get("eta_cstar", 1.0)
                c = chain(self.cfg, self.values0["pc"], self.values0["of"], self.values0["eps"], 0.01, eta, self.values0["p_amb"])
                return (f"{names} cannot all hold: thrust / (mdot g0) = {f / (m * G0):.1f} s but the model gives {c['isp']:.1f} s here ({abs(f / (m * G0) / c['isp'] - 1):.1%} apart). "
                        f"Free one of: eta_cstar (would be {eta * f / (m * G0) / c['isp']:.3f}), eps, O/F, Pc, or drop the thrust or the flow.")
            except (KeyError, ValueError):
                pass
        return (f"{len(self.eq) + len(self.values0)} values are fixed or targeted ({names}) but only {len(self.unknown)} unknown(s) ({', '.join(self.unknown) or 'none'}) can move. "
                f"Free one of: {', '.join(n for n in self.values0 if any(n in DEPS.get(e, VARS) for e in self.eq))}, or drop one of the targets {', '.join(self.eq)}, or turn it into a limit.")

    def _under(self):
        miss = [NAME.get(VARS[n][0], n) if n in VARS else n for n in self.unknown]
        hint = "; ".join(f"{NAME[d]}: fix {FIX[d]}" for d in CORE_DOF if not any(VARS[n][0] == d and n in self.values0 for n in VARS) and not any(
            m in self.eq for m in dict(size=("thrust", "mdot", "mdot_fuel", "mdot_ox"), eps=("pe",)).get(d, ())))
        return (f"{len(self.unknown)} unknown(s) ({', '.join(miss)}) but {len(self.eq)} equation(s): under-determined. Fix more ({hint or 'a thrust, flow, throat or exit pressure'}), "
                f"or pick Minimise or Maximise on a result.")

    # -- the sizing chain ------------------------------------------------------------------------------------------------
    def _eval_chain(self, x):
        r_t = x.get("d_t", 0.02) / 2                     # size placeholder while an equation that does not depend on it is solved
        return chain(self.cfg, x["pc"], x["of"], x["eps"], r_t, x.get("eta_cstar", self.cfg.operating.eta_cstar), x.get("p_amb", self.cfg.operating.p_amb))

    def _chain_unknowns(self):
        """the unknowns the equations will solve for (priority size, pc, of, eps, eta, pamb), the rest become search variables."""
        order = sorted(self.unknown, key=lambda n: PRIORITY.index(VARS[n][0]))
        return order[:len(self.eq)], order[len(self.eq):]

    def _bounds(self, k):
        q = self.q.get(k, {})
        return (q.get("min") or VARS[k][4][0]), (q.get("max") or VARS[k][4][1])

    def _root_chain(self, x, solved):
        """Solve the equations for the unknowns: one at a time where an equation has a single unknown left (pe fixes eps whatever the size is),
        the rest together (scipy hybr)."""
        from scipy.optimize import root
        left, todo, x = list(solved), [(n, self.q[n]["value"]) for n in self.eq], dict(x)
        while todo:
            one = next(((e, [u for u in left if u in DEPS[e[0]]]) for e in todo if len([u for u in left if u in DEPS[e[0]]]) == 1), None)
            if one is None:
                break
            (n, v), (u,) = one
            x = self._solve1(x, n, v, u)
            todo.remove((n, v))
            left.remove(u)
        if todo:
            keys = left
            lo, hi = zip(*[self._bounds(k) for k in keys])
            start = [x.get(k) or math.sqrt(a * b) for k, a, b in zip(keys, lo, hi)]

            def res(vec):
                y = {**x, **dict(zip(keys, np.exp(vec)))}
                c = self._eval_chain(y)
                return [c[n] / v - 1.0 for n, v in todo]
            r = root(res, np.log(start), method="hybr", tol=1e-12)
            if len(keys) < len(todo) or not r.success or max(abs(np.array(r.fun))) > 1e-8:
                raise StateError(f"no solution for {', '.join(n for n, _ in todo)} with {', '.join(keys) or 'nothing'} free. Loosen one of them", [n for n, _ in todo])
            x.update(dict(zip(keys, np.exp(r.x))))
        return x

    def _solve1(self, x, n, v, k):
        from scipy.optimize import brentq
        lo, hi = self._bounds(k)
        g = np.linspace(math.log(lo), math.log(hi), 160)

        def res(t):
            return self._eval_chain({**x, k: math.exp(t)})[n] / v - 1.0
        f = np.array([res(t) for t in g])
        roots = [brentq(res, g[i], g[i + 1], xtol=1e-13, rtol=1e-13) for i in range(len(g) - 1) if f[i] * f[i + 1] < 0]
        if not roots:
            j = int(np.nanargmin(np.abs(f)))
            raise StateError(self._unreachable(n, v, k, math.exp(g[j]), (f[j] + 1) * v, x, lo, hi), [n, k])
        guess = x.get(k) or math.sqrt(lo * hi)
        return {**x, k: math.exp(min(roots, key=lambda r: abs(r - math.log(guess))))}

    def _unreachable(self, n, v, k, xbest, best, x, lo, hi):
        msg = f"{n} {v:.5g} cannot be reached by changing {k} in [{lo:.4g}, {hi:.4g}]: the closest is {best:.5g} at {k} = {xbest:.5g}."
        if n == "thrust" and "d_t" in x and "pc" in x and k != "pc":
            cf = v / (x["pc"] * math.pi * (x["d_t"] / 2) ** 2)
            cmax = max(self._eval_chain({**x, k: t})["cf"] for t in np.geomspace(lo, hi, 200))
            msg += f" Thrust {v:.5g} N on this throat and Pc needs Cf {cf:.4g}. The highest Cf in the range is {cmax:.4g}. Raise Pc or the throat."
        return msg

    # -- solve -------------------------------------------------------------------------------------------------------------
    def solve(self, workers=1, progress=None, cancel=None):
        d = self.dof()
        if not d["ok"]:
            raise StateError(d["message"], d.get("fields", []))
        if not self.pure_core:
            return self._solve_full(d, workers, progress, cancel)
        mode = d["mode"]
        solved, search = self._chain_unknowns()
        base = dict(self.fixed_values)
        if mode in ("evaluate", "solve"):
            x = self._root_chain(base, solved) if solved else base
            return self._solution(x, mode, solved)
        if mode == "sweep":
            rows = []
            grids = [np.linspace(self.q[n]["min"], self.q[n]["max"], int(self.q[n].get("n", 15))) for n in self.ranges]
            for pt in itertools.product(*grids):
                x = {**base, **dict(zip(self.ranges, map(float, pt)))}
                try:
                    c = self._eval_chain(self._root_chain(x, solved) if solved else x)
                    rows.append(dict(zip(self.ranges, pt), ok=True, **c))
                except StateError as e:
                    rows.append(dict(zip(self.ranges, pt), ok=False, error=str(e)))
            sol = self._solution(base, mode, solved)
            sol.update(rows=rows, ranges=self.ranges)
            return sol
        return self._optimise_core(base, solved, search, workers, progress, cancel)

    def _solution(self, x, mode, solved, study=None):
        c = self._eval_chain(x)
        thrust_pinned = "thrust" in self.q and self.q["thrust"]["state"] in ("fixed", "target")
        patch = {"operating.pc": c["pc"], "operating.of": c["of"], "chamber.eps": c["eps"], "operating.eta_cstar": c["eta_cstar"], "operating.p_amb": c["p_amb"]}
        patch.update({"chamber.thrust": self.q["thrust"]["value"], "chamber.r_t": None} if thrust_pinned and "d_t" not in self.values0 else {"chamber.thrust": None, "chamber.r_t": c["d_t"] / 2})
        lim = []
        for n in self.limits:
            q = self.q[n]
            v = c.get(n)
            ok = v is not None and (q.get("min") is None or v >= q["min"]) and (q.get("max") is None or v <= q["max"])
            lim.append(dict(quantity=n, value=v, min=q.get("min"), max=q.get("max"), ok=bool(ok), message=None if ok else f"{n} {v:.5g} outside [{q.get('min', '-')}, {q.get('max', '-')}]"))
        return dict(mode=mode, values=c, patch=patch, unknown=self.unknown, equations=self.eq, solved={n: c[n] for n in solved if n in c}, limits=lim, study=study,
                    states={n: dict(state=q["state"], implicit=bool(q.get("implicit"))) for n, q in self.q.items()})

    def _optimise_core(self, base, solved, search, workers, progress, cancel):
        from bsep_sim.optimise.study import Study
        vars_ = [*self.ranges, *[n for n in search if n not in self.ranges]]
        vs = []
        for n in vars_:
            q = self.q.get(n, {})
            lo, hi = q.get("min", VARS[n][4][0]), q.get("max", VARS[n][4][1])
            vs.append(Variable(path=n, low=lo, high=hi, label=VARS[n][2], unit=VARS[n][3]))
        spec = self._study_spec("core_problem", vs, base=None)
        r = Study(spec, evaluator=_Chain(self, solved), workers=0, progress=progress, cancel=cancel).run()
        b = r.best
        if b is None:
            raise StateError(self._no_feasible(r), [c.metric for c in spec.constraints])
        x = {**base, **{n: b[n] for n in vars_}}
        x = self._root_chain(x, solved) if solved else x
        return self._solution(x, spec.method.name if len(spec.objectives) == 1 else "pareto", solved, r)

    def _study_spec(self, name, vs, base):
        obj = self.objective
        objs = [Objective(metric=o["metric"], sense=o.get("sense", "max")) for o in (obj if isinstance(obj, list) else [obj])]
        cons = []
        for n in self.limits:
            q = self.q[n]
            if q.get("min") is not None:
                cons.append(Constraint(metric=n, op=">=", limit=q["min"], label=n))
            if q.get("max") is not None:
                cons.append(Constraint(metric=n, op="<=", limit=q["max"], label=n))
        m = dict(name="de", popsize=12, maxiter=40, refine="coordinate", seed=1)
        m.update(self.method)
        if len(objs) > 1:
            m.update(name="nsga2", refine=None, generations=m.get("generations", 25))
        return StudySpec(name=name, base=base, variables=vs, objectives=objs, constraints=cons, method=Method(**m), ipa_table=self.ipa_table)

    @staticmethod
    def _no_feasible(r):
        d = r.designs
        if not len(d):
            return "no design could be evaluated"
        b = d.sort_values("violation").iloc[0]
        return f"no point inside the bounds meets every limit: the closest ({b['violation']:.3g} off in scaled violation) fails: {b['reason'] or 'evaluation failed'}. Relax the limit or widen a range."

    # -- anything with config paths or full-analysis metrics ----------------------------------------------------------
    def _path(self, n):
        return VARS[n][1] if n in VARS else n

    def _solve_full(self, d, workers, progress, cancel):
        import yaml
        from bsep_sim.optimise.evaluate import Problem as EvalProblem
        base = yaml.safe_load(yaml.safe_dump(self.cfg.model_dump(mode="json", exclude_none=False)))
        mode = d["mode"]
        if "thrust" in self.eq and "d_t" in self.unknown:       # the analysis sizes the throat from the thrust itself
            self.eq = [e for e in self.eq if e != "thrust"]
            self.unknown = [u for u in self.unknown if u != "d_t"]
            mode = self._mode()
        solve_names = [n for n in self.unknown if n in self.q and self.kind[n] in ("var", "path")]
        if len(solve_names) < len(self.unknown):
            raise StateError("with metrics or config paths in the problem, every unknown must be named: give state solve (and min, max) for "
                             + ", ".join(n for n in self.unknown if n not in solve_names), [n for n in self.unknown])
        vars_ = [*self.ranges, *solve_names]
        for n in vars_:
            if self.kind[n] == "var" and n == "d_t":
                raise StateError("d_t as a variable in a full-analysis problem: use thrust fixed or give chamber.r_t as the path (metres)", ["d_t"])
        vs = []
        for n in vars_:
            q = self.q[n]
            lo, hi = q.get("min", VARS.get(n, (0, 0, 0, 0, (None, None)))[4][0]), q.get("max", VARS.get(n, (0, 0, 0, 0, (None, None)))[4][1])
            vs.append(Variable(path=self._path(n), low=lo, high=hi, label=VARS[n][2] if n in VARS else n))
        extra = {self._path(n): self.q[n]["value"] for n in self.q if self.kind[n] in ("var", "path") and self.q[n]["state"] in ("fixed", "target") and n not in ("thrust",)}
        patch = {self._path(n): (self.q[n]["value"] / 2 if n == "d_t" else self.q[n]["value"]) for n in self.q if self.kind[n] == "var" and self.q[n]["state"] in ("fixed", "target")}
        patch.update({p: v for p, v in extra.items() if p not in patch})
        if "thrust" in self.q and self.q["thrust"]["state"] in ("fixed", "target") and "d_t" not in self.q:
            patch.update({"chamber.thrust": self.q["thrust"]["value"], "chamber.r_t": None})
        elif "chamber.r_t" in patch:
            patch["chamber.thrust"] = None
        tm = [n for n in self.eq if self.kind[n] == "metric"]
        rm = [n for n in self.eq if self.kind[n] == "result"]
        if rm:
            raise StateError(f"results {rm} cannot be mixed with full-analysis metrics here. Use the metric names (thrust_N, mdot_kg_s, isp_ideal_s)", rm)
        patch = {**patch, **self.extra.get("set", {})}
        spec_kw = dict(name="problem", base=base, set={**patch}, cases=self.extra.get("cases", {}), macros=self.extra.get("macros", {}),
                       metric_params=self.extra.get("metric_params", {}), variables=vs or [Variable(path="operating.of", low=0.1, high=9.0)], ipa_table=self.ipa_table)
        rec = list(dict.fromkeys([*tm, *self.limits]))
        cons = []
        for n in self.limits:
            q = self.q[n]
            cons += ([Constraint(metric=n, op=">=", limit=q["min"], label=n)] if q.get("min") is not None else []) + ([Constraint(metric=n, op="<=", limit=q["max"], label=n)] if q.get("max") is not None else [])
        if mode in ("evaluate", "solve", "sweep"):
            objs = [Objective(metric=(rec or ["T_wg_max_K"])[0])]
            sp = StudySpec(**spec_kw, objectives=objs, constraints=cons, record=rec)
            pb = EvalProblem(sp)
            start = pb.start()
            if mode == "solve":
                start = self._root_full(pb, start, vars_, solve_names, tm)
            rec0 = pb.evaluate(start)
            if rec0["status"] == "failed":
                raise StateError(self._plain_failure(rec0["reason"], patch))
            m = {k.split("@")[0]: v for k, v in rec0["metrics"].items()}
            sol = dict(mode=mode, values=m, unknown=self.unknown, equations=self.eq, solved={n: start[self._path(n)] for n in solve_names}, config_patch=patch, design=start,
                       limits=[dict(quantity=n, value=m.get(n), min=self.q[n].get("min"), max=self.q[n].get("max"),
                                    ok=m.get(n) is not None and (self.q[n].get("min") is None or m[n] >= self.q[n]["min"]) and (self.q[n].get("max") is None or m[n] <= self.q[n]["max"])) for n in self.limits],
                       states={n: dict(state=q["state"]) for n, q in self.q.items()})
            if mode == "sweep":
                sol["rows"] = self._sweep_full(pb, start, vars_)
            return sol
        # optimise: targets become tolerance limits, unknowns become search variables
        if self.objective is None:
            raise StateError(self._under())
        for n in tm:
            q = self.q[n]
            tol = q.get("tol", 1e-3) * max(abs(q["value"]), 1.0)
            cons += [Constraint(metric=n, op=">=", limit=q["value"] - tol, label=f"{n} target"), Constraint(metric=n, op="<=", limit=q["value"] + tol, label=f"{n} target")]
        obj = self.objective if isinstance(self.objective, list) else [self.objective]
        m = dict(name="de", popsize=8, maxiter=15, refine="coordinate", seed=1)
        m.update(self.method)
        if len(obj) > 1:
            m.update(name="nsga2", refine=None)
        from bsep_sim.optimise.study import Study
        sp = StudySpec(**spec_kw, objectives=[Objective(metric=o["metric"], sense=o.get("sense", "max")) for o in obj], constraints=cons, record=rec, method=Method(**m))
        r = Study(sp, workers=workers, progress=progress, cancel=cancel).run()
        if r.best is None:
            raise StateError(self._no_feasible(r))
        return dict(mode="optimise", study=r, best=r.best, values={c.split("@")[0]: v for c, v in r.best.items() if "@" in c and not c.startswith(("obj:", "con:", "spread:"))},
                    unknown=self.unknown, equations=self.eq, limits=[], solved={})

    @staticmethod
    def _plain_failure(reason, patch):
        import re
        m = re.search(r"needs n_channels divisible by (\d+)", reason)
        if m:
            k, n = int(m.group(1)), next((v for p, v in patch.items() if p.endswith("n_channels")), None)
            if n is not None:
                lo = int(n) // k * k
                return f"Channel count must divide by {k} for this layout: {n} channels cannot. Nearest {lo} or {lo + k}."
        return "the design could not be evaluated: " + reason

    def _root_full(self, pb, start, vars_, solve_names, tm):
        from scipy.optimize import brentq, root
        keys = [self._path(n) for n in solve_names]
        tg = [(n, self.q[n]["value"]) for n in tm]

        def res(x):
            v = dict(start)
            v.update(dict(zip(keys, x)))
            r = pb.evaluate(v)
            if r["status"] == "failed":
                raise StateError(f"the analysis failed at {dict(zip(keys, np.round(x, 6)))}: {r['reason']}", keys)
            return [r["metrics"][f"{n}@base"] / t - 1.0 if t else r["metrics"][f"{n}@base"] for n, t in tg]
        lo = [pb.spec.variables[[v.path for v in pb.spec.variables].index(k)].low for k in keys]
        hi = [pb.spec.variables[[v.path for v in pb.spec.variables].index(k)].high for k in keys]
        if len(keys) == 1:
            flo, fhi = res([lo[0]])[0], res([hi[0]])[0]
            if flo * fhi > 0:
                n, t = tg[0]
                raise StateError(f"{n} {t:.5g} is not reached for {keys[0]} between {lo[0]:.5g} and {hi[0]:.5g}: it runs from {(flo + 1) * t:.5g} to {(fhi + 1) * t:.5g} there. "
                                 f"Widen the range or change another quantity.", [n, keys[0]])
            x = brentq(lambda t: res([t])[0], lo[0], hi[0], xtol=1e-9 * abs(hi[0]), rtol=1e-8)
            return {**start, keys[0]: x}
        r = root(res, [0.5 * (a + b) for a, b in zip(lo, hi)], method="hybr", tol=1e-8)
        if not r.success:
            raise StateError("no solution for the targets with the unknowns given: " + r.message, [n for n, _ in tg])
        return {**start, **dict(zip(keys, r.x))}

    def _sweep_full(self, pb, start, vars_):
        rows = []
        keys = [self._path(n) for n in self.ranges]
        grids = [np.linspace(self.q[n]["min"], self.q[n]["max"], int(self.q[n].get("n", 5))) for n in self.ranges]
        for pt in itertools.product(*grids):
            r = pb.evaluate({**start, **dict(zip(keys, map(float, pt)))})
            rows.append(dict(zip(keys, pt), ok=r["status"] != "failed", error=r["reason"], **{k.split("@")[0]: v for k, v in r["metrics"].items()}))
        return rows
