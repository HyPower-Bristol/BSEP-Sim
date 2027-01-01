# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""The Fortran CEA holds its last answer in memory that the whole process shares. The app draws the 3-D body in one thread while it works the numbers
in another, so without a lock one engine was given the pressure ratio of the other."""
import sys
from concurrent.futures import ThreadPoolExecutor

from bsep_sim.nozzle.performance import cea_pc_over_pe
from bsep_sim.thermochem import cea

CASES = [(4e6, 1.2, 6.0, dict(fuel="IPA", ox="LOX")), (3e6, 2.8, 4.0, dict(fuel="METHANE", ox="LOX")), (3e6, 2.2, 8.0, dict(fuel="RP1", ox="LOX"))]


def test_two_calculations_at_once_keep_their_own_numbers():
    src = sorted(cea.IPA_DFH_LIQ)[0]

    def one(case):
        pc, of, eps, prop = case
        p = cea.performance(pc, of, eps, src, p_amb_pa=101325.0, fuel_T=111.0 if prop["fuel"] == "METHANE" else 298.15, **prop)
        return p.isp_vac, p.cstar, p.tc, cea_pc_over_pe(pc, of, eps, src, prop=prop, fuel_T=111.0 if prop["fuel"] == "METHANE" else 298.15)
    alone = [one(c) for c in CASES]
    was = sys.getswitchinterval()
    sys.setswitchinterval(1e-6)
    try:
        with ThreadPoolExecutor(len(CASES)) as pool:
            got = list(pool.map(one, CASES * 60))
    finally:
        sys.setswitchinterval(was)
    wrong = [(i % len(CASES), g) for i, g in enumerate(got) if g != alone[i % len(CASES)]]
    assert not wrong, f"{len(wrong)} of {len(got)} differ from the same calculation alone, first {wrong[0]} for {alone[wrong[0][0]]}"
