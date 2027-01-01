# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""High-frequency combustion instability screen: Crocco's sensitive time lag against the chamber's acoustic modes, with the
nozzle and injector admittance, acoustic cavities and baffle rules (docs/models/stability-high-frequency.md).

Combustion answers a pressure oscillation with a gas source n (1 - e^{-i w tau}) p'/p (NASA SP-194 Eq 4.2.1-4). required()
gives the source that keeps a mode at constant amplitude for combustion concentrated at the injector face, which is the
least stable place (SP-194 Fig 4.2.2e, 4.2.2h). Setting the two equal gives the limit curve n(tau) of each mode. A point
above the curve grows. The combustion's own n and tau come from Reardon's correlations of firings (SP-194 Sect. 6.3.3), or
are given. Lengths are divided by the chamber radius and speeds by the chamber sound speed inside the functions."""
from __future__ import annotations

import cmath
import math

import numpy as np
from pydantic import BaseModel, ConfigDict, Field
from scipy.integrate import solve_ivp
from scipy.interpolate import CubicSpline
from scipy.optimize import brentq

from bsep_sim.stability import acoustics

TRANSVERSE = ("1T", "2T", "3T", "1R")
SPREAD = 0.5                    # range of n and tau about the correlation, stated by SP-194 p. 280
GAMMA_QUARTER_WAVE = (0.3, 0.6)  # resistance coefficient of quarter-wave cavities, NASA SP-8113 p. 94
CAVITY_SOUND_SPEED = 0.5        # cavity over chamber sound speed of the LM ascent engine, SP-8113 Fig 29
IN, PSI = 0.0254, 6894.757
# critical temperature [K] and pressure [Pa]: CoolProp, IPA props/ipa.py, RP-1 as n-dodecane
CRITICAL = dict(LOX=(154.58, 5.043e6), N2O=(309.52, 7.245e6), IPA=(508.3, 4.764e6), ETHANOL=(514.71, 6.268e6),
                METHANE=(190.56, 4.599e6), RP1=(658.1, 1.817e6))
COAXIAL = ("coax_swirl", "shear_coax", "single_swirl")
UNLIKE = ("unlike_doublet", "unlike_triplet", "unlike_pentad")
NOT_IMPINGING = ("like_doublet", "like_triplet", "showerhead")
# dashed curves of SP-194, hole diameter [in]: Fig 6.3.3c tau M^(1/3) beta_p [ms], Fig 6.3.3d n. Read to about 5 %
FIG_633C = ((0.0265, 0.196), (0.0329, 0.130), (0.0416, 0.0902), (0.0544, 0.0692), (0.0787, 0.0634), (0.118, 0.066), (0.20, 0.074))
FIG_633D = ((0.0265, 2.07), (0.0372, 1.29), (0.0503, 0.96), (0.0806, 0.75), (0.113, 0.665), (0.163, 0.62), (0.30, 0.588))


class _M(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Cavity(_M):
    """Acoustic cavities around the injector face. Quarter-wave slots by default, resonators with a neck when given one."""
    area_fraction: float = Field(gt=0, le=0.6, description="open area of all cavities over the injector face area")
    depth: float = Field(ge=1e-3, le=1.0, description="cavity depth, m")
    aperture_area_ratio: float = Field(1.0, gt=0, le=1, description="opening area over cavity cross-section, 1 for a plain slot")
    aperture_length: float = Field(0.0, ge=0, description="length of the neck, m, 0 for a plain slot")
    aperture_diameter: float | None = Field(None, gt=0, description="opening diameter or slot width, m, for the end correction")
    sound_speed: float | None = Field(None, gt=0, description="sound speed of the gas in the cavity, m/s. Without it half the "
                                                              "chamber value, as in the LM ascent engine")


class Baffle(_M):
    """Radial blades on the injector face."""
    blades: int = Field(ge=1, le=12, description="number of radial blades")
    length: float = Field(gt=0, description="blade length from the face, m")
    hub: bool = Field(False, description="a ring joins the blades")


class HighFrequency(_M):
    """Inputs of the high-frequency instability screen."""
    n: float | None = Field(None, gt=0, le=10, description="combustion interaction index. Without it SP-194's correlation")
    tau: float | None = Field(None, gt=0, lt=0.1, description="sensitive time lag, s. Without it SP-194's correlation")
    amplitude: float = Field(0.1, gt=0, le=1, description="pressure amplitude over chamber pressure for the cavity resistance. "
                                                          "SP-8113 asks for 0.1 to 1")
    cavity: Cavity | None = Field(None, description="acoustic cavities")
    baffle: Baffle | None = Field(None, description="injector face baffle")


# --- chamber ---------------------------------------------------------------------------------------------------------------
def _area_over_throat(m, g):
    return (1 / m) * (2 / (g + 1) * (1 + (g - 1) / 2 * m * m)) ** ((g + 1) / (2 * (g - 1)))


def nozzle_admittance(x, r, gamma, w, s):
    """(Y, u_e): admittance (u'/a0) / (p' / (gamma p)) at the start of a converging nozzle for each frequency w, and the mean
    velocity there over a0. x, r run from that start to the throat, in chamber radii. s is the transverse eigenvalue, 0 for a
    longitudinal mode.

    Linear isentropic, irrotational flow with the mode shape stretched to the local radius (SP-194 Sect. 3.6). With the
    potential amplitude f and p'/(gamma p) = -(i w f + u f')/a^2 the continuity equation is a second-order equation in f,
    integrated here for f'/f from the throat, where only one solution is regular."""
    g, w = gamma, np.atleast_1d(np.asarray(w, float))
    area = (r / r[-1]) ** 2
    m = np.array([1.0 if a <= 1 + 1e-10 else brentq(lambda q: _area_over_throat(q, g) - a, 1e-5, 1.0) for a in area])
    u_of, r_of = CubicSpline(x, m / np.sqrt(1 + (g - 1) / 2 * m * m)), CubicSpline(x, r)
    du_of = u_of.derivative()

    def local(q):
        u = float(u_of(q))
        return u, float(du_of(q)), 1 - (g - 1) / 2 * u * u, float(r_of(q))
    u, du, _, rt = local(x[-1])
    u = math.sqrt(2 / (g + 1))
    z0 = -(1j * w * (g - 1) * du / u ** 2 - w * w / u ** 2 + (s / rt) ** 2) / ((g + 1) * du / u + 2j * w / u)

    def slope(q, z):
        u, du, a2, rq = local(q)
        b = -du / u - u * (1j * w + du) / a2 - (g - 1) * u ** 3 * du / a2 ** 2 - 1j * w * u / a2
        c = -1j * w * (g - 1) * u * u * du / a2 ** 2 + w * w / a2 - (s / rq) ** 2
        return -(b * z + c) / (1 - u * u / a2) - z * z
    span = x[-1] - x[0]
    sol = solve_ivp(slope, (x[-1] - 1e-3 * span, x[0]), z0.astype(complex), rtol=1e-7, atol=1e-9)
    if not sol.success:
        raise RuntimeError("nozzle admittance did not integrate: " + sol.message)
    z = sol.y[:, -1]
    u, _, a2, _ = local(x[0])
    return z / (-(1j * w + u * z) / a2), u


