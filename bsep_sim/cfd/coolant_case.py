# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Conjugate heat transfer of one regen cooling channel pitch in OpenFOAM (chtMultiRegionSimpleFoam, k-omega SST), SI units. UNVALIDATED.

Geometry and loads as bsep_sim.cfd.cht_sector.from_engine, over the whole circuit: the wall is unrolled flat, x = s along the channel in the
coolant direction, y = n across it, z off the hot face. A helical channel has its cross-planes skewed along lines of constant engine station
(s = n tan(helix)). The two sides of the pitch, at mid-rib, pass no heat (the section is symmetric there, and the skew leaves only a slight
conduction along the channel). A cyclic join lost 6 % of the heat, because OpenFOAM does not know the step between two sides whose distance
changes along s. The section is a
rectangle of the flow area of the channel, so gables and fillets change the wetted area. Hot face q = h_g(station) (T_drive - T_wall) at
the solved wall temperature, as an expression (exprMixed, gradient only). On v1912, a mixed condition linear about the 1-D wall temperature. Walls are smooth. Coolant enters uniform (not developed) at its mass flow. The outlet
is held at zero pressure: the properties do not depend on pressure, and OpenFOAM puts p/rho into the enthalpy, which across the wall adds heat
in proportion to the pressure level.

Properties: tables of the coolant at the mean pressure of the circuit. OpenFOAM v1912 has no tabulated properties. There they are
polynomials of 8 coefficients, or, when a polynomial is more than 5 % off (IPA across its pseudo-critical temperature), constants at the mean
bulk temperature, which is not the coolant at the hot wall.

The temperature the solver sees is not kelvin where cp varies. OpenFOAM solves the coolant enthalpy h, and across the solid-fluid interface it
takes heat out of the metal as k (T_solid - T_coolant) but puts it into the coolant as k/cp(T_wall) (h(T_solid) - h(T_coolant)). The two are only
equal for a constant cp: with IPA tables the energy balance stayed 13 to 18 % open (OpenFOAM 2606). So the case is written in the variable
theta = T_in + (h(T) - h(T_in)) / cp0, in which the coolant has the constant cp0, its conductivity is k cp0 / cp, so k / cp and with it the
enthalpy equation are unchanged, and the metal conducts with k_metal cp0 / cp, so k_metal grad T is unchanged too. Both are exact. theta of
temperature is one function for both regions, so the interface keeps one temperature. The T files of a run hold theta: read() turns them back.

IPA at 50 bar is just above its critical pressure and cp peaks near 35 kJ/(kg K) at 513 K, so the metal conductivity of theta dips to a seventh
over some 10 K. The solid solution then flips between two states at every iteration and the balance stays 3 to 4 % open. The metal therefore
takes the running mean of that conductivity over MEAN_WIDTH in theta. It keeps the integral of k dT, so on the demo engine the metal
temperatures move by 8 K at most, near the peak, and by 0.3 K at 900 K. Half the width still flipped, twice the width changed the hottest
temperature by 0.1 K and the heat by 0.6 %. The coolant keeps its exact properties.

Scaled similarity: the case is written SCALE times larger than the channel, with viscosity and both conductivities SCALE times higher. Speed,
temperature, pressure and heat flux are then unchanged and mass flow and heat are SCALE squared larger (read back accordingly). At true size the
v1912 face-flux reconstruction returns nonsense velocities in tapered cells this small, and the run blows up in two iterations.

