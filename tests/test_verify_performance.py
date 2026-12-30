# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Performance features against published numbers and exact balances."""
import pytest
from scipy.optimize import minimize_scalar

from bsep_sim.engine import io
from bsep_sim.optimise import propellants as pr
from bsep_sim.thermochem import cea, expansion, userprop

PSI = 6894.757293168
PC, PA = 1000 * PSI, 14.7 * PSI


def _optimum(of, **kw):
    """Best area ratio for expansion from 1000 psia to 14.7 psia, the condition of the published tables."""
    perf = lambda e: cea.performance(PC, of, e, "chao_rossini_1965", p_amb_pa=PA, **kw)  # noqa: E731
    return perf(minimize_scalar(lambda e: -perf(e).isp_amb, bounds=(1.5, 60), method="bounded").x)


def _lh2():
    return dict(fuel=userprop.spec("LH2", [userprop.from_thermo("H2(L)")]), fuel_T=None)


def _peroxide():
    h, w = userprop.from_thermo("H2O2(L)"), userprop.from_thermo("H2O(L)")
    h["w"], w["w"] = 0.95, 0.05
    return dict(ox=userprop.spec("HTP95", [h, w]), fuel="RP1", fuel_T=298.15, ox_T=298.15)


@pytest.mark.parametrize("of,cstar_fts,isp_s,kw", [
    (2.56, 5920, 300, dict(fuel="RP1", fuel_T=298.15)),
    (1.73, 5605, 287, dict(fuel="ETHANOL:w=0.05", fuel_T=293.15)),
    (4.02, 7980, 391, None),
    (7.35, 5405, 273, "peroxide"),
], ids=["lox-rp1", "lox-ethanol-95", "lox-lh2", "htp95-rp1"])
def test_ideal_performance_against_sp125(of, cstar_fts, isp_s, kw):
    """Huzel and Huang, NASA SP-125 (NTRS 19710019929), Tables 1-7 and 1-9: theoretical c* and Isp, 1000 psia to 14.7 psia.
    A different code and older property data than the software's CEA, so 1 %."""
    p = _optimum(of, **(_lh2() if kw is None else _peroxide() if kw == "peroxide" else kw))
    assert p.cstar / 0.3048 == pytest.approx(cstar_fts, rel=0.01)
    assert p.isp_amb == pytest.approx(isp_s, rel=0.01)


def test_pair_table_ethanol_row_against_sp125():
    """The same table's 95 % ethanol row, read through the table that compares pairs (NASA SP-125 Table 1-9)."""
    p = _optimum(1.73, fuel="ETHANOL:w=0.05", fuel_T=293.15)
    row = pr.compare(("LOX/ETHANOL:w=0.05",), pc=PC, eps=p.eps, p_amb=PA, of=1.73, fuel_T=293.15)["rows"][0]
    assert row["isp_amb_s"] == pytest.approx(287, rel=0.01)
    assert row["cstar_m_s"] / 0.3048 == pytest.approx(5605, rel=0.01)


@pytest.mark.parametrize("of", [0.8, 1.2, 2.0])
def test_product_list_keeps_the_atoms_of_the_feed(of):
    """Exact atom balance of IPA (C3H8O) and oxygen: the listed mole fractions must hold C, H and O in the fed ratio, at
    chamber, throat and exit."""
    cfg = io.load("configs/demo_3kN_40bar.yaml")
    cfg = cfg.model_copy(update=dict(operating=cfg.operating.model_copy(update=dict(of=of))))
    out = expansion.products(cfg)["species"]
    fuel = 1.0 / 60.095                                      # mol IPA per g of fuel
    c, h, o = 3 * fuel, 8 * fuel, fuel + 2 * of / 31.998
    atoms = {"CO2": (1, 0, 2), "CO": (1, 0, 1), "H2O": (0, 2, 1), "H2": (0, 2, 0), "H": (0, 1, 0), "OH": (0, 1, 1), "O": (0, 0, 1),
             "O2": (0, 0, 2), "HCO": (1, 1, 1), "COOH": (1, 1, 2), "HCOOH": (1, 2, 2), "HO2": (0, 1, 2), "H2O2": (0, 2, 2),
             "CH4": (1, 4, 0), "CH2O": (1, 2, 1), "CH3": (1, 3, 0), "C2H4": (2, 4, 0), "C2H2,acetylene": (2, 2, 0), "C(gr)": (1, 0, 0)}
    names = {k.lstrip("*"): v for k, v in out.items()}
    for i in range(3):
        C, H, Ox = (sum(x[i] * atoms[k][j] for k, x in names.items()) for j in range(3))
        assert sum(x[i] for x in names.values()) == pytest.approx(1.0, abs=2e-4)
        assert H / C == pytest.approx(h / c, rel=2e-3)
        assert Ox / C == pytest.approx(o / c, rel=2e-3)