def required(w, s, length, mach, y, gamma):
    """Combustion response (gas source over mean source, per p'/p) that holds a mode at constant amplitude at frequency w.

    Uniform flow at `mach` behind a thin flame at the injector face, nozzle admittance y at `length`. The new gas has the mean
    stagnation temperature and no transverse momentum, so the flow behind the flame is two sound waves, a shear wave that
    cancels their transverse velocity at the face, and an entropy wave. No expansion in the Mach number is made."""
    w = np.asarray(w, complex)
    root = np.sqrt(w * w - (1 - mach ** 2) * s * s + 0j)
    k = [(mach * w - q * root) / (1 - mach ** 2) for q in (1, -1)]           # e^{i(w t + k x)}
    u, v, e = ([f(q) for q in k] for f in (lambda q: -q / (w + mach * q), lambda q: 1j / (w + mach * q),
                                           lambda q: np.exp(1j * q * length)))
    a, b = (u[1] - y) * e[1], -(u[0] - y) * e[0]                             # amplitudes that meet the nozzle condition
    u0 = (a * u[0] + b * u[1] - 1j * s * s * mach / w * (a * v[0] + b * v[1])) / (a + b)
    return 1 + u0 * (1 + (gamma - 1) * mach ** 2) / (gamma * mach)


def limit_curve(w, need):
    """(tau, n) that give the combustion response `need` at frequency w, on the first lobe 0 < w tau < 2 pi."""
    return 2 * np.arctan2(need.real, need.imag) / w, np.abs(need) ** 2 / (2 * need.real)


