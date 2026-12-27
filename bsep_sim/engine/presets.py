# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Design presets (docs/models/sensitivity-presets.md).

resize_only      new thrust and/or Pc, every shape ratio kept; channel width and height scaled by a stated rule.
reuse_injector   the injector CdA of an existing design held; flows, O/F and Pc solved at a new feed pressure or Pc on
                 that design's hardware, or on a resized one (`into`).

Neither adds physics. resize_only solves the sizing chain with `optimise.problem.Problem` (the quantity states of
server.quantities), reuse_injector is `engine.hardware.freeze` + `engine.offdesign.predict_fire` with the CdA carried over."""
from __future__ import annotations

import json
import math
from dataclasses import dataclass, field
from pathlib import Path

import yaml

from bsep_sim.engine.config import EngineConfig
from bsep_sim.textio import dump_json

RULES = {
    "geometric": "channel width and height x (throat radius new / old): the section grows with the engine, rib and aspect ratio kept",
    "velocity": "channel width and height x sqrt(total flow new / old): coolant velocity kept at the design value, aspect ratio kept",
}
KEPT = ("chamber.contraction", "chamber.l_star", "chamber.eps", "chamber.l_frac", "chamber.theta_*_deg, r*_over_rt, lambda_div (bell shape)",
        "cooling.n_channels, helix_deg, helix_points, split_outside, point positions (all in x / r_t)")
HELD_ABSOLUTE = ("cooling.wall (liner thickness), cooling.ra and roughness, corner_fillet: set by printability and wall temperature. Independent of engine size",
                 "feed block (delivery pressures, line losses, stand flow limits) and injector element count: stand and hardware values")


@dataclass
class Resized:
    config: EngineConfig
    rule: str
    factor: float                  # channel scale factor applied
    d_t_old: float
    d_t_new: float
    thrust_old: float
    thrust_new: float
    pc_old: float
    pc_new: float
    mdot_old: float
    mdot_new: float
    rows: list = field(default_factory=list)       # (field, old, new, rule)

    def save(self, path):
        p = Path(path)
        p.parent.mkdir(parents=True, exist_ok=True)
        d = json.loads(self.config.model_dump_json(exclude_none=True))
        p.write_text(f"# resize-only preset of {self.rule.split(':')[0]}. Shape ratios kept, channels scaled x {self.factor:.5g} (docs/models/sensitivity-presets.md)\n"
                     + yaml.safe_dump(d, sort_keys=False), encoding="utf-8")
        return p


def _scale3(st, f):
    for k in ("chamber", "throat", "exit"):
        st[k] = st[k] * f
    if st.get("points"):
        st["points"] = [[p[0], p[1] * f] for p in st["points"]]


def resize_only(cfg, thrust=None, pc=None, channel_rule="geometric", name=None) -> Resized:
    """cfg: EngineConfig. thrust N and/or pc Pa (None = keep). Returns Resized(config=...)."""
    from bsep_sim.optimise.problem import Problem
    if channel_rule not in RULES:
        raise ValueError(f"channel_rule must be one of {list(RULES)}")
    if thrust is None and pc is None:
        raise ValueError("give a new thrust and/or a new Pc")
    if cfg.film is not None:
        raise ValueError("resize_only is not available with a film block (film changes c* and Isp, edit the fields directly)")
    old = Problem(cfg, {}).solve()["values"]
    q = {}
    if thrust is not None:
        q["thrust"] = thrust
    elif cfg.chamber.thrust is None:
        q["thrust"] = float(old["thrust"])
    if pc is not None:
        q["pc"] = pc
    sol = Problem(cfg, q).solve()
    new, patch = sol["values"], sol["patch"]
    k = new["d_t"] / old["d_t"]
    f = k if channel_rule == "geometric" else math.sqrt(new["mdot"] / old["mdot"])
    d = json.loads(cfg.model_dump_json())
    rows = []

    def put(path, v):
        segs = path.split(".")
        t = d
        for s in segs[:-1]:
            t = t[int(s)] if isinstance(t, list) else t[s]
        old_v = t.get(segs[-1]) if isinstance(t, dict) else None
        t[segs[-1]] = v
        rows.append((path, old_v, v, "new target" if not path.startswith("cooling") else ""))
    put("operating.pc", float(patch["operating.pc"]))
    if "chamber.thrust" in patch and patch["chamber.thrust"] is not None:
        put("chamber.thrust", float(patch["chamber.thrust"]))
        d["chamber"]["r_t"] = None
    else:
        put("chamber.r_t", float(patch["chamber.r_t"]))
    rows.append(("chamber.r_t (throat radius, derived)", old["d_t"] / 2, new["d_t"] / 2, "from thrust and Pc by the CEA sizing chain"))
    for i, kk in enumerate(d.get("cooling") or []):
        for g in ("width", "height"):
            before = kk[g]["throat"]
            _scale3(kk[g], f)
            rows.append((f"cooling.{i}.{g} (throat)", before, kk[g]["throat"], f"x {f:.5g}"))
        m = kk.get("manifold")
        if m:
            for a in ("inlet_area", "outlet_area"):
                m[a] *= f * f
            for a in ("inlet_dh", "outlet_dh"):
                if m.get(a):
                    m[a] *= f
            rows.append((f"cooling.{i}.manifold areas, hydraulic diameters", None, None, f"x {f * f:.5g} and x {f:.5g}"))
    d["name"] = name or f"{cfg.name}_resized"
    new_cfg = EngineConfig.model_validate(d)
    return Resized(new_cfg, f"{cfg.name}: {RULES[channel_rule]}", f, old["d_t"], new["d_t"], float(old["thrust"]), float(new["thrust"]), cfg.operating.pc,
                   new["pc"], old["mdot"], new["mdot"], rows)


def reuse_injector(cfg, setting, into=None, fast=False):
    """Injector CdA of `cfg` (designed: design flow over sqrt(2 rho dP_inj), engine.hardware.freeze) held; `setting` is an offdesign.FireSetting
    (any two of Pc, O/F, flows, delivery pressures) solved on the hardware of `into` (an EngineConfig, e.g. a Resized.config; default cfg itself).
    Returns (FirePrediction, Hardware, notes)."""
    from bsep_sim.engine.hardware import freeze
    from bsep_sim.engine.offdesign import predict_fire
    old = freeze(cfg)
    if into is None:
        hw = old
        notes = ["the injector and the hardware are the existing design's"]
    else:
        keep = {s: getattr(old, f"cda_{s}").model_copy(update=dict(source=f"carried from {cfg.name}: {getattr(old, f'cda_{s}').source}"))
                for s in ("fuel", "ox") if getattr(old, f"cda_{s}") is not None}
        if len(keep) < 2:
            raise ValueError(f"{cfg.name} has no feed block, so no designed injector CdA to carry over")
        hw = freeze(into, cda_fuel=keep["fuel"], cda_ox=keep["ox"])
        notes = [f"CdA fuel {keep['fuel'].value * 1e6:.3f} mm2 and ox {keep['ox'].value * 1e6:.3f} mm2 held from {cfg.name}. Contour, jacket and limits from {into.name}"]
    return predict_fire(hw, setting, fast=fast), hw, notes


def add_cli(sub):
    p = sub.add_parser("preset", help="design presets: resize only. Reuse the injector (docs/models/sensitivity-presets.md)")
    ps = p.add_subparsers(dest="preset", required=True, metavar="preset")
    r = ps.add_parser("resize", help="new thrust and/or Pc, shape ratios kept, channels scaled by a stated rule")
    r.add_argument("config")
    r.add_argument("--thrust", type=float, default=None, help="new sea-level thrust target, N")
    r.add_argument("--pc", type=float, default=None, help="new chamber pressure, bar")
    r.add_argument("--channel-rule", choices=list(RULES), default="geometric", help="; ".join(f"{k}: {v}" for k, v in RULES.items()))
    r.add_argument("-o", "--out", default=None, help="write the new config here (YAML)")
    r.add_argument("--run", action="store_true", help="also analyse the new design and print the headline numbers (about 30 s)")
    u = ps.add_parser("reuse-injector", help="hold the injector CdA of a design, solve flows, O/F and Pc at a new feed pressure or Pc")
    u.add_argument("config", help="the design whose injector is reused")
    u.add_argument("--into", default=None, help="engine config of the hardware the injector goes into (e.g. a `preset resize` output); default: the same design")
    for n, h in (("pc", "chamber pressure, bar abs"), ("of", "O/F"), ("mdot-ox", "oxidiser flow, kg/s"), ("mdot-fuel", "fuel flow, kg/s"), ("mdot-total", "total flow, kg/s"),
                 ("p-ox", "oxidiser delivery, bar(g)"), ("p-fuel", "fuel delivery, bar(g)"), ("eta", "c* efficiency (default: the hardware's design value, flagged)"),
                 ("fuel-T-c", "fuel temperature, degC"), ("ox-T-c", "oxidiser temperature, degC"), ("p-amb", "ambient, bar abs")):
        u.add_argument(f"--{n}", type=float, default=None, help=h)
    u.add_argument("--fast", action="store_true", help="skip the boundary-layer and kinetics loss models")
    u.add_argument("--json", default=None)
    return p


def cli_main(a):
    from bsep_sim.engine import io
    cfg = io.load(a.config)
    if a.preset == "resize":
        r = resize_only(cfg, thrust=a.thrust, pc=None if a.pc is None else a.pc * 1e5, channel_rule=a.channel_rule)
        print(f"resize only: {cfg.name} -> {r.config.name}\nchannel rule '{a.channel_rule}': {RULES[a.channel_rule]}")
        print(f"thrust {r.thrust_old:.6g} -> {r.thrust_new:.6g} N, Pc {r.pc_old / 1e5:.6g} -> {r.pc_new / 1e5:.6g} bar, throat diameter {r.d_t_old * 1e3:.5g} -> {r.d_t_new * 1e3:.5g} mm "
              f"(x {r.d_t_new / r.d_t_old:.5g}), total flow {r.mdot_old:.5g} -> {r.mdot_new:.5g} kg/s, channel factor x {r.factor:.5g}")
        for f_, o, n, why in r.rows:
            print(f"  {f_:44s} {'' if o is None else format(o, '.6g'):>12s} -> {'' if n is None else format(n, '.6g'):<12s} {why}")
        print("kept: " + "; ".join(KEPT) + "\nheld as built: " + "; ".join(HELD_ABSOLUTE))
        if a.out:
            print(f"written to {r.save(a.out)}")
        if a.run:
            from bsep_sim.engine.analysis import analyze
            from bsep_sim.engine.analysis import jacket_dp_notes
            res = analyze(r.config)
            s = res.summary
            for k in ("thrust_sl", "isp_sl_delivered", "mdot", "T_wg_max", "c0_IPA_T_out", "c0_IPA_dp", "fuel_p_margin", "min_sf_yield"):
                if k in s:
                    print(f"  {k:20s} {s[k]:.6g}")
            for f_ in jacket_dp_notes(res):
                print(f"  {f_}")
        return 0
    into = io.load(a.into) if a.into else None
    from bsep_sim.engine.offdesign import _print_prediction, setting_from_args
    if sum(getattr(a, k) is not None for k in ("pc", "of", "mdot_ox", "mdot_fuel", "mdot_total", "p_ox", "p_fuel")) != 2:
        raise ValueError("give exactly two of --pc, --of, --mdot-ox, --mdot-fuel, --mdot-total, --p-ox, --p-fuel")
    p, hw, notes = reuse_injector(cfg, setting_from_args(a), into=into, fast=a.fast)
    print("reuse the injector: " + "; ".join(notes))
    ef, eo = hw.effective_cda("fuel"), hw.effective_cda("ox")
    print(f"  fuel: {ef[1]}\n  ox:   {eo[1]}")
    _print_prediction(p)
    if a.json:
        Path(a.json).parent.mkdir(parents=True, exist_ok=True)
        Path(a.json).write_text(dump_json(p.to_dict(stations=True), indent=1), encoding="utf-8")
        print(f"\nwritten to {a.json}")
    return 0 if p.ok else 1
