# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Every Fail and Check the app can give has a row to stand beside and a wiki page (issue #17)."""
import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
JS = ROOT / "bsep_sim" / "web" / "cae" / "js"


@pytest.mark.skipif(shutil.which("node") is None, reason="node not installed")
def test_every_reason_has_a_place_and_a_page():
    limit = [dict(name=n, label=n, unit="deg" if n == "roof_min" else "m", value=1e-4 if n != "roof_min" else 30, min=1 if n != "roof_min" else 45, ok=False)
             for n in ("rib_tip_min", "rib_min", "liner_min", "channel_min", "roof_min", "l_star")]
    ms = dict(ligament=dict(MS=-0.1), ring_on_ties=dict(MS=0.1))
    m = dict(
        t1=dict(limits=limit, within_limits=False, circuits=[dict(printability=dict(checks=limit, problems=["channel width 4.0e-3 m exceeds the pitch 3.0e-3 m at x = 0.0 m (x = 0.0 mm)"]))],
                flags=["Throat Cd 0.9946 inviscid, unvalidated: 0.6 <= R < 2"], perf=dict(separated=True, pe_over_psep=0.9), feed=dict(fuel=dict(mdot_ok=False)),
                limit_defs=dict(T_wg_max=dict(max=900), T_wg_melt=dict(max=1500))),
        t2=dict(summary=dict(T_wg_max=1600, fuel_p_margin=-1e5)),
        stress=dict(summary=dict(min_sf_yield=0.5, max_melan_hot=2, max_shakedown_ratio=2, min_life=1, structures_ok=False), conditions=dict(required_sf_yield=1.1, required_cycles=3)),
        stab=dict(unconditionally_stable=False, gain_sum=1.5),
        inj=dict(geometry=dict(checks=[dict(name="web between element bodies", value=0.2, limit=1.0, unit="mm", ok=False)])), injErr="no gas model",
        surv=dict(assessed=True, min_MS_proof=-0.1, min_MS_burst=-0.1, buckling=dict(startup=ms, steady=ms, shutdown=ms), creep=dict(worst=dict(fraction_hotface=2))),
        tf=[dict(overall_asbuilt="no")])
    js = f"""const F = require({json.dumps(str(JS / "fix5.js"))}), P = require({json.dumps(str(JS / "flags.js"))});
    const r = F.reasons({json.dumps(m)}); console.log(JSON.stringify(Object.values(r).flat().map(x => {{ const p = P.place(x.text); return [x.text, p && p.rows, p && p.wk]; }})));"""
    got = json.loads(subprocess.run(["node", "-e", js], capture_output=True, text=True, encoding="utf-8", check=True).stdout)
    # one of each `add(` in FIX.reasons, less the summary line on Combustion, which repeats another stage's reason
    assert len({t for t, _, _ in got}) >= 22
    wiki = (ROOT / "bsep_sim/web/js/wikimap.js").read_text(encoding="utf-8")
    everything = "".join(p.read_text(encoding="utf-8") for p in JS.glob("*.js"))
    assert any(t.startswith("Throat Cd") for t, _, _ in got)
    for text, rows, wk in got:
        assert wk and re.search(rf"'?{re.escape(wk)}'?: \[", wiki), text
        for k in rows:
            assert f"k: '{k}'" in everything or f"dimRow('{k}'" in everything or f"R('{k}'" in everything, (text, k)