def _lowest(w, tau, n, points=400):
    """(w, tau, n) of the lowest branch on an even grid of tau. A curve can turn back in tau, and the lowest n is the limit."""
    grid = np.linspace(tau.min(), tau.max(), points)
    grid = np.unique(np.append(grid, tau[np.argmin(n)]))
    best, at = np.full(grid.size, np.inf), np.zeros(grid.size)
    for i in range(len(tau) - 1):
        a, b = tau[i], tau[i + 1]
        f = (grid - a) / (b - a) if b != a else np.where(grid == a, 0.0, -1.0)
        q = np.where((f >= 0) & (f <= 1), n[i] + f * (n[i + 1] - n[i]), np.inf)
        at, best = np.where(q < best, w[i] + f * (w[i + 1] - w[i]), at), np.minimum(q, best)
    keep = np.isfinite(best)
    return at[keep], grid[keep], best[keep]


def zones(chamber):
    """[dict(mode, w, tau, n, w0, need0)] limit curves of the longitudinal modes 1L, 2L and the TRANSVERSE modes.
    chamber: dict(gamma, length, x_nozzle, r_nozzle), nondimensional."""
    g, L = chamber["gamma"], chamber["length"]
    full = L + chamber["x_nozzle"][-1] - chamber["x_nozzle"][0]
    out = []
    for names, s, w in [(("1L", "2L"), 0.0, np.linspace(0.45 * math.pi / full, 2.4 * math.pi / L, 260))] + [
            ((m,), acoustics.alpha(*acoustics.MODE_NAMES[m]), None) for m in TRANSVERSE]:
        w = s * np.linspace(0.9, 1.12, 90) if w is None else w
        y, mach = nozzle_admittance(chamber["x_nozzle"], chamber["r_nozzle"], g, w, s)
        need = required(w, s, L, mach, y, g)
        im = need.imag
        up = [i for i in range(len(w) - 1) if im[i] < 0 <= im[i + 1] and need.real[i] > 0]
        down = [-1] + [i for i in range(len(w) - 1) if im[i] >= 0 > im[i + 1]] + [len(w) - 1]
        if s and up:
            up = [min(up, key=lambda i: abs(w[i] - s))]
        for name, i in zip(names, up):
            lo, hi = max(d for d in down if d < i) + 1, min(d for d in down if d > i) + 1
            t = -im[i] / (im[i + 1] - im[i])
            while need.real[lo] <= 0:
                lo += 1
            hi = next((j for j in range(i + 1, hi) if need.real[j] <= 0), hi)
            lo = max([j + 1 for j in range(lo, i) if need.real[j] <= 0] + [lo])
            ws, tau, n = _lowest(w[lo:hi], *limit_curve(w[lo:hi], need[lo:hi]))
            out.append(dict(mode=name, w=ws, tau=tau, n=n, w0=float(w[i] + t * (w[i + 1] - w[i])),
                            need0=float(need.real[i] + t * (need.real[i + 1] - need.real[i])), mach=mach, s=s))
    return out


# --- combustion and injector -------------------------------------------------------------------------------------------------
def controlling(ox, fuel):
    """The less volatile propellant, by critical temperature: 'ox' or 'fuel'."""
    return "ox" if CRITICAL[ox][0] > CRITICAL[fuel][0] else "fuel"


