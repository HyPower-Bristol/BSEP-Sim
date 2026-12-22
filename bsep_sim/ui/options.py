# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Data prep for the Engine tab: heat-load choices, wall-temperature limits, and kept runs for the Compare tab."""
from __future__ import annotations

from pathlib import Path

import numpy as np

from bsep_sim.textio import GAS_SIDE, TABLES

ROOT = Path(__file__).resolve().parents[2]
GAS_SIDE_DIR = TABLES / "gas_side"
# 1255 K end of the held IN718 tensile data (plate), 1533 K IN718 solidus
T_STRENGTH_END = 1255.0
T_MELT = 1533.0
# the two plain scales named in docs/verification/gas-side-cfd.md (2.3x basis = scale 0.247)
PLAIN_SCALES = (("Bartz as published", 1.0), ("2.3x case (injector / near-wall assumption)", 0.247))


def supports_gas_side():
    from bsep_sim.engine.config import EngineConfig
    return "gas_side" in EngineConfig.model_fields


def table_label(path):
    """The text after '# label:' in a gas-side CSV, else the file stem."""
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        if line.startswith("#") and line[1:].strip().lower().startswith("label:"):
            return line.split(":", 1)[1].strip()
        if not line.startswith("#"):
            break
    return Path(path).stem


def heat_load_options(directory=GAS_SIDE_DIR):
    """{label: gas_side block}: the plain scales, then one entry per CSV in data/gas_side/ (scale 1, table path)."""
    out = {name: dict(scale=s, ratio_table=None) for name, s in PLAIN_SCALES}
    tables = {}
    for p in sorted(Path(directory).glob("*.csv")):
        if p.name.startswith("._"):
            continue
        tables[table_label(p)] = dict(scale=1.0, ratio_table=GAS_SIDE + p.name if p.parent == GAS_SIDE_DIR else str(p))
    # withdrawn tables (label says so) go below the others
    out.update(sorted(tables.items(), key=lambda kv: "withdrawn" in kv[0].lower()))
    return out


def heat_load_label(block, options):
    """The option label matching a gas_side block (None = Bartz as published)."""
    if block is None:
        block = dict(scale=1.0, ratio_table=None)
    for k, v in options.items():
        if v["ratio_table"] == block.get("ratio_table") and abs(v["scale"] - float(block.get("scale", 1.0))) < 1e-12:
            return k
    t = block.get("ratio_table")
    return f"custom (scale {block.get('scale')}" + (f", table {t})" if t else ")")


def wall_limits(res):
    """[(label, K)] of _material_limits, led by the design's own limit when that is stricter (engine/wall_limit.py)."""
    from bsep_sim.engine.wall_limit import wall_limit
    out, w = _material_limits(res), wall_limit(res.config)
    own = [(w.source, w.limit)] if w.limit is not None and w.source.startswith("the design's") and w.limit < out[0][1] else []
    return own + out


def _material_limits(res):
    """[(label, K)]: end of the strength data of the structures tensile table, then IN718 start of melting. For a
    non-IN718 liner the liner conductivity data end only."""
    if not res.config.liner.startswith("IN718"):
        from bsep_sim.materials import registry
        m = registry.get(res.config.liner)
        out = [(f"{res.liner.name} conductivity data end", float(res.liner.T_range[1]))]
        if m.T_wg_limit is not None:
            out.append((f"{res.liner.name} limit ({m.T_wg_limit_basis})", float(m.T_wg_limit)))
        if m.T_melt is not None:
            out.append((f"{res.liner.name} {m.T_melt_kind}", float(m.T_melt)))
        return out
    out = []
    s = res.config.structures
    if s is not None:
        from bsep_sim.structures import allowables as al
        try:
            out.append(("end of strength data", float(al.range_K(s.tensile_condition)[1])))
        except ValueError:
            pass
    if not out:
        out.append(("end of strength data", T_STRENGTH_END))
    out.append(("start of melting", T_MELT))
    return out


