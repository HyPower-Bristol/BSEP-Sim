# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""E5 PicoGK build parameters: BSEP config + run CSVs + E4 heritage -> cad/e5_picogk/params/<option>.json.

The C# generator (cad/e5_picogk) reads only that JSON. Every value carries a source tag in `table`:
  BSEP        a BSEP-Sim output (config, runs/<name>/*.csv, data/e5/*.csv)
  E4 <ref>    measured from or stated on the E4 drawings / CAD (docs/e5/picogk-build.md, section 1)
  DERIVED     computed here from tagged values
  ASSUMPTION  neither BSEP nor E4 gives it
Also writes cad/e5_picogk/params/<option>_parameters.md (the parameters table for the docs).

Usage: e5_picogk_params.py [--option A] [--config configs/e5_60bar_2kN.yaml] [--run runs/e5_60bar_2kN]
                           [--n-el 4] [--fillet 0.2] [--fillet-source ASSUMPTION]
"""
import argparse
import json
import math
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "cad" / "e5_picogk" / "params"
DZ = 0.2   # mm, resampling step of the profile tables

# E4 constants (docs/e5/picogk-build.md section 1)
E4 = dict(
    flange_t=8.0, lobe_R=7.5, bolt_d=6.5, bolt_n_e4=12, bolt_pcd_e4=158.0, flange_od_e4=173.0,
    tc_tap_d=8.8, tc_thread_depth=10.0, tc_pilot_d=1.5, tc_dry_remaining=1.0, tc_wet_remaining=0.8,
    inlet_tap_d=19.0, inlet_tap_depth=16.0, inlet_bore_d=12.0,
    ign_tap_d=11.4, ign_spot_d=19.5, ign_passage_d=4.5, ign_angle_deg=45.0, ign_thread_depth=11.0,
    base_t=10.0, base_hole_d=5.5, base_holes=6, base_outer_margin=1.5,
    elem_pcd_ratio=22.0 / 59.8,           # INJ base s14: 44 mm PCD in a 119.6 mm bore
    closeout=1.0,                          # STL: shell 62.53 -> 63.51 at y -18
    pickup_d=2.0,
)


LINER_NORMAL = 0.8     # mm, wall thickness normal to the hot wall (0 = BSEP radial offset)


def radial_offset(grid, r_curve, t, margin=0.005):
    """Smallest radius r(z) >= r_curve(z) whose euclidean distance to the (z, r_curve) polyline is at least t + margin (outward offset along r)."""
    from scipy.spatial import cKDTree
    zf = np.arange(grid[0] - 2.0, grid[-1] + 2.0, 0.01)
    rf = np.interp(zf, grid, r_curve)
    tree = cKDTree(np.c_[zf, rf])
    lo = np.zeros_like(r_curve); hi = np.full_like(r_curve, t * 2.5)
    for _ in range(28):
        mid = 0.5 * (lo + hi)
        d, _i = tree.query(np.c_[grid, r_curve + mid])
        ok = d >= t + margin
        hi = np.where(ok, mid, hi); lo = np.where(ok, lo, mid)
    return r_curve + hi


def uniform(z, arr, grid):
    return np.interp(grid, z, arr)


GAP = 1.5     # mm solid between adjacent ring cavities


def multipass(P, n, w_n, h_max, closeout, length, grid, r_top, r_out=None, shell_margin=0.1, liner_margin=0.1):
    """Interleaved legs (channel k belongs to leg k mod P, leg 0 flows nozzle -> injector, legs alternate). Every ring
    header is an outer ring outside the closeout, reaching its legs' channels through round pickups at the channel ends
    (E4 precedent: ~28 x 2 mm pickups from the outlet ring). Ring cavity = trapezoid in (u, z), u from the outer skin + 0.1 mm: vertical inner face
    (height H), floor rising and roof falling at 50 deg from horizontal (self-supporting both sides and outside), vertical outer face 2 mm tall
    at depth Uo. Area = 1.12 x max(channels served x w_n x h_max, 6.4^2) (manifold study rule 1.05 plus the apex margin). Shell 1.1 mm."""
    per = n // P
    T = math.tan(math.radians(50.0))
    margin = liner_margin
    r_skin = r_out if r_out is not None else (r_top + closeout)

    def dims(legs):
        a_t = 1.12 * max(per * len(legs) * w_n * h_max, 6.4 ** 2)
        H = math.sqrt(4.0 * T * a_t + 4.0)
        Uo = (H - 2.0) / (2.0 * T)
        return round(H, 2), round(Uo, 2), round(H * Uo - T * Uo * Uo, 2)

    lo = [dict(role="turn", legs=[j, j + 1]) for j in range(1, P - 1, 2)]
    if P % 2 == 0:
        lo.append(dict(role="outlet", legs=[P - 1]))
    lo.append(dict(role="inlet", legs=[0]))                       # port rings last (top): no bore crosses another ring
    hi = []
    if P % 2 == 1:
        hi.append(dict(role="outlet", legs=[P - 1]))              # outlet ring nearest the flange: straight port up
    hi += [dict(role="turn", legs=[j, j + 1]) for j in range(0, P - 1, 2)]
    rings = []
    z = closeout
    for rg in lo:
        H, Uo, A = dims(rg["legs"])
        rings.append(dict(rg, hi=False, side=Uo, h1=H, height=H, area=A, z0=z)); z += H + GAP
    z = length - closeout
    for rg in hi:
        H, Uo, A = dims(rg["legs"])
        z -= H
        rings.append(dict(rg, hi=True, side=Uo, h1=H, height=H, area=A, z0=z)); z -= GAP
    zlo, zhi = {}, {}
    for rg in rings:
        rg["zp"] = round(rg["z0"] + 0.5 * rg["h1"], 3)
        zs = np.linspace(rg["z0"], rg["z0"] + rg["h1"], 9)
        rsk = float(np.interp(rg["zp"], grid, r_skin))
        rg["rc"] = rsk + margin + 0.5 * rg["side"]
        rg["r_outer"] = float(np.max(np.interp(zs, grid, r_skin))) + margin + rg["side"] + max(closeout, 1.0) + shell_margin
        for j in rg["legs"]:
            (zhi if rg["hi"] else zlo)[j] = rg["zp"]
    if len(zlo) != P or len(zhi) != P:
        raise SystemExit("ring layout does not serve every leg at both ends")
    return dict(legs=P, rings=rings, zlo=[zlo[j] for j in range(P)], zhi=[zhi[j] for j in range(P)],
                pickup_r=0.5 * w_n, gap=GAP)


def swept_rings(grid, r_floor, r_top, length, n, w_n, h_max, closeout, port_beta_deg=50.0, shell_margin=0.1):
    """Self-supporting ring cavities (50 deg flanks) for the single-pass layout. Each cavity is the polygon
    {u >= u_in (liner clip), u <= U, flank from (u1 = u_in, z0) at tan(T), roof z0 + H - (u + 0.5) T}: a triangle, no flat floor with u = r - rf0.
    H is solved so the section area is at least 1.12 x max(n w_n h_max, 6.4^2) (manifold-distribution.md: 1.05, plus 7 % for the rounded apex and the blends)."""
    T = math.tan(math.radians(50.0))
    a_t = 1.12 * max(n * w_n * h_max, 6.4 ** 2)
    rf = lambda z: float(np.interp(z, grid, r_floor))

    def area(z0, H, U, u1, rf0, u_in):
        zs = np.arange(z0 - 0.2, z0 + H + 0.2, 0.05)
        us = np.arange(-1.0, U + 0.2, 0.05)
        Z, Uu = np.meshgrid(zs, us, indexing="ij")
        rfz = np.interp(np.clip(Z, 0, length), grid, r_floor)
        m = (rf0 + Uu - rfz >= u_in) & (Uu <= U) & (Z >= z0) & (((Uu - u1) * T - (Z - z0)) <= 0) & ((Z - (z0 + H) + (Uu + 0.5) * T) <= 0)
        return float(m.sum() * 0.05 * 0.05)

    def solve(kind):
        for H in np.arange(8.0, 24.0, 0.05):
            if kind == "head":
                z0 = length - 4.0 - H + 0.5 * T
                zm = z0 + 0.45 * H
                u_in = 0.15
            else:
                z0 = 1.5
                zm = z0 + 0.45 * H
                u_in = 0.15
            rf0 = rf(zm if kind == "inlet" else length)
            u1 = u_in
            U = 0.5 * (H / T + u1 - 0.5) + 0.5
            a = area(z0, H, U, u1, rf0, u_in)
            if a >= a_t:
                u_c = 0.35 * U
                lo = z0 + max(0.0, u_c - u1) * T
                hi = z0 + H - (u_c + 0.5) * T
                return dict(z0=round(z0, 3), H=round(float(H), 3), U=round(U, 3), u1=round(u1, 3), u_in=u_in, rf0=round(rf0, 4),
                            area=round(a, 2), pc_r=round(rf0 + u_c, 3), pc_z=round(0.5 * (lo + hi), 3), cav_h=round(hi - lo, 2))
        raise SystemExit("ring solver failed")
    return dict(T_deg=50.0, k_round=1.4, wall=max(closeout, 1.0) + shell_margin, area_target=round(a_t, 2), head=solve("head"), inlet=solve("inlet"))


def tc_list(xs, angs, pilot_d, phi, grid, pitch_deg, zt):
    """Throat TC placeholders: dry back-face TCs through a rib (tip on the liner back face), snapped to the rib centre.
    x is measured from the throat, + downstream (toward the exit), so z = zt - x."""
    out = []
    for i, (x, a) in enumerate(zip(xs, angs)):
        z = zt - x
        ph = float(np.interp(z, grid, phi))
        k = round((a - ph) / pitch_deg - 0.5)
        ang = (ph + (k + 0.5) * pitch_deg) % 360.0
        out.append(dict(name=f"TC{i + 1}", angle_deg=ang, z_mm=z, x_mm=x, kind="dry", pilot_d=pilot_d, boss_R=7.0, boss_h=5.5,
                        tap_d=E4["tc_tap_d"], thread_depth=4.5))
    return out


def build(option, cfg_path, run_dir, n_el, fillet, fillet_src, label, tc_x, tc_ang, tc_pilot, roof="flat", shell_margin=0.1, liner_margin=0.1):
    cfg = yaml.safe_load(Path(cfg_path).read_text())
    cool = cfg["cooling"][0]
    ch = pd.read_csv(Path(run_dir) / "channels.csv")
    pd.read_csv(Path(run_dir) / "contour.csv")
    inj = pd.read_csv(ROOT / "data/e5/e5_injector_resize.csv")
    inj = inj[inj.n_el == n_el].set_index("circuit")

    x_mm = ch.x_m.to_numpy() * 1e3
    s = x_mm - x_mm[0]                    # from the injector face toward the exit
    length = float(s[-1])
    z = length - s                         # world z: exit plane 0, injector face L (print orientation, nozzle down)
    order = np.argsort(z)
    z = z[order]
    grid = np.arange(0.0, length + 1e-9, DZ)
    r_hot = uniform(z, ch.r_hot_m.to_numpy()[order] * 1e3, grid)
    r_floor = uniform(z, ch.r_channel_floor_m.to_numpy()[order] * 1e3, grid)
    r_top = uniform(z, ch.r_channel_top_m.to_numpy()[order] * 1e3, grid)
    closeout_t = float(cfg.get("structures", {}).get("closeout_thickness", 1e-3)) * 1e3
    r_out = r_top + closeout_t
    if LINER_NORMAL > 0:
        # BSEP offsets the channel floor 0.8 mm RADIALLY from the hot wall; on a cone the wall thickness normal to the surface is 0.8 cos(slope)
        # (0.69 mm at the 30 degree convergent section). The 0.8 mm limit is a wall thickness, so the floor and top move out together
        # (channel height and area unchanged) until the euclidean distance to the hot-wall curve is LINER_NORMAL; the outer skin is set the
        # same way, 1.0 mm from the channel top.
        r_floor_n = radial_offset(grid, r_hot, LINER_NORMAL)
        dr = np.maximum(r_floor_n - r_floor, 0.0)
        r_floor, r_top = r_floor + dr, r_top + dr
        r_out = radial_offset(grid, r_top, closeout_t)
    helix = float(ch.helix_deg.iloc[0])
    w_n = float(ch.width_normal_m.iloc[0] * 1e3)
    n = int(cool["n_channels"])

    # channel centre-line angle: d(phi)/ds = tan(helix) / r_mid  (helix measured from the axis, as BSEP channels.csv:
    # width_circ = width_normal / cos(helix)); phi = 0 at the injector face, increasing toward the exit
    r_mid = 0.5 * (r_floor + r_top)
    ds = DZ
    phi = np.zeros_like(grid)
    for i in range(len(grid) - 2, -1, -1):          # grid index 0 = exit, last = face
        k = 0.5 * (math.tan(math.radians(helix)) / r_mid[i] + math.tan(math.radians(helix)) / r_mid[i + 1])
        phi[i] = phi[i + 1] + math.degrees(k * ds)

    h_max = float((r_top - r_floor).max())
    side = math.sqrt(n * w_n * h_max)
    ring = math.ceil(side * 10) / 10       # square header side, rounded up to 0.1 mm
    closeout = float(cfg.get("structures", {}).get("closeout_thickness", 1e-3)) * 1e3
    t_post = float(cfg.get("injector", {}).get("t_post", 0.5e-3)) * 1e3

    def row(circ):
        r = inj.loc[circ]
        return dict(R_n=float(r.R_n_mm), R_in=float(r.R_in_mm), r_in=float(r.r_in_mm), n_in=int(r.n_inlets),
                    A=float(r.A), CdA_mm2=float(r.CdA_mm2), film_mm=float(r.film_mm))
    lox, ipa = row("lox"), row("ipa")
    # BSEP geometry rules (swirl.size / size_outer_stage_fixed_core): R_vc = R_in + r_in; l_in = 2 r_in (LOx) / 3 r_in
    # (IPA); l_n = 4 R_n (LOx) / 2 R_n (IPA); tilt 0 (purely tangential). All scaled by the same factor as the resize.
    lox.update(R_vc=lox["R_in"] + lox["r_in"], l_in=2.0 * lox["r_in"], l_n=4.0 * lox["R_n"])
    ipa.update(R_vc=ipa["R_in"] + ipa["r_in"], l_in=3.0 * ipa["r_in"], l_n=2.0 * ipa["R_n"])
    scale_l, scale_i = float(inj.loc["lox"].scale), float(inj.loc["ipa"].scale)
    lox["l_in"] *= scale_l; lox["l_n"] *= scale_l      # the resize scaled these too (e5_injector_resize.scaled)
    ipa["l_in"] *= scale_i; ipa["l_n"] *= scale_i

    layout = cool.get("layout", "single")
    n_legs = {"single": 1, "up_and_back": 2}.get(layout, int(cool.get("passes", 1)))
    if n_legs > 1 and n % n_legs:
        raise SystemExit(f"{n} channels not divisible by {n_legs} legs")
    r_c = float(r_hot[-1])
    multi = None
    if n_legs == 1:
        r_out_face = r_c + (r_floor[-1] - r_hot[-1]) + ring + closeout
        base_out = None
        outlet_r = float(r_floor[-1]) + 0.5 * ring
        port_side = ring
        sw = swept_rings(grid, r_floor, r_top, length, n, w_n, h_max, closeout, shell_margin=shell_margin)
        rb_head = r_c + 0.1
        outlet_r = rb_head + 7.7
        port_d_sw = 2.0 * math.sqrt(sw["area_target"] / math.pi)
        pcd_fl = outlet_r + 4.8
        r_out_face = pcd_fl + 3.25 + 3.2 - 1.5      # flange outer radius R_f = pcd + bolt radius + 3.2; waist_R below = R_f
        base_out = float(r_top[0]) + closeout + 3.0
    else:
        multi = multipass(n_legs, n, w_n, h_max, closeout, length, grid, r_top, r_out, shell_margin, liner_margin)
        r_out_face = max(rg["r_outer"] for rg in multi["rings"] if rg["hi"])
        base_out = max(rg["r_outer"] for rg in multi["rings"] if not rg["hi"]) + 3.0
        hi_out = [rg for rg in multi["rings"] if rg["hi"] and rg["role"] == "outlet"]
        outlet_r = hi_out[0]["rc"] if hi_out else None      # even legs: filled below from the flange waist
        ring = max(rg["side"] for rg in multi["rings"])
        port_side = math.sqrt([rg for rg in multi["rings"] if rg["role"] == "inlet"][0]["area"] / 1.12)
    pcd_r = E4["elem_pcd_ratio"] * r_c

    P = dict(
        margins=dict(shell=shell_margin, liner=liner_margin),
        option=option, label=label, config=str(cfg_path), run=str(run_dir),
        length=length, throat_d=float(2 * r_hot.min()), chamber_d=float(2 * r_c), exit_d=float(2 * r_hot[0]),
        n_channels=n, helix_deg=helix, passes=n_legs,
        profile=dict(dz=DZ, r_hot=np.round(r_hot, 4).tolist(), r_floor=np.round(r_floor, 4).tolist(),
                     r_top=np.round(r_top, 4).tolist(), r_out=np.round(r_out, 4).tolist(), phi_deg=np.round(phi, 4).tolist()),
        channel=dict(width_normal=w_n, fillet=fillet, closeout=closeout, h_max=h_max),
        ring=dict(side=ring, land=1.0, inlet_angle=20.0, outlet_angle=0.0, outlet_r=outlet_r,
                  port_d=(port_d_sw if n_legs == 1 else 2.0 * math.sqrt(port_side * port_side / math.pi)), standpipe_r=5.0),
        flange=dict(t=E4["flange_t"], lobe_R=E4["lobe_R"], bolt_d=E4["bolt_d"], n=6, phase=30.0,
                    waist_R=r_out_face + 1.5, pcd_r=(pcd_fl if n_legs == 1 else r_out_face + 1.5 + 3.0), land=0.0, R_f=None),
        base=dict(t=E4["base_t"], holes=E4["base_holes"], hole_d=E4["base_hole_d"], margin=3.0, inner_gap=(0.0 if n_legs == 1 else 2.0), out_r=base_out),
        inlet=dict(tap_d=E4["inlet_tap_d"], tap_depth=E4["inlet_tap_depth"], bore_d=E4["inlet_bore_d"],
                   boss_R=11.5, length=24.0, z=11.0),
        injector=dict(n_el=n_el, pcd_r=pcd_r, phase_deg=0.0, t_post=t_post, lox=lox, ipa=ipa,
                      plug_t=E4["flange_t"], plate_flange_t=(6.0 if n_legs == 1 else 2.0), neck_R=r_out_face - 2.0, plenum_R=None,
                      lox_inlet_d=12.0, bolt_n=6, bolt_r=None, ign=dict(angle_deg=180.0), top_t=8.0),
        igniter=dict(tap_d=E4["ign_tap_d"], spot_d=E4["ign_spot_d"], passage_d=E4["ign_passage_d"],
                     angle_deg=E4["ign_angle_deg"], thread_depth=E4["ign_thread_depth"]),
        ports18=dict(tap_d=E4["tc_tap_d"], thread_depth=E4["tc_thread_depth"], angles_deg=[60.0, 120.0, 240.0, 300.0]),
        tc=tc_list(tc_x, tc_ang, tc_pilot, phi, grid, 360.0 / n, float(np.argmin(r_hot) * DZ)),
    )
    if n_legs == 1:
        P["swept"] = dict(sw, roof=roof, tear_deg=39.0, beta_in_deg=50.0, tap_clear=3.0, boss_R=11.5, port_r=port_d_sw / 2.0,
                          r_exit=outlet_r, exit_ang=0.0, in_ang=20.0, exit_top=4.0,
                          passages=dict(r=27.5, ig_ang=180.0, pt_ang=[120.0, 240.0], ig_d=3.0, pt_d=1.6, seal_w=2.0, seal_d=1.4, r_in=18.0, z_in=-0.7))
    if multi:
        P["multi"] = multi
        if P["ring"]["outlet_r"] is None:                    # even legs: outlet at the nozzle end, return line to a flange boss
            P["ring"]["outlet_r"] = round(P["flange"]["waist_R"] - 5.0, 3)
    P["flange"]["R_f"] = round(P["flange"]["pcd_r"] + 8.5, 3)
    if n_legs == 1:
        P["flange"]["waist_R"] = P["flange"]["R_f"]
    P["injector"].update(lox_tap_d=24.1, lox_tap_depth=14.0, lox_hex_af=32.0)
    # derived sizes that need the tagged values above
    inj_p = P["injector"]
    inj_p["plenum_R"] = round(min(pcd_r + ipa["R_vc"] + 2.5, P["flange"]["waist_R"] - 6.0), 3)
    inj_p["bolt_r"] = round(inj_p["plenum_R"] + 5.0, 3)

    tb = []
    def add(name, val, unit, src, note=""):
        tb.append((name, val, unit, src, note))
    add("channel count", n, "-", "BSEP", "config cooling[0].n_channels")
    add("helix angle from axis", helix, "deg", "BSEP", "channels.csv; constant")
    add("channel normal width", round(w_n, 3), "mm", "BSEP", "channels.csv")
    add("channel height range", f"{(r_top - r_floor).min():.2f}-{h_max:.2f}", "mm", "BSEP", "channels.csv")
    add("hot-wall (liner) thickness", float(ch.liner_m.iloc[0] * 1e3), "mm", "BSEP", "channels.csv")
    add("closeout thickness", closeout, "mm", "BSEP", "config structures.closeout_thickness; E4 STL 0.98 mm")
    add("corner fillet on channels", fillet, "mm", fillet_src, "3-D Abaqus sector result replaces it when it reports")
    add("contour, length, throat/chamber/exit diameters", f"{length:.2f}; {P['throat_d']:.2f}/{P['chamber_d']:.2f}/{P['exit_d']:.2f}", "mm", "BSEP", "contour.csv")
    if n_legs == 1:
        sw_ = P["swept"]; hd_ = sw_["head"]; in_ = sw_["inlet"]
        add("ring cross-section (swept)", f"{hd_['area']:.1f} mm2 head, {in_['area']:.1f} mm2 nozzle end, height {hd_['H']:.1f} / {in_['H']:.1f} mm", "mm", "DERIVED",
            f"area >= 1.12 x max(n w_n h_max, 6.4^2) = {sw_['area_target']:.1f} mm2 (manifold-distribution.md asks 1.05; the extra covers the rounded apex and the blends); triangular section, flank and roof {sw_['T_deg']:.0f} deg from horizontal (self-supporting), rounded; wall {sw_['wall']:.1f} mm (76 bar basis is below the printable minimum)")
        add("channel entry into the ring", "each helical channel continues into the ring along its own helix, blended (smooth-min 1.0 mm), no step", "-", "ASSUMPTION", "answers the manifold-uniformity brief; CFD cross-check pending")
        add("ring land at the nozzle end / inlet-ring inner wall", f"z0 = {in_['z0']:.1f} mm; liner held at the 0.8 mm nominal over both rings (the channel-ring blend is clamped at the channel floor)", "mm", "ASSUMPTION", "the liner under the nozzle ring is the same 0.8 mm cylinder as along the channels; the 1 mm shell outside the ring supports it")
        add("inlet port", f"tube diameter {2 * sw_['port_r']:.1f} mm, tangential at {sw_['in_ang_deg'] if 'in_ang_deg' in sw_ else sw_['in_ang']:.0f} deg, rising {sw_['beta_in_deg']:.0f} deg from horizontal, entering the ring along its tangent", "mm", "DERIVED", "tube area = ring area (manifold study: one port each); self-supporting")
        add("outlet port", f"tube diameter {2 * sw_['port_r']:.1f} mm from the head ring along its tangent, rising to the flange face at r {sw_['r_exit']:.2f} mm, angle {sw_['exit_ang']:.0f} deg", "mm", "DERIVED", "internal transfer: ends at the flange face with an O-ring groove; the base plate carries a vertical feed and a radial gallery to the IPA plenum (E4 used ~28 x 2 mm pickups)")
        add("inlet fitting", f"1/2 BSPP, tap 19.0 x 16, bore 12.0, boss R {sw_['boss_R']:.1f}, tap edge >= {sw_['tap_clear']:.0f} mm outside the exit-cone wall", "mm", "E4 CH s1, s3", "boss blended to the tube (smooth-min 3 mm); AEL J1 plumbing reuse is an ASSUMPTION")
        add("flange", f"circular disc R {P['flange']['R_f']:.1f} mm, 8 mm thick, 45 deg underside gusset running to the rim (no flat land: a flat underside would be a horizontal bridge), chamfered rim, blended to the wall", "mm", "E4 STL y 0..8", "6 stud holes M5 tapped blind (E4 tapped M5) with 6.5 mm clearance holes in the plates")
        add("flange bolt count, phase / PCD radius", f"6, 30 deg / {P['flange']['pcd_r']:.1f}", "-", "ASSUMPTION", "E4 has 12 on PCD 158 for a 119.6 mm bore")
        add("machining stock", "0.3 mm on the flange face and the plug bore", "mm", "ASSUMPTION", "E4 notes face seal as printed, bore H7: bore printed undersize and reamed")
        add("bore over the flange", "chamber radius + 0.1 (printed 0.3 undersize)", "mm", "E4 CH s1", "piston-seal turn-to-size, 119.6 +0.1/-0")
        add("sealing", "O-ring groove (2.4 x 1.4) round the transfer port on the flange, round the IPA plenum on base-plate top, round the LOx pocket on mid-plate top, round each passage", "mm", "E4 INJ s5-s7", "local grooves; no groove crosses a transfer; PTFE for LOx. E4 five grooves on the plates")
    else:
        add("ring header side (square)", ring, "mm", "DERIVED", f"sqrt(n x w_n x h_max) = {side:.3f} rounded up; manifold-distribution.md")
        add("ring land at the nozzle end", 1.0, "mm", "ASSUMPTION", "solid below the inlet ring")
        add("inlet / outlet port angle", "20 / 0", "deg", "ASSUMPTION", "inlet 20 deg as the manifold CFD blind case; outlet opposite the igniter")
        add("outlet transfer port bore", round(P["ring"]["port_d"], 2), "mm", "DERIVED", "area = ring section (manifold study: one port each); E4 used ~28 x 2 mm pickups")
        add("inlet boss thread / bore", "1/2 BSPP, tap 19.0 x 16, bore 12.0", "mm", "E4 CH s1, s3", "AEL J1 plumbing reuse is an ASSUMPTION")
        add("inlet boss radius, axis height", "11.5, z = 11.0", "mm", "ASSUMPTION", "boss clear of the depowdering base; standpipe 5 mm radius to the ring")
        add("flange thickness", E4["flange_t"], "mm", "E4 STL y 0..8", "")
        add("flange lobe radius, bolt hole", f"{E4['lobe_R']}, {E4['bolt_d']}", "mm", "E4 INJ s5", "convex R 7.5, hole 6.5")
        add("flange bolt count, phase", "6, 30 deg", "-", "ASSUMPTION", "E4 has 12 on PCD 158 for a 119.6 mm bore")
        add("flange waist radius / bolt PCD radius", f"{P['flange']['waist_R']:.1f} / {P['flange']['pcd_r']:.1f}", "mm", "ASSUMPTION", "waist = ring outer + 1.5; PCD = waist + 3.0")
        add("bore over the flange", "chamber radius + 0.1", "mm", "E4 CH s1", "piston-seal turn-to-size, 119.6 +0.1/-0")
    add("depowdering base thickness", E4["base_t"], "mm", "E4 CH s1-3", "drawing; STL shows 12.5. Sacrificial, wire-EDM cut at the exit plane; the machined-state render clips it")
    add("base holes", f"{E4['base_holes']} x {E4['base_hole_d']}", "mm", "E4 STL [8]", "powder escape only through the base holes and the ring ports; the cut at z = 0 opens the channel ends")
    add("elements", n_el, "-", "BSEP", "config injector.n_elements")
    add("element pitch-circle radius", round(pcd_r, 3), "mm", "E4 INJ s14 x R_c", "0.368 x chamber radius (E4 22/59.8)")
    add("element angular phase", 0.0, "deg", "ASSUMPTION", "")
    for nm, g in (("LOx", lox), ("IPA", ipa)):
        add(f"{nm} nozzle R_n / inlets r_in x n / R_in", f"{g['R_n']:.3f} / {g['r_in']:.3f} x {g['n_in']} / {g['R_in']:.3f}", "mm", "BSEP", "e5_injector_resize.csv")
        add(f"{nm} vortex chamber R_vc, l_in, l_n", f"{g['R_vc']:.3f}, {g['l_in']:.3f}, {g['l_n']:.3f}", "mm", "BSEP", "swirl.size rules, scaled as the resize")
    add("LOx post wall", t_post, "mm", "BSEP", "config injector.t_post")
    add("vortex-chamber axial length", "4 r_in", "mm", "ASSUMPTION", "BSEP leaves it undefined (lbar_s unused)")
    add("swirl inlet tilt", 0.0, "deg", "BSEP", "BSEP sizes tilt 0; E4 drilled 30 deg (machined)")
    add("plenum radius (IPA and LOx)", inj_p["plenum_R"], "mm", "ASSUMPTION", "")
    add("injector plug depth / plate flange thickness / top plate", f"{E4['flange_t']} / 8 / 8", "mm", "E4 flange_t; ASSUMPTION", "E5 keeps the E4 three-plate stack: base, mid with LOx posts, top")
    add("injector bolting", "the 6 flange bolts clamp chamber flange, base, mid and top plates", "-", "ASSUMPTION", "E4 also uses 11 x M5 mid-plate holes")
    add("LOx inlet", "1/2 BSPP, hex boss, bore 12", "mm", "ASSUMPTION", "E4 3/4 BSPP is sized for 1.325 kg/s; E5 LOx is 0.47 kg/s")
    if n_legs == 1:
        pa = P["swept"]["passages"]
        add("igniter port", f"1/4 BSPP tap 11.4 x 11 on the top plate, passage {pa['ig_d']:.1f} mm vertical at r {pa['r']:.1f}, {pa['ig_ang']:.0f} deg, then ~46 deg in the chamber flange to the gas path at z = L - 0.7", "mm", "E4 INJ s8 sizes; routing ASSUMPTION", "E4 is 45 deg in the base plate; passage bore reduced from E4 4.5 so it fits the stack; full-diameter through plug and flange")
        add("chamber PT ports", f"{pa['pt_d']:.1f} mm passages at r {pa['r']:.1f}, {pa['pt_ang'][0]:.0f} and {pa['pt_ang'][1]:.0f} deg, then ~46 deg to the gas path", "mm", "E4 INJ s4; positions ASSUMPTION", "tap 8.8 x 10 (1/8 BSPP) on the top plate")
    else:
        add("igniter port", "1/4 BSPP tap 11.4 x 11, passage 4.5, axial from the top plate at r 19, 180 deg", "mm", "E4 INJ s8 sizes; axial routing ASSUMPTION", "E4 is 45 deg in the base plate; E5 stack needs a clear path past the chamber flange")
    add("throat TC bosses", "; ".join(f"{t['name']} x {t['x_mm']:+g} mm, {t['angle_deg']:.1f} deg" for t in P["tc"]), "-", "throat-instrumentation.md", "dry back-face TC in a rib: positions -0.3 / -10 (upstream) / +10 mm (downstream) from the throat, tip depth 0.80 mm; conical blended boss R 7 on the closeout, 1/8 BSPP tap 8.8 x 4.5; pilot %.1f mm. E4 used 1.5 mm but the E5 rib is 1.16 mm at the throat, so a printed pilot cannot exceed about 0.8 mm: finish by EDM or use wet TCs" % tc_pilot)
    wall_ipa = 2.0 * pcd_r * math.sin(math.pi / n_el) - 2.0 * ipa["R_vc"]
    add("wall between neighbouring IPA vortex chambers", round(wall_ipa, 2), "mm", "DERIVED", "pitch circle 0.368 R_c (E4 ratio); the E5 swirler IPA island wall is 0.8 mm" + ("; BELOW 1.0 mm, elements crowd" if wall_ipa < 1.0 else ""))
    if multi:
        add("coolant legs", n_legs, "-", "BSEP", "interleaved legs, channel k in leg k mod legs; leg 0 flows nozzle -> injector, alternating")
        add("ring headers (outer rings on the closeout, round pickups into the channel ends)", "; ".join(
            f"{g['role']} {'head' if g['hi'] else 'nozzle'} end legs {g['legs']} depth {g["side"]} x height {g["height"]} mm, area {g["area"]} mm2, z {g['z0']:.1f}-{g['z0'] + g['height']:.1f}" for g in multi["rings"]),
            "mm", "ASSUMPTION", "no E4 precedent for turnaround manifolds; trapezoid cavity, 50 deg floor and roof (self-supporting), shell 1.0 mm limit + design margin, area >= 1.12 x max(n_served x w_n x h_max, 6.4^2); pickup diameter = channel normal width")
        if not any(g["hi"] and g["role"] == "outlet" for g in multi["rings"]):
            add("fuel return to the injector", "external line from the nozzle-end outlet boss (1/2 BSPP) to a 1/4 BSPP boss on the chamber flange rim", "-", "ASSUMPTION", "not modelled; its pressure drop is outside the BSEP jacket drop")
    if n_legs != 1:
        add("1/8 BSPP ports modelled", "chamber PT, face TC: 60/300 deg, r 19, passage 2 mm, tap 8.8 x 10", "mm", "E4 INJ s4; positions ASSUMPTION", "fuel-manifold PT/TC (E4 has both) not modelled")
    P["table"] = [dict(name=a, value=b, unit=c, source=d, note=e) for a, b, c, d, e in tb]
    return P


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--option", default="A")
    ap.add_argument("--config", default="configs/e5_60bar_2kN.yaml")
    ap.add_argument("--run", default="runs/e5_60bar_2kN")
    ap.add_argument("--n-el", type=int, default=4)
    ap.add_argument("--fillet", type=float, default=0.2)
    ap.add_argument("--fillet-source", default="ASSUMPTION")
    ap.add_argument("--tc-x", default="-0.3,-10,10", help="TC axial stations from the throat, mm, + downstream")
    ap.add_argument("--tc-ang", default="100,220,340", help="requested TC circumferential positions, deg (snapped to a rib centre)")
    ap.add_argument("--tc-pilot", type=float, default=0.8)
    ap.add_argument("--roof", default="flat", choices=["flat", "teardrop"])
    ap.add_argument("--shell-margin", type=float, default=0.1, help="ring shell designed = 1.0 mm limit + this")
    ap.add_argument("--liner-margin", type=float, default=0.1, help="extra liner over the ring zones")
    ap.add_argument("--label", default="adopted single-pass 65 deg, 9 channels")
    a = ap.parse_args()
    P = build(a.option, ROOT / a.config, ROOT / a.run, a.n_el, a.fillet, a.fillet_source, a.label,
                [float(v) for v in a.tc_x.split(",") if v], [float(v) for v in a.tc_ang.split(",") if v], a.tc_pilot, a.roof, a.shell_margin, a.liner_margin)
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / f"{a.option}.json").write_text(json.dumps(P, indent=1))
    md = ["| Parameter | Value | Unit | Source | Note |", "|---|---|---|---|---|"]
    md += [f"| {r['name']} | {r['value']} | {r['unit']} | {r['source']} | {r['note']} |" for r in P["table"]]
    (OUT / f"{a.option}_parameters.md").write_text("\n".join(md) + "\n")
    print(f"wrote {OUT / (a.option + '.json')}  L={P['length']:.2f} mm, ring {P['ring']['side']} mm, plenum R {P['injector']['plenum_R']}")


if __name__ == "__main__":
    main()