def correlation(kind, mach, pc, p_critical, d_hole=None):
    """dict(n, tau [s], source, flags) of SP-194 Sect. 6.3.3 for propellants that do not ignite on contact, or None for an
    element type without a correlation. d_hole [m] is the hole of the controlling propellant."""
    beta, flags = min(pc / p_critical, 1.0) ** (1 / 3), []
    if not 0.01 <= mach <= 0.44 or not 100 * PSI <= pc <= 2500 * PSI:
        flags.append("n and tau: outside the chamber Mach number 0.01 to 0.44 or pressure 7 to 172 bar of the firings")
    if kind in COAXIAL:
        flags.append("n and tau: the firings had the less volatile propellant in the middle, no swirl, and were mostly LOx/hydrogen")
        return dict(n=0.5, tau=0.076e-3 * 0.9 / (mach ** (1 / 7) * beta), source="NASA SP-194 Eq 6.3.3-1, coaxial", flags=flags)
    if kind not in UNLIKE + NOT_IMPINGING or d_hole is None:
        return None
    d = d_hole / IN
    log = lambda table: math.exp(np.interp(math.log(d), *zip(*[(math.log(a), math.log(b)) for a, b in table])))   # noqa: E731
    if not FIG_633D[0][0] <= d <= FIG_633D[-1][0]:
        flags.append(f"n and tau: hole diameter {d_hole * 1e3:.2f} mm is outside the 0.67 to 7.6 mm of the firings")
    lag = 0.165 * math.sqrt(d) if kind in UNLIKE else log(FIG_633C)
    return dict(n=log(FIG_633D), tau=lag * 1e-3 / (mach ** (1 / 3) * beta),
                source="NASA SP-194 " + ("Eq 6.3.3-3, unlike impinging" if kind in UNLIKE else "Fig 6.3.3c, not impinging") + ", n from Fig 6.3.3d",
                flags=flags)


def injection_response(omega, dp_over_pc, rho=0.0, velocity=0.0, length=0.0):
    """Size of the flow oscillation of an injection passage over its mean flow, per p'/p in the chamber, with a steady
    manifold pressure: 1 / |2 dp/pc + i w rho v l / pc|. The second term is the inertia of the liquid in the passage, with
    rho v l already divided by pc by the caller."""
    return 1 / math.hypot(2 * dp_over_pc, omega * rho * velocity * length)


# --- damping devices ---------------------------------------------------------------------------------------------------------
def cavity_impedance(w, cav, c_c, resistance):
    """Impedance of a cavity opening over the chamber's rho c, at (complex) frequency w. SP-8113 Eqs A-4, A-6 and A-8 with the
    end correction of SP-194 Eq 8.3.2-1. Lengths in chamber radii, c_c over the chamber sound speed, density 1 / c_c^2."""
    a = cav["area_ratio"]
    neck = cav["neck"] + 0.85 * cav["diameter"] * (1 - 0.7 * math.sqrt(a))
    return resistance / c_c ** 2 + 1j * w * neck / c_c ** 2 - 1j * a / c_c / cmath.tan(w * cav["depth"] / c_c)


def cavity_damping(w0, s, m, length, cav, c_c, drive):
    """Decay rate (over a0 / R) that the cavities give a mode of frequency w0: the least damped solution of
    w^2 - w0^2 = i w a / (Z N L), an energy balance with one mode shape. N is the mean of the squared mode shape over its square at the
    cavity: 1 - m^2/s^2 for a transverse mode and 1/2 for a longitudinal one. drive = Gamma p' / (gamma p)."""
    norm = (1 - m * m / (s * s) if s else 0.5) * length
    found = []
    for start in (0.7, 0.85, 1.0, 1.15, 1.3):
        w = complex(start * w0, 0.02 * w0)
        for _ in range(300):
            x = abs(cavity_impedance(w, cav, c_c, 0.0)) * c_c ** 2                                  # opening velocity from drive
            v = math.sqrt((math.sqrt(x ** 4 + 4 * (drive * c_c ** 2) ** 2) - x * x) / 2)

            def balance(q):
                return q * q - w0 * w0 - 1j * q * cav["area_fraction"] / (norm * cavity_impedance(q, cav, c_c, v))
            h = 1e-6 * w0
            step = balance(w) / ((balance(w + h) - balance(w - h)) / (2 * h))
            w -= 0.5 * step * min(1.0, 0.2 * w0 / abs(step))
            if abs(step) < 1e-8 * w0:
                if 0.3 * w0 < w.real < 2 * w0:
                    found.append(w)
                break
    return min(found, key=lambda q: q.imag) if found else None


