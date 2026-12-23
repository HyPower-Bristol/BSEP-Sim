# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Property curves of one liner condition for the material visualiser: GET /api/materials/{liner}/curves?n=60, and the material
library (materials/library.py): GET /api/material-library, /compare?ids=a,b&prop=k and /liners?T=600.

Each property is sampled on a uniform T grid inside its own held span, so no point is extrapolated (the registry holds the
end value outside a span; those values are never returned). A single-value property returns its one temperature. Sources,
spans and limits come from bsep_sim.materials.registry unchanged. Additive: no other route changes.
"""
from __future__ import annotations

import numpy as np

from bsep_sim.materials import registry as rg

N_DEFAULT, N_MIN, N_MAX = 60, 2, 400


def curves(name: str, n: int = N_DEFAULT) -> dict:
    """Curves and limits of liner condition `name`; ValueError for an unknown name."""
    m = rg.get(name)
    n = max(N_MIN, min(N_MAX, int(n)))
    out = {}
    for p, pr in m.props.items():
        lo, hi = pr.span
        T = np.array([lo]) if hi - lo < 1e-9 else np.linspace(lo, hi, n)
        out[p] = dict(unit=pr.unit, span=[lo, hi], T=T.tolist(), v=[pr.at(t) for t in T], n_table=len(pr.T), how=pr.how,
                      condition=pr.condition, source=pr.source, borrowed=pr.borrowed or "", note=pr.note,
                      T_ref=pr.T_ref)
    limits = dict(
        T_wg_limit=dict(value=m.T_wg_limit, basis=m.T_wg_limit_basis),
        T_wg_caution=dict(value=m.T_wg_caution),
        melt=dict(value=m.T_melt, kind=m.T_melt_kind))
    return dict(liner=m.name, description=m.description, legacy=bool(m.legacy), curves=out, limits=limits,
                oxygen_note=m.oxygen_note, borrowed=m.borrowed(), missing=[p for p in ("k", "cp", "rho", "E", "nu", "thermal_strain",
                                                                                      "yield", "uts") if p not in m.props])


def extension_materials() -> list:
    """The wall materials a nozzle extension can use, with limits, held spans and emissivity (nozzle.extension)."""
    from bsep_sim.nozzle import extension as ex
    out = []
    for name, d in ex._materials().items():
        m = d["material"]
        e = m.props.get("emissivity")
        out.append(dict(name=name, description=m.description, brittle=bool(getattr(m, "brittle", False)), T_limit=m.T_wg_limit,
                        T_limit_basis=m.T_wg_limit_basis, properties=m.report(),
                        emissivity=None if e is None else dict(T=e.T.tolist(), v=e.v.tolist(), source=e.source)))
    return out


def add_routes(app, JSON):
    from bsep_sim.materials import library

    def answer(f, *a):
        try:
            return JSON(f(*a))
        except ValueError as e:
            return JSON(dict(error=dict(code="not_found", message=str(e))), status_code=404)

    @app.get("/api/material-library")
    async def get_library():
        return JSON(dict(entries=library.index(), units=library.UNITS, labels=library.LABELS, max_compare=library.MAX_COMPARE))

    @app.get("/api/material-library/compare")
    async def get_compare(ids: str, prop: str = "k"):
        return answer(library.compare, [q for q in ids.split(",") if q], prop)

    @app.get("/api/material-library/liners")
    async def get_liners(T: float = 600.0):
        return answer(library.cards, T)

    @app.get("/api/extension/materials")
    async def get_extension_materials():
        return JSON(dict(materials=extension_materials()))

    @app.get("/api/materials/{liner}/curves")
    async def get_curves(liner: str, n: int = N_DEFAULT):
        try:
            return JSON(curves(liner, n))
        except ValueError as e:
            return JSON(dict(error=dict(code="not_found", message=str(e))), status_code=404)
