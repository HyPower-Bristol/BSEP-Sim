"""A stage that failed is not shown as better because its results are out of date (state.js holdFails)."""
import json
import shutil
import subprocess
from pathlib import Path

import pytest

JS = Path(__file__).parents[1] / "bsep_sim/web/cae/js/state.js"
RUN = """
const S = require(%s), mem = {}, mk = o => { const s = { stages: {}, stale: [], count: 0 }; for (const x of S.STAGES) s.stages[x.id] = Object.assign({ status: 'pass', base: 'pass', why: '', reasons: [] }, o[x.id]); for (const id in s.stages) if (s.stages[id].status === 'stale') s.stale.push(id); return s; };
const out = [], go = (o, has) => { const r = S.holdFails(mk(o), mem, has || {}); out.push([r.stages.structure.status, r.stages.make.status, r.count, r.stages.structure.why]); };
const fail = { structure: { status: 'fail', base: 'fail', why: 'Shakedown 1.72' } };
go(fail, { structure: ['pressure'] });
go({ structure: { status: 'stale' } });
go({ structure: { status: 'running' } });
go({ structure: { status: 'warn', base: 'warn' } });
go({ structure: { status: 'warn', base: 'warn' } }, { structure: ['pressure'] });
go(fail, { structure: ['pressure'] });
go({ structure: { status: 'off' } });
go({ structure: { status: 'stale' } });
console.log(JSON.stringify(out));
"""


@pytest.mark.skipif(not shutil.which("node"), reason="node is not installed")
def test_a_failed_stage_stays_failed_until_it_is_checked_again():
    r = subprocess.run(["node", "-e", RUN % json.dumps(str(JS))], capture_output=True, text=True, encoding="utf-8", timeout=60)
    assert r.returncode == 0, r.stderr
    out = json.loads(r.stdout)
    old = "Shakedown 1.72, before the last change. Not checked since"
    assert out[0] == ["fail", "warn", 0, "Shakedown 1.72"]
    assert out[1] == ["fail", "warn", 1, old]                       # out of date
    assert out[2][:2] == ["running", "warn"]                        # Make gives no pass while the check runs
    assert out[3] == ["fail", "warn", 1, old]                       # only a part of the checks has run
    assert out[4][:3] == ["warn", "pass", 0]                        # every check has run again
    assert out[6][0] == "off" and out[7][0] == "stale"              # a stage that was switched off forgets it