def baffle_checks(blades, length, diameter, frequencies, c, hub=False):
    """Rules for radial face baffles, SP-194 Sect. 8.2 and SP-8113 Sect. 2.1. There is no theory to give their damping."""
    chord = diameter * math.sin(math.pi / blades) if blades > 1 else diameter
    widest = max(chord, diameter / 2)

    def row(name, value, limit, ok, source):
        return dict(check=name, value=value, limit=limit, ok=bool(ok), source=source)
    rows = [row("blade length over chamber diameter", length / diameter, "0.2 to 0.3", 0.2 <= length / diameter <= 0.3, "SP-194 p. 397"),
            row("widest compartment over blade length", widest / length, "at most 5", widest <= 5 * length, "SP-8113 p. 17")]
    if blades > 2:
        rows.append(row("chamber diameter in inches over (blades - 2)", diameter / IN / (blades - 2), "at most 5",
                        diameter / IN / (blades - 2) <= 5, "SP-8113 p. 12"))
    for mode in ("1T", "2T", "3T"):
        order = int(mode[0])
        rows.append(row(f"{mode}: mode order over blade count is not a whole number", order / blades, "not whole", order % blades,
                        "SP-194 p. 397"))
    if "1R" in frequencies:
        rows.append(row("1R: a ring at the velocity antinode", 1.0 if hub else 0.0, "needed", hub, "SP-194 p. 397"))
    return dict(blades=blades, length_mm=length * 1e3, compartment_mm=widest * 1e3, compartment_mode_hz=c / (2 * widest), checks=rows)


# --- the screen ---------------------------------------------------------------------------------------------------------------
def _chamber(res):
    """Nondimensional chamber of an analysed engine, its radius, cylinder length and sound speed."""
    x, r = np.asarray(res.contour.x), np.asarray(res.contour.r)
    keep = x <= 0
    x, r = x[keep], r[keep]
    radius = float(r[0])
    start = int(np.nonzero(r >= radius * (1 - 1e-6))[0][-1])
    xn, rn = np.append(x[start:], 0.0), np.append(r[start:], res.contour.r_t)
    keep = np.append(np.diff(xn) > 1e-9 * radius, True)
    xn, rn = xn[keep], rn[keep]
    even = np.linspace(xn[0], 0.0, 300)
    pf = res.perf
    c = acoustics.sound_speed_gamma(pf.gamma_chamber, pf.mw_chamber * 1e-3, pf.tc) * res.config.operating.eta_cstar
    length = float(x[start] - x[0])
    return dict(gamma=float(pf.gamma_chamber), length=length / radius, x_nozzle=even / radius, r_nozzle=np.interp(even, xn, rn) / radius), radius, length, c


def chamber_modes(res):
    """Frequencies of the chamber modes, the same ones as in the high-frequency screen: gas at the sound speed that the c* efficiency leaves, with the
    converging part solved. A chamber with no cylinder has no such solution and takes the closed cylinder to the throat, 1L included."""
    chamber, radius, length, c = _chamber(res)
    total, ideal = float(-res.contour.x_injector), c / res.config.operating.eta_cstar
    if chamber["length"] < 0.05:
        modes, how = acoustics.all_modes(c, 2 * radius, total), "The chamber is taken as a closed cylinder from the injector face to the throat"
    else:
        modes = {z["mode"]: float(z["w0"]) * c / radius / (2 * math.pi) for z in zones(chamber)}
        how = "The converging part of the nozzle is solved with the cylinder"
    return dict(c=c, c_ideal=ideal, D_mm=2e3 * radius, L_mm=total * 1e3, modes=modes,
                note=f"gas at the sound speed of this engine: the ideal {ideal:.0f} m/s times the c* efficiency. {how}. Engines on test rang up to 20 % lower")


