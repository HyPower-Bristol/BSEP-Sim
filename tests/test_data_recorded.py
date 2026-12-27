# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""A recorded fire as the profile of the transient (bsep_sim/data/recorded.py, docs/models/engine-sequence-api.md#recorded-profile). The fire is made up."""
import re
import shutil
import subprocess
from pathlib import Path

import h5py
import numpy as np
import pytest

from bsep_sim.data import daq as D, example_log as X, recorded as R
from bsep_sim.engine import analysis, io

ROOT = Path(__file__).resolve().parents[1]
DEMO = ROOT / "configs/demo_3kN_40bar.yaml"
CH = dict(pc="PT01", fuel="FM02", ox="FM01")


def stand_file(path, noise=0.0, atm=None, gauge=True):
    """The made-up fire in the layout of the stand's files, each channel at its own rate."""
    with h5py.File(path, "w") as h:
        h.attrs["version"], h.attrs["name"] = 2, "made up"
        if atm:
            h.attrs["atmospheric_pressure"] = atm
        for cid, q, rate, unit in (("PT01", "pc", 1000.0, "bar(g)" if gauge else "bar(a)"), ("FM01", "mdot_ox", 500.0, "kg/s"), ("FM02", "mdot_fuel", 250.0, "kg/s")):
            t, s = X.series(rate=rate, noise=noise)
            g = h.create_group(f"channels/{cid}")
            g.attrs["name"], g.attrs["units"], g["time"] = q, unit, t
            g["data"] = (s[q] - (X.P_AMB if gauge else 0)) / 1e5 if q == "pc" else s[q]
        h.create_group("groups")
    return path


@pytest.fixture(scope="module")
def files(tmp_path_factory):
    d = tmp_path_factory.mktemp("rec")
    (d / X.NAME).write_text(X.text(), encoding="utf-8")
    return dict(h5=stand_file(d / "fire.h5"), log=d / X.NAME, dir=d)


@pytest.fixture(scope="module")
def cfg():
    c = io.load(DEMO)
    return c.model_copy(update=dict(losses=None, transient=None))


def test_the_shape_is_the_one_put_in(files):
    d = R.profile(R.stand_file(files["h5"], CH, X.P_AMB))
    c = {k: np.array(v) for k, v in d["columns"].items()}
    T = X.TRUTH
    up = lambda z: z * z * (3 - 2 * z)                                                   # noqa: E731  the made-up rise over 0.12 s
    z = np.linspace(0, 1, 100001)
    base = X.P_AMB / T["pc"]
    ign = X.IGNITION + 0.12 * z[np.argmax(up(z) > 0.10)]                                 # 10 % of the rise from ambient
    assert d["ignition"] == pytest.approx(ign, abs=1.1e-3) and (d["window"][0], d["window"][1]) == pytest.approx((3.1, 8.0), abs=0.35)
    t = c["t"] + d["ignition"]
    want = base + (1 - base) * np.where(t < X.SHUTDOWN, up(np.clip((t - X.IGNITION) / 0.12, 0, 1)), np.exp(-np.clip(t - X.SHUTDOWN, 0, None) / 0.08))
    calm = np.abs(t - X.SHUTDOWN) > 0.01                                                 # the corner at shutdown is rounded over 5 ms
    assert np.abs(c["pc"] - want)[calm].max() < 0.01
    assert np.abs(np.diff(c["t"]) - 0.005).max() < 1e-9 and c["t"][0] == pytest.approx(-1.0, abs=0.005) and d["means"]["fuel"] == pytest.approx(T["mdot_fuel"], rel=1e-3)


def test_against_the_reader_of_stand_files_in_the_transient(files):
    """engine/analysis.py reads the same file by its own route: raw gauge pressure over the mean from 2.0 to 4.5 s after the start."""
    from bsep_sim.engine.config import Transient
    tt, old = analysis._ael_profiles(Transient(profile="ael", ael_file=str(files["h5"]), channels=dict(pc="PT01", fuel_mdot="FM02", ox_mdot="FM01")))
    d = R.profile(R.stand_file(files["h5"], CH, X.P_AMB))
    c = {k: np.array(v) for k, v in d["columns"].items()}
    shift = (tt[np.argmax(old["pc"] > 0.5)] - c["t"][np.argmax(c["pc"] > 0.5)])
    g = np.interp(c["t"] + shift, tt, old["pc"])
    a = X.P_AMB / X.TRUTH["pc"]
    ok = c["t"] < 5.0
    assert np.abs(c["pc"] - (a + (1 - a) * g))[ok].max() < 0.06 and np.abs(c["fuel"] - np.interp(c["t"] + shift, tt, old["fuel"]))[ok].max() < 0.06     # one 5 ms step on a rise of 0.12 s
    calm = (c["t"] > 0.3) & (c["t"] < 4.5)
    assert np.abs(c["pc"] - 1)[calm].max() < 2e-3 and np.abs(c["ox"] - 1)[calm].max() < 2e-3


