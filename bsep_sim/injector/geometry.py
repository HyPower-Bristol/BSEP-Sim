# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""The structured description of a sized injector (docs/models/injector-geometry.md), one layout for every injector
type: what it is, where its elements are, every bore, hole, post, recess, plate and port dimension in millimetres, and
the flows and pressures. A CAD generator draws from this block, so its field names are fixed by
tests/test_injector_geometry.py. A dimension that is not known is null and is listed under 'incomplete'."""
from __future__ import annotations

from bsep_sim.injector import coax_swirl, external, layout
from bsep_sim.stability import chug

SCHEMA = "bsep-injector-1"


def _circuit(res, key, pc_bar, dp_bar, rho, T, mdot, cd, cone_deg, dp_band):
    o = res.config.operating
    return dict(fluid=o.oxidizer if key == "ox" else o.fuel, T_K=T, rho_kg_m3=rho, mdot_kg_s=mdot, dp_bar=dp_bar,
                dp_with_cd_error_bar=dp_band, manifold_pressure_bar=pc_bar + dp_bar, cd=cd, cone_full_deg=cone_deg)


def _block(res, kind, source, n_elements, circuits, element, elements, face, seals, ports, checks, buildable,
           incomplete):
    return dict(schema=SCHEMA, type=kind, source=source, units="mm, kg/s, bar, K, deg",
                operating=dict(pc_bar=res.config.operating.pc / 1e5, of=res.config.operating.of,
                               mdot_ox_kg_s=res.mdot_ox, mdot_fuel_kg_s=res.mdot_fuel, n_elements=n_elements),
                circuits=circuits, element=element, elements=elements, face=face, seals=seals, ports=ports,
                checks=checks, buildable=buildable, incomplete=incomplete)


def _stage(row):
    return dict(nozzle_bore_d_mm=2 * row["R_n_mm"], nozzle_length_mm=row["l_n_mm"],
                swirl_chamber_d_mm=2 * row.get("R_vc_mm", row["R_in_mm"] + row["r_in_mm"]), inlet_count=row["n_inlets"],
                inlet_hole_d_mm=2 * row["r_in_mm"], inlet_arm_radius_mm=row["R_in_mm"], inlet_length_mm=row["l_in_mm"])


def _swirl(out, res, inj):
    ext = inj.external
    lay = inj.layout or layout.Layout()
    if ext is not None:
        external.apply(out, ext)
        lay = lay.model_copy(update={k: v for k, v in (("recess", ext.recess), ("post_wall", ext.post_wall))
                                     if v is not None})
    o = res.config.operating
    theta = chug.gas_residence_time_gamma(res.contour.l_star(), res.cstar, res.perf.gamma_chamber)
    coax = out["coax"] = coax_swirl.analyse(out, o.pc, o.of, lay.recess, lay.tolerance, theta)
    rows = coax_swirl.design_rows(out)
    st = res.config.structures
    plate = None if st is None or st.injector_plate is None else st.injector_plate.thickness * 1e3
    face = out["face"] = layout.face(rows, out["n_elements"], float(res.contour.r[0]) * 1e3, inj.t_post * 1e3, lay, plate)
    fl = out["fluids"]
    pc_bar = o.pc / 1e5
    circuits = {}
    for i, (key, row, dp) in enumerate(zip(("ox", "fuel"), rows, coax["dp"])):
        angle = coax["sheets"]["angles_full_deg"]["inner_exit" if i == 0 else "outer_exit"]
        band = None if dp["with_error_low_bar"] is None else [dp["with_error_low_bar"], dp["with_error_high_bar"]]
        circuits[key] = _circuit(res, key, pc_bar, row["dp_friction_bar"], fl["rho_" + key], fl["T_" + key],
                                 row["mdot_element"] * out["n_elements"], row["Cd_friction"], angle, band)
    element = dict(ox=_stage(rows[0]), fuel=_stage(rows[1]),
                   post_outer_d_mm=face["post_outer_d_mm"], post_wall_mm=face["post_wall_mm"],
                   post_clearance_mm=face["post_clearance_mm"], recess_mm=coax["sheets"]["recess_mm"])
    return _block(res, "coax_swirl", out.get("source") or "sized by BSEP-Sim", out["n_elements"], circuits, element,
                  face["elements"], {k: face[k] for k in ("chamber_bore_d_mm", "plate_outer_d_mm", "plate_thickness_mm")},
                  face["seals"], face["ports"], face["checks"], face["buildable"], face["incomplete"])


def _orifice(out, res):
    fl = out["fluids"]
    pc_bar = res.config.operating.pc / 1e5
    circuits, element = {}, {}
    for key, row in zip(("ox", "fuel"), out["elements"]):
        circuits[key] = _circuit(res, key, pc_bar, row["dp_design_bar"], row["rho"], fl["T_" + key], row["mdot"],
                                 row["Cd"], None, None)
        element[key] = dict(hole_count=row["n_holes"], hole_d_mm=row["d_hole_mm"], hole_length_mm=None)
    bore = 2 * float(res.contour.r[0]) * 1e3
    return _block(res, "orifice", "sized by BSEP-Sim", out["n_elements"], circuits, element, [],
                  dict(chamber_bore_d_mm=bore, plate_outer_d_mm=None, plate_thickness_mm=None), [], [], [], None,
                  ["element positions", "hole length", "plate outer diameter", "plate thickness", "seal grooves",
                   "igniter position and size", "pressure port position and size"])


def report(out, res, inj=None):
    """Add the analysis of the sized (or external) injector and its 'geometry' block to an injector result."""
    out["geometry"] = _orifice(out, res) if out.get("kind") == "orifice" else _swirl(out, res, inj)
    return out


def print_cli(out):
    """The coaxial sheets, the chugging margin and the layout checks, as text."""
    c, g = out.get("coax"), out["geometry"]
    if c:
        s, a, ch = c["sheets"], c["sheets"]["angles_full_deg"], c["chug"]
        rn = "" if s["recess_number"] is None else f", recess number {s['recess_number']:.2f} ({s['mixing']})"
        print(f"sheets: inner {a['inner_exit']:.1f} deg, outer {a['outer_exit']:.1f} deg, meet at {s['collision_length_mm']:.2f} "
              f"mm of recess{rn}")
        for k, w in (c["tolerance"]["worst_case"] or {}).items():
            print(f"  tolerance, {k}: flow within {w['flow_pct']:.1f} %, dP {w['dp_low_bar']:.2f} to {w['dp_high_bar']:.2f} bar")
        for row in c["dp"]:
            band = ("" if row["with_error_low_bar"] is None else
                    f", {row['with_error_low_bar']:.2f} to {row['with_error_high_bar']:.2f} bar with the held Cd error")
            print(f"  {row['circuit']}: dP {row['design_bar']:.2f} bar as designed{band}")
        lag = "" if ch["max_total_lag_ms"] is None else f", stable for a total lag below {ch['max_total_lag_ms']:.2f} ms"
        print(f"chug margin {ch['margin']:.2f}{lag}")
        for f in c["flags"]:
            print(f"  - {f}")
    if g["checks"]:
        bad = [k for k in g["checks"] if not k["ok"]]
        print("layout: " + ("CANNOT BE BUILT" if bad else "the checks held pass") + f" ({len(g['checks'])} checks)")
        for k in bad:
            print(f"  - {k['name']}: {k['value']:.2f} against {k['limit']:.2f} {k['unit']}. {k['fix']}")
    if g["incomplete"]:
        print("not given: " + ", ".join(g["incomplete"]))
