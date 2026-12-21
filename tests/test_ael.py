# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
from pathlib import Path

import h5py
import numpy as np
import pytest

from bsep_sim.data.ael import AELFile, AELFormatError, to_si

DRIVE = Path(__file__).resolve().parents[1] / "data" / "r2s_drive"


def make_file(path, version=2, config_text="", channels=None, atm=None):
    channels = channels or {
        "PT730": ("IPA Delivery", "bar(g)", np.array([1.0, 2.0, np.nan, 4.0])),
        "LC190": ("Thrust", "N", np.array([5.0, 5.0, 5.0, 5.0])),
    }
    with h5py.File(path, "w") as h:
        h.attrs["version"] = version
        h.attrs["name"] = "20250101-001"
        h.attrs["template_variables"] = "{'duration': 2.0}"
        h.attrs["template"] = '{"name": "Hot Fire"}'
        if atm is not None:
            h.attrs["atmospheric_pressure"] = atm
        t = np.arange(4, dtype=float) * 0.01
        for cid, (name, units, data) in channels.items():
            g = h.create_group(f"channels/{cid}")
            g.attrs["name"] = name
            g.attrs["units"] = units
            g["time"] = t
            g["data"] = data
        grp = h.create_group("groups/ipa")
        grp["PT730"] = h5py.SoftLink("/channels/PT730")
        h.create_dataset("config/assets.yaml", data=np.array([config_text.encode()], dtype=object),
                         dtype=h5py.string_dtype())
    return path


def test_reads_channel_meta_and_groups(tmp_path):
    with AELFile(make_file(tmp_path / "a.h5")) as f:
        assert f.channel_ids == ["LC190", "PT730"]
        c = f.channel("PT730")
        assert (c.name, c.units, c.groups) == ("IPA Delivery", "bar(g)", ("ipa",))
        assert np.isnan(c.data[2])  # raw values untouched
        m = f.meta
        assert m["template_variables"] == {"duration": 2.0}
        assert m["template"] == {"name": "Hot Fire"}
        assert f.atmospheric_pressure_pa is None


def test_rejects_other_versions(tmp_path):
    with pytest.raises(AELFormatError):
        AELFile(make_file(tmp_path / "v1.h5", version=1))


def test_redacted_config_is_none(tmp_path):
    with AELFile(make_file(tmp_path / "r.h5")) as f:
        assert f.config() == {"assets.yaml": None}
    with AELFile(make_file(tmp_path / "c.h5", config_text="AEL30xx: {}")) as f:
        assert f.config() == {"assets.yaml": "AEL30xx: {}"}


def test_qa_flags(tmp_path):
    with AELFile(make_file(tmp_path / "q.h5")) as f:
        q = f.qa()
    assert q["PT730"] == ["nonfinite:1"]
    assert q["LC190"] == ["constant"]


def test_to_si_requires_ambient_for_gauge():
    with pytest.raises(ValueError):
        to_si([1.0], "bar(g)")
    assert to_si([1.0], "bar(g)", p_atm_pa=101325.0)[0] == pytest.approx(201325.0)
    assert to_si([20.0], "degC")[0] == pytest.approx(293.15)
    assert to_si([2.0], "bar(a)")[0] == pytest.approx(2e5)
    with pytest.raises(ValueError):
        to_si([1.0], "counts")


def _real_files():
    if not DRIVE.exists():
        return []
    out = []
    for p in sorted(DRIVE.rglob("*")):
        if p.is_file() and not p.name.startswith("._"):
            with open(p, "rb") as fh:
                if fh.read(8) == b"\x89HDF\r\n\x1a\n":
                    out.append(p)
    return out


@pytest.mark.skipif(not _real_files(), reason="R2S drive data not present")
def test_all_real_files_open_and_qa():
    bad = []
    for p in _real_files():
        try:
            with AELFile(p) as f:
                q = f.qa()
                assert f.channel_ids
                assert set(q) == set(f.channel_ids)
        except Exception as e:  # collect, then fail with the full list
            bad.append(f"{p.relative_to(DRIVE)}: {e!r}")
    assert not bad, "\n".join(bad)


def test_stand_map_check(tmp_path):
    from bsep_sim.data.stand_maps import check
    stand = {"mdot_ipa": ("M730", "M730 IPA Massflow", "kg/s"), "p_ipa_delivery": ("PT730", "IPA Delivery", "bar(g)")}
    with AELFile(make_file(tmp_path / "s.h5")) as f:
        assert check(f, stand) == {"mdot_ipa": "absent"}


@pytest.mark.skipif(not _real_files(), reason="R2S drive data not present")
def test_real_files_match_stand_maps():
    from bsep_sim.data.stand_maps import STANDS, check
    bad = []
    for p in _real_files():
        with AELFile(p) as f:
            stand = STANDS.get(str(f.meta.get("location", "")).strip())
            if stand is None:
                continue
            oxidiser_specific = {q for q in stand if "lox" in q or "n2o" in q}
            # the six-axis side-load channels (LC191-196) are absent from the R2S-26 Swansea J1 files (20260709-104..106):
            # the stand does not always record them; reduce.py already treats them as optional
            side_load = {q for q in stand if q.startswith(("force_", "moment_"))}
            probs = {q: v for q, v in check(f, stand).items()
                     if not (q in oxidiser_specific | side_load and v == "absent")}
            if probs:
                bad.append(f"{p.relative_to(DRIVE)}: {probs}")
    assert not bad, "\n".join(bad)


def test_whitespace_config_is_redacted(tmp_path):
    with AELFile(make_file(tmp_path / "w.h5", config_text="\n")) as f:
        assert f.config() == {"assets.yaml": None}
