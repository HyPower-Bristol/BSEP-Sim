# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Variable-mass 6-DOF and 3-DOF trajectory driven by engine thrust and mass-flow histories.

Frames: inertial ENU (x east, y north, z up), flat non-rotating Earth with altitude-dependent gravity (US76 g(Z));
body frame with b3 along the vehicle axis toward the nose, origin O at station `x_ref`. Attitude is the unit
quaternion q = (w, x, y, z) rotating body components to inertial components. Launch azimuth is measured clockwise
from north, elevation from the horizontal.

Equations of motion (6-DOF), derived in docs/models/flight.md from a control-volume balance on the vehicle plus
exhaust (the same starting point as the RocketPy EoM document, Ceotto, Alves et al., docs.rocketpy.org
"Equations of Motion v0", Reynolds-transport-theorem section; that document treats a solid-motor temporary mass,
here the removed mass is taken from the user's tank/grain histories). With V the velocity of O in body axes,
omega the body rate, m(t), r_c(t) the CG relative to O, I_O(t) the inertia about O, r_e the exit-plane point,
mdot_out = -dm/dt the exhaust flow and F, M the external force and moment about O (thrust included):

  m (dV/dt + w x V) - m rc x dw/dt = F - m w x (w x rc) - 2 w x (m drc/dt + mdot_out (r_e - rc))
  m rc x dV/dt + I_O dw/dt        = M - [ dI_O/dt w + w x (m rc x V + I_O w) + m V x (w x rc) + mdot_out r_e x (w x r_e)
                                          + exit-ring inertia terms ]

Jet damping, Coriolis and thrust terms appear explicitly. m drc/dt + mdot_out (r_e - rc) is the momentum, relative to the
body, of the propellant on its way from the tanks to the nozzle exit. Without it the turn would depend on the speed over the
ground. Its own rate of change (start-up, shut-down) is left out.

Validity guards (raise `ValidityError`): angle of attack beyond `alpha_max` at a state of the flight (the Barrowman model assumes small
alpha), flow reaching the tail first, altitude outside the US76 range of `atmosphere.py`, fin/body aerodynamics
outside their Mach validity (see aero.py). Roll aerodynamics (fin cant, roll damping) are not modelled: the vehicle
is aerodynamically roll-neutral.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Optional

import numpy as np
from scipy.integrate import solve_ivp

from . import atmosphere as atm
from .aero import GALEJS_K, ValidityError, Vehicle, drag_coefficient, pitch_damping_moment_coeff, static_aero
from .vehicle import MassModel


@dataclass
class Rocket:
    aero: Vehicle
    mass: MassModel
    body_lift: bool = True
    allow_transonic: bool = False
    pitch_damping: bool = True
    cf_model: str = "niskanen"
    # optional table (Mach, CA) or (Mach, CA engine off, CA engine on) used in place of the drag build-up (wind tunnel, CFD, RASAero)
    ca_table: Optional[tuple] = None


@dataclass
class Launch:
    elevation: float = math.pi / 2
    azimuth: float = 0.0
    rail_length: float = 0.0          # travel distance of the vehicle on the rail before it is free (user's effective value)
    site_altitude: float = 0.0        # m above MSL (US76 geometric altitude of the pad)
    initial_speed: float = 0.0        # m/s along the launch axis at t = 0 (only used when rail_length == 0; tests)


@dataclass
class Trajectory:
    t: np.ndarray
    pos: np.ndarray        # position of O, inertial (n,3)
    vel_b: np.ndarray      # velocity of O, body axes (n,3)
    quat: np.ndarray       # (n,4)
    omega: np.ndarray      # (n,3) body rates
    mode: str
    events: dict
    launch: Launch
    rocket: Rocket
    rail: Optional[dict] = None

    def vel_inertial(self) -> np.ndarray:
        return np.array([quat_to_R(q) @ v for q, v in zip(self.quat, self.vel_b)])

    @property
    def apogee(self) -> float:
        return float(np.max(self.pos[:, 2]))


# ------------------------------------------------------------------------------------------------
def quat_to_R(q) -> np.ndarray:
    w, x, y, z = q
    return np.array([
        [1 - 2 * (y * y + z * z), 2 * (x * y - w * z), 2 * (x * z + w * y)],
        [2 * (x * y + w * z), 1 - 2 * (x * x + z * z), 2 * (y * z - w * x)],
        [2 * (x * z - w * y), 2 * (y * z + w * x), 1 - 2 * (x * x + y * y)]])


def R_to_quat(R) -> np.ndarray:
    tr = np.trace(R)
    if tr > 0:
        s = 2 * math.sqrt(tr + 1.0)
        q = [0.25 * s, (R[2, 1] - R[1, 2]) / s, (R[0, 2] - R[2, 0]) / s, (R[1, 0] - R[0, 1]) / s]
    else:
        i = int(np.argmax(np.diag(R)))
        if i == 0:
            s = 2 * math.sqrt(1 + R[0, 0] - R[1, 1] - R[2, 2])
            q = [(R[2, 1] - R[1, 2]) / s, 0.25 * s, (R[0, 1] + R[1, 0]) / s, (R[0, 2] + R[2, 0]) / s]
        elif i == 1:
            s = 2 * math.sqrt(1 + R[1, 1] - R[0, 0] - R[2, 2])
            q = [(R[0, 2] - R[2, 0]) / s, (R[0, 1] + R[1, 0]) / s, 0.25 * s, (R[1, 2] + R[2, 1]) / s]
        else:
            s = 2 * math.sqrt(1 + R[2, 2] - R[0, 0] - R[1, 1])
            q = [(R[1, 0] - R[0, 1]) / s, (R[0, 2] + R[2, 0]) / s, (R[1, 2] + R[2, 1]) / s, 0.25 * s]
    q = np.array(q)
    return q / np.linalg.norm(q)


def launch_attitude(elevation: float, azimuth: float) -> np.ndarray:
    """Body-to-inertial rotation with b3 along the launch axis, b2 horizontal to the right of the heading."""
    b3 = np.array([math.cos(elevation) * math.sin(azimuth), math.cos(elevation) * math.cos(azimuth),
                   math.sin(elevation)])
    b2 = np.array([math.cos(azimuth), -math.sin(azimuth), 0.0])
    b1 = np.cross(b2, b3)
    return np.column_stack([b1, b2, b3])


def _cross(a, b):
    return np.array([a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]])