No function objects: the answers are worked out from the fields the solver writes, because the v1912 packaged by Debian and Ubuntu stops at
start-up on any case that has one.
"""
from __future__ import annotations

import math
import re
import subprocess
from functools import partial
from pathlib import Path

import numpy as np

from . import fields
from . import openfoam as of
from .plume_case import _spread

P_OUT = 0.0                     # pressure level of the run, see above
PRT = 0.85                      # as the earlier coolant CHT runs (data/verification/coolant_cht_tca_b/send)
SEGMENT = 5e-3                  # length of one mesh block along the channel, m
ITERATIONS = 3000
SCALE = 1000.0                  # see above: the case is in mm where the channel is in m
WRITES = 20                     # field writes in a run, the histories have one point each
FIT_LIMIT = 0.05                # largest misfit of a property polynomial that is still used
SETTLE_PART, SETTLE_K = 0.005, 1.0      # change of dp and heat, and of temperatures, between the last two windows
PLANES = ("inlet", "throat", "outlet")
GRADE = 4.0                     # largest over smallest coolant cell across the channel
MEAN_WIDTH = 120.0              # in theta: the metal conductivity of theta is a running mean this wide, see above


def _tabulated():
    """True when the OpenFOAM of this machine knows tabulated properties (after v1912), or when there is none here."""
    inst = of.find_install()
    if inst is None:
        return True
    out = subprocess.run(inst.command(["blockMesh", "-help"], "."), capture_output=True, text=True, encoding="utf-8", errors="replace").stdout
    m = re.search(r"OpenFOAM[-=: ()v]*(\d{4})", out)
    return m is None or int(m.group(1)) > 1912


def _table(cool, p, t0, t1):
    """(T, rho, cp, k, mu) rows every 5 K from t0, cut where the coolant has no state or boils. Returns rows and why they end early."""
    rows, why = [], None
    for T in np.arange(t0, t1 + 2.5, 5.0):
        try:
            s = cool.state_Tp(float(T), float(p))
        except ValueError as e:
            why = f"no coolant state above {T - 5:.0f} K: {e}"
            break
        if rows and not 0.5 < s.rho / rows[-1][1] < 2.0:
            why = f"the coolant boils near {T:.0f} K at {p / 1e5:.1f} bar. Boiling is not modelled"
            break
        rows.append((float(T), s.rho, s.cp, s.k, s.mu))
    if len(rows) < 10:
        raise of.OpenFOAMError(f"no coolant property table: {why}")
    return np.array(rows), why


def _poly(T, y, deg=7):
    """8 coefficients of y(T), least squares of the relative error, and the largest relative error."""
    a = np.vander(T / 1000.0, deg + 1, increasing=True)      # in kK: powers of kelvin up to T**7 lose the fit to round-off
    c = np.linalg.lstsq(a / y[:, None], np.ones_like(y), rcond=None)[0]
    return np.r_[c / 1000.0 ** np.arange(deg + 1), np.zeros(7 - deg)], float(np.abs(a @ c / y - 1).max())


def _enthalpy_nodes(T, cp, T_in):
    """Temperatures from 250 to 4000 K that hold the table's, their theta, the cp at each and cp0. cp is held beyond the table's ends."""
    g = np.unique(np.r_[min(250.0, T[0]), T, np.arange(T[-1] + 25.0, 1600.0, 25.0), 4000.0])
    c = np.interp(g, T, cp)
    h = np.r_[0.0, np.cumsum(0.5 * (c[1:] + c[:-1]) * np.diff(g))]
    h -= np.interp(T_in, g, h)
    cp0 = float((np.interp(T[-1], g, h)) / (T[-1] - T_in))
    return g, T_in + h / cp0, c, cp0


def _pairs(x, v):
    return "(" + " ".join(f"({a:.9g} {b:.9g})" for a, b in zip(x, v)) + ")"


def _running_mean(x, y, width):
    """(x every 10, mean of the piecewise linear y over `width` about each), y held beyond its ends."""
    fine = np.arange(x[0] - width / 2, x[-1] + width / 2 + 1.0, 1.0)
    v = np.interp(fine, x, y)
    area = np.r_[0.0, np.cumsum(0.5 * (v[1:] + v[:-1]) * np.diff(fine))]
    at = np.arange(x[0], x[-1], 10.0)
    return at, (np.interp(at + width / 2, fine, area) - np.interp(at - width / 2, fine, area)) / width


def _coeffs(c):
    return "(" + " ".join(f"{v:.12g}" for v in c) + ")"


def _list(a):
    return f"nonuniform List<scalar> {len(a)} (" + " ".join(f"{v:.9g}" for v in a) + ")"


def _foam(obj, body, cls="dictionary"):
    return of.foam_header(obj, cls) + body


# ---------------------------------------------------------------- geometry

def stations(res, circuit=0):
    """The channel along s: dict of arrays at the mesh block ends, and the 1-D march. Refuses what one channel pitch cannot show."""
    if not res.regen or not 0 <= circuit < len(res.circuits):
        raise of.OpenFOAMError("the design has no such cooling circuit")
    q = res.circuits[circuit]
    ch = q["channels"]
    if len(q["legs"]) != 1:
        raise of.OpenFOAMError(f"the circuit has {len(q['legs'])} legs that heat each other across the wall. One channel pitch cannot show that")
    a = q["legs"][0].arrays()
    xl = np.asarray(a["x"], float)                  # in coolant order
    xf = np.linspace(xl[0], xl[-1], 2000)
    if {int(ch.branches(float(v))) for v in xf} != {1}:
        raise of.OpenFOAMError("the channels split along this circuit. A split channel cannot be meshed yet")
    beta = np.array([float(ch.helix(float(v))) if ch.helix else 0.0 for v in xf])
    rf = np.array([float(res.contour.radius(float(v))) for v in xf])
    s = np.r_[0.0, np.cumsum(np.hypot(np.diff(xf), np.diff(rf)) / np.cos(0.5 * (beta[1:] + beta[:-1])))]
    n = max(2, math.ceil(s[-1] / SEGMENT))
    sv = np.linspace(0, s[-1], n + 1)
    x = np.interp(sv, s, xf)
    closeout = res.config.structures.closeout_thickness if res.config.structures is not None else None
    g = {k: np.empty(n + 1) for k in ("r", "tanb", "cosb", "w", "h", "t")}
    for i, xi in enumerate(x):
        b = float(ch.helix(float(xi))) if ch.helix else 0.0
        h = float(ch.height(float(xi)))
        area = float(ch.width(float(xi))) * math.cos(b) * h - (4.0 - math.pi) * ch.fillet ** 2      # as Channels.section
        g["r"][i], g["tanb"][i], g["cosb"][i] = float(res.contour.radius(float(xi))), math.tan(b), math.cos(b)
        g["w"][i], g["h"][i], g["t"][i] = area / h, h, float(ch.wall(float(xi)))
    g.update(s=sv, x=x, c=np.full(n + 1, closeout or 1.0e-3), n_wall=int(ch.n_wall))
    pitch = 2 * math.pi * (g["r"] + g["t"]) / g["n_wall"] * g["cosb"]
    if (g["w"] >= pitch).any():
        raise of.OpenFOAMError("the rectangle of equal flow area is wider than the channel pitch")
    order = np.argsort(xl)
    march = {k: np.interp(x, xl[order], np.asarray(a[k], float)[order]) for k in ("q", "T_wg", "T_wc", "T_b", "p")}
    g["T_drive"] = np.array([float(res.gas.t_drive(float(v))) for v in x])
    g["h_g"] = march["q"] / np.maximum(g["T_drive"] - march["T_wg"], 1.0)
    return g, q, a


def _pitch(g, z):
    return 2 * math.pi * (g["r"] + z) / g["n_wall"] * g["cosb"]


def _nodes(g):
    """(y, z) of the 4 by 4 cross-section grid lines at every block end: y[i, k, j], z[i, k]. k: hot face, floor, ceiling, outside."""
    z = np.stack([0 * g["t"], g["t"], g["t"] + g["h"], g["t"] + g["h"] + g["c"]], 1)
    y = np.empty((len(z), 4, 4))
    for k in range(4):
        half = _pitch(g, z[:, k]) / 2
        y[:, k] = np.stack([-half, -g["w"] / 2, g["w"] / 2, half], 1)
    return y, z


def _mesh(g, counts, region):
    """blockMeshDict of one region. counts: cells (along per block, rib, channel width, liner, channel height, closeout)."""
    nx, nr, nw, nl, nh, nc = counts
    y, z = _nodes(g)
    n = len(g["s"])
    vid = lambda i, k, j: (i * 4 + k) * 4 + j      # noqa: E731
    verts = "\n".join(f"({g['s'][i] + y[i, k, j] * g['tanb'][i]:.10g} {y[i, k, j]:.10g} {z[i, k]:.10g})" for i in range(n) for k in range(4) for j in range(4))
    two = f"((0.5 0.5 {GRADE:g}) (0.5 0.5 {1 / GRADE:g}))"
    blocks, patches = [], {}
    add = lambda name, *ids: patches.setdefault(name, []).append("(" + " ".join(map(str, ids)) + ")")      # noqa: E731
    fluid = region == "fluid"
    for i in range(n - 1):
        for k, nz, gz in ((0, nl, "1"), (1, nh, two), (2, nc, "1")):
            for j, ny, gy in ((0, nr, "1"), (1, nw, two), (2, nr, "1")):
                if (k == 1 and j == 1) != fluid:
                    continue
                v = [vid(i, k, j), vid(i + 1, k, j), vid(i + 1, k, j + 1), vid(i, k, j + 1),
                     vid(i, k + 1, j), vid(i + 1, k + 1, j), vid(i + 1, k + 1, j + 1), vid(i, k + 1, j + 1)]
                blocks.append(f"hex ({' '.join(map(str, v))}) ({nx} {ny} {nz}) simpleGrading (1 {gy} {gz})")
                xlo, xhi = (v[0], v[4], v[7], v[3]), (v[1], v[2], v[6], v[5])
                ylo, yhi = (v[0], v[1], v[5], v[4]), (v[3], v[7], v[6], v[2])
                zlo, zhi = (v[0], v[3], v[2], v[1]), (v[4], v[5], v[6], v[7])
                if fluid:
                    if i == 0:
                        add("inlet", *xlo)
                    if i == n - 2:
                        add("outlet", *xhi)
                    for f in (ylo, yhi, zlo, zhi):
                        add("fluid_to_solid", *f)
                    continue
                if i == 0 or i == n - 2:
                    add("ends", *(xlo if i == 0 else xhi))
                if k == 0:
                    add("hotWall", *zlo)
                    if j == 1:
                        add("solid_to_fluid", *zhi)
                if k == 2:
                    add("outerWall", *zhi)
                    if j == 1:
                        add("solid_to_fluid", *zlo)
                if j == 0:
                    add("sides", *ylo)
                    if k == 1:
                        add("solid_to_fluid", *yhi)
                if j == 2:
                    add("sides", *yhi)
                    if k == 1:
                        add("solid_to_fluid", *ylo)
    other = "solid" if fluid else "fluid"
    kind = dict(inlet="type patch;", outlet="type patch;", ends="type wall;", hotWall="type wall;", outerWall="type wall;", sides="type wall;")
    for me, them in (("fluid_to_solid", "solid_to_fluid"), ("solid_to_fluid", "fluid_to_solid")):
        kind[me] = f"type mappedWall; sampleMode nearestPatchFace; sampleRegion {other}; samplePatch {them};"
    bnd = "\n".join(f"{p} {{ {kind[p]} faces ({' '.join(f)}); }}" for p, f in patches.items())
    return _foam("blockMeshDict", f"scale {SCALE:g};\nvertices\n(\n{verts}\n);\nblocks\n(\n" + "\n".join(blocks) + f"\n);\nedges ();\nboundary\n(\n{bnd}\n);\n")


def _hot_faces(g, counts):
    """(s at n = 0) of every hotWall face, in the order blockMesh numbers them: blocks as listed, across within along s."""
    nx, nr, nw = counts[:3]
    out = []
    for i in range(len(g["s"]) - 1):
        along = g["s"][i] + (np.arange(nx) + 0.5) / nx * (g["s"][i + 1] - g["s"][i])
        for ny in (nr, nw, nr):
            out.append(np.repeat(along, ny))
    return np.concatenate(out)


# ---------------------------------------------------------------- case

def _field(obj, dims, inner, patches, cls="volScalarField"):
    return _foam(obj, f"dimensions [{dims}];\ninternalField uniform {inner};\nboundaryField\n{{\n" +
                 "\n".join(f"  {p} {{ {v} }}" for p, v in patches.items()) + "\n}\n", cls)


def build(res, cells_across, circuit=0, iterations=ITERATIONS, tables=None, name="coolant"):
    """openfoam.Case of one channel pitch of an analysed engine. cells_across: cells across the channel width."""
    if not 4 <= cells_across <= 64 or not 10 <= iterations <= 50_000:
        raise of.OpenFOAMError("cells across must be 4 to 64 and iterations 10 to 50000")
    tables = _tabulated() if tables is None else tables
    g, q, leg = stations(res, circuit)
    ch, cfg = q["channels"], q["cfg"]
    cool = q["cool"]
    if cfg.coolant == "IPA":
        from bsep_sim.heat.regen import IPACoolant
        cool = IPACoolant()                     # as cht_sector: the tabulated march model stops at 600 K
    p_ref = float(np.mean(leg["p"]))
    T_in = float(leg["T_b"][0])
    top = 1200.0 if tables else float(leg["T_wc"].max()) + 100.0
    tab, cut = _table(cool, p_ref, T_in - 10.0, top)
    T, rho, cp, kf, mu = tab.T
    mdot = float(q["mdot"]) / ch.n
    nw = 2 * round(cells_across / 2)
    wmin = float(g["w"].min())
    n_seg = len(g["s"]) - 1
    nx = max(1, round(g["s"][-1] / n_seg / (wmin * 8 / nw)))
    nh = max(6, 2 * round(nw * float(np.mean(g["h"] / g["w"])) / 2))
    nr = max(3, round(nw * float(np.mean((_pitch(g, g["t"]) - g["w"]) / 2 / g["w"]))))
    nl, nc = max(4, nw // 2), max(3, nw // 3)
    counts = (nx, nr, nw, nl, nh, nc)
    cells = n_seg * nx * (nw + 2 * nr) * (nl + nh + nc)

    # metal conductivity: cubic in T over the range a liner sees
    Tk = np.linspace(250.0, 1600.0, 100)
    kk = np.array([float(res.liner.conductivity(float(t))) for t in Tk])
    k_c, k_err = _poly(Tk, kk, 3)
    props = dict(tabulated=bool(tables), pressure=p_ref, T_from=float(T[0]), T_to=float(T[-1]), cut=cut, wall_k_error=k_err)

    # the coolant, in theta (see above). theta is T itself where cp is constant
    z8 = np.zeros(7)
    so_type = lambda tran, thermo, eos: (f"thermoType {{ type heSolidThermo; mixture pureMixture; transport {tran}; thermo {thermo}; equationOfState {eos}; specie specie; "      # noqa: E731
                                         "energy sensibleEnthalpy; }\nmixture { specie { molWeight 58.7; }")
    so_poly = lambda kc: (so_type("polynomial", "hPolynomial", "icoPolynomial") + f" equationOfState {{ rhoCoeffs<8> {_coeffs(np.r_[8190, z8])}; }}\n"      # noqa: E731
                          f"  thermodynamics {{ Hf 0; Sf 0; CpCoeffs<8> {_coeffs(np.r_[500, z8])}; }}\n  transport {{ kappaCoeffs<8> {_coeffs(SCALE * kc)}; }} }}\n")
    k_of = lambda t: np.polyval(k_c[::-1], np.clip(t, Tk[0], Tk[-1]))      # noqa: E731
    Tn, th, c_n, cp0 = _enthalpy_nodes(T, cp, T_in)
    mixture = "thermoType {{ type heRhoThermo; mixture pureMixture; transport {}; thermo {}; equationOfState {}; specie specie; energy sensibleEnthalpy; }}\nmixture {{ specie {{ molWeight 60; }}"
    if tables:
        rho_in = float(np.interp(T_in, T, rho))
        at_n = lambda v: np.interp(Tn, T, v)      # noqa: E731
        kf_n = at_n(kf) * cp0 / c_n
        th_s, k_s = _running_mean(th, k_of(Tn) * cp0 / c_n, MEAN_WIDTH)
        fl = (mixture.format("tabulated", "hTabulated", "icoTabulated") + f" equationOfState {{ rho {_pairs(th, at_n(rho))}; }}\n"
              f"  thermodynamics {{ Hf 0; Sf 0; Cp {_pairs(th[[0, -1]], [cp0, cp0])}; }}\n"
              f"  transport {{ mu {_pairs(th, SCALE * at_n(mu))}; kappa {_pairs(th, SCALE * kf_n)}; }} }}\n")
        so = (so_type("tabulated", "hTabulated", "icoTabulated") + f" equationOfState {{ rho {_pairs(th[[0, -1]], [8190, 8190])}; }}\n"
              f"  thermodynamics {{ Hf 0; Sf 0; Cp {_pairs(th[[0, -1]], [500, 500])}; }}\n  transport {{ kappa {_pairs(th_s, SCALE * k_s)}; }} }}\n")
        wall = dict(table=[th_s.tolist(), k_s.tolist()])
    else:
        th_T = np.interp(T, Tn, th)
        fit = {n: _poly(x, v) for n, x, v in (("rho", th_T, rho), ("k", th_T, kf * cp0 / cp), ("mu", th_T, mu),
                                              ("wall_k", np.interp(Tk, Tn, th), kk * cp0 / np.interp(Tk, Tn, c_n)))}
        plain = {n: _poly(T, v)[1] for n, v in (("rho", rho), ("cp", cp), ("k", kf), ("mu", mu))}
        props["fit_error"] = dict(plain, **{n: f[1] for n, f in fit.items()})
        if max(props["fit_error"].values()) <= FIT_LIMIT:
            rho_in = float(np.polyval(fit["rho"][0][::-1], T_in))
            fl = (mixture.format("polynomial", "hPolynomial", "icoPolynomial") + f"\n  equationOfState {{ rhoCoeffs<8> {_coeffs(fit['rho'][0])}; }}\n"
                  f"  thermodynamics {{ Hf 0; Sf 0; CpCoeffs<8> {_coeffs(np.r_[cp0, z8])}; }}\n"
                  f"  transport {{ muCoeffs<8> {_coeffs(SCALE * fit['mu'][0])}; kappaCoeffs<8> {_coeffs(SCALE * fit['k'][0])}; }} }}\n")
            so = so_poly(fit["wall_k"][0])
            wall = dict(poly=fit["wall_k"][0].tolist())
        else:                                   # a polynomial this far off does not even give a solver that runs
            T_c = float(0.5 * (leg["T_b"][0] + leg["T_b"][-1]))
            r_c, c_c, k_cn, m_c = (float(np.interp(T_c, T, v)) for v in (rho, cp, kf, mu))
            props["constant_at"], rho_in, cp0 = T_c, r_c, c_c
            Tn = th = np.array([0.0, 1e4])      # theta is T
            c_n = np.array([c_c, c_c])
            fl = (mixture.format("const", "hConst", "rhoConst") + f"\n  equationOfState {{ rho {r_c:.9g}; }}\n  thermodynamics {{ Hf 0; Cp {c_c:.9g}; }}\n"
                  f"  transport {{ mu {SCALE * m_c:.9g}; Pr {c_c * m_c / k_cn:.9g}; }} }}\n")
            so = so_poly(k_c)
            wall = dict(poly=k_c.tolist())
    theta = lambda t: np.interp(t, Tn, th)      # noqa: E731

    # hot face: h_g (T_drive - T_wall)
    T_start = float(theta(np.mean(leg["T_wc"])))
    sf = _hot_faces(g, counts)
    if tables:
        # the flux itself, as a gradient of theta, T_wall from the solved theta. A condition linear in theta does not settle where cp peaks,
        # because the conductivity of theta at the face moves with the solution and takes the flux with it
        at = np.linspace(th[0], theta(2500.0), 800)
        x_m = SCALE * g["s"]                    # the mesh is SCALE times larger, and so is the conductivity in it
        f = dict(tanb=(x_m, g["tanb"]), hg=(x_m, g["h_g"]), Td=(x_m, g["T_drive"]), Tk=(at, np.interp(at, th, Tn)), kap=(th_s, SCALE * k_s))
        along = lambda n: f"fn:{n}(pos().x() - pos().y()*fn:tanb(pos().x()))"      # noqa: E731
        hot = (f'type exprMixed; valueExpr "0"; fractionExpr "0"; gradientExpr "{along("hg")}*({along("Td")} - fn:Tk(T))/fn:kap(T)";' + "\n    functions<scalar> { " +
               " ".join(f"{n} {{ type table; values {_pairs(*xy)}; }}" for n, xy in f.items()) + f" }}\n    value uniform {T_start:.6g};")
    else:       # v1912 has no tabulated properties and not this expression: mixed condition, linear about the 1-D wall temperature
        h_g = np.interp(sf, g["s"], g["h_g"])
        T_wg = np.interp(np.interp(sf, g["s"], g["x"]), np.asarray(leg["x"], float)[np.argsort(leg["x"])], np.asarray(leg["T_wg"], float)[np.argsort(leg["x"])])
        delta = 2 * nl / np.interp(sf, g["s"], g["t"])         # 1 over the distance from the face to the first cell centre
        frac = h_g / (h_g + k_of(T_wg) * delta)
        ref = theta(T_wg) + (np.interp(sf, g["s"], g["T_drive"]) - T_wg) * np.interp(T_wg, Tn, c_n) / cp0
        hot = f"type mixed; refValue {_list(ref)}; refGradient uniform 0; valueFraction {_list(frac)}; value uniform {T_in:.6g};"
        wall["T_wg"] = [float(v) for v in np.interp(g["s"], sf, T_wg)]

    w_in, h_in = g["w"][0], g["h"][0]
    U = mdot / (rho_in * w_in * h_in)
    dh = 2 * w_in * h_in / (w_in + h_in)
    k_in = 1.5 * (0.05 * U) ** 2
    om_in = math.sqrt(k_in) / (0.09 ** 0.25 * 0.07 * dh * SCALE)

    at = dict(inlet=g["s"][1] / 2, throat=float(np.interp(0.0, *((g["x"], g["s"]) if g["x"][0] < g["x"][-1] else (g["x"][::-1], g["s"][::-1])))),
              outlet=(g["s"][-1] + g["s"][-2]) / 2)

    base = "ddtSchemes { default steadyState; }\ninterpolationSchemes { default linear; }\nsnGradSchemes { default corrected; }\n"
    lap = "laplacianSchemes { default Gauss linear " + ("corrected" if np.abs(g["tanb"]).max() <= 1 else "limited 0.667") + "; }\n"
    w = "fluid_to_solid"
    zg = "type zeroGradient;"
    calc = f"type calculated; value uniform {P_OUT:g};"
    io = lambda v: f"type inletOutlet; inletValue uniform {v}; value uniform {v};"       # noqa: E731
    fx = lambda v: f"type fixedValue; value uniform {v};"                                # noqa: E731
    couple = lambda kind: f"type compressible::turbulentTemperatureCoupledBaffleMixed; Tnbr T; kappaMethod {kind}; value uniform {T_in:.6g};"      # noqa: E731
    files = {
        "constant/regionProperties": _foam("regionProperties", "regions ( fluid (fluid) solid (solid) );\n"),
        "constant/g": _foam("g", "dimensions [0 1 -2 0 0 0 0];\nvalue (0 0 0);\n", "uniformDimensionedVectorField"),
        "constant/fluid/thermophysicalProperties": _foam("thermophysicalProperties", fl),
        "constant/solid/thermophysicalProperties": _foam("thermophysicalProperties", so),
        "constant/fluid/turbulenceProperties": _foam("turbulenceProperties", f"simulationType RAS;\nRAS {{ RASModel kOmegaSST; turbulence on; printCoeffs on; kOmegaSSTCoeffs {{ Prt {PRT}; }} }}\n"),
        "constant/fluid/radiationProperties": _foam("radiationProperties", "radiation off;\nradiationModel none;\n"),
        "constant/solid/radiationProperties": _foam("radiationProperties", "radiation off;\nradiationModel none;\n"),
        "system/controlDict": _foam("controlDict", f"application chtMultiRegionSimpleFoam;\nstartFrom latestTime;\nstartTime 0;\nstopAt endTime;\nendTime {iterations};\ndeltaT 1;\n"
                                    f"writeControl timeStep;\nwriteInterval {max(1, iterations // WRITES)};\npurgeWrite 0;\nwriteFormat ascii;\nwritePrecision 9;\ntimeFormat general;\n"
                                    "runTimeModifiable true;\n"),
        "system/fvSchemes": _foam("fvSchemes", base + "gradSchemes { default Gauss linear; }\ndivSchemes { default none; }\n" + lap),
        "system/fvSolution": _foam("fvSolution", ""),
        "system/fluid/fvSchemes": _foam("fvSchemes", base + lap +
                                        "gradSchemes { default Gauss linear; grad(U) cellLimited Gauss linear 1; grad(h) cellLimited Gauss linear 1; }\n"
                                        "divSchemes { default none; div(phi,U) bounded Gauss linearUpwind grad(U); div(phi,h) bounded Gauss linearUpwind grad(h); "
                                        "div(phi,K) bounded Gauss linear; div(phi,k) bounded Gauss upwind; div(phi,omega) bounded Gauss upwind; "
                                        "div(((rho*nuEff)*dev2(T(grad(U))))) Gauss linear; }\nwallDist { method meshWave; }\n"),
        "system/solid/fvSchemes": _foam("fvSchemes", base + lap + "gradSchemes { default Gauss linear; }\ndivSchemes { default none; }\n"),
        "system/fluid/fvSolution": _foam("fvSolution", "solvers {\n  p_rgh { solver GAMG; smoother DICGaussSeidel; tolerance 1e-8; relTol 0.01; maxIter 100; }\n"
                                         '  "(U|h|k|omega)" { solver PBiCGStab; preconditioner DILU; tolerance 1e-9; relTol 0.1; }\n}\n'
                                         f"SIMPLE {{ nNonOrthogonalCorrectors 1; rhoMin {0.8 * rho.min():.6g}; rhoMax {1.1 * rho.max():.6g}; }}\n"
                                         "relaxationFactors { fields { rho 1; p_rgh 0.7; } equations { U 0.3; h 0.5; k 0.3; omega 0.3; } }\n"),
        "system/solid/fvSolution": _foam("fvSolution", "solvers { h { solver PCG; preconditioner DIC; tolerance 1e-9; relTol 0.1; } }\nSIMPLE { nNonOrthogonalCorrectors 1; }\n"
                                         "relaxationFactors { equations { h 1; } }\n"),
        "system/fluid/blockMeshDict": _mesh(g, counts, "fluid"),
        "system/solid/blockMeshDict": _mesh(g, counts, "solid"),
        "0/fluid/U": _field("U", "0 1 -1 0 0 0 0", f"({U:.9g} 0 0)", {"inlet": fx(f"({U:.9g} 0 0)"), "outlet": io("(0 0 0)"), w: "type noSlip;"}, "volVectorField"),
        "0/fluid/p_rgh": _field("p_rgh", "1 -1 -2 0 0 0 0", f"{P_OUT:g}", {"inlet": f"type fixedFluxPressure; value uniform {P_OUT:g};", "outlet": fx(f"{P_OUT:g}"),
                                                                           w: f"type fixedFluxPressure; value uniform {P_OUT:g};"}),
        "0/fluid/p": _field("p", "1 -1 -2 0 0 0 0", f"{P_OUT:g}", {'".*"': calc}),
        "0/fluid/T": _field("T", "0 0 0 1 0 0 0", f"{T_in:.6g}", {"inlet": fx(f"{T_in:.6g}"), "outlet": io(f"{T_in:.6g}"), w: couple("fluidThermo")}),
        "0/fluid/k": _field("k", "0 2 -2 0 0 0 0", f"{k_in:.6g}", {"inlet": fx(f"{k_in:.6g}"), "outlet": io(f"{k_in:.6g}"), w: f"type kLowReWallFunction; value uniform {k_in:.6g};"}),
        "0/fluid/omega": _field("omega", "0 0 -1 0 0 0 0", f"{om_in:.6g}", {"inlet": fx(f"{om_in:.6g}"), "outlet": io(f"{om_in:.6g}"),
                                                                           w: f"type omegaWallFunction; value uniform {om_in:.6g};"}),
        "0/fluid/nut": _field("nut", "0 2 -1 0 0 0 0", "0", {"inlet": "type calculated; value uniform 0;", "outlet": "type calculated; value uniform 0;",
                                                            w: "type nutUSpaldingWallFunction; value uniform 0;"}),
        "0/fluid/alphat": _field("alphat", "1 -1 -1 0 0 0 0", "0", {"inlet": "type calculated; value uniform 0;", "outlet": "type calculated; value uniform 0;",
                                                                   w: f"type compressible::alphatWallFunction; Prt {PRT}; value uniform 0;"}),
        "0/solid/T": _field("T", "0 0 0 1 0 0 0", f"{float(theta(np.mean(leg['T_wc']))):.6g}", {"hotWall": hot, "outerWall": zg, "ends": zg, "sides": zg, "solid_to_fluid": couple("solidThermo")}),
        "0/solid/p": _field("p", "1 -1 -2 0 0 0 0", f"{P_OUT:g}", {'"(hotWall|outerWall|ends|sides|solid_to_fluid)"': calc}),
    }
    stages = [of.Stage(["blockMesh", "-region", "fluid"]), of.Stage(["blockMesh", "-region", "solid"]), of.Stage(["checkMesh", "-region", "fluid"]),
              of.Stage(["checkMesh", "-region", "solid"]), of.Stage(["chtMultiRegionSimpleFoam"], solver=True)]      # one process: not tried in parallel

    from bsep_sim.validation.outside import design_of
    x = np.asarray(leg["x"], float)
    march = dict(T_hot_max=float(leg["T_wg"].max()), dp=float(leg["p"][0] - leg["p"][-1]), T_out=float(leg["T_b"][-1]), heat=float(q["legs"][0].Q_total),
                 x=[float(v) for v in x], T_hot=[float(v) for v in leg["T_wg"]])
    meta = dict(cp0=cp0, theta=dict(T=Tn.tolist(), theta=th.tolist(), cp=c_n.tolist()), wall=wall, k_wall=k_c.tolist(), kind="coolant", rough=bool(ch.ra or ch.roughness or ch.ra_faces), circuit=circuit + 1, circuits=len(res.circuits), cells_across=nw, n_channels=int(ch.n), mdot=mdot,
                mdot_total=float(q["mdot"]),
                T_in=T_in, length=float(g["s"][-1]), counts=list(counts), s=[float(v) for v in g["s"]], x=[float(v) for v in g["x"]], tanb=[float(v) for v in g["tanb"]],
                w=[float(v) for v in g["w"]], h=[float(v) for v in g["h"]], t=[float(v) for v in g["t"]], half_pitch=[float(v) for v in _pitch(g, 0.0) / 2],
                c=[float(v) for v in g["c"]], half_outside=[float(v) for v in _pitch(g, g["t"] + g["h"] + g["c"]) / 2],
                cut_s={k: float(v) for k, v in at.items()}, h_g=[float(v) for v in g["h_g"]], T_drive=[float(v) for v in g["T_drive"]],
                properties=props, march=march, design=design_of(res.config),
                section=("rectangle of the flow area of the channel, height kept. The gable, roof and fillets are not meshed, so the wetted area differs"
                         if ch.fillet or ch.gable_deg or ch.roof else "rectangle, as designed"))
    return of.Case(name, files, stages, cells, iterations, passes=3.0, meta=meta)


def from_config(config, cells_across, iterations=ITERATIONS, circuit=0, tables=None):
    """A channel of an engine config (file path or EngineConfig)."""
    from bsep_sim.engine import io
    from bsep_sim.engine.analysis import analyze
    cfg = io.load(config) if isinstance(config, (str, Path)) else config
    res = analyze(cfg.model_copy(update=dict(transient=None, losses=None)))
    return build(res, cells_across, circuit, iterations, tables)


def predict(case):
    """The 1-D march of the circuit: highest hot-wall temperature, coolant pressure drop, outlet temperature, heat of the circuit."""
    return dict(case.meta["march"], section=case.meta["section"])


# ---------------------------------------------------------------- read back

_LIST = re.compile(r"\s*(?:uniform\s+(\([^)]*\)|[^\s;]+)|nonuniform\s+List<\w+>\s*(\d+)\s*([({]))")


def _values(text, at):
    """A scalar or vector field entry that starts at `at`: an array, or one value when uniform."""
    m = _LIST.match(text, at)
    if not m:
        raise ValueError("no field values")
    if m[1]:
        return np.array(m[1].strip("()").split(), float)
    n, i = int(m[2]), m.end()
    if m[3] == "{":                             # n equal values
        return np.tile(np.array(text[i:text.index("}", i)].strip("()").split(), float), (n, 1)).squeeze()
    end = re.compile(r"\)\s*;").search(text, i).start()
    a = np.array(text[i:end].replace("(", " ").replace(")", " ").split(), float)
    if not n or a.size % n:
        raise ValueError("the field is half written")
    return a.reshape(n, -1).squeeze(1) if a.size == n else a.reshape(n, -1)


def _entry(path, patch=None):
    """Values of the cells, or of one patch, of a written field."""
    text = path.read_text(encoding="utf-8", errors="replace")
    if patch is None:
        return _values(text, text.index("internalField") + len("internalField"))
    m = re.compile(r"\n\s*" + patch + r"\s*\{[^}]*?\bvalue\b").search(text, text.index("boundaryField"))
    if not m:
        raise ValueError(f"no values on {patch}")
    return _values(text, m.end())


def _times(folder):
    return sorted((float(d.name), d) for d in Path(folder).iterdir() if d.is_dir() and re.fullmatch(r"\d+(\.\d+)?", d.name) and float(d.name) > 0)


def _hot_grid(meta):
    """(s at n = 0, n, area) of every hot-face cell, in blockMesh order."""
    nx, nr, nw = meta["counts"][:3]
    sv = np.array(meta["s"])
    s = _hot_faces(dict(s=sv), meta["counts"])
    half, w = np.interp(s, sv, meta["half_pitch"]), np.interp(s, sv, meta["w"])
    ds = np.concatenate([np.full(nx * (2 * nr + nw), (b - a) / nx) for a, b in zip(sv[:-1], sv[1:])])
    two = np.r_[_spread(nw // 2, GRADE) / 2, 0.5 + _spread(nw // 2, 1 / GRADE)[1:] / 2]         # node positions 0 to 1 across the channel
    u = np.linspace(0, 1, nr + 1)
    cols = [u, two, u]
    col = np.concatenate([np.repeat([0, 1, 2], [nx * nr, nx * nw, nx * nr]) for _ in sv[:-1]])      # blocks as _mesh lists them
    j = np.concatenate([np.tile(np.arange(ny), nx) for _ in sv[:-1] for ny in (nr, nw, nr)])
    mid = np.array([0.5 * (cols[c][i] + cols[c][i + 1]) for c, i in zip(col, j)])
    wide = np.array([cols[c][i + 1] - cols[c][i] for c, i in zip(col, j)])
    lo = np.choose(col, [-half, -w / 2, w / 2])
    span = np.choose(col, [half - w / 2, w, half - w / 2])
    return s, lo + mid * span, ds * wide * span


def kelvin(meta, theta):
    """Temperature of the values a T file of a run holds."""
    return np.interp(theta, meta["theta"]["theta"], meta["theta"]["T"])


def wall_flux(meta, s, th_w):
    """Heat flux into the hot face that the condition of the case lets through, at the solved values th_w of its faces, and the temperatures
    there."""
    at = lambda k: np.interp(s, meta["s"], meta[k])       # noqa: E731
    T_w, wall = kelvin(meta, th_w), meta["wall"]
    if "T_wg" not in wall:                                # the expression: h_g (T_drive - T_wall)
        return at("h_g") * (at("T_drive") - T_w), T_w
    k_s = lambda T: np.polyval(meta["k_wall"][::-1], np.clip(T, 250.0, 1600.0))      # noqa: E731
    th, T_wg = meta["theta"], np.interp(s, meta["s"], wall["T_wg"])
    ref = np.interp(T_wg, th["T"], th["theta"]) + (at("T_drive") - T_wg) * np.interp(T_wg, th["T"], th["cp"]) / meta["cp0"]
    return np.polyval(wall["poly"][::-1], th_w) * at("h_g") / k_s(T_wg) * (ref - th_w), T_w


def snapshot(d, meta):
    """The answers from one written time folder."""
    s, _, area = _hot_grid(meta)
    th_w = _entry(d / "solid/T", "hotWall")
    if th_w.size != s.size:
        raise ValueError("the hot face has another number of faces than the case")
    q, Tf = wall_flux(meta, s, th_w)
    at = lambda k: np.interp(s, meta["s"], meta[k])       # noqa: E731
    n = (len(meta["s"]) - 1) * meta["counts"][0]
    col = np.clip((s / meta["length"] * n).astype(int), 0, n - 1)
    used = np.unique(col)
    by = lambda v: (np.bincount(col, v * area, n) / np.maximum(np.bincount(col, area, n), 1e-30))[used]       # noqa: E731
    sc, mean = by(s), by(Tf)
    phi_o, phi_i = _entry(d / "fluid/phi", "outlet"), _entry(d / "fluid/phi", "inlet")
    ends = {}
    for patch, phi in (("inlet", phi_i), ("outlet", phi_o)):
        for f in ("T", "p"):
            ends[patch, f] = np.broadcast_to(_entry(d / "fluid" / f, patch), np.shape(phi))
    mass = lambda patch, phi, v: float((phi * v).sum() / phi.sum())        # noqa: E731
    mdot = float(phi_o.sum()) / SCALE ** 2
    th_o, th_i = mass("outlet", phi_o, ends["outlet", "T"]), mass("inlet", phi_i, ends["inlet", "T"])
    rise = meta["cp0"] * (th_o - th_i)                                     # enthalpy, mass flux weighted
    Q = float((q * area).sum())
    return dict(T_hot_max=float(mean.max()), x_T_hot_max=float(np.interp(sc[np.argmax(mean)], meta["s"], meta["x"])), T_hot_peak=float(Tf.max()),
                dp=mass("inlet", phi_i, ends["inlet", "p"]) - mass("outlet", phi_o, ends["outlet", "p"]), T_out=float(kelvin(meta, th_o)),
                heat=Q * meta["n_channels"], balance=dict(hot_against_coolant_rise=Q / (mdot * rise) - 1 if mdot * rise else math.inf,
                                                          mass_flow=mdot / meta["mdot"] - 1, heat_hot_face=Q * meta["n_channels"],
                                                          heat_coolant=mdot * rise * meta["n_channels"],
                                                          hot_face_law=Q / float((at("h_g") * (at("T_drive") - Tf) * area).sum()) - 1),
                x=[float(v) for v in np.interp(sc, meta["s"], meta["x"])], T_hot=[float(v) for v in mean])


def _snapshots(folder, meta, last=None):
    out = []
    times = _times(folder)
    for t, d in times[-last:] if last else times:
        try:
            out.append((t, snapshot(d, meta)))
        except (OSError, ValueError):           # the newest one can still be incomplete
            continue
    if not out:
        raise of.OpenFOAMError(f"no results yet in {folder}: the fields are written {WRITES} times in a run")
    return out


def read(folder):
    """Answers of a run beside the 1-D march, with energy and mass balance and whether the run settled. `not_checked` says why it cannot be
    judged, `unchecked` what no check of this case covers."""
    job = of.status(folder)
    meta = job["meta"]
    snaps = _snapshots(folder, meta, last=4)
    r = snaps[-1][1]
    limits = dict(T_hot_max=SETTLE_K, T_out=SETTLE_K, dp=SETTLE_PART * abs(r["dp"]), heat=SETTLE_PART * abs(r["heat"]))
    change = {k: max(v[k] for _, v in snaps) - min(v[k] for _, v in snaps) for k in limits}
    settled = job["state"] == "finished" and len(snaps) == 4 and all(change[k] <= v for k, v in limits.items())
    b = r["balance"]
    why = None
    if not all(math.isfinite(r[k]) for k in limits):
        why = "the solution has values that are not numbers"
    elif job["state"] != "finished":
        why = f"the run is {job['state']}, it has not finished"
    elif not settled:
        why = "the run did not settle"
    elif abs(b["hot_against_coolant_rise"]) > 0.02 or abs(b["mass_flow"]) > 0.001:
        why = "the energy or mass balance does not close, so these figures are NOT USABLE"
    prop = meta["properties"]
    unchecked = ["no comparison with measurement or another code", "one mesh only", meta["section"], "coolant inlet is uniform, not developed",
                 f"coolant properties at {prop['pressure'] / 1e5:.1f} bar everywhere", "y+ is not reported, wall functions valid at any y+ are used",
                 "no heat crosses the mid-rib sides of the pitch, although a helical channel conducts slightly across them",
                 "the T files of the run hold the coolant enthalpy over a constant cp, not kelvin where cp varies"]
    if abs(b["hot_face_law"]) > 0.001:
        unchecked.append(f"the hot face takes {100 * abs(b['hot_face_law']):.1f} % {'more' if b['hot_face_law'] > 0 else 'less'} heat than "
                         "h_g (T_drive - T_wall) at the solved wall, because its condition is linear about the 1-D wall temperature")
    if meta["rough"]:
        unchecked.append("the walls of the case are smooth and the 1-D march has the channel's roughness, so its pressure drop is not comparable")
    if "constant_at" in prop:
        unchecked.append(f"coolant properties are CONSTANT at {prop['constant_at']:.0f} K, because this OpenFOAM has no tabulated properties and no polynomial fits. "
                         "The coolant at the hot wall is wrong and the 1-D march is not a like-for-like comparison")
    elif "fit_error" in prop:
        unchecked.append(f"coolant properties are polynomials up to {100 * max(prop['fit_error'].values()):.1f} % off the tables")
    if prop["tabulated"]:
        unchecked.append("the metal conductivity of the solver's temperature is averaged across the cp peak of the coolant, which moves metal "
                         "temperatures near the peak by some kelvin")
    if prop["cut"]:
        unchecked.append(prop["cut"])
    return dict(r, name=job["name"], state=job["state"], cells=job["cells"], iterations=job["time"], solver_seconds=job["solver_seconds"],
                read_at=snaps[-1][0], settled=bool(settled), change=change, march=meta["march"], not_checked=why, unchecked=unchecked)


def monitor(folder, points=400):
    """Hot-face temperatures, outlet temperature, pressure drop and heat of the circuit against the iteration."""
    snaps = _snapshots(folder, of.status(folder)["meta"])
    snaps = of.thin(snaps, points)
    spec = (("T_hot_max", "hottest section, mean across the pitch", "temperature", "K"), ("T_hot_peak", "hot face peak", "temperature", "K"),
            ("T_out", "coolant outlet", "temperature", "K"), ("dp", "pressure drop", "pressure", "Pa"), ("heat", "heat of the circuit", "heat", "W"))
    return dict(iteration=[t for t, _ in snaps], series=[dict(name=name, quantity=quantity, unit=unit, values=[v[k] for _, v in snaps])
                                                        for k, name, quantity, unit in spec])


def _sections(folder, meta):
    """Write p and U on three channel sections of the newest written time, in the raw form that fields.load reads."""
    times = _times(folder)
    if not times:
        return
    t, d = times[-1]
    out = Path(folder) / "postProcessing/pictures" / d.name
    nx, nr, nw, nl, nh, nc = meta["counts"]
    sv = np.array(meta["s"])
    try:
        p, U = _entry(d / "fluid/p"), _entry(d / "fluid/U")
    except (OSError, ValueError):
        return
    n_seg = len(sv) - 1
    if p.size != n_seg * nx * nw * nh or len(U) != p.size:
        return
    two = lambda n: np.r_[_spread(n // 2, GRADE) / 2, 0.5 + _spread(n // 2, 1 / GRADE)[1:] / 2]       # noqa: E731
    yn, zn = two(nw), two(nh)
    ym, zm = 0.5 * (yn[1:] + yn[:-1]), 0.5 * (zn[1:] + zn[:-1])
    ym[[0, -1]], zm[[0, -1]] = (0, 1), (0, 1)      # the cells along a wall are drawn with their value up to it
    out.mkdir(parents=True, exist_ok=True)
    for name, s in meta["cut_s"].items():
        seg = int(np.clip(np.searchsorted(sv, s) - 1, 0, n_seg - 1))
        i = int(np.clip((s - sv[seg]) / (sv[seg + 1] - sv[seg]) * nx, 0, nx - 1))
        first = seg * nx * nw * nh
        ids = np.array([first + i + nx * (j + nw * k) for k in range(nh) for j in range(nw)])
        y = np.tile((ym - 0.5) * np.interp(s, sv, meta["w"]), nh)
        z = np.repeat(np.interp(s, sv, meta["t"]) + zm * np.interp(s, sv, meta["h"]), nw)
        for f, v in (("p", p[ids, None]), ("U", U[ids])):
            rows = "\n".join(" ".join(f"{a:.9g}" for a in (s, yy, zz, *vv)) for yy, zz, vv in zip(y, z, v))
            (out / f"{f}_{name}.raw").write_text(f"# {f}  FACE_DATA {len(ids)}\n#\n{rows}\n", encoding="utf-8", newline="\n")


def _node_values(y, z, T, metal):
    """Triangles of a section with a value at every corner. y, z: corners (nz + 1, ny + 1), T and metal: cells (nz, ny). Metal and coolant have
    corners of their own, so that their edge stays sharp. A corner gets the mean of the cells round it, each carried there on its own slope."""
    yc, zc = (0.25 * (v[1:, 1:] + v[:-1, 1:] + v[1:, :-1] + v[:-1, :-1]) for v in (y, z))
    k, j = np.indices(T.shape)
    slope = []
    for axis, c in ((1, yc), (0, zc)):
        ends = []
        for step in (-1, 1):
            kk, jj = (k, np.clip(j + step, 0, T.shape[1] - 1)) if axis else (np.clip(k + step, 0, T.shape[0] - 1), j)
            same = metal[kk, jj] == metal
            ends.append((np.where(same, kk, k), np.where(same, jj, j)))
        run = c[ends[1]] - c[ends[0]]
        slope.append(np.divide(T[ends[1]] - T[ends[0]], run, out=np.zeros(T.shape), where=run > 0))
    node = np.arange(y.size).reshape(y.shape)
    corner = [node[:-1, :-1], node[:-1, 1:], node[1:, 1:], node[1:, :-1]]
    ids = np.stack([c + np.where(metal, 0, y.size) for c in corner])
    at = np.stack([T + slope[0] * (y.ravel()[c] - yc) + slope[1] * (z.ravel()[c] - zc) for c in corner])
    used, ids = np.unique(ids, return_inverse=True)
    ids = ids.reshape(4, -1)
    v = np.bincount(ids.ravel(), at.ravel()) / np.bincount(ids.ravel())
    return y.ravel()[used % y.size], z.ravel()[used % y.size], np.vstack((ids[[0, 1, 2]].T, ids[[0, 2, 3]].T)), v


def _temperatures(folder, meta):
    """(iteration, {section: (y, z, triangles, T)}) in m and K of the newest complete time: metal and coolant of one pitch."""
    nx, nr, nw, nl, nh, nc = meta["counts"]
    sv, two = np.array(meta["s"]), lambda n: np.r_[_spread(n // 2, GRADE) / 2, 0.5 + _spread(n // 2, 1 / GRADE)[1:] / 2]
    ny, nz, n_seg = 2 * nr + nw, nl + nh + nc, len(sv) - 1
    metal = np.ones((nz, ny), bool)
    metal[nl:nl + nh, nr:nr + nw] = False
    for t, d in _times(folder)[::-1]:
        try:
            Ts, Tf = (kelvin(meta, _entry(d / region / "T")) for region in ("solid", "fluid"))
        except (OSError, ValueError):
            continue
        if Ts.size != n_seg * nx * metal.sum() or Tf.size != n_seg * nx * nw * nh:
            continue
        out = {}
        for name, s in meta["cut_s"].items():
            seg = int(np.clip(np.searchsorted(sv, s) - 1, 0, n_seg - 1))
            i = int(np.clip((s - sv[seg]) / (sv[seg + 1] - sv[seg]) * nx, 0, nx - 1))
            w, h, liner, close, half, out_half = (np.interp(s, sv, meta[k]) for k in ("w", "h", "t", "c", "half_pitch", "half_outside"))
            T, at = np.empty((nz, ny)), seg * nx * int(metal.sum())
            T[~metal] = Tf[seg * nx * nw * nh + i::nx][:nw * nh]
            for k0, k1 in ((0, nl), (nl, nl + nh), (nl + nh, nz)):                     # blocks as _mesh lists them
                for j0, j1 in ((0, nr), (nr, nr + nw), (nr + nw, ny)):
                    if metal[k0, j0]:
                        n = (k1 - k0) * (j1 - j0)
                        T[k0:k1, j0:j1] = Ts[at + i:at + n * nx:nx].reshape(k1 - k0, j1 - j0)
                        at += n * nx
            z = np.r_[np.linspace(0, liner, nl + 1), liner + two(nh)[1:] * h, liner + h + np.linspace(0, close, nc + 1)[1:]]
            wide = half + (out_half - half) * z / z[-1]
            u = np.linspace(0, 1, nr + 1)
            y = np.array([np.r_[-b + u * (b - w / 2), (two(nw)[1:] - 0.5) * w, w / 2 + u[1:] * (b - w / 2)] for b in wide])
            out[name] = _node_values(y, np.repeat(z[:, None], ny + 1, 1), T, metal)
        return t, out
    raise of.OpenFOAMError(f"no temperatures in {folder} yet: they are written {WRITES} times in a run")


def _temperature(folder, meta, name):
    """The section `name` for fields.load, on the scale of all three."""
    t, cuts = _temperatures(folder, meta)
    y, z, tri, T = cuts[name]
    ends = [float(f(c[3].min() if f is min else c[3].max() for c in cuts.values())) for f in (min, max)]
    return dict(iteration=t, x=y * 1e3, y=z * 1e3, triangles=tri, temperature=T,
                quantities=dict(temperature=dict(label="temperature of metal and coolant", unit="K", range=ends)))


def planes(folder):
    """(planes, density) of the field pictures: sections across the channel. Pressures are in Pa above the outlet's."""
    meta = of.status(folder)["meta"]
    _sections(folder, meta)
    near = {n: f"near the {n}" if n != "throat" else "at the throat" for n in PLANES}
    flow = [fields.Plane(n, f"Channel section {near[n]}", (1, 2), ("n, mm", "z, mm"), lambda a, b: np.ones_like(a, bool)) for n in PLANES]
    if "half_outside" not in meta:              # a case written before the temperatures were drawn
        return flow, 1.0
    heat = [fields.Plane(f"T_{n}", f"Temperature {near[n]}", (1, 2), ("n, mm", "z, mm"), None, partial(_temperature, folder, meta, n)) for n in PLANES]
    return heat + flow, 1.0


