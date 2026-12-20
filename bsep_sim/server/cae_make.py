# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Server side of the BSEP-Sim/CAE Make stage: the PicoGK parameter files that tools/e5_picogk_params.py wrote (cad/e5_picogk/params/). Additive: new
GET routes only. The generator reads E5 run files and E4 heritage constants, so these files exist for the E5 layouts only; no new geometry is made here."""
from __future__ import annotations

import json
import re
from pathlib import Path

from fastapi.responses import FileResponse, JSONResponse

PARAMS = Path(__file__).resolve().parents[2] / "cad" / "e5_picogk" / "params"
OPTION = re.compile(r"^[A-Za-z0-9_-]{1,20}$")


def _options():
    out = []
    for f in sorted(PARAMS.glob("*.json")) if PARAMS.is_dir() else []:
        try:
            d = json.loads(f.read_text())
        except (OSError, ValueError):
            continue
        out.append(dict(option=f.stem, label=d.get("label", ""), n_channels=d.get("n_channels"), helix_deg=d.get("helix_deg"), length_mm=d.get("length"),
                        throat_d_mm=d.get("throat_d"), size_kb=round(f.stat().st_size / 1024), has_table=(PARAMS / f"{f.stem}_parameters.md").is_file()))
    return out


def add_routes(app, JSON):
    @app.get("/api/cad/picogk")
    async def picogk_list():
        return JSON(dict(options=_options(), source="tools/e5_picogk_params.py (E5 run files and E4 heritage constants; docs/e5/picogk-build.md)"))

    @app.get("/api/cad/picogk/{option}")
    async def picogk_file(option: str, table: bool = False):
        if not OPTION.match(option):
            return JSONResponse(dict(error=dict(code="bad_request", message="option is letters, digits, - and _")), status_code=400)
        f = PARAMS / (f"{option}_parameters.md" if table else f"{option}.json")
        if not f.is_file():
            return JSONResponse(dict(error=dict(code="not_found", message="no such PicoGK option")), status_code=404)
        return FileResponse(f, media_type="text/markdown" if table else "application/json", filename=f.name)