def _skew(a):
    return np.array([[0.0, -a[2], a[1]], [a[2], 0.0, -a[0]], [-a[1], a[0], 0.0]])


def _qdot(q, w):
    qw, qx, qy, qz = q
    return 0.5 * np.array([-qx * w[0] - qy * w[1] - qz * w[2],
                           qw * w[0] + qy * w[2] - qz * w[1],
                           qw * w[1] - qx * w[2] + qz * w[0],
                           qw * w[2] + qx * w[1] - qy * w[0]])


# below this air-relative speed the angle of attack is ill-defined (apogee turn-over, pad); guard not applied
ALPHA_GUARD_MIN_SPEED = 3.0


class _Sim:
    def __init__(self, rocket: Rocket, launch: Launch, wind, gravity: str, alpha_max: float, aero_forces: bool = True,
                 coast_guard_q: float = 0.0):
        self.aero_forces = aero_forces
        self.rk = rocket
        self.la = launch
        self.wind = wind
        self.gravity = gravity
        self.alpha_max = alpha_max
        self.coast_guard_q = coast_guard_q
        self.mm = rocket.mass
        self.eng = rocket.mass.engine
        self.xref = rocket.mass.x_ref
        eng = self.eng
        self.r_e = np.array([eng.lateral_offset[0], eng.lateral_offset[1], self.xref - eng.nozzle_station])
        self.that = eng.thrust_direction()
        self.re_ring = math.sqrt(eng.exit_area / math.pi) if eng.exit_area > 0 else 0.0
        self.L = rocket.aero.length
        self.aref = rocket.aero.reference_area
        self.d = rocket.aero.reference_diameter
        self._slope = None
        area = [c.planform_area() if rocket.body_lift else 0.0 for c in rocket.aero.components]
        self._body_lift = (GALEJS_K * sum(area) / self.aref,           # of the 3-DOF model: slope with sin^2, station
                           sum(k * c.planform_centroid() for k, c in zip(area, rocket.aero.components)) / sum(area) if sum(area) else 0.0)

    # --- environment
    def env(self, z_agl: float):
        zm = self.la.site_altitude + max(z_agl, 0.0)        # round-off at the pad, and trial steps of the integrator below it
        if not self.aero_forces:                      # vacuum: no atmosphere, ambient pressure 0, any altitude
            g = {"variable": lambda: atm.gravity(zm), "constant": lambda: atm.G0, "none": lambda: 0.0}[self.gravity]()
            return 0.0, 1.0, 0.0, 1.0, g
        a = atm.speed_of_sound(zm)
        rho = atm.density(zm)
        p = atm.pressure(zm)
        mu = atm.dynamic_viscosity(zm)
        g = {"variable": lambda: atm.gravity(zm), "constant": lambda: atm.G0, "none": lambda: 0.0}[self.gravity]()
        return rho, a, p, mu, g

    def _ca(self, mach, re, powered):
        if self.rk.ca_table is not None:
            tab = self.rk.ca_table
            return float(np.interp(mach, tab[0], tab[2] if powered and len(tab) > 2 else tab[1]))
        return drag_coefficient(self.rk.aero, mach, re, powered, self.rk.cf_model).total

    # --- 6 DOF
    def rhs6(self, t, y):
        V = y[3:6]
        q = y[6:10] / np.linalg.norm(y[6:10])
        w = y[10:13]
        R = quat_to_R(q)
        m, dm, zc, dzc, Ia, It, dIa, dIt = self.mm.properties(t)
        mdot_out = -dm
        rc = np.array([0.0, 0.0, zc])
        rcd = np.array([0.0, 0.0, dzc])
        I = np.diag([It, It, Ia])
        Id = np.diag([dIt, dIt, dIa])
        rho, a, p, mu, g = self.env(y[2])
        g_b = R.T @ np.array([0.0, 0.0, -g])
        wind_b = R.T @ self.wind(self.la.site_altitude + y[2])
        u = V + _cross(w, rc) - wind_b
        speed = float(np.linalg.norm(u))
        F = m * g_b
        M = _cross(m * rc, g_b)
        if speed > 1e-3 and self.aero_forces:
            mach = speed / a
            ul = math.hypot(u[0], u[1])
            alpha = math.atan2(ul, u[2])
            q_dyn = 0.5 * rho * speed * speed
            re = rho * speed * self.L / mu
            powered = self.eng.active(t) and self.eng.thrust_at(t) > 0
            ca = self._ca(mach, re, powered)
            fa = np.array([0.0, 0.0, -q_dyn * self.aref * ca])
            if ul > 1e-6 * speed:
                # the model ends at 90 degrees. Beyond it are trial states of the integrator and states the guard lets through (below
                # 3 m/s, or the turn-over at apogee), where the air force is small: `steep` judges the flight itself
                sa = static_aero(self.rk.aero, mach, min(alpha, math.pi / 2), self.rk.body_lift, self.rk.allow_transonic)
                fn = q_dyn * self.aref * sa.cn
                fa[0] = -fn * u[0] / ul
                fa[1] = -fn * u[1] / ul
                r_cp = np.array([0.0, 0.0, self.xref - sa.x_cp])
                M = M + _cross(r_cp, fa)
                if self.rk.pitch_damping:
                    wt = np.array([w[0], w[1], 0.0])
                    wn = float(np.linalg.norm(wt))
                    if wn > 0.0:
                        x_cg = self.xref - zc
                        cd = pitch_damping_moment_coeff(self.rk.aero, x_cg, wn, speed)
                        M = M - q_dyn * self.aref * self.d * cd * wt / wn
            F = F + fa
        T = self.eng.thrust_at(t, p)
        FT = T * self.that
        F = F + FT
        M = M + _cross(self.r_e, FT)
        # jet terms
        rem = self.r_e - rc
        flow = m * rcd + mdot_out * rem      # momentum of the propellant moving through the body
        rhs1 = F - m * _cross(w, V) - m * _cross(w, _cross(w, rc)) - 2 * _cross(w, flow)
        ring = mdot_out * np.array([w[0] * self.re_ring ** 2 / 4, w[1] * self.re_ring ** 2 / 4,
                                    w[2] * self.re_ring ** 2 / 2])
        H = m * _cross(rc, V) + I @ w
        rhs2 = (M - (Id @ w + _cross(w, H)
                     + m * _cross(V, _cross(w, rc)) + mdot_out * _cross(self.r_e, _cross(w, self.r_e))
                     + ring))
        S = _skew(rc)
        A = np.zeros((6, 6))
        A[:3, :3] = m * np.eye(3)
        A[:3, 3:] = -m * S
        A[3:, :3] = m * S
        A[3:, 3:] = I
        sol = np.linalg.solve(A, np.concatenate([rhs1, rhs2]))
        dy = np.empty(13)
        dy[0:3] = R @ V
        dy[3:6] = sol[:3]
        dy[6:10] = _qdot(q, w)
        dy[10:13] = sol[3:]
        return dy

    def steep(self, t, y):
        """(angle of attack, whether the 6-DOF aerodynamic model no longer holds there). For states of the flight, not the
        integrator's trial states: a long step across burnout tries velocities the vehicle never has, tail first among them."""
        R = quat_to_R(y[6:10] / np.linalg.norm(y[6:10]))
        zc = self.mm.properties(t)[2]
        u = y[3:6] + _cross(y[10:13], np.array([0.0, 0.0, zc])) - R.T @ self.wind(self.la.site_altitude + y[2])
        speed = float(np.linalg.norm(u))
        alpha = math.atan2(math.hypot(u[0], u[1]), u[2])
        coasting = t > self.eng.burn_end and 0.5 * self.env(y[2])[0] * speed * speed < self.coast_guard_q
        return alpha, self.aero_forces and speed > ALPHA_GUARD_MIN_SPEED and alpha > self.alpha_max and not coasting

    # --- 3 DOF: point mass with an axis that swings in the air flow. No roll, thrust offset or aerodynamic damping
    def _normal(self, mach):
        """(CNa, x_cp) at small angles, held above Mach 0.6: this model needs them for the slow start, and an angle stays small at speed."""
        if self._slope is None:
            grid, rows = np.linspace(0.0, 0.6, 7), []
            for x in grid:
                try:
                    sa = static_aero(self.rk.aero, float(x))
                    rows.append((sa.cn_alpha, sa.x_cp))
                except ValidityError:           # no normal force at all
                    rows.append((0.0, 0.0))
            self._slope = grid, *np.array(rows, float).T
        return tuple(float(np.interp(mach, self._slope[0], c)) for c in self._slope[1:])

    def rhs3(self, t, y):
        """y = position, velocity, unit axis and its turning rate, all in inertial axes."""
        pos, v, rate = y[0:3], y[3:6], y[9:12]
        axis = y[6:9] / np.linalg.norm(y[6:9])
        m, dm, zc, dzc, _, It, _, dIt = self.mm.properties(t)
        rho, a, p, mu, g = self.env(pos[2])
        u = v - self.wind(self.la.site_altitude + pos[2])
        speed = float(np.linalg.norm(u))
        inertia = It - m * zc * zc                                     # about the centre of gravity
        # the change of inertia and the exhaust, which leaves with the sideways speed of the nozzle, damp the turn
        moment = -(dIt - dm * zc * zc - 2 * m * zc * dzc - dm * ((self.r_e[2] - zc) ** 2 + self.re_ring ** 2 / 4)) * rate
        force = self.eng.thrust_at(t, p) * axis
        if speed > 1e-3 and self.aero_forces:
            flow, mach = u / speed, speed / a
            qa, along, turn = 0.5 * rho * speed * speed * self.aref, float(axis @ flow), _cross(axis, flow)
            cna, xcp = self._normal(mach)
            lift = self._body_lift[0] * float(np.linalg.norm(turn))     # grows with the angle [N13 3.26]
            powered = self.eng.active(t) and self.eng.thrust_at(t) > 0
            force = force - qa * (self._ca(mach, rho * speed * self.L / mu, powered) * along * axis + (cna + lift) * (flow - along * axis))
            x_cg = self.xref - zc
            moment = moment + qa * (cna * (xcp - x_cg) + lift * (self._body_lift[1] - x_cg)) * turn
        acc = force / m + np.array([0.0, 0.0, -g])
        if pos[2] <= 0.0 and v[2] <= 0.0 and acc[2] < 0.0:
            return np.zeros(12)                                        # pad supports the vehicle while T < W
        return np.concatenate([v, acc, _cross(rate, axis), moment / inertia])

    def liftoff_time(self, t_max):
        """First time the thrust exceeds the weight along the launch axis (0 if it does at once), or None. The pad holds until then."""
        p = 0.0 if not self.aero_forces else atm.pressure(self.la.site_altitude)
        g = self.env(0.0)[4] * math.sin(self.la.elevation)
        net = lambda t: self.eng.thrust_at(t, p) - self.mm.properties(t)[0] * g
        grid = np.unique(np.concatenate([self.eng.time, np.linspace(0.0, min(self.eng.burn_end, t_max), 2001)]))
        on = next((i for i, t in enumerate(grid) if net(t) > 0.0), None)
        if on is None or on == 0:
            return None if on is None else 0.0
        a, b = float(grid[on - 1]), float(grid[on])
        for _ in range(60):
            m = 0.5 * (a + b)
            a, b = (a, m) if net(m) > 0.0 else (m, b)
        return b

    # --- rail (1-D along the launch axis, shared by both modes)
    def rhs_rail(self, t, y):
        s, v = y
        m, dm, zc, dzc, Ia, It, dIa, dIt = self.mm.properties(t)
        el = self.la.elevation
        axis = np.array([math.cos(el) * math.sin(self.la.azimuth), math.cos(el) * math.cos(self.la.azimuth),
                         math.sin(el)])
        zm = self.la.site_altitude + s * axis[2]
        rho, a, p, mu, g = self.env(s * axis[2])
        wv = self.wind(zm)
        va = v - float(axis @ wv)
        mach = abs(va) / a
        q_dyn = 0.5 * rho * va * abs(va)           # signed: drag opposes air-relative motion along the axis
        re = rho * max(abs(va), 1e-3) * self.L / mu
        powered = self.eng.active(t) and self.eng.thrust_at(t) > 0
        drag = q_dyn * self.aref * self._ca(mach, re, powered) if (abs(va) > 1e-3 and self.aero_forces) else 0.0
        T = self.eng.thrust_at(t, p)
        acc = (T - drag) / m - g * axis[2]
        if s <= 1e-12 and v <= 1e-12 and acc < 0:
            return [0.0, 0.0]                         # pad supports the vehicle
        return [v, acc]

    _axis0 = np.array([0.0, 0.0, 1.0])


