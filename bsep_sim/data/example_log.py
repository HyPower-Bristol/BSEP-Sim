# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""A made-up logger file of a fire of the demo engine, for the app's example and the tests. No measured data."""
from __future__ import annotations

import numpy as np

NAME = "made_up_logger.csv"
# steady values of the made-up fire: absolute pressures Pa, kg/s, N, K
TRUTH = dict(pc=39.0e5, mdot_ox=0.722, mdot_fuel=0.602, thrust=2880.0, p_fuel_delivery=57.5e5, p_ox_delivery=47.6e5, T_jacket_out=402.0, T_jacket_in=293.15)
P_AMB = 1.002e5
CELL_ZERO = 35.0                 # N the load cell reads before the fire
THROAT = 25.21e-3                # m
IGNITION, SHUTDOWN = 3.0, 8.0    # s
MAP = dict(name="Made-up logger", time="Time", time_unit="ms", delimiter=";", header=3, first=5, tare_window=(0.5, 2.5), markers=[dict(t=2.6, name="Start command")],
           channels=dict(pc=dict(column="PT-01 chamber", unit="bar(g)"), mdot_ox=dict(column="FM-LOX flow", unit="kg/s"), mdot_fuel=dict(column="FM-IPA flow", unit="L/min", density=785.0),
                         thrust=dict(column="LC-01 thrust", unit="kN", tare=True), p_fuel_delivery=dict(column="PT-02 IPA delivery", unit="bar(g)"),
                         p_ox_delivery=dict(column="PT-03 LOX delivery", unit="bar(g)"), T_jacket_in=dict(column="TC-01 jacket in", unit="degC"), T_jacket_out=dict(column="TC-02 jacket out", unit="degC")),
           thermocouples={"Wall 1": dict(column="TC-11 wall", unit="degC", x=-0.05), "Wall 2": dict(column="TC-12 wall", unit="degC", x=-0.05)},
           other={"Valve current": dict(column="Valve", unit="A")})


# the wall of the two thermocouples: depth of each and its liner, flux at the full burn, and the coolant side that made the readings
WALL = dict(material="IN718", depths=(0.2e-3, 0.6e-3), thickness=0.8e-3, flux=9.0e6, coolant=(20.0e3, 293.15))


def wall_readings(t, level):
    """Readings of the two thermocouples for a flux that follows the chamber pressure, by forward conduction."""
    from bsep_sim.data import inverse as iv
    k, cp, rho, _ = iv.material(WALL["material"])
    q = WALL["flux"] * np.maximum(level, 0.0) ** 0.8
    far = WALL["coolant"]
    return q, iv.simulate(t, q, WALL["depths"], iv.Wall(k, cp, rho, thickness=WALL["thickness"], far=far), TRUTH["T_jacket_in"])


def series(rate=500.0, end=11.0, noise=1.0, seed=7):
    """(t, {quantity: SI series}): a rise of 0.12 s, a steady burn and a fall, with white noise of 0.3 % of the steady value."""
    t = np.arange(int(end * rate)) / rate
    rng = np.random.default_rng(seed)
    up = np.clip((t - IGNITION) / 0.12, 0, 1)
    level = np.where(t < SHUTDOWN, up * up * (3 - 2 * up), np.exp(-np.clip(t - SHUTDOWN, 0, None) / 0.08))
    lead = np.where(t < SHUTDOWN, np.clip((t - IGNITION + 0.25) / 0.1, 0, 1), level)
    n = lambda v: noise * 0.003 * v * rng.standard_normal(len(t))                 # noqa: E731
    T = TRUTH
    out = dict(pc=P_AMB + (T["pc"] - P_AMB) * level + n(T["pc"]), mdot_ox=T["mdot_ox"] * lead + n(T["mdot_ox"]), mdot_fuel=T["mdot_fuel"] * lead + n(T["mdot_fuel"]), thrust=T["thrust"] * level + n(T["thrust"]),
               p_fuel_delivery=61e5 - (61e5 - T["p_fuel_delivery"]) * lead + n(T["p_fuel_delivery"]), p_ox_delivery=50e5 - (50e5 - T["p_ox_delivery"]) * lead + n(T["p_ox_delivery"]))
    warm = np.where(t < SHUTDOWN, 1 - np.exp(-np.clip(t - IGNITION, 0, None) / 0.15), np.exp(-np.clip(t - SHUTDOWN, 0, None) / 1.5))
    out["T_jacket_in"] = np.full(len(t), T["T_jacket_in"]) + noise * 0.2 * rng.standard_normal(len(t))
    out["T_jacket_out"] = T["T_jacket_in"] + (T["T_jacket_out"] - T["T_jacket_in"]) * warm + noise * 0.3 * rng.standard_normal(len(t))
    _, wall = wall_readings(t, level)
    rng2 = np.random.default_rng(seed + 1)
    for i, k in enumerate(("wall_1", "wall_2")):
        out[k] = wall[:, i] + noise * 0.3 * rng2.standard_normal(len(t))
    return t, out


def text(**k):
    """The file as a logger might write it: a title, a line of units, semicolons, gauge pressures, flow in L/min and thrust in kN."""
    t, s = series(**k)
    valve = np.where((t > 2.6) & (t < 7.95), 1.85, 0.0)
    cols = [t * 1e3, (s["pc"] - P_AMB) / 1e5, s["mdot_ox"], s["mdot_fuel"] / 785.0 * 6e4, (s["thrust"] + CELL_ZERO) / 1e3, (s["p_fuel_delivery"] - P_AMB) / 1e5, (s["p_ox_delivery"] - P_AMB) / 1e5,
            s["T_jacket_in"] - 273.15, s["T_jacket_out"] - 273.15, s["wall_1"] - 273.15, s["wall_2"] - 273.15, valve]
    c = MAP["channels"]
    head = ["Time"] + [c[k]["column"] for k in ("pc", "mdot_ox", "mdot_fuel", "thrust", "p_fuel_delivery", "p_ox_delivery", "T_jacket_in", "T_jacket_out")] + ["TC-11 wall", "TC-12 wall", "Valve"]
    unit = ["ms", "bar(g)", "kg/s", "L/min", "kN", "bar(g)", "bar(g)", "degC", "degC", "degC", "degC", "A"]
    rows = "\n".join(";".join(f"{v:.6g}" for v in r) for r in np.column_stack(cols))
    return "Made-up logger file for the demo engine\nNo measured data\n" + ";".join(head) + "\n" + ";".join(unit) + "\n" + rows + "\n"
