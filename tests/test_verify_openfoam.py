# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Run, stop and read OpenFOAM cases, against the solver's own log and the exact square-duct answer."""
import json
import re
from pathlib import Path

import pytest

from bsep_sim.cfd import cases
from bsep_sim.cfd import openfoam as of

STORED = Path(__file__).resolve().parents[1] / "data/verification/openfoam_runner"


def test_stored_duct_run_against_the_fourier_series():
    """Darcy f Re of a square duct is 56.908 (Fourier series of the velocity). The stored
    runs of the fine mesh read it within 1 % and the porous block within 0.5 %, the limits of docs/models/openfoam-runner.md."""
    r = json.loads((STORED / "duct_fine.json").read_text(encoding="utf-8"))
    assert r["solver_converged"] and r["f_re"] == pytest.approx(56.908, rel=0.01) and abs(r["porous_error"]) < 0.005


@pytest.mark.parametrize("stop_after", [None, 5])
def test_a_real_run_ends_or_stops_as_its_log_says(tmp_path, stop_after):
    """A real OpenFOAM, skipped without one. The watched quantities are left out: the Ubuntu package 1912 fails on function
    objects. State, iteration and residual must be those of the solver's log."""
    if of.find_install() is None:
        pytest.skip("OpenFOAM is not installed")
    folder = of.write_case(cases.build("duct_coarse"), tmp_path / "duct")
    ctl = folder / "system/controlDict"
    text = ctl.read_text(encoding="utf-8")
    ctl.write_text(text[:text.index("functions")], encoding="utf-8")
    progress = None if stop_after is None else (lambda s: s.get("time", 0) >= stop_after and of.stop(folder))
    job = of.run(folder, progress=progress, poll=0.2)
    log = (folder / "log.simpleFoam").read_text(encoding="utf-8")
    last = int(re.findall(r"^Time = (\d+)", log, re.M)[-1])
    assert job["state"] == ("finished" if stop_after is None else "stopped") and job["time"] == last
    assert job["residuals"]["p"] == pytest.approx(float(re.findall(r"Solving for p, Initial residual = ([\d.eE+-]+)", log)[-1]))
    assert stop_after is None or stop_after <= last < 100          # it ran to 113 iterations when left alone