# ------------------------------------------------------------------------------------------------
def _rk4(f, t0, y0, t_end, dt, events=None):
    """Fixed-step RK4. `events` = list of (g(t,y), direction) terminal events; located by linear interpolation of
    the step. Returns t, y arrays and index/time of terminal event (or None)."""
    ts = [t0]
    ys = [y0.copy()]
    t, y = t0, y0.copy()
    hit = None
    while t < t_end - 1e-12:
        h = min(dt, t_end - t)
        k1 = np.asarray(f(t, y))
        k2 = np.asarray(f(t + h / 2, y + h / 2 * k1))
        k3 = np.asarray(f(t + h / 2, y + h / 2 * k2))
        k4 = np.asarray(f(t + h, y + h * k3))
        yn = y + h / 6 * (k1 + 2 * k2 + 2 * k3 + k4)
        if events:
            for k, (g, d) in enumerate(events):
                g0, g1 = g(t, y), g(t + h, yn)
                if (d <= 0 and g0 > 0 >= g1) or (d >= 0 and g0 < 0 <= g1):
                    w = g0 / (g0 - g1)
                    te = t + w * h
                    ye = y + w * (yn - y)
                    ts.append(te)
                    ys.append(ye)
                    return np.array(ts), np.array(ys), (k, te)
        t += h
        y = yn
        ts.append(t)
        ys.append(y.copy())
    return np.array(ts), np.array(ys), hit