def test_a_loggers_file_gives_the_same_profile(files):
    a = R.profile(R.stand_file(stand_file(files["dir"] / "noisy.h5", noise=1.0), CH, X.P_AMB))
    b = R.profile(D.load(files["log"], D.ChannelMap(**X.MAP), X.P_AMB))
    f = lambda d, k: np.interp(np.arange(-0.5, 5.5, 0.01), d["columns"]["t"], d["columns"][k])                                   # noqa: E731
    calm = np.arange(-0.5, 5.5, 0.01)
    calm = (calm < -0.3) | ((calm > 0.2) & (calm < 4.8))
    for k in ("pc", "fuel", "ox"):
        assert np.abs(f(a, k) - f(b, k))[calm].max() < 0.02, k


def test_the_transient_on_it(files, cfg):
    """The run on the recorded shape reaches the same steady state as the design's own ramp, and its pressure and flow are those of the record."""
    res = analysis.analyze(cfg)
    from bsep_sim.engine.config import Transient
    d = R.profile(R.stand_file(files["h5"], CH, X.P_AMB))
    k = dict(closeout_thickness=1.5e-3, n_stations=15)
    run, ramp = analysis.transient(res, Transient(profile="table", table=d["columns"], **k)), analysis.transient(res, Transient(burn=5.0, **k))
    assert run.summary["Twg_peak_K"] == pytest.approx(ramp.summary["Twg_peak_K"], rel=0.01)
    i = np.argmin(np.abs(run.inputs["t"] - 3.0))
    assert run.inputs["pc_n"][i] == pytest.approx(1.0, abs=2e-3) and run.inputs["mdot"][i] == pytest.approx(res.circuits[0]["mdot"], rel=2e-3)


def test_what_is_refused(files, tmp_path):
    with pytest.raises(ValueError, match="ambient pressure of the day"):
        R.stand_file(files["h5"], CH)
    assert R.stand_file(stand_file(tmp_path / "a.h5", atm=1.002e5), CH).p_amb is not None                                         # the file's own ambient pressure is used
    with pytest.raises(ValueError, match="has no channel PT99. It has FM01, FM02, PT01"):
        R.stand_file(files["h5"], dict(CH, pc="PT99"))
    with pytest.raises(ValueError, match="name the chamber pressure"):
        R.stand_file(files["h5"], dict(fuel="FM02"))
    rec = R.stand_file(files["h5"], dict(pc="PT01"), X.P_AMB)
    with pytest.raises(ValueError, match="no steady window is looked for without oxidiser flow, fuel flow"):
        R.profile(rec)
    assert set(R.profile(rec, (4.0, 7.0))["columns"]) == {"t", "pc"}                                                              # with a window of the user's own
    cut = D.load(files["log"], D.ChannelMap(**X.MAP), X.P_AMB)
    cut.t, cut.si = cut.t[:3500], {k: v[:3500] for k, v in cut.si.items()}
    assert any("ends before the shutdown" in f for f in R.profile(cut)["flags"])


def test_command_and_task(files, cfg, tmp_path, monkeypatch, capsys):
    from bsep_sim import cli
    from bsep_sim.server import inputs, sim_extra
    m = tmp_path / "map.yaml"
    from bsep_sim.data.daq_cli import write_map
    write_map(m, D.ChannelMap(**X.MAP))
    assert cli.main(["transient", str(DEMO), "--recorded", str(files["log"]), "--map", str(m), "--p-amb", "1.002", "-o", str(tmp_path / "o")]) == 3                 # the coolant boils after the cut-off of that record
    out = capsys.readouterr().out
    assert "the profile is that of made_up_logger.csv" in out and "runs at 39.0 bar" in out
    assert cli.main(["transient", str(DEMO), "--recorded", str(files["log"])]) != 0
    monkeypatch.setattr(inputs, "ROOT", tmp_path)
    monkeypatch.setattr(inputs, "DATA", tmp_path / "data")
    monkeypatch.setenv("BSEP_DATA_PRIVATE", str(tmp_path / "data"))
    (tmp_path / "data/uploads").mkdir(parents=True)
    shutil.copy(files["h5"], tmp_path / "data/uploads/fire.h5")
    r = dict(path="data/uploads/fire.h5", channels=CH, p_amb=X.P_AMB)
    d = sim_extra.TASKS["transient_profile"](cfg, dict(recorded=r), None)
    assert d["profile"] == "recorded" and "run" not in d and len(d["columns"]["t"]) < 1300 and d["recorded"]["means"]["pc"] == pytest.approx(X.TRUTH["pc"], rel=1e-3)
    with pytest.raises(inputs.InputError, match="ambient pressure"):
        sim_extra.TASKS["transient_profile"](cfg, dict(recorded=dict(r, p_amb=None)), None)
    with pytest.raises(inputs.InputError):
        sim_extra.TASKS["transient_profile"](cfg, dict(recorded=dict(path="configs/x.h5")), None)


def test_page_script():
    js = (ROOT / "bsep_sim/web/cae/js/r8_profile.js").read_text(encoding="utf-8")
    assert "recorded: s.rec" in js and "['ael', 'Recorded']" in js and not re.search(r"no file path is ever sent", js)
    if shutil.which("node"):
        subprocess.run(["node", "--check", str(ROOT / "bsep_sim/web/cae/js/r8_profile.js")], check=True)
