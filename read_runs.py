import json, sys
from pathlib import Path
import numpy as np
from bsep_sim.cfd import cases, plume_case as pc
run, name, folder, out = sys.argv[1:5]
f = Path(folder); job = json.loads((f / "job.json").read_text())
if "-" in name:
    e, n = name.rsplit("-", 1); c = cases.build_engine(next(Path("configs").rglob(e + ".yaml")), "nozzle_plume", int(n)); keep = f"{e}_{n}"
else:
    c = cases.build(name); keep = name
old = cases.read(folder)
assert abs(c.meta["d_exit"] / job["meta"]["d_exit"] - 1) < 1e-9 and c.meta["cells_across"] == job["meta"]["cells_across"] and c.cells == job["cells"], (c.cells, job["cells"])
job["meta"]["r_last"] = c.meta["r_last"]; job["name"] = keep
(f / "job.json").write_text(json.dumps(job))
r = cases.read(folder)
m = job["meta"]
q = pc.exit_integrals(folder, m["gas"], m["d_exit"] / 2, m["cells_across"] // 2, m["r_last"])
rows = np.vstack([np.loadtxt(p, comments="#", ndmin=2) for p in sorted((f / "postProcessing/inlet").rglob("*.dat"))])
late = rows[rows[:, 0] > 0.5 * job["end"]]
extra = dict(old_mdot=old["mdot"], old_thrust_vac=old["thrust_vac"], r_last=m["r_last"], inlet_mdot=float(-late[:, 1].mean() * 2 * np.pi / pc.WEDGE), inlet_n=len(late), inlet_halves=float(late[len(late)//2:, 1].mean() / late[:len(late)//2, 1].mean() - 1), mdot_t=q[:, 0].tolist(), thrust_t=q[:, 1].tolist())
g = lambda v: float(f"{v:.6g}") if isinstance(v, float) else [g(x) for x in v] if isinstance(v, list) else {k: g(x) for k, x in v.items()} if isinstance(v, dict) else v
Path(out, f"{run}_{keep}.json").write_text(json.dumps(g(dict(actions_run=int(run), solver="OpenFOAM v2606", **r)), separators=(",", ":")))
Path(out, f"{run}_{keep}_extra.json").write_text(json.dumps(g(extra)))
