# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""The structured description of a sized injector (docs/models/injector-geometry.md), one layout for every injector
type: what it is, where its elements are, every bore, hole, post, recess, plate and port dimension in millimetres, and
the flows and pressures. A CAD generator draws from this block, so its field names are fixed by
tests/test_injector_geometry.py. A dimension that is not known is null and is listed under 'incomplete'."""
from __future__ import annotations

import math

from bsep_sim.injector import coax_swirl, drops, layout, types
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
        lay = lay.model_copy(update={k: v for k, v in (("recess", ext.recess), ("post_wall", ext.post_wall))
                                     if v is not None})
    drops.apply(out)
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


def _passage(key, c, d):
    """One circuit of an element of the types in injector/types.py, millimetres in the element's own axes: origin on the
    element axis at the face, x along the element's angle_deg, z into the chamber."""
    mm = 1e3
    if c["shape"] == "round":
        holes = []
        for h in d["holes"]:
            if h["circuit"] == key:
                ux, uy, uz = h["dir"]
                side = math.hypot(ux, uy)
                azimuth = round(math.degrees(math.atan2(uy, ux)), 9) % 360.0 if side > 1e-12 else 0.0
                holes.append(dict(x_mm=round(h["x"] * mm, 9) + 0.0, y_mm=round(h["y"] * mm, 9) + 0.0,
                                  angle_deg=math.degrees(math.atan2(side, uz)), azimuth_deg=azimuth))
        holes = holes or [dict(x_mm=0.0, y_mm=0.0, angle_deg=0.0, azimuth_deg=0.0)]
        return dict(shape="round", hole_count=c["n"], hole_d_mm=c["d"] * mm, area_mm2=c["area"] * 1e6,
                    hole_length_mm=None if c["length"] is None else c["length"] * mm, holes=holes)
    if c["shape"] == "annulus":
        return dict(shape="annulus", inner_d_mm=c["di"] * mm, outer_d_mm=c["do"] * mm, gap_mm=(c["do"] - c["di"]) / 2 * mm,
                    area_mm2=c["area"] * 1e6, length_mm=None if c["length"] is None else c["length"] * mm)
    if c["shape"] == "port":
        el = d["element"]
        return dict(shape="port", port=c["port"], port_count=c["n"], port_d_mm=c["d"] * mm if "d" in c else None,
                    port_width_mm=c["w"] * mm if "w" in c else None, port_height_mm=c["h"] * mm if "h" in c else None,
                    port_angle_deg=el["port_angle_deg"], area_mm2=c["area"] * 1e6)
    s = d["element"].get("spacing")
    x = 0.0 if s is None else s / 2 * mm * (-1 if key == "ox" else 1)
    return dict(shape="swirl", x_mm=x, y_mm=0.0, area_mm2=c["area"] * 1e6, **_stage(c["row"]))


def _typed(out, res, inj):
    """The block of every type but coax_swirl and the plain orifice, from the passages sized by injector.elements."""
    d, kind, o = out.pop("_design"), out["kind"], res.config.operating
    lay = inj.layout or layout.Layout()
    c, e, mm = d["circuits"], d["element"], 1e3
    length = lambda v: None if v is None else v * mm  # noqa: E731
    el = {k: _passage(k, c[k], d) for k in ("ox", "fuel")}
    missing = [f"{n} hole length" for k, n in (("ox", "oxidiser"), ("fuel", "fuel"))
               if el[k]["shape"] == "round" and el[k]["hole_length_mm"] is None]
    if "annulus" in (el["ox"]["shape"], el["fuel"]["shape"]) and all(p.get("length_mm") is None for p in (el["ox"], el["fuel"])):
        missing.append("annulus length")
    if kind in types.IMPINGING:
        el.update(included_angle_deg=e["included_angle_deg"], impingement_distance_mm=d["points"][0]["z"] * mm,
                  impingement_points=[dict(circuit=p["circuit"], x_mm=p["x"] * mm, y_mm=p["y"] * mm, z_mm=p["z"] * mm)
                                      for p in d["points"]],
                  free_length_over_d=e["free_length_over_d"], resultant_angle_deg=e["resultant_deg"])
    if kind in types.LIKE:
        el.update(spacing_mm=e["spacing"] * mm, cant_deg=e["cant_deg"])
    if kind in ("showerhead", "simplex_swirl"):
        el.update(spacing_mm=e["spacing"] * mm)
    if kind in types.COAXIAL:
        el.update(center=d["order"][0], post_outer_d_mm=e["post_outer"] * mm, post_wall_mm=e["post_wall"] * mm,
                  recess_mm=length(e["recess"]))
        if e["recess"] is None:
            missing.insert(0, "recess")
    if kind == "pintle":
        w = e["pintle_wall"]
        el.update(center=e["center"], pintle_d_mm=e["pintle_d"] * mm, pintle_wall_mm=length(w),
                  pintle_bore_d_mm=None if w is None else (e["pintle_d"] - 2 * w) * mm, skip_distance_mm=length(e["skip"]))
        missing += [n for n, v in (("pintle wall", w), ("skip distance", e["skip"])) if v is None]
    if kind in ("pintle", "single_swirl"):
        el["combined_half_angle_deg"] = out["jets"]["combined_half_angle_deg"]
    st = res.config.structures
    plate = None if st is None or st.injector_plate is None else st.injector_plate.thickness * 1e3
    face = out["face"] = layout.face_of_body(out["n_elements"], layout.body_radius(el), float(res.contour.r[0]) * 1e3, lay, plate,
                                             layout.element_checks(kind, el, lay), missing)
    face["elements"] = layout.turned(face["elements"])
    if kind in types.IMPINGING:
        for c in face["checks"]:
            if c["name"] in ("element body inside the chamber bore", "web between element bodies"):
                c["fix"] = "shorter injector.element.free_length_over_d, " + c["fix"]
    pc_bar, fl, circuits = o.pc / 1e5, out["fluids"], {}
    for row, jet in zip(out["elements"], out["jets"]["circuits"]):
        k = row["key"]
        band = None
        if k in d["swirl"] and not row["cd_measured"] and d["residuals"]:
            dps = [row["dp_bar"] * (1 + r) ** 2 for r in d["residuals"].values()]
            band = [min(dps), max(dps)]
        circuits[k] = _circuit(res, k, pc_bar, row["dp_bar"], row["rho"], fl["T_" + k], row["mdot"], row["Cd"],
                               jet["full_cone_deg"], band)
    return _block(res, kind, out.get("source") or "sized by BSEP-Sim", out["n_elements"], circuits, el, face["elements"],
                  {k: face[k] for k in ("chamber_bore_d_mm", "plate_outer_d_mm", "plate_thickness_mm")}, face["seals"],
                  face["ports"], face["checks"], face["buildable"], face["incomplete"])


def report(out, res, inj=None):
    """Add the analysis of the sized (or external) injector and its 'geometry' block to an injector result."""
    if "_design" in out:
        out["geometry"] = _typed(out, res, inj)
    else:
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
