# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""The wall layers of the section view, drawn thicker than they are (issue 131)."""
import json
import math
import shutil
import subprocess
from pathlib import Path

import numpy as np
import pytest

JS = Path(__file__).resolve().parents[1] / "bsep_sim" / "web" / "cae" / "js" / "offset.js"
pytestmark = pytest.mark.skipif(shutil.which("node") is None, reason="node not installed")


def edge(x, r, d, ball=0.0):
    js = f"const {{edge}} = require({json.dumps(str(JS))}); console.log(JSON.stringify(edge({json.dumps(list(x))}, {json.dumps(list(r))}, {json.dumps(list(d))}, {ball})));"
    return np.array(json.loads(subprocess.run(["node", "-e", js], capture_output=True, text=True, encoding="utf-8", check=True).stdout))


def test_a_cylinder_and_a_cone_have_their_layer_along_the_normal():
    x = np.linspace(0, 100, 401)
    assert edge(x, 0 * x + 30, 0 * x + 9.6, 8.0) == pytest.approx(39.6, abs=0.01)
    s = math.tan(math.radians(30))
    mid = slice(100, 300)      # the ends of a cone see no wall beyond them
    assert edge(x, 20 + s * x, 0 * x + 5, 8.0)[mid] == pytest.approx((20 + s * x + 5 / math.cos(math.radians(30)))[mid], abs=0.02)


def test_the_throat_has_no_notch_when_the_layer_is_thicker_than_the_arc():
    """Throat arc of 4.8 mm between two cones, a layer of 9.6 mm: the plain offset has a corner, the drawn edge turns gradually."""
    x, R, a = np.linspace(-40, 40, 801), 4.8, math.radians(30)
    r = np.where(abs(x) < R * math.sin(a), 12.6 + R - np.sqrt(np.maximum(R * R - x * x, 0)), 12.6 + R - R / math.cos(a) + abs(x) * math.tan(a))
    turn = lambda y: np.max(np.abs(np.diff(np.degrees(np.arctan(np.gradient(y, x)))))[100:-100])      # noqa: E731
    d = 0 * x + 9.6
    sharp, drawn = edge(x, r, d), edge(x, r, d, 8.0)
    assert turn(sharp) > 15 and turn(drawn) < 3
    assert (drawn >= sharp - 1e-9).all() and drawn[400] - sharp[400] < 2.0      # it only fills the hollow
