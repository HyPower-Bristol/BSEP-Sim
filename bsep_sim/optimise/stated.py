# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Ranges of the inputs of one design that have a source (docs/models/sensitivity-presets.md#stated-ranges).

Three kinds and no others: a measurement error stated in the design file with its source (`stated_errors`), the held-out residuals of a
model (data/validation), and a published range of a quantity. An input without one has no range here, with the reason. Nothing is assumed."""
from __future__ import annotations

from dataclasses import asdict, dataclass
from pathlib import Path

from bsep_sim.optimise.sensitivity import INPUTS, STATED, base_value

ROOT = Path(__file__).resolve().parents[2]
RESIDUALS = "data/validation/bartz_aerojet_ethanol_residuals.csv"


@dataclass(frozen=True)
class Range:
    input: str
    lo: float                      # in the input's unit
    hi: float
    kind: str                      # "measurement", "residual" or "published"
    source: str
    note: str = ""
    standard: float | None = None  # standard uncertainty in the input's unit, when that is what the source states

    def to_dict(self):
        return asdict(self)


def _bartz(cfg):
    """Range of the gas-side scale from the held heat-flux residuals: measured over predicted flux at the nozzle stations."""
    import pandas as pd
    g = cfg.gas_side
    if cfg.operating.oxidizer != "LOX":
        return f"the held heat-flux residuals are for oxygen, and this design burns {cfg.operating.oxidizer}"
    if cfg.operating.fuel not in ("IPA", "ETHANOL"):
        return "the held heat-flux residuals are for alcohol fuel"
    if cfg.gas_side_constant != "bartz_1957" or (g is not None and (g.model != "bartz" or g.ratio_table or g.scale != 1.0 or g.roughness)):
        return "the held heat-flux residuals are for Bartz 1957 as published, and this design uses another gas side"
    f = ROOT / RESIDUALS
    if not f.is_file():
        return f"{RESIDUALS} is not in this copy"
    d = pd.read_csv(f, comment="#")
    b = d[(d.region != "nozzle") & d.dev_base.notna()]
    d = d[(d.region == "nozzle") & d.dev_base.notna()]
    s = 1.0 / (1.0 + d.dev_base)
    pc = cfg.operating.pc / 1e5
    out = [f"lowest to highest of {len(d)} nozzle stations, {int((s > 1).sum())} of them above the prediction, the unsafe side for the wall",
           f"{len(b)} barrel stations left out, since Bartz has no injector model: {int((1 / (1 + b.dev_base) > 1).sum())} of them are above the prediction, up to {1 / (1 + b.dev_base.min()):.2f} times, "
           f"{int((1 / (1 + b.dev_base) > s.max()).sum())} above the upper end used here, which is the unsafe side for the barrel wall"]
    if cfg.operating.fuel != "ETHANOL":
        out.append(f"the tests burned ethanol, this design burns {cfg.operating.fuel}")
    if not d.Pc_bar.min() <= pc <= d.Pc_bar.max():
        out.append(f"EXTRAPOLATED: the tests ran at {d.Pc_bar.min():.0f} to {d.Pc_bar.max():.0f} bar")
    extra = [n for n, on in (("gas radiation", g is not None and g.radiation), ("a wall layer", cfg.deposit is not None or cfg.coating is not None), ("film cooling", cfg.film is not None)) if on]
    if extra:
        out.append(f"the residuals are for Bartz alone, this design adds {' and '.join(extra)}")
    return Range("gas_scale", float(s.min()), float(s.max()), "residual",
                 "measured over predicted heat flux, LOX/ethanol and GOX/ethanol calorimeter chambers, NASA CR-171714", "; ".join(out))


def _ra(cfg):
    from bsep_sim.heat.roughness_orientation import CURVES
    if not cfg.liner.startswith("IN718"):
        return f"no published roughness range is held for {cfg.liner}"
    c = CURVES["composite"]
    ra = [p[1] for p in c["points"]]
    return Range("roughness", min(ra), max(ra), "published", c["source"].split(";")[0], "IN718 as printed, over all print angles")


def stated_ranges(cfg):
    """-> ({input: Range}, {input: why there is none}) for every input of the what-if table that this design has."""
    base, out, none = cfg.model_dump(mode="json"), {}, {}
    given = {e.input: e for e in cfg.stated_errors or []}
    for n, i in INPUTS.items():
        x, why = base_value(i, base)
        if x is None:
            if n in given:
                none[n] = f"{STATED}{why}"
            continue
        x *= i.unit_scale
        r = "no source states a range"
        if n in given:
            e = given[n]
            h = e.plus_minus * (abs(x) / 100.0 if e.percent else 1.0)
            r = Range(n, x - h, x + h, "measurement", e.source, "one standard uncertainty" if e.kind == "standard" else "limits of error", h if e.kind == "standard" else None)
        elif n == "gas_scale" and cfg.cooling:
            r = _bartz(cfg)
        elif n == "roughness":
            r = _ra(cfg)
        if isinstance(r, str):
            none[n] = r
        else:
            out[n] = r
    return out, none
