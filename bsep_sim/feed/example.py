# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Example feed system for the demo engine (configs/demo_3kN_40bar.yaml). Made up: not a team design and no supplier's parts.
The valve times bring both propellants to the chamber within 1 ms, so that little collects before it lights (docs/models/feed-transient.md)."""

EXAMPLE = dict(
    start=dict(fuel=dict(open_at=0.0025, open_time=0.5, close_at=0.02, close_time=0.02, volume=1.0e-4),
               ox=dict(open_at=0.0025, open_time=0.5, close_at=0.0, close_time=0.02, volume=0.5e-4), ignition_at=0.0, ignition_delay=0.0006, duration=0.6),
    sequence=dict(hold=2.0, burn=5.0, purge_fuel=dict(p=30e5, cda=2.0e-6, volumes=5.0), purge_ox=dict(p=30e5, cda=2.0e-6, volumes=5.0),
                  chill=dict(p=5e5, vent_cda=2.0e-5, wall=1.65e-3, metal=[dict(name="Main LOx valve", at=2, mass=0.8), dict(name="LOx filter", at=1, mass=0.5)])),
    trapped=[dict(name="LOx run", side="ox", volume=1.2e-4, p=48e5, T_env=300.0, limit=100e5, heat=200.0, relief=70e5),
             dict(name="Fuel run", side="fuel", volume=1.6e-4, p=55e5, T_env=320.0, limit=100e5, heat=20.0)],
    gas="N2", gas_model="adiabatic", bottle=dict(volume=0.010, p=300e5, T=293.15),
    fuel=dict(tank=dict(volume=6.0e-3, liquid=5.0e-3, p=60.8e5, unusable=0.03, head=0.4), pressurisation="regulated",
              regulator=dict(dp_min=10e5, droop=1.0e5),
              line=[dict(kind="fitting", type="entrance", d=15.75e-3), dict(kind="pipe", name="Tank outlet", d=15.75e-3, length=0.4, dz=-0.4),
                    dict(kind="valve", name="Main fuel valve", type="ball", d=12.7e-3), dict(kind="fitting", type="elbow_90", d=15.75e-3, count=2),
                    dict(kind="filter", name="Fuel filter", dp_ref=0.5e5, mdot_ref=0.6, rho_ref=998.0),
                    dict(kind="pipe", name="Run to the engine", d=15.75e-3, length=0.8)]),
    ox=dict(tank=dict(volume=6.0e-3, liquid=4.6e-3, p=57.5e5, unusable=0.03, head=0.4), pressurisation="regulated",
            regulator=dict(dp_min=10e5, droop=1.0e5),
            line=[dict(kind="fitting", type="entrance", d=15.75e-3), dict(kind="pipe", name="Tank outlet", d=15.75e-3, length=0.4, dz=-0.4),
                  dict(kind="valve", name="Main LOx valve", type="ball", d=12.7e-3), dict(kind="fitting", type="elbow_90", d=15.75e-3, count=2),
                  dict(kind="filter", name="LOx filter", dp_ref=0.5e5, mdot_ref=0.72, rho_ref=998.0),
                  dict(kind="pipe", name="Run to the engine", d=15.75e-3, length=0.6),
                  dict(kind="orifice", name="Trim orifice", cda=1.70e-5)]))

# Made-up readings of three fires on the made-up system, for the calibration page and its tests. No fire was measured.
FIRES = [dict(name=f"Made-up fire {n}", fuel=dict(mdot=mf, p_tank=56.5e5, p_engine=pf, err_mdot=0.005, err_p=0.1e5),
              ox=dict(mdot=mo, p_tank=56.5e5, p_engine=po, p_orifice_in=50.0e5, p_orifice_out=pb, err_mdot=0.005, err_p=0.1e5))
         for n, mf, pf, mo, po, pb in ((1, 0.600, 55.216e5, 0.720, 47.067e5, 41.44e5), (2, 0.480, 55.679e5, 0.576, 50.515e5, 44.52e5), (3, 0.372, 56.040e5, 0.4464, 52.925e5, 46.71e5))]
