# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Static route for the BSEP-Sim/CAE front end (web/cae/), served at /cae beside the old app at /. Additive: no other route changes."""
from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse

CAE = Path(__file__).resolve().parents[1] / "web" / "cae"
NOCACHE = {"Cache-Control": "no-cache"}


def add_routes(app: FastAPI) -> None:
    @app.get("/cae")
    async def cae_root():
        return RedirectResponse("/cae/")

    @app.get("/cae/")
    async def cae_index():
        return FileResponse(CAE / "index.html", headers=NOCACHE)

    @app.get("/cae/{path:path}")
    async def cae_file(path: str):
        p = (CAE / path).resolve()
        if CAE.resolve() not in p.parents or not p.is_file() or any(part.startswith(".") for part in Path(path).parts):
            return JSONResponse(dict(error=dict(code="not_found", message="no such file")), status_code=404)
        return FileResponse(p, headers=NOCACHE)
