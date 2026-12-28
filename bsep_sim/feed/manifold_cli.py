# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""`bsep manifold`: shape of the ring manifold of the cooling jacket (docs/models/manifold-shape.md)."""
from __future__ import annotations

from pathlib import Path

from bsep_sim.textio import dump_json


def add_cli(sub):
    p = sub.add_parser("manifold", help="jacket ring manifold: the smallest tapered or constant ring that keeps the channel flows even")
    p.add_argument("config")
    p.add_argument("--ring", choices=("inlet", "outlet"), default=None)
    p.add_argument("--target", type=float, default=None, metavar="PCT", help="largest (max - min) / mean of the channel flows, %% (default 2)")
    p.add_argument("--side-max", type=float, default=None, metavar="MM", help="largest side of the square section (default 15)")
    p.add_argument("--side-min", type=float, default=None, metavar="MM", help="smallest side (default 1.5)")
    p.add_argument("--ports-max", type=int, default=None, help="size rings with 1 port up to this many (default 2)")
    p.add_argument("--shape", type=float, nargs=3, default=None, metavar=("PORT_MM", "END_MM", "PORTS"), help="check this ring and do no search")
    p.add_argument("-o", "--out", default=None, help="folder for manifold.json and ring_section.csv (default runs/<name>_manifold)")


def cli_main(a, cfg):
    from bsep_sim.cli import _flags, _table, flag_code
    from bsep_sim.feed.verdict import FAILED
    from bsep_sim.feed import manifold as M
    from bsep_sim.feed.spec import ManifoldShape
    from bsep_sim.report.document import _json_default
    from bsep_sim.server.compute import analyse_cooled
    d = (cfg.manifold_shape or ManifoldShape()).model_dump()
    d.update({k: v for k, v in dict(ring=a.ring, target=a.target and a.target / 100.0, side_max=a.side_max and a.side_max / 1e3, side_min=a.side_min and a.side_min / 1e3,
                                    ports_max=a.ports_max).items() if v is not None})
    if a.shape:
        d.update(side_port=a.shape[0] / 1e3, side_end=a.shape[1] / 1e3, ports=int(a.shape[2]))
    spec = ManifoldShape(**d)
    o = M.design(analyse_cooled(cfg)[0], spec)
    c, s = o["circuit"], o["shape"]
    print(f"{o['ring']} ring for {c['n']} channels, {c['mdot']:.3f} kg/s, channel drop {c['dp'] / 1e5:.2f} bar, on a wall of radius {c['r_wall'] * 1e3:.1f} mm")
    if o["options"]:
        print(f"\nsmallest ring for a {100 * o['target']:g} % spread:")
        _table([dict(ports=r["ports"], port_mm=None if r["side_port"] is None else r["side_port"] * 1e3, end_mm=None if r["side_end"] is None else r["side_end"] * 1e3,
                     volume_mL=None if r["volume"] is None else r["volume"] * 1e6, constant_mm=None if r["constant_side"] is None else r["constant_side"] * 1e3,
                     constant_mL=None if r["constant_volume"] is None else r["constant_volume"] * 1e6) for r in o["options"]])
    out = Path(a.out or f"runs/{cfg.name}_manifold")
    out.mkdir(parents=True, exist_ok=True)
    if s:
        print(f"\nring: {s['ports']} port(s), first at {s['port_angle']:.1f} deg from a channel, side {s['side_port'] * 1e3:.2f} mm at a port and {s['side_end'] * 1e3:.2f} mm midway, "
              f"{s['volume'] * 1e6:.2f} mL, {s['v_port']:.1f} m/s beside a port")
        _table([dict(gamma=x["gamma"], spread_pct=100 * x["spread"], lowest=float(min(x["m"])), highest=float(max(x["m"]))) for x in s["cases"]])
        M.write_csv(out / "ring_section.csv", o)
    if o["checks"]:
        print("\nchecks:")
        _table(o["checks"], ["quantity", "sim", "hand", "ratio", "method"])
    print("\nport pressure of the 1-D model against 3-D CFD:")
    _table([dict(ring=r["ring"], cfd_over_model_pct=100 * r["over"], limit_pct=100 * r["limit"], result=r["status"], reason=r["why"]) for r in o["pressure_3d"]])
    _flags(o["flags"])
    (out / "manifold.json").write_text(dump_json(dict(spec=spec.model_dump(mode="json"), result=o), indent=1, default=_json_default), encoding="utf-8")
    print(f"\nwritten to {out}")
    return flag_code(o["flags"], a.strict, FAILED)
