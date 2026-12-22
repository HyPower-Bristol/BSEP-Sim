# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Combustion products, finite-area combustor and freeze point (bsep_sim/thermochem/expansion.py, docs/models/thermochem-expansion.md)."""
import math
import re
from pathlib import Path

import pytest
import yaml
from pydantic import ValidationError

from bsep_sim.engine import analysis
from bsep_sim.engine.config import EngineConfig
from bsep_sim.thermochem import cea, expansion as ex

ROOT = Path(__file__).resolve().parents[1]
DFH, PC = "chao_rossini_1965", 40e5


def cfg(chamber=None, **op):
    d = yaml.safe_load((ROOT / "configs/demo_3kN_40bar.yaml").read_text(encoding="utf-8"))
    d.update(structures=None, transient=None, losses=None, cooling=None, injector=None, deposit=None, gas_side=None)
    d["operating"].update(op)
    d["chamber"].update(chamber or {})
    return EngineConfig.model_validate(d)


def analyse(**kw):
    return analysis.analyze(cfg(**kw), run_regen=False)


def cea_obj():
    return cea._obj(DFH, 298.15, 0.101325e6, None, None)[0]


def test_species_data_against_gri_mech():
    """The held GRI-Mech 3.0 file thermo30.dat (NASA-7 polynomials, another fit): enthalpy rise and entropy of the main products, 600 to 3000 K."""
    from bsep_sim.nozzle import kinetics
    R, data = 8314.462618, kinetics._thermo()
    for name in ("CO2", "H2O", "CO", "H2", "OH"):
        d = data[name]
        for T in (600.0, 1500.0, 2000.0, 3000.0):
            h = lambda t: R * t * (lambda a: a[0] + a[1] * t / 2 + a[2] * t ** 2 / 3 + a[3] * t ** 3 / 4 + a[4] * t ** 4 / 5 + a[5] / t)(d["lo"] if t < d["tm"] else d["hi"])          # noqa: B023, E731
            a = d["lo"] if T < d["tm"] else d["hi"]
            s = R * (a[0] * math.log(T) + a[1] * T + a[2] * T ** 2 / 2 + a[3] * T ** 3 / 3 + a[4] * T ** 4 / 4 + a[6])
            _, _, h1, s1 = ex.species(name, T)
            assert h1 - ex.species(name, 298.15)[2] == pytest.approx(h(T) - h(298.15), rel=0.01), (name, T)
            assert s1 == pytest.approx(s + R * math.log(1.01325), rel=3e-3), (name, T)          # 1 atm there, 1 bar here
    with pytest.raises(ValueError, match="below the species data"):
        ex.species("CO", 100.0)


@pytest.mark.parametrize("of", [1.2, 1.8, 2.4])
def test_freeze_point_at_the_throat_is_ceas_own_throat_freeze(of):
    c, ps = cea_obj(), PC * cea.PSIA_PER_PA
    f = ex.frozen_from(PC, of, 1.0, 6.0)
    kw = dict(Pc=ps, MR=of, eps=6.0, frozen=1, frozenAtThroat=1)
    assert f.isp_vac == pytest.approx(float(c.get_IvacCstrTc(**kw)[0]), rel=2e-5)
    assert f.pc_over_pe == pytest.approx(float(c.get_PcOvPe(**kw)), rel=2e-4)
    assert f.T_e == pytest.approx(float(c.get_Temperatures(**kw)[2]) / 1.8, abs=0.5)


def test_freeze_point_runs_from_frozen_to_equilibrium():
    c, ps, of = cea_obj(), PC * cea.PSIA_PER_PA, 1.8
    v = [ex.frozen_from(PC, of, e, 6.0).isp_vac for e in (1.0, 1.2, 2.0, 4.0, 5.99, 6.0, 9.0)]
    eq = float(c.get_IvacCstrTc(Pc=ps, MR=of, eps=6.0)[0])
    assert all(b > a - 0.02 for a, b in zip(v, v[1:]))          # 0.01 s: digits of the state CEA prints at the freeze point
    assert v[-3] == pytest.approx(eq, rel=1e-4) and v[-2] == v[-1] == pytest.approx(eq)
    with pytest.raises(ValueError, match="at least 1"):
        ex.frozen_from(PC, of, 0.9, 6.0)


def test_finite_area_combustor_momentum():
    """Heated flow in a constant area keeps p + rho u^2: checked with CEA's own end state, and large contraction gives the infinite-area chamber."""
    f = ex.finite_area(PC, 1.2, 2.0)
    out = cea_obj().get_full_cea_output(Pc=PC * cea.PSIA_PER_PA, MR=1.2, eps=2.0, short_output=1, output="siunits", fac_CR=2.0)
    a = [float(v) for v in re.search(r"SON VEL,M/SEC\s+(.+)", out).group(1).split()][1]
    p = [float(v) for v in re.search(r"P, BAR\s+(.+)", out).group(1).split()]
    rho = re.search(r"RHO, KG/CU M\s+(.+)", out).group(1).split()
    r1 = float(rho[2]) * 10 ** int(rho[3])
    assert (p[1] * 1e5 + r1 * (f.mach * a) ** 2) / (p[0] * 1e5) == pytest.approx(1.0, abs=5e-4)
    assert f.pinj_over_pend > f.pinj_over_pinf > 1.0
    big = ex.finite_area(PC, 1.2, 50.0)
    assert big.pinj_over_pinf == pytest.approx(1.0, abs=2e-4) and big.mach < 0.02
    with pytest.raises(ValueError):
        ex.finite_area(PC, 1.2, 1.0)