def wall_verdict(T, limits):
    """(text, colour) for a peak wall temperature against the limits of wall_limits."""
    (_, T_data), T_melt = limits[0], (limits[-1][1] if len(limits) > 1 else None)
    if T_melt is not None and T >= T_melt:
        return f"{T - T_melt:.0f} K past melting", "negative"
    if T > T_data:
        extra = f", {T_melt - T:.0f} K below melting" if T_melt is not None else ""
        return f"{T - T_data:.0f} K past strength data{extra}", "warning"
    return f"{T_data - T:.0f} K inside strength data", None


KEPT_KEYS = ("thrust_sl", "isp_sl", "mdot", "T_wg_max", "q_max", "min_sf_yield")


def kept_run(res, name, heat_load):
    """What the Compare tab keeps of one run: name, key numbers, and the wall-temperature curve."""
    from bsep_sim.engine.analysis import stations
    s = res.summary
    row = dict(name=name, heat_load=heat_load)
    row.update({k: float(s[k]) if k in s else None for k in KEPT_KEYS})
    row["circuit_dp_bar"] = next((s[k] / 1e5 for k in s if k.startswith("c0_") and k.endswith("_dp")), None)
    row["feed_margin_bar"] = min((s[f"{p}_p_margin"] / 1e5 for p in ("fuel", "ox") if f"{p}_p_margin" in s),
                                 default=None)
    curve = None
    if res.regen is not None:
        a = stations(res)
        sel = (a["circuit"] == 0) & (a["leg"] == 0)
        curve = dict(x=a["x"][sel] * 1e3, T_wg=a["T_wg"][sel])
    return dict(row=row, curve=curve)


def compare_table(kept):
    """Rows for the table: the numbers rounded for display, one dict per kept run."""
    def r(v, n):
        return None if v is None else round(v, n)
    return [dict(id=i, name=k["row"]["name"], heat_load=k["row"]["heat_load"], thrust=r(k["row"]["thrust_sl"], 0),
                 isp=r(k["row"]["isp_sl"], 1), mdot=r(k["row"]["mdot"], 3), T_wg=r(k["row"]["T_wg_max"], 0),
                 q=r(None if k["row"]["q_max"] is None else k["row"]["q_max"] / 1e6, 2),
                 dp=r(k["row"]["circuit_dp_bar"], 1), margin=r(k["row"]["feed_margin_bar"], 1),
                 sf=r(k["row"]["min_sf_yield"], 2)) for i, k in enumerate(kept)]


def compare_curves(kept):
    """[(name, x_mm, T_wg_K)] for the runs that have a cooling result."""
    return [(k["row"]["name"], np.asarray(k["curve"]["x"]), np.asarray(k["curve"]["T_wg"]))
            for k in kept if k["curve"] is not None]


def temp_colour(T):
    """KPI colour for a wall temperature: red past the start of melting, amber past the end of the strength data."""
    return "negative" if T >= T_MELT else ("warning" if T > T_STRENGTH_END else None)


# plain names for the summary keys offered in the Sweep tab (anything else shows its key)
SUMMARY_LABELS = {"isp_sl": "Isp at sea level (s)", "isp_sl_div": "Isp at sea level, with divergence (s)",
                  "thrust_sl": "Sea-level thrust (N)", "mdot": "Mass flow (kg/s)", "T_wg_max": "Peak hot-wall temperature (K)",
                  "T_wc_max": "Peak coolant-face wall temperature (K)", "q_max": "Peak heat flux (W/m2)",
                  "d_t_mm": "Throat diameter (mm)", "min_sf_yield": "Lowest yield safety factor",
                  "fuel_p_margin": "Fuel feed pressure margin (Pa)", "ox_p_margin": "Oxidiser feed pressure margin (Pa)",
                  "Q_jacket": "Heat into the coolant (W)", "length_mm": "Engine length (mm)"}


def summary_label(k):
    return SUMMARY_LABELS.get(k, k)
