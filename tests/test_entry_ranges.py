# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Every number the app takes has a lowest and a highest value, checked at the field (issue #38). tests/ui types values outside each of them."""
import re
from pathlib import Path

import pytest
import yaml

from bsep_sim.server import schema

ROOT = Path(__file__).resolve().parents[1]
FIELDS = {f["path"]: f for f in schema.field_list() if f["kind"] in ("number", "integer")}
JS = "\n".join(p.read_text(encoding="utf-8") for p in sorted((ROOT / "bsep_sim/web/cae/js").glob("*.js")))


def test_every_input_row_has_a_range():
    names = set(re.findall(r"(?:\bpath|\brp): '([\w.]+)'", JS)) | set(re.findall(r"\bR\('\w+', .*?, '((?:injector|orifice_injector|feed)\.\w+)'", JS))
    names |= {f"cooling.0.{a}.{b}" for a in ("width", "height", "wall") for b in ("chamber", "throat", "exit")} | {"gas_side.roughness." + b for b in ("ks", "k_rms", "ra")}
    where = dict(E="injector.element.", L="injector.layout.", F="injector.high_frequency.")      # built by st_inj.js
    names |= {where[f] + p for f, p in re.findall(r"\b([ELF])\('\w+', [^,]+(?:\([^()]*\)[^,]*)?, '([\w.]+)'", JS)}
    assert "injector.element.pintle_wall" in names and "injector.high_frequency.cavity.depth" in names
    paths = {re.sub(r"\.0\.", "[].", n) for n in names}
    numbers = paths & set(FIELDS)
    assert len(numbers) > 55
    assert sorted(p for p in numbers if FIELDS[p]["range"] is None) == []


def test_ranges_stay_inside_the_schema_limits():
    for p, f in FIELDS.items():
        if f["range"]:
            lo, hi = f["range"]
            assert lo < hi and lo >= max([f["limits"].get(k, -1e300) for k in ("gt", "ge")]) and hi <= min([f["limits"].get(k, 1e300) for k in ("lt", "le")]), p
            assert f["default"] is None or lo <= f["default"] <= hi, p


def _numbers(node, path=""):
    if isinstance(node, dict):
        for k, v in node.items():
            yield from _numbers(v, f"{path}.{k}" if path else k)
    elif isinstance(node, list):
        for v in node:
            yield from _numbers(v, path + "[]")
    elif isinstance(node, (int, float)) and not isinstance(node, bool):
        yield path, node


@pytest.mark.parametrize("f", sorted((ROOT / "configs").glob("*.yaml")), ids=lambda f: f.stem)
def test_every_shipped_design_is_inside(f):
    for p, v in _numbers(yaml.safe_load(f.read_text(encoding="utf-8"))):
        r = FIELDS.get(p, {}).get("range")
        assert r is None or r[0] <= v <= r[1], (p, v, r)


def test_the_core_quantities_of_the_app_use_the_same_ranges():
    src = re.search(r"FIX\.RANGE = \{(.*?)\};", JS)[1]
    app = {k: (float(a), float(b)) for k, a, b in re.findall(r"(\w+): \[([\d.e-]+), ([\d.e-]+)", src)}
    for k, leaf in dict(thrust="thrust", pc="pc", of="of", eps="eps").items():
        assert app[k] == pytest.approx(schema.RANGE[leaf])
    assert app["d_t"] == pytest.approx([2 * v for v in schema.RANGE["r_t"]])
    assert {"mdot", "pe"} <= set(app)
