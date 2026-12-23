# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""The c* efficiency input beside what the injector stage knows about it (docs/models/injector-cstar-link.md):

  1. the values held sources report for the same element type (efficiency.py)
  2. the element mixing efficiency E_m at which mixing alone would give the input value, by the two-stream form of
     cstar_model.eta_mix. E_m is what a cold-flow mixing test measures.
  3. for LOx/IPA bi-swirl elements, the prediction of cstar_model.py with its errors on the held engine tests. The model
     over-predicts those tests, so its value is shown as a failed prediction and never replaces the input."""
from __future__ import annotations

import csv
from pathlib import Path

from scipy.optimize import brentq

from bsep_sim.injector import efficiency

T_CRIT_IPA = 508.3                                                # K, heat/film.py
EM_LOW = 0.05
NEAREST = dict(coax_swirl="single_swirl")                         # no source reports an element with both sides swirled


def held_test(root=None):
    """Error of the model on the held engine tests, in points of efficiency: predicted minus measured, scored rows only."""
    from bsep_sim.validation.registry import ROOT
    path = Path(root or ROOT) / "data/validation/injector_cstar_e4.csv"
    if not path.exists():
        return None
    with open(path, encoding="utf-8") as f:
        rows = [r for r in csv.DictReader(f) if r["scored"] == "True"]
    if not rows:
        return None
    e = [float(r["resid_points"]) for r in rows]
    m, pc = ([float(r[k]) for r in rows] for k in ("eta_meas", "pc_bar"))
    return dict(n=len(e), pc_low_bar=min(pc), pc_high_bar=max(pc), over_low_points=min(e), over_high_points=max(e), measured_low=min(m), measured_high=max(m))


def mixing_for(eta, of, cstar_of):
    """E_m at which the two-stream mixing loss alone gives the efficiency eta. None when E_m down to 0.05 does not reach it."""
    from bsep_sim.injector import cstar_model as cm
    if eta >= 1.0:
        return 1.0
    f = lambda em: cm.eta_mix(of, em, cstar_of) - eta            # noqa: E731
    return None if f(EM_LOW) > 0 else brentq(f, EM_LOW, 1.0, xtol=1e-4)


def _cstar(res):
    from bsep_sim.thermochem import cea
    o, c, held = res.config.operating, res.config.chamber, {}

    def at(of):
        k = round(of, 6)
        if k not in held:
            held[k] = cea.performance(o.pc, of, c.eps, o.ipa_dfh_source, frozen=o.frozen, fuel_T=o.fuel_T, **o.prop).cstar
        return held[k]
    return at


def _model(res, inj, T_fuel, root):
    """(prediction or None, why there is none)."""
    o = res.config.operating
    if inj is None or inj.type != "coax_swirl":
        return None, "the model holds for coax_swirl only"
    if o.oxidizer != "LOX" or o.fuel != "IPA":
        return None, "the model holds for LOx and IPA only"
    if inj.external is not None:
        return None, "the model needs the sized element, and this injector is an external one"
    if T_fuel >= T_CRIT_IPA:
        return None, f"IPA enters at {T_fuel:.0f} K, above its critical temperature, so it has no surface tension to break up"
    from bsep_sim.injector import cstar_model as cm
    p = cm.predict_engine(res, inj=inj).as_dict()
    return dict({k: p[k] for k in ("eta_cstar", "eta_vap", "eta_mix", "Em", "smd_ox", "smd_fuel", "L_eff", "L95")},
                flags=p["flags"], held_test=held_test(root)), None


def compare(res, inj=None, root=None):
    """The 'cstar' comparison of an engine result, plain numbers. Efficiencies are fractions."""
    from bsep_sim.injector import elements
    cfg = res.config
    inj = inj or cfg.injector
    kind = inj.type if inj is not None else "orifice"
    eta, o = cfg.operating.eta_cstar, cfg.operating
    rows = [dict(element=r.element + (" (energy release efficiency from thrust)" if "energy release" in r.caveat else ""),
                 propellants=r.propellants, low=r.eta_low / 100, high=r.eta_high / 100,
                 pc_low_bar=r.pc_bar[0] if r.pc_bar else None, pc_high_bar=r.pc_bar[1] if r.pc_bar else None,
                 source=f"ntrs.nasa.gov {r.source}, {r.locator}", basis=r.basis, caveat=r.caveat)
            for r in efficiency.for_type(NEAREST.get(kind, kind))]
    t = held_test(root) if kind == "coax_swirl" else None
    if t:
        rows.insert(0, dict(element=f"E4, 5 bi-swirl elements, {t['n']} fires", propellants="LOx/IPA", low=t["measured_low"],
                            high=t["measured_high"], pc_low_bar=t["pc_low_bar"], pc_high_bar=t["pc_high_bar"],
                            source="data/validation/injector_cstar_e4.csv", basis="table",
                            caveat="a LOx surge and a fuel-flow shortfall are on record for these tests"))
    lit = dict(low=min(r["low"] for r in rows), high=max(r["high"] for r in rows), records=rows) if rows else None
    model, why = _model(res, inj, elements._temperatures(res)[1], root)
    em = mixing_for(eta, o.of, _cstar(res))
    flags = ["the c* efficiency is an input: nothing on this list changes it"]
    if lit is None:
        flags.append("no held source reports c* efficiency for this element type")
    else:
        flags.append("the reported values are for other engines, pressures and chamber lengths: UNVALIDATED for this engine")
        if kind in NEAREST:
            flags.append("the LOx/methane values are for the nearest type, a swirled LOx centre with an unswirled fuel annulus")
        if eta > lit["high"] + 1e-9:
            flags.append(f"the input {eta:.3f} is above every value reported for this element type (highest {lit['high']:.3f})")
    if model is not None and model["held_test"]:
        t = model["held_test"]
        flags.append(f"the prediction FAILS its held engine tests: {t['over_low_points']:.0f} to {t['over_high_points']:.0f} points "
                     f"too high on {t['n']} fires that measured {t['measured_low']:.2f} to {t['measured_high']:.2f}. Do not design to it")
    return dict(kind=kind, eta_input=eta, literature=lit, mixing_efficiency_for_input=em, model=model, model_missing=why, flags=flags)


def print_cli(d):
    print(f"\nc* efficiency: input {d['eta_input']:.3f}")
    if d["literature"]:
        for r in d["literature"]["records"]:
            v = f"{r['low']:.3f}" if r["low"] == r["high"] else f"{r['low']:.3f} to {r['high']:.3f}"
            print(f"  reported {v}: {r['element']}, {r['propellants']} ({r['source']})")
    if d["mixing_efficiency_for_input"] is not None:
        print(f"  mixing alone gives the input at an element mixing efficiency of {d['mixing_efficiency_for_input']:.2f}")
    if d["model"]:
        m = d["model"]
        print(f"  predicted {m['eta_cstar']:.3f} (vaporisation {m['eta_vap']:.3f}, mixing {m['eta_mix']:.4f}), UNVALIDATED")
    else:
        print(f"  no prediction: {d['model_missing']}")


def task(cfg, p, ctx):
    """Server task 'injector_cstar'."""
    from bsep_sim.engine import analysis
    from bsep_sim.server import tier3
    if cfg.injector is None and cfg.orifice_injector is None:
        raise ValueError("no injector block in the config")
    res = tier3._res(cfg, ctx) if cfg.cooling is not None else analysis.analyze(
        cfg.model_copy(update=dict(losses=None, structures=None, transient=None)))
    return dict(task="injector_cstar", **compare(res))


TASKS = dict(injector_cstar=task)
DESCRIPTIONS = dict(injector_cstar="c* efficiency input beside reported values, the mixing it needs and the prediction")
