# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Files saved from Excel start with a byte order mark. They read the same as the plain files (#238)."""
import json
from pathlib import Path

import numpy as np
import pytest
import yaml

from bsep_sim.data.ambient import read_metars
from bsep_sim.engine import io, profile
from bsep_sim.engine.hardware import read_contour_csv
from bsep_sim.geometry import contour

ROOT = Path(__file__).resolve().parents[1]
MARK = b"\xef\xbb\xbf"


def _pair(tmp_path, name, text):
    """The same text as a plain file and as Excel's "CSV UTF-8" saves it (mark first, CRLF line ends)."""
    a, b = tmp_path / name, tmp_path / f"excel_{name}"
    a.write_bytes(text.encode())
    b.write_bytes(MARK + text.replace("\n", "\r\n").encode())
    return a, b


@pytest.mark.parametrize("head", ["", "x,r\n"], ids=["bare columns", "header"])
def test_contour_csv(tmp_path, head):
    c = contour.build(0.01, 0.025, 0.05, 0.6, 0.01, 0.015, 0.004, 5.0, divergent="cone", alpha=0.26, n=8)
    plain, excel = _pair(tmp_path, "c.csv", head + "".join(f"{x!r},{r!r}\n" for x, r in zip(c.x.tolist(), c.r.tolist())))
    a = read_contour_csv(plain)
    assert len(a) == len(c.x) and np.array_equal(a, read_contour_csv(excel))


def test_transient_table_as_a_file_and_as_text(tmp_path):
    text = "t,pc\n0,0\n0.5,1\n3,1\n3.2,0\n"
    plain, excel = _pair(tmp_path, "t.csv", text)
    assert profile.read_csv(plain) == profile.read_csv(excel) == profile.read_csv("\ufeff" + text)


def test_design_file(tmp_path):
    d = yaml.safe_load((ROOT / "configs/demo_3kN_40bar.yaml").read_text(encoding="utf-8"))
    for name, text in (("d.json", json.dumps(d)), ("d.yaml", yaml.safe_dump(d))):
        plain, excel = _pair(tmp_path, name, text)
        assert io.load(plain) == io.load(excel)


def test_metar_table(tmp_path):
    plain, excel = _pair(tmp_path, "m.csv", "station,valid,metar\nEGXX,2026-07-01 12:00,EGXX 011200Z 24008KT 9999 18/10 Q1016\n")
    assert len(read_metars(plain)) == 1 and read_metars(plain) == read_metars(excel)


def test_ratio_table(tmp_path):
    from bsep_sim.engine.analysis import gas_side_ratio
    from bsep_sim.validation.handcalc import _read_ratio
    plain, excel = _pair(tmp_path, "r.csv", "# label: my table\nx_over_rt,h_ratio\n-1,1.1\n0,0.9\n2,1.0\n")
    a, b = gas_side_ratio(plain), gas_side_ratio(excel)
    assert a[0] == b[0] == "my table" and np.array_equal(a[1:], b[1:])
    assert np.array_equal(_read_ratio(plain), _read_ratio(excel))


def test_other_encodings_name_the_file_and_the_remedy(tmp_path):
    p = tmp_path / "c.csv"
    p.write_bytes("x \u00b5m,r\n0,1\n".encode("cp1252"))
    with pytest.raises(ValueError, match=r"c\.csv: not UTF-8 text .*save it as UTF-8"):
        read_contour_csv(p)
    j = tmp_path / "d.json"
    j.write_bytes('{"name": "\u00b5"}'.encode("cp1252"))
    with pytest.raises(io.ConfigError, match=r"d\.json: not UTF-8 text"):
        io.load(j)