def _passages(out):
    """[(key, dp [Pa], rho, velocity, passage length [m])] of the built injector. A swirl nozzle's liquid inertia is left out."""
    fl, rows = out["fluids"], out.get("resized") or out["elements"]
    for key, r in zip(("ox", "fuel"), rows):
        el = out["geometry"]["element"][key]
        dp = r.get("dp_friction_bar", r.get("dp_bar"))
        plain = el.get("shape") == "round" and el.get("hole_length_mm")
        area = r.get("A_total_mm2", 0) * 1e-6
        yield (key, dp * 1e5, fl["rho_" + key], r["mdot"] / (fl["rho_" + key] * area) if plain else 0.0,
               el["hole_length_mm"] * 1e-3 if plain else 0.0)


def screen(res, out, inj):
    """The 'high_frequency' block of a sized injector: limit curves of the modes, the combustion's n and tau, the injector's
    part, and what cavities and baffles do."""
    o, given = res.config.operating, inj.high_frequency or HighFrequency()
    chamber, radius, length, c = _chamber(res)
    if chamber["length"] < 0.05:
        return dict(modes=[], flags=["high-frequency screen: the chamber has no cylindrical part"])
    kind = inj.type
    ctl = controlling(o.oxidizer, o.fuel)
    rows = out.get("resized") or out["elements"]
    hole = rows[0 if ctl == "ox" else 1].get("d_hole_mm")
    zs = zones(chamber)
    mach, unit = zs[0]["mach"], c / radius                                     # rad/s of one unit of w
    flags = ["high-frequency screen: UNVALIDATED for this engine. It is linear, takes all combustion at the injector face and "
             "leaves out droplet drag, combined modes and velocity effects"]
    cor = correlation(kind, mach, o.pc, CRITICAL[o.oxidizer if ctl == "ox" else o.fuel][1], hole and hole * 1e-3)
    n = given.n if given.n is not None else cor and cor["n"]
    tau = given.tau if given.tau is not None else cor and cor["tau"]
    if cor and (given.n is None or given.tau is None):
        flags += cor["flags"]
    known = n is not None and tau is not None
    if not known:
        flags.append("no published n and tau for this element type: give injector.high_frequency.n and tau for a result per mode")
    passages = list(_passages(out))
    of = o.of / (1 - res.config.film.fraction) if res.config.film is not None else o.of        # of the elements, without the film
    share = dict(ox=of / (1 + of), fuel=1 / (1 + of))
    cav = given.cavity
    if cav is not None:
        c_c = cav.sound_speed / c if cav.sound_speed else CAVITY_SOUND_SPEED
        shape = dict(area_fraction=cav.area_fraction, depth=cav.depth / radius, neck=cav.aperture_length / radius,
                     area_ratio=cav.aperture_area_ratio, diameter=(cav.aperture_diameter or 0.0) / radius)
        flags.append("cavity damping: UNVALIDATED for this engine. Its order agreed with the LM ascent engine firings, its size within "
                     "about a factor of 2 of the published prediction")

    def verdict(z, add=0.0):
        """Result of a mode at the n, tau point, and the least n at that tau. add raises the needed response. The curve comes
        back each time the lag grows by one period. Those later zones count as 'may grow'."""
        lift = (z["need0"] + add) / z["need0"]
        t = z["tau"] / unit
        at = float(np.interp(tau, t, z["n"], left=np.inf, right=np.inf)) * lift
        lo, hi = (1 - SPREAD) * tau, (1 + SPREAD) * tau
        period = 2 * math.pi / z["w"] / unit
        near = [q * lift for k in range(int(hi / period.min()) + 1) for a, q in zip(t + k * period, z["n"]) if lo <= a <= hi]
        near = min(near + [at])
        return ("grows" if n > at else "may grow" if (1 + SPREAD) * n > near else "decays"), (None if math.isinf(at) else at)
    modes = []
    for z in zs:
        w = float(z["w0"]) * unit
        i = int(np.argmin(z["n"]))
        even = np.linspace(z["tau"][0], z["tau"][-1], 60)
        m = dict(mode=z["mode"], f_hz=w / (2 * math.pi), n_min=float(z["n"][i]), tau_min_ms=float(z["tau"][i] / unit * 1e3),
                 curve=dict(tau_ms=[float(q) for q in even / unit * 1e3], n=[float(q) for q in np.interp(even, z["tau"], z["n"])]))
        parts = {key: share[key] * injection_response(w, dp / o.pc, rho / o.pc, v, l) for key, dp, rho, v, l in passages}
        m["injector_response"] = dict(parts, total=sum(parts.values()))
        if known:
            m["result"], m["n_limit"] = verdict(z)
            left = z["need0"] - n * (1 - math.cos(w * tau))
            m["injector_response"]["share_to_grow"] = max(left, 0.0) / m["injector_response"]["total"]
        if cav is not None:
            order = 0 if not z["s"] else acoustics.MODE_NAMES[z["mode"]][0]
            sols = [cavity_damping(z["w0"], z["s"], order, chamber["length"], shape, c_c, g_ * given.amplitude / chamber["gamma"])
                    for g_ in GAMMA_QUARTER_WAVE]
            sols = [q for q in sols if q is not None]
            m["cavity"] = dict(tuned_depth_mm=c_c * c / (4 * m["f_hz"]) * 1e3, damping_per_s=None)
            if sols:
                q = min(sols, key=lambda q: q.imag)
                add = (2 if z["s"] else 1) * q.imag * chamber["length"] / (chamber["gamma"] * mach)
                m["cavity"].update(damping_per_s=q.imag * unit, n_min=m["n_min"] * (z["need0"] + add) / z["need0"])
                if known:
                    m["cavity"]["result"] = verdict(z, add)[0]
        modes.append(m)
    growing = [m["mode"] for m in modes if m.get("result") == "grows"]
    if growing:
        flags.append("HIGH FREQUENCY: " + ", ".join(growing) + " would grow with the combustion response of the correlation"
                     if given.n is None and given.tau is None else "HIGH FREQUENCY: " + ", ".join(growing) + " would grow with the given n and tau")
    return dict(chamber=dict(mach=mach, sound_speed=c, gamma=chamber["gamma"], diameter_mm=2e3 * radius, cylinder_mm=length * 1e3),
                combustion=dict(n=n, tau_ms=None if tau is None else tau * 1e3, spread=SPREAD, controlling=ctl,
                                sensitive_hz=None if tau is None else 1 / (2 * tau),
                                source="given" if given.n is not None and given.tau is not None else cor and cor["source"]),
                modes=modes, baffle=None if given.baffle is None else baffle_checks(
                    given.baffle.blades, given.baffle.length, 2 * radius, {m["mode"] for m in modes}, c, given.baffle.hub), flags=flags)


def print_cli(d):
    print("\nhigh-frequency screen (sensitive time lag, UNVALIDATED for this engine)")
    if not d["modes"]:
        return print("  " + d["flags"][0])
    q = d["combustion"]
    if q["n"] is not None and q["tau_ms"] is not None:
        print(f"  combustion: n {q['n']:.2f}, tau {q['tau_ms']:.3f} ms, most sensitive at {q['sensitive_hz']:.0f} Hz ({q['source']})")
    for m in d["modes"]:
        cav = m.get("cavity")
        damped = "" if not cav or cav["damping_per_s"] is None else (
            f", with cavities {cav.get('result', '')} (damping {cav['damping_per_s']:.0f} 1/s, tuned depth {cav['tuned_depth_mm']:.1f} mm)")
        print(f"  {m['mode']}: {m['f_hz']:.0f} Hz, least n {m['n_min']:.2f} at tau {m['tau_min_ms']:.3f} ms"
              + (f", {m['result']}" if "result" in m else "") + damped)
    if d["baffle"]:
        for r in d["baffle"]["checks"]:
            print(f"  baffle, {r['check']}: {r['value']:.2f} ({r['limit']}) {'ok' if r['ok'] else 'FAILS'}")
