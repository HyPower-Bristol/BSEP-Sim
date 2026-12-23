# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""The part of the uncertainty of a result that is known (docs/models/uncertainty.md).

Two sources and no others: measurement errors stated in the design file with their source, and the held-out residuals of a model
(optimise/stated.py). Each is carried through the analysis by running it at both ends. With neither, the result is that no uncertainty is
known. Published ranges and the user's what-if steps are not errors of this engine and are left out.

Standard uncertainties are combined as the root of the sum of squares (JCGM 100:2008 Eq 10, uncorrelated inputs). Each term is the larger of the
changes at x + u and x - u. Clause 5.1.3 note 2 takes half their difference, which is the same on a straight line and close to nothing at an optimum. Limits of error and residual ranges have no stated distribution, so their changes are added as they are
and give an interval. The two are never merged into one number."""
from __future__ import annotations

import math

from bsep_sim.optimise.sensitivity import THROAT

KINDS = ("measurement", "residual")
# the heat-flux residual is carried to heat and to what follows from the wall temperature. On Isp, thrust or a pressure it would give a small number that hides the errors that matter there
HEAT = ("T_wg_max_K", "T_wc_max_K", "T_coolant_out_K", "q_max_MW_m2", "Q_jacket_kW", "min_sf_yield", "max_melan_hot", "max_shakedown_ratio")
PUBLISHED = "only a published range is held, which is not an error of this engine"
NONE = "No uncertainty is known."
PART = "The inputs are taken as independent of each other. The errors of the models are not in it unless a held residual is named."
NO_HEAT = "The held heat-flux residual is not carried to this result."


def known_terms(cfg):
    """-> ({input: Range}, {input: why it has none})"""
    from bsep_sim.optimise.stated import stated_ranges
    have, none = stated_ranges(cfg)
    out = {k: r for k, r in have.items() if r.kind in KINDS}
    return out, {**{k: PUBLISHED for k in have if k not in out}, **none}


def left_out(r, terms):
    """Every input that is not in the uncertainty, with the reason: [dict(input, label, why)]. Held, skipped, and those with only a published range."""
    from bsep_sim.optimise.sensitivity import INPUTS
    why = {x["input"]: PUBLISHED for x in r.ranges if x["input"] not in terms}
    why.update({n: w for n, w in [*r.held, *r.skipped] if n in INPUTS})
    return [dict(input=n, label=INPUTS[n].label, why=w) for n, w in why.items() if n not in terms]


def named(missing):
    """'Not in it: a and b (reason), c (reason).' with the inputs of one reason together."""
    by = {}
    for m in missing:
        by.setdefault(m["why"], []).append(m["label"].split(" (")[0])
    return "Not in it: " + ". ".join(f"{', '.join(v)} ({k})" for k, v in by.items()) + "." if by else ""


def combine(r, also=()) -> dict:
    """The known part for each output of a SensitivityResult that was run with `ranges=True`. also: inputs that were not in that run, as
    [dict(input, label, why)]."""
    if r.ranges is None:
        raise ValueError("the sensitivity was run without its stated ranges")
    terms = {x["input"]: x for x in r.ranges if x["kind"] in KINDS}
    out = left_out(r, terms)
    out += [m for m in also if m["input"] not in {q["input"] for q in out} | set(terms)]
    outs = {}
    for o, m in r.outputs.items():
        y0, rows, failed = r.base[o], [], []
        for x in r.rows:
            if x["output"] != o or x["input"] not in terms or not (y0 == y0):
                continue
            if terms[x["input"]]["kind"] == "residual" and o not in HEAT:
                continue
            t, a, z = terms[x["input"]], x["ry_lo"], x["ry_hi"]
            if a != a or z != z:
                failed.append(x["input_label"])
            elif max(abs(a - y0), abs(z - y0)) > 1e-9 * max(abs(y0), 1e-9):
                rows.append(dict(input=x["input"], label=x["input_label"], kind=t["kind"], source=t["source"], note=t["note"], lo=t["lo"], hi=t["hi"], unit=t["unit"], y_lo=min(a, z), y_hi=max(a, z),
                                 standard=None if t["standard"] is None else max(abs(a - y0), abs(z - y0)), one_side=(a - y0) * (z - y0) > 0))
        std = [q["standard"] for q in rows if q["standard"] is not None]
        lim = [q for q in rows if q["standard"] is None]
        d = dict(label=m["label"], unit=m["unit"], value=y0, terms=rows, failed=failed, standard=math.sqrt(sum(s * s for s in std)) if std and not failed else None,
                 interval=[y0 + sum(min(q["y_lo"] - y0, 0.0) for q in lim), y0 + sum(max(q["y_hi"] - y0, 0.0) for q in lim)] if lim and not failed else None)
        d["text"] = say(d, out, any(t["kind"] == "residual" for t in terms.values()) and o not in HEAT)
        outs[o] = d
    return dict(known=any(v["standard"] is not None or v["interval"] is not None for v in outs.values()), outputs=outs, missing=out, skipped=[dict(output=n, why=w) for n, w in r.skipped if n not in {q["input"] for q in out}])


def say(d, missing=(), no_heat=False) -> str:
    if d["failed"]:
        return "NOT CHECKED: the analysis failed at an end of " + " and ".join(x.split(" (")[0] for x in d["failed"]) + "."
    if not d["terms"]:
        return NONE
    u = "" if d["unit"] == "-" else " " + d["unit"]
    out = []
    if d["interval"]:
        kinds = {q["kind"] for q in d["terms"] if q["standard"] is None}
        out.append(f"{d['interval'][0]:.5g} to {d['interval'][1]:.5g}{u} from the " + " and the ".join(n for k, n in (("measurement", "stated limits of error"), ("residual", "held residuals")) if k in kinds))
    if d["standard"] is not None:
        out.append(f"standard uncertainty {d['standard']:.3g}{u} from the stated standard uncertainties")
    bent = [q["label"].split(" (")[0] for q in d["terms"] if q["one_side"]]
    side = f"Both ends of {' and of '.join(bent)} change the result in the same direction, so the model value is one end of what they give." if bent else ""
    held = [q["label"].split(" (")[0] for q in d["terms"] if q["input"] in THROAT]
    throat = f"The throat is held at its designed size for the error of {', '.join(held)}." if held else ""
    return " ".join(x for x in ("Known part: " + ", and ".join(out) + ".", side, throat, NO_HEAT if no_heat else "", PART, named(missing)) if x)


def uncertainty(cfg, outputs=None, ipa_table=False, workers=4, progress=None, stations=None):
    """-> (combine(...), SensitivityResult or None). Without a term nothing is run and the answer is that no uncertainty is known."""
    from bsep_sim.optimise.sensitivity import INPUTS, sensitivity
    terms, none = known_terms(cfg)
    out = [dict(input=k, label=INPUTS[k].label, why=w) for k, w in none.items()]
    if not terms:
        return dict(known=False, outputs={}, missing=out, skipped=[]), None
    r = sensitivity(cfg, inputs=list(terms), outputs=outputs, ipa_table=ipa_table, workers=workers, progress=progress, ranges=True, stations=stations)
    return combine(r, also=out), r
