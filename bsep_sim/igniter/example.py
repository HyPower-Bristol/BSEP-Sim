# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Example torch for the demo engine (configs/demo_3kN_40bar.yaml). Made up: not a team design and no supplier's parts."""

EXAMPLE = dict(
    device=dict(kind="torch", fuel="IPA", mdot=0.018, of=1.2, of_core=12.0, coolant_joins="chamber", pc=10e5, eta_cstar=0.6, d_chamber=8.0e-3, volume=2.0e-6,
                p_fuel=20e5, p_ox=30e5, spark_energy=0.05, spark_rate=300.0, ox_open=0.0, fuel_open=0.0, spark_on=0.0, fill_ox=1.0e-6, fill_fuel=0.3e-6, off=0.3),
    delay=0.0006)