def simulate(rocket: Rocket, launch: Launch, wind=atm.CALM, mode: str = "6dof", integrator: str = "dop853",
             dt: float = 0.01, rtol: float = 1e-9, atol: float = 1e-9, t_max: float = 300.0, stop: str = "apogee",
             gravity: str = "variable", alpha_max: float = math.radians(30.0), dt_out: float = 0.02,
             initial_attitude_perturbation: Optional[np.ndarray] = None, aero_forces: bool = True,
             initial_omega: Optional[np.ndarray] = None, resume: Optional[Trajectory] = None, max_step: float = 0.1,
             coast_guard_q: float = 0.0) -> Trajectory:
    """Integrate the flight from ignition (t = 0) to `stop` in {'apogee', 'ground', 'time'}.

    mode '6dof': rigid body with the equations in the module docstring. mode '3dof': point mass with thrust
    along an axis that starts on the rail and swings in the air flow (normal force, body lift, pitch inertia and damping by the
    exhaust, without roll, thrust offset, aerodynamic damping and the sideways force of the moving propellant).
    The rail phase is 1-D in both modes; `launch.rail_length` is the vehicle travel before release; 0 skips it.
    integrator 'dop853' (adaptive, rtol/atol) or 'rk4' (fixed `dt`).
    `coast_guard_q`: after burnout the angle-of-attack guard does not act below this dynamic pressure (Pa). A vehicle turning over at
    apogee passes any angle, with next to no air force on it.
    `resume`: start from the last state of another trajectory of the same mode, on the same clock, with this rocket's mass and
    aerodynamics (stage separation). The rail is skipped, `t_max` stays the absolute end time, and both rockets need the same x_ref.
    """
    q = rocket.mass.props
    if np.min(q.i_trans - q.m * q.z_c ** 2) <= 1e-9 * np.max(q.i_trans):
        raise ValidityError("the vehicle has no pitch inertia about its centre of gravity: give a dry mass its transverse inertia, or more than one mass")
    if mode not in ("6dof", "3dof"):
        raise ValueError(mode)
    if stop not in ("apogee", "ground", "time"):
        raise ValueError(stop)
    if gravity not in ("variable", "constant", "none"):
        raise ValueError(gravity)
    sim = _Sim(rocket, launch, wind, gravity, alpha_max, aero_forces, coast_guard_q)
    el, az = launch.elevation, launch.azimuth
    axis = np.array([math.cos(el) * math.sin(az), math.cos(el) * math.cos(az), math.sin(el)])
    sim._axis0 = axis
    events = {}
    rail_info = None
    R0 = launch_attitude(el, az)
    q0 = R_to_quat(R0)
    if initial_attitude_perturbation is not None:
        # small rotation vector (body axes) applied to the launch attitude before release
        rv = np.asarray(initial_attitude_perturbation, float)
        ang = np.linalg.norm(rv)
        if ang > 0:
            k = rv / ang
            Rp = np.eye(3) * math.cos(ang) + math.sin(ang) * _skew(k) + (1 - math.cos(ang)) * np.outer(k, k)
            q0 = R_to_quat(R0 @ Rp)

    t_now = t_hold = 0.0
    if resume is None and not (launch.rail_length == 0.0 and launch.initial_speed > 0.0) and gravity != "none":
        t_hold = sim.liftoff_time(t_max)
        if t_hold is None and launch.rail_length > 0.0:
            raise ValidityError("vehicle did not reach the end of the rail (the thrust never exceeds the weight)")
        t_now = t_hold = t_hold or 0.0
    s_exit, v_exit = 0.0, launch.initial_speed if launch.rail_length == 0.0 else 0.0
    if resume is not None and (resume.mode != mode or resume.rocket.mass.x_ref != rocket.mass.x_ref):
        raise ValueError("resume needs the same mode and reference point")
    if launch.rail_length > 0.0 and resume is None:
        ev = lambda t, y: y[0] - launch.rail_length
        if integrator == "dop853":
            ev.terminal = True
            ev.direction = 1
            sol = solve_ivp(sim.rhs_rail, (t_hold, t_max), [0.0, 0.0], method="DOP853", events=ev, rtol=rtol, atol=atol,
                            dense_output=True, max_step=0.5 * max_step)
            if sol.t_events[0].size == 0:
                raise ValidityError("vehicle did not reach the end of the rail (thrust-to-weight too low or rail "
                                    "longer than the burn can cover)")
            t_now = float(sol.t_events[0][0])
            s_exit, v_exit = float(sol.y_events[0][0][0]), float(sol.y_events[0][0][1])
            tr = np.append(np.arange(t_hold, t_now, dt_out), t_now)
            yr = sol.sol(tr).T
        else:
            tr, yr, hit = _rk4(sim.rhs_rail, t_hold, np.array([0.0, 0.0]), t_max, dt, [(ev, 1)])
            if hit is None:
                raise ValidityError("vehicle did not reach the end of the rail")
            t_now = hit[1]
            s_exit, v_exit = float(yr[-1][0]), float(yr[-1][1])
        events["rail_exit"] = {"t": t_now, "v": v_exit, "s": s_exit}
        if t_hold > 0.0:
            tr, yr = np.append(0.0, tr), np.vstack([[0.0, 0.0], yr])
            events["liftoff"] = {"t": t_hold}
        rail_info = {"t": tr, "s": yr[:, 0], "v": yr[:, 1]}

    pos0 = s_exit * axis
    if mode == "6dof":
        w0 = np.zeros(3) if initial_omega is None else np.asarray(initial_omega, float)
        y0 = np.concatenate([pos0, [0.0, 0.0, v_exit], q0, w0])
        f = sim.rhs6
    else:
        y0 = np.concatenate([pos0, v_exit * axis, axis, np.zeros(3)])
        f = sim.rhs3
    if resume is not None:
        t_now = float(resume.t[-1])
        R = quat_to_R(resume.quat[-1])
        parts = [resume.pos[-1], resume.vel_b[-1]] + ([resume.quat[-1], resume.omega[-1]] if mode == "6dof" else [R[:, 2], R @ resume.omega[-1]])
        y0, q0 = np.concatenate(parts), resume.quat[-1]
        if stop == "apogee" and _vz(y0, mode) <= 0.0:
            raise ValidityError(f"t={t_now:.2f}s: the vehicle is already past apogee at the start of this phase")

    zidx = 2
    g_apo = lambda t, y: _vz(y, mode)
    g_gnd = lambda t, y: y[zidx]
    evs = []
    if stop == "apogee":
        evs = [(g_apo, -1)]
    elif stop == "ground":
        evs = [(g_gnd, -1)]
    if mode == "6dof":
        def too_steep(t, y):
            return ValidityError(
                f"t={t:.3f}s: angle of attack {math.degrees(sim.steep(t, y)[0]):.1f} deg exceeds alpha_max "
                f"{math.degrees(alpha_max):.1f} deg (Barrowman small-alpha model, reverse flow if > 90)")
        if sim.steep(t_now, y0)[1]:
            raise too_steep(t_now, y0)
        evs.append((lambda t, y: -1.0 if sim.steep(t, y)[1] else 1.0, -1))     # last in the list
    if integrator == "dop853":
        ev_list = []
        for g, d in evs:
            g.terminal = True
            g.direction = d
            ev_list.append(g)
        sol = solve_ivp(f, (t_now, t_max), y0, method="DOP853", events=ev_list or None, rtol=rtol, atol=atol,
                        dense_output=True, max_step=max_step)
        if sol.status == -1:
            raise RuntimeError(sol.message)
        t_end = sol.t[-1]
        if mode == "6dof" and sol.t_events[-1].size:
            raise too_steep(float(sol.t_events[-1][0]), sol.y_events[-1][0])
        tt = np.arange(t_now, t_end, dt_out)
        tt = np.append(tt, t_end)
        yy = sol.sol(tt).T
    else:
        tt, yy, hit = _rk4(f, t_now, y0, t_max, dt, evs)
        if mode == "6dof" and hit is not None and hit[0] == len(evs) - 1:
            raise too_steep(float(tt[-1]), yy[-1])
    if mode == "6dof":
        q = yy[:, 6:10]
        q = q / np.linalg.norm(q, axis=1)[:, None]
        vel_b, quat, omega = yy[:, 3:6], q, yy[:, 10:13]
        pos = yy[:, 0:3]
    else:
        pos = yy[:, 0:3]
        vel_i = yy[:, 3:6]
        ax = yy[:, 6:9] / np.linalg.norm(yy[:, 6:9], axis=1)[:, None]
        turned = [launch_attitude(math.asin(min(1.0, max(-1.0, z))), math.atan2(x, y)) for x, y, z in ax]
        quat = np.array([R_to_quat(R) for R in turned])
        vel_b = vel_i                      # inertial components in 3-DOF mode
        omega = np.array([R.T @ w for R, w in zip(turned, yy[:, 9:12])])
    apo = int(np.argmax(pos[:, 2]))
    events["apogee"] = {"t": float(tt[apo]), "z": float(pos[apo, 2])}
    events["burnout"] = {"t": rocket.mass.engine.burn_end}
    return Trajectory(tt, pos, vel_b, quat, omega, mode, events, launch, rocket, rail_info)


