# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Freeze the two worked-example engines into as-built engine files (configs/hardware/):
  e5_60bar_65split.hardware.yaml  E5 recommended design (configs/e5_60bar_2kN_65split_90bar.yaml), designed CdA, no as-built data
  ipsa_redwing.hardware.yaml      IPL/IPSA Redwing as published in its CDR (data/validation/r2s26_ipsa_geometry.json): contour,
                                  66 channels, CuCrZr liner. Injector CdA is NOT frozen: the CDR's orifice count and size cannot
                                  pass the flows it was designed for (72 x 1.0 mm LOx would need ~1100 bar), cold-flow results are
                                  not in the drive, so the CdA stays unknown and fires impose the measured jacket outlet pressure.
Run: PYTHONPATH=. ~/.venvs/bsep-sim/bin/python tools/testday_hardware.py
"""
import sys
import warnings
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
warnings.filterwarnings("ignore")
from bsep_sim.engine import io  # noqa: E402
from bsep_sim.engine.config import EngineConfig  # noqa: E402
from bsep_sim.engine.hardware import Stand, freeze  # noqa: E402

OUT = ROOT / "configs" / "hardware"


def e5():
    cfg = io.load(ROOT / "configs/e5_60bar_2kN_65split_90bar.yaml")
    hw = freeze(cfg, name="E5 65 deg split, as designed", notes="Designed CdA (no cold flow yet). Put the measured CdA and jacket dP "
                "in the as_built block after the cold-flow test (docs/e5/cold-flow-plan.md).")
    hw.save(OUT / "e5_60bar_65split.hardware.yaml")
    return hw


def ipsa():
    r_t = 17.85e-3
    d = dict(name="ipsa_redwing",
             operating=dict(pc=50e5, of=1.43, eta_cstar=0.85),
             chamber=dict(r_t=r_t, eps=7.73, contraction=(55e-3 / r_t) ** 2, l_star=1.4, theta_conv_deg=30.0,
                          r_cu_over_rt=0.0, r1_over_rt=1.5, r2_over_rt=0.382, divergent="parabola",
                          theta_n_deg=25.0, theta_e_deg=10.5, l_frac=0.8),
             cooling=[dict(coolant="IPA", n_channels=66, layout="single", direction="counter",
                           width=dict(chamber=2.5e-3, throat=1.0e-3, exit=2.0e-3),
                           height=dict(chamber=3.0e-3, throat=2.0e-3, exit=2.0e-3),
                           wall=dict(chamber=1.0e-3, throat=1.0e-3, exit=1.0e-3), roughness=60e-6,
                           p_in=64e5, T_in=305.0)],
             liner="CuCrZr_LPBF_direct_aged_RT", losses={})
    cfg = EngineConfig.model_validate(d)
    hw = freeze(cfg, name="IPSA / IPL Redwing, CDR as published",
                stand=Stand(name="AEL J1 as run on 2026-07-07", p_fuel_max=100e5 + 101325, p_ox_max=95e5 + 101325,
                            mdot_fuel_max=1.6, mdot_ox_max=7.0, thrust_max=8000.0,
                            source={"p_fuel_max": "IPA tank ran to 97-101 bar(g) on R2S-26 J1",
                                    "p_ox_max": "ICD Issue 8 p4", "mdot_fuel_max": "1.5-1.6 kg/s reached on IPSA 101/102",
                                    "mdot_ox_max": "ICD Issue 8 p4", "thrust_max": "ICD Issue 8 thrust table"}),
                notes="CDR geometry (docs: data/validation/r2s26_ipsa_geometry.json). Chamber-to-cone arc and cylinder "
                      "length are not stated in the CDR (sharp corner assumed, as tools/r2s26_blind_ipsa.py); L* 1.4 m "
                      "(the CDR also states 1.6). Liner conductivity is room-temperature only. Design eta_c* 0.85 is the CDR's.")
    hw.save(OUT / "ipsa_redwing.hardware.yaml")
    return hw


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    for f in (e5, ipsa):
        h = f()
        print(h.name, h.fingerprint(), "r_t mm", round(h.r_t * 1e3, 3), "cda", h.cda_fuel and h.cda_fuel.value)
