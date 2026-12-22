# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Example feed system for the demo engine (configs/demo_3kN_40bar.yaml). Made up: not a team design and no supplier's parts."""

EXAMPLE = dict(
    gas="N2", gas_model="adiabatic", bottle=dict(volume=0.010, p=300e5, T=293.15),
    fuel=dict(tank=dict(volume=6.0e-3, liquid=5.0e-3, p=57.5e5, unusable=0.03, head=0.4), pressurisation="regulated",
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
