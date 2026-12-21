# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""JSON with NaN/inf as null and numpy / dataclass / pydantic values converted."""
from __future__ import annotations

import dataclasses
import json
import math
from pathlib import Path

import numpy as np

from bsep_sim.plain import plain

TEXT = {"flags", "notes", "abort", "go_rules", "infeasible", "message", "source", "reason", "note"}      # what people read


def clean(o, text=True):
    """Recursively convert to plain JSON types; non-finite floats become None."""
    if o is None or isinstance(o, (bool, str)):
        return o
    if isinstance(o, (int, np.integer)):
        return int(o)
    if isinstance(o, (float, np.floating)):
        f = float(o)
        return f if math.isfinite(f) else None
    if isinstance(o, np.ndarray):
        return clean(o.tolist(), text)
    if isinstance(o, dict):
        return {str(k): _text(v) if text and k in TEXT else clean(v, text and k != "config") for k, v in o.items()}      # a design's own words are never changed
    if isinstance(o, (list, tuple, set)):
        return [clean(v, text) for v in o]
    if isinstance(o, Path):
        return str(o)
    if hasattr(o, "model_dump"):
        return clean(o.model_dump(mode="json"), text)
    if dataclasses.is_dataclass(o) and not isinstance(o, type):
        return clean(dataclasses.asdict(o), text)
    return str(o)


def _text(v):
    if isinstance(v, str):
        return plain(v)
    if isinstance(v, (list, tuple)):
        return [_text(x) for x in v]
    return clean(v)


def dumps(o) -> str:
    return json.dumps(clean(o), allow_nan=False, separators=(",", ":"))