def test_finite_area_performance_is_ceas_own():
    c = cea_obj()
    out = c.get_full_cea_output(Pc=PC * cea.PSIA_PER_PA, MR=1.2, eps=6.0, short_output=1, output="siunits", fac_CR=2.5)
    ivac = float(re.search(r"Ivac, M/SEC\s+(.+)", out).group(1).split()[-1]) / 9.80665
    cs = float(re.search(r"CSTAR, M/SEC\s+(.+)", out).group(1).split()[-1])
    ratio = float(re.search(r"Pinj/Pinf\s*=\s*([\d.]+)", out).group(1))
    p = cea.performance(PC, 1.2, 6.0, DFH, finite_area_cr=2.5)
    assert p.isp_vac == pytest.approx(ivac, rel=1e-4) and p.cstar == pytest.approx(cs * ratio, rel=2e-4)
    assert p.isp_vac * 9.80665 == pytest.approx(p.cstar * p.cf_vac)


def test_products_keep_the_elements():
    r = ex.products(cfg(of=1.8))
    atoms = {"CO": (1, 0, 1), "CO2": (1, 0, 2), "H2": (0, 2, 0), "H2O": (0, 2, 1), "H": (0, 1, 0), "OH": (0, 1, 1), "O2": (0, 0, 2), "O": (0, 0, 1), "HO2": (0, 1, 2), "HCO": (1, 1, 1), "H2O2": (0, 2, 2), "CH4": (1, 4, 0)}
    assert set(r["species"]) <= set(atoms) and [s["name"] for s in r["stations"]] == ["chamber", "throat", "exit"]
    for i in range(3):
        C, Hy, O = (sum(v[i] * atoms[k][j] for k, v in r["species"].items()) for j in range(3))
        assert sum(v[i] for v in r["species"].values()) == pytest.approx(1.0, abs=1e-3)
        assert Hy / C == pytest.approx(8.0 / 3.0, rel=2e-3)                              # C3H8O
        assert O / C == pytest.approx((1.0 + 1.8 * 60.095 / 15.9994) / 3.0, rel=2e-3)
    assert r["species"]["CO2"][2] > r["species"]["CO2"][0] and r["stations"][1]["mach"] == 1.0


def test_engine_options():
    from bsep_sim.validation import handcalc as H
    base, fac, frz = analyse(), analyse(finite_area=True, chamber=dict(contraction=3.0)), analyse(freeze_eps=1.0)
    assert "chamber_mach" not in base.summary and base.perf.pinj_over_pinf == 1.0
    s = fac.summary
    assert 0.19 < s["chamber_mach"] < 0.21 and s["p_nozzle_stagnation"] < 40e5 and s["cstar"] > base.summary["cstar"]
    assert s["r_t_mm"] > base.summary["r_t_mm"] and s["thrust_sl"] == pytest.approx(3000.0)
    assert frz.summary["isp_sl"] < base.summary["isp_sl"] and frz.summary["cstar"] == base.summary["cstar"]
    assert analysis.exit_pressure(frz) < analysis.exit_pressure(base)
    for r, need in ((fac, ("Mach number at the end", "Stagnation-pressure loss")), (frz, ("Vacuum specific impulse with",))):
        rows = H._performance(r)
        assert all(c.status != "does not line up" for c in rows)
        for n in need:
            assert next(c for c in rows if c.quantity.startswith(n)).status == "lines up", n
    assert any("FINITE-AREA" in f for f in fac.flags) and any("FREEZE POINT" in f for f in frz.flags)


def test_option_checks():
    with pytest.raises(ValidationError, match="not both"):
        cfg(frozen=True, freeze_eps=2.0)
    with pytest.raises(ValidationError):
        cfg(freeze_eps=0.5)
    d = cfg(finite_area=True).model_dump()
    d["film"] = dict(fraction=0.1, slot_height=3e-4, u_c=20.0)
    with pytest.raises(ValueError, match="film"):
        analysis.analyze(EngineConfig.model_validate(d), run_regen=False)


def test_cli_and_server_task(capsys, tmp_path):
    from bsep_sim import cli
    from bsep_sim.server import inputs, sim_extra
    out = tmp_path / "x.csv"
    assert cli.main(["gas", str(ROOT / "configs/demo_3kN_40bar.yaml"), "--freeze", "1", "2", "-o", str(out)]) == 0
    txt = capsys.readouterr().out
    assert "mole fractions, equilibrium" in txt and "(throat)" in txt and out.read_text(encoding="utf-8").startswith("species,chamber,throat,exit")

    class Ctx:
        def progress(self, *a):
            pass
    r = sim_extra.gas_products(cfg(), {"freeze_eps": [1.0]}, Ctx())
    assert r["freeze"][0]["isp_vac_s"] > r["freeze"][1]["isp_vac_s"] > r["freeze"][2]["isp_vac_s"] and r["finite_area"]["applied"] is False
    with pytest.raises(inputs.InputError):
        sim_extra.gas_products(cfg(), {"freeze_eps": [0.5]}, Ctx())