def outside_result(folder):
    """(result document, {table name: text}) that bsep_sim.validation.outside.parse takes. No limits are set, so every value reads NOT CHECKED."""
    r = read(folder)
    if "NOT USABLE" in (r["not_checked"] or ""):
        raise of.OpenFOAMError("the energy or mass balance of this run is open, so its figures are NOT USABLE")
    meta = of.status(folder)["meta"]
    circuit = {"circuit": meta["circuit"]} if meta["circuits"] > 1 else {}
    values = {k: dict(value=r[k], unit=u, **circuit) for k, u in (("T_hot_max", "K"), ("dp", "Pa"), ("T_out", "K"), ("heat", "W"))}
    values["T_hot"] = dict(file="T_hot.csv", x_column="x", x_unit="m", column="T_hot", unit="K", **circuit)
    doc = dict(kind="coolant", name="coolant_case", source=dict(program="OpenFOAM chtMultiRegionSimpleFoam", by="bsep_sim.cfd.coolant_case"),
               design=meta["design"], settled=r["not_checked"] is None, values=values, note=". ".join(["UNVALIDATED", *([r["not_checked"]] if r["not_checked"] else []), *r["unchecked"]]))
    return doc, {"T_hot.csv": "x,T_hot\n" + "".join(f"{x:.9g},{t:.9g}\n" for x, t in zip(r["x"], r["T_hot"]))}