def _vz(y, mode):
    if mode == "6dof":
        R = quat_to_R(y[6:10] / np.linalg.norm(y[6:10]))
        return float((R @ y[3:6])[2])
    return float(y[5])


# ------------------------------------------------------------------------------------------------
def diagnostics(traj: Trajectory, wind=atm.CALM, gravity: str = "variable") -> dict:
    """Mach, dynamic pressure, speed, acceleration-independent quantities along the trajectory (6-DOF or 3-DOF)."""
    rk, la = traj.rocket, traj.launch
    out = {"mach": [], "q": [], "airspeed": [], "alpha": [], "mass": [], "thrust": [], "cg": [], "xcp": []}
    for t, p, vb, qq, w in zip(traj.t, traj.pos, traj.vel_b, traj.quat, traj.omega):
        zm = la.site_altitude + p[2]
        a, rho, pa = atm.speed_of_sound(zm), atm.density(zm), atm.pressure(zm)
        if traj.mode == "6dof":
            R = quat_to_R(qq)
            m, dm, zc, dzc, *_ = rk.mass.properties(t)
            u = vb + np.cross(w, [0, 0, zc]) - R.T @ wind(zm)
            alpha = math.atan2(math.hypot(u[0], u[1]), u[2])
        else:
            m = rk.mass.properties(t)[0]
            u = vb - wind(zm)
            alpha = math.acos(min(1.0, max(-1.0, float(quat_to_R(qq)[:, 2] @ u) / max(float(np.linalg.norm(u)), 1e-9)))) if np.linalg.norm(u) > 1e-3 else 0.0
        sp = float(np.linalg.norm(u))
        out["mach"].append(sp / a)
        out["q"].append(0.5 * rho * sp * sp)
        out["airspeed"].append(sp)
        out["alpha"].append(alpha)
        out["mass"].append(m)
        out["thrust"].append(rk.mass.engine.thrust_at(t, pa))
        zc = rk.mass.properties(t)[2]
        out["cg"].append(rk.mass.x_ref - zc)
    return {k: np.array(v) for k, v in out.items() if v}


def static_margin(rocket: Rocket, t: float, mach: float, alpha: float = 1e-4) -> float:
    """(x_cp - x_cg)/d in reference diameters, positive = stable, at time t and Mach."""
    sa = static_aero(rocket.aero, mach, alpha, rocket.body_lift, rocket.allow_transonic)
    return (sa.x_cp - rocket.mass.cg_station(t)) / rocket.aero.reference_diameter
