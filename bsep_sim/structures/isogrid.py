# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""A ribbed outer shell (config `isogrid`): smeared-rib stiffness, buckling, rib and skin stress, mass and a least-mass search. UNVALIDATED: nothing here
is compared with a test.

Model: each rib family is smeared into the skin as a bar of section (width x height) / spacing, off the skin mid-surface (rib torsion and crossings are
left out). For triangles this gives the closed forms of the Isogrid Design Handbook (NASA CR-124075), which tests/test_isogrid.py checks. Buckling under
axial compression is the Donnell equations of a simply supported cylinder over every mode, times the knockdown of NASA SP-8007. Poisson's ratio is 1/3,
the value the handbook's equivalence rests on. Triangles take the handbook's skin pocket and rib crippling constants (sections 4.2.006 and
4.2.008), and tests/test_isogrid.py repeats its worked cylinder (section 4.2.3, example 1)."""
import math

import numpy as np

NU = 1 / 3
ISO_POCKET = 10.2       # CR-124075 eq. 4.2.006: a triangle pocket buckles at a line load 10.2 E t (1 + alpha) (t / h)^2
ISO_CRIPPLING = 0.616   # CR-124075 eq. 4.2.008: the ribs cripple at a line load 0.616 E t (1 + alpha) (b / d)^2
CRIPPLING_K = 0.425     # other patterns: long flat strip, one long edge held (simply) and one free (Timoshenko & Gere, Theory of Elastic Stability, ch. 9)


def families(pattern, aspect=1.0, angle=45.0, twist=0.0):
    """Rib centrelines as linear forms (cw, cv): a rib lies where cw*w + cv*v is a whole number, w in cells around, v in cell widths along the wall."""
    tw, td = math.tan(math.radians(twist)), math.tan(math.radians(angle))
    base = {"iso": [(0.0, 2 / math.sqrt(3)), (1.0, 1 / math.sqrt(3)), (1.0, -1 / math.sqrt(3))],
            "ortho": [(1.0, 0.0), (0.0, 1 / aspect)],
            "diamond": [(1.0, 1 / td), (1.0, -1 / td)],
            "hex": []}[pattern]
    return [(cw, cv - cw * tw) for cw, cv in base]


def stiffness(spec, t, E, width):
    """(A, B, D) about the skin mid-surface, x along the engine and y around. t: skin, m. width: cell width around, m."""
    Q = E / (1 - NU ** 2) * np.array([[1, NU, 0], [NU, 1, 0], [0, 0, (1 - NU) / 2]])
    A, B, D = Q * t, np.zeros((3, 3)), Q * t ** 3 / 12
    d, b = spec["rib_h"], spec["rib_w"]
    z = (t + d) / 2
    for cw, cv in families(spec["pattern"], spec["aspect"], spec["angle"], spec["twist"]):
        phi = math.atan2(-cv, cw)       # from the engine axis
        g = np.array([math.cos(phi) ** 2, math.sin(phi) ** 2, math.sin(phi) * math.cos(phi)])
        ea = E * b * d / (width / math.hypot(cw, cv))
        G = np.outer(g, g)
        A, B, D = A + ea * G, B + ea * z * G, D + ea * (z ** 2 + d ** 2 / 12) * G
    return A, B, D


def neutral_bending(A, B, D):
    return D - B @ np.linalg.solve(A, B)


def buckling(A, B, D, R, L, modes=60):
    """Lowest axial line load, N/m, at which a simply supported cylinder of radius R and length L buckles (Donnell, no knockdown)."""
    a = np.pi * np.arange(1, modes + 1) / L
    b = np.arange(0, modes + 1) / R
    a, b = [x.ravel() for x in np.meshgrid(a, b, indexing="ij")]
    Bm, Bk = np.zeros((a.size, 3, 3)), np.zeros((a.size, 3, 3))
    Bm[:, 0, 0], Bm[:, 1, 1], Bm[:, 1, 2], Bm[:, 2, 0], Bm[:, 2, 1] = -a, b, 1 / R, -b, a
    Bk[:, 0, 2], Bk[:, 1, 2], Bk[:, 2, 2] = a ** 2, b ** 2, 2 * a * b
    T = lambda x: x.transpose(0, 2, 1)
    mix = T(Bm) @ B @ Bk
    K = T(Bm) @ A @ Bm + mix + T(mix) + T(Bk) @ D @ Bk
    uv = np.linalg.solve(K[:, :2, :2], K[:, :2, 2:])
    k = K[:, 2, 2] - (K[:, 2:, :2] @ uv)[:, 0, 0]
    return float((k / a ** 2).min())


def knockdown(R, t_eq):
    """NASA SP-8007 (1968), cylinders in axial compression."""
    return 1 - 0.901 * (1 - math.exp(-math.sqrt(R / t_eq) / 16))


def pocket(spec, t, E, width):
    """Line load on the skin, N/m, that buckles one pocket between ribs, edges taken as simply supported."""
    D = E * t ** 3 / (12 * (1 - NU ** 2))
    p = spec["pattern"]
    if p == "iso":      # the skin's part of the handbook's line load, h the triangle's height
        return ISO_POCKET * E * t ** 3 / (width * math.sqrt(3) / 2) ** 2
    if p == "ortho":    # rectangle, compression along the length
        a, b = width * spec["aspect"], width
        return min(math.pi ** 2 * D / b ** 2 * (m * b / a + a / (m * b)) ** 2 for m in range(1, 8))
    side = width * math.cos(math.radians(spec["angle"]))     # diamonds: taken as a square of the rib spacing (approximate)
    return 4 * math.pi ** 2 * D / side ** 2


def plain_buckling(t, R, E):
    """Line load, N/m, that buckles the shell with no ribs: the classical cylinder with the SP-8007 knockdown."""
    return knockdown(R, t) * E * t ** 2 / (R * math.sqrt(3 * (1 - NU ** 2)))


def mass_per_area(spec, t_add, width, rho):
    """kg/m2 added to the plain shell: the added skin and the ribs (bosses and blends left out: the drawn solid counts them)."""
    ribs = sum(math.hypot(*f) for f in families(spec["pattern"], spec["aspect"], spec["angle"], spec["twist"]))
    return rho * (t_add + spec["rib_w"] * spec["rib_h"] * ribs / width)


def analyse(spec, shell):
    """Checks of one design. shell: R (largest radius under the pattern, m), L (patterned length, m), t0 (closeout, m), E, Sy (Pa), rho, thrust (N).
    Returns loads, margins (allowable over factored load, minus 1) and the numbers behind them."""
    R, L, E, Sy, sf = shell["R"], shell["L"], shell["E"], shell["Sy"], spec["safety"]
    t = shell["t0"] + spec["skin"]
    width = 2 * math.pi * R / spec["cells"]
    A, B, D = stiffness(spec, t, E, width)
    Dn = neutral_bending(A, B, D)
    plain = E * shell["t0"] ** 3 / (12 * (1 - NU ** 2))
    t_eq = math.sqrt(12 * Dn[0, 0] / A[0, 0])
    gamma = knockdown(R, t_eq)
    F = spec["axial_load"] or shell["thrust"]
    Nc = sf * (F / (2 * math.pi * R) + spec["moment"] / (math.pi * R ** 2))     # compression, pressure relief ignored
    p = sf * spec["pressure"]
    skin_worst, rib_worst, rib_comp = 0.0, 0.0, 0.0
    for Nx in (-Nc + p * R / 2, p * R / 2):     # loaded, and pressure alone
        eps = np.linalg.solve(A, [Nx, p * R, 0.0])
        sx, sy, sxy = E / (1 - NU ** 2) * np.array([eps[0] + NU * eps[1], eps[1] + NU * eps[0], (1 - NU) / 2 * eps[2]])
        skin_worst = max(skin_worst, math.sqrt(sx * sx - sx * sy + sy * sy + 3 * sxy * sxy))
        for cw, cv in families(spec["pattern"], spec["aspect"], spec["angle"], spec["twist"]):
            phi = math.atan2(-cv, cw)
            s = E * float(eps @ [math.cos(phi) ** 2, math.sin(phi) ** 2, math.sin(phi) * math.cos(phi)])
            rib_worst, rib_comp = max(rib_worst, abs(s)), max(rib_comp, -s)
    Ncr = gamma * buckling(A, B, D, R, L)
    # skin's share of the line load: its share of the axial strain stiffness
    share = E * t / (1 - NU ** 2) / A[0, 0]
    Npocket = pocket(spec, t, E, width) / share
    crip = CRIPPLING_K * math.pi ** 2 * E / (12 * (1 - NU ** 2)) * (spec["rib_w"] / spec["rib_h"]) ** 2
    if spec["pattern"] == "iso":      # the handbook states this on the whole line load, not on one rib's stress
        rib_comp, crip = Nc / A[0, 0] * E / (1 - NU ** 2), ISO_CRIPPLING * E * (spec["rib_w"] / spec["rib_h"]) ** 2
    ms = lambda allow, got: allow / got - 1 if got > 0 else math.inf
    return dict(width=width, N=Nc, Ncr=Ncr, Npocket=Npocket, gamma=gamma, t_eq=t_eq, stiffness=min(Dn[0, 0], Dn[1, 1]) / plain,
                mass=mass_per_area(spec, spec["skin"], width, shell["rho"]) * 2 * math.pi * R * L,
                skin_stress=skin_worst, rib_stress=rib_worst, crippling=crip,
                margins={"Buckling of the whole shell": ms(Ncr, Nc), "Buckling of a skin pocket": ms(Npocket, Nc),
                         "Crippling of a rib": ms(crip, rib_comp), "Skin yield": ms(Sy, skin_worst), "Rib yield": ms(Sy, rib_worst)})


def print_faults(spec, min_wall):
    """What the printer cannot make, m."""
    out = []
    if spec["rib_w"] < min_wall - 1e-9:
        out.append(f"Ribs thinner than the {min_wall * 1e3:.1f} mm print limit.")
    if spec["rib_h"] > 6 * spec["rib_w"] + 1e-9:
        out.append("Ribs taller than 6 times their thickness.")
    return out


GRID = dict(cells=range(8, 61, 2), rib_w=(0.0008, 0.001, 0.0012, 0.0015, 0.002, 0.0025, 0.003, 0.004, 0.005),
            rib_h=(0.0005, 0.001, 0.0015, 0.002, 0.003, 0.004, 0.005, 0.006, 0.008, 0.01, 0.012), skin=(0.0, 0.0005, 0.001, 0.002, 0.003, 0.004))


def optimise(spec, shell, min_wall):
    """The lightest cells, rib size and added skin of GRID, for the chosen pattern, that passes every check, holds the wanted stiffness and prints.
    Returns (spec, result), or None when nothing in the grid does."""
    tries = []
    for skin in GRID["skin"]:
        for n in GRID["cells"]:
            for w in GRID["rib_w"]:
                for h in GRID["rib_h"]:
                    s = dict(spec, cells=n, rib_w=w, rib_h=h, skin=skin)
                    if not print_faults(s, min_wall):
                        tries.append((mass_per_area(s, skin, 2 * math.pi * shell["R"] / n, shell["rho"]), len(tries), s))
    plain = shell["E"] * shell["t0"] ** 3 / (12 * (1 - NU ** 2))
    for _, _, s in sorted(tries):
        A, B, D = stiffness(s, shell["t0"] + s["skin"], shell["E"], 2 * math.pi * shell["R"] / s["cells"])
        Dn = neutral_bending(A, B, D)
        if min(Dn[0, 0], Dn[1, 1]) < spec["stiffness"] * plain:     # cheap test first
            continue
        r = analyse(s, shell)
        if min(r["margins"].values()) >= 0:
            return s, r
    return None
