# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""The OpenFOAM cases that `bsep cfd`, the app and the CFD workflow can run: named ones (published, made-up or demo geometry
only, because GitHub runs are public) and ones built from an engine config, which run on the user's own computer."""

from __future__ import annotations

import functools
import importlib.util
import re
from dataclasses import replace

from bsep_sim.textio import EXAMPLES

from . import collector_case, coolant_case, duct_case, fields, gas_case, manifold_case, orifice_case, plume_case
from . import openfoam as of

SMALL_SIDE = 7.10e-3           # header side of the smallest demo ring with two ports, 7.052 mm, rounded up to 0.05 mm
DEMO = EXAMPLES / "demo_3kN_40bar.yaml"


def demo_cfg():
    """The demo engine as the recorded runs took it, at a mixture ratio of 1.2. It ships at 1.0 since alpha 2."""
    from bsep_sim.engine import io
    cfg = io.load(DEMO)
    return cfg.model_copy(update=dict(operating=cfg.operating.model_copy(update=dict(of=1.2))))


@functools.lru_cache(1)
def _demo():
    return manifold_case.from_config(demo_cfg())


def _demo_ring(cell, iterations):
    return manifold_case.build(_demo(), cell, iterations)


def _demo_shape(ports, side, cell):
    """The demo ring in one of the shapes chosen by bsep_sim.optimise.ring (docs/verification/manifold-optimisation.md): same inner
    wall, same number of cells across the header as the demo ring at `cell`."""
    c = _demo()
    side = side or c.side
    return manifold_case.build_time(replace(c, side=side, r_c=c.r_c + (side - c.side) / 2, ports=ports), cell * side / c.side)


# demo_collector_topology_c<cell, um> is the topology-optimised shape
# demo_collector_c<cell, um>[_s<side>][_e<side_end>][_b<blend>][_h<hole>][_p<passages>][_d<bore>][_a<half angle, deg>], sizes in 0.1 mm: any shape of the built-in
# manifold can be run on GitHub by its name, without a change to this file
COLLECTOR = re.compile(r"demo_collector_c(\d{3})(?:_s(\d+))?(?:_e(\d+))?(?:_b(\d+))?(?:_h(\d+))?(?:_p(\d))?(?:_d(\d+))?(?:_a(\d+))?")


@functools.lru_cache(1)
def _demo_analysis():
    from bsep_sim.engine.analysis import analyze
    cfg = demo_cfg()
    return cfg, analyze(cfg)


def _demo_collector(name):
    if name.startswith("demo_collector_topology_c"):
        cfg, res = _demo_analysis()
        return collector_case.build(collector_case.from_config(cfg, res, version="topology"), int(name.rsplit("c", 1)[1]) * 1e-6)
    m = COLLECTOR.fullmatch(name)
    cell, *sizes, passages, bore, angle = m.groups()
    side, side_end, blend, hole = (None if v is None else int(v) * 1e-4 for v in sizes)
    cfg, res = _demo_analysis()
    c = collector_case.from_config(cfg, res, side=side, side_end=side_end, blend=blend, hole_d=hole, passages=passages and int(passages),
                                   bore=bore and int(bore) * 1e-4, angle=angle and float(angle))
    return collector_case.build(c, int(cell) * 1e-6)


# the bell that `bsep nozzle` gives the demo engine for a limit of 290 mm (data/verification/nozzle_optimise/demo_length_290.json)
BELL = dict(divergent="toc", eps=5.3662, l_frac=1.19988, r_t=0.012605399928387068, thrust=None, theta_n_deg=None, theta_e_deg=None, alpha_deg=None, lambda_div=None)


def _demo_plume(cells, startup=None, **chamber):
    from bsep_sim.engine.analysis import analyze
    cfg = demo_cfg()
    cfg = cfg.model_copy(update=dict(chamber=cfg.chamber.model_copy(update=chamber)))
    return plume_case.from_engine(analyze(cfg.model_copy(update=dict(structures=None, transient=None, losses=None))), cells, passes=6.0, startup=startup)


# Mach number and pressure ratio of a measured point of NASA TR R-6 Fig 8
SONIC, MACH15 = plume_case.Jet(1.0, 9.8), plume_case.Jet(1.5, 5.99)
MACH20, MACH25, MACH30 = plume_case.Jet(2.0, 3.13), plume_case.Jet(2.5, 4.13), plume_case.Jet(3.0, 2.66)
CASES = {
    "duct_coarse": lambda: duct_case.build(16),
    "duct_fine": lambda: duct_case.build(32),
    "square_ring_coarse": lambda: manifold_case.build(manifold_case.SQUARE_RING, 0.40e-3, 3000),
    "square_ring_medium": lambda: manifold_case.build(manifold_case.SQUARE_RING, 0.29e-3, 3000),
    "square_ring_fine": lambda: manifold_case.build(manifold_case.SQUARE_RING, 0.21e-3, 3000),
    "demo_ring_coarse": lambda: _demo_ring(0.60e-3, 3000),
    "demo_ring_medium": lambda: _demo_ring(0.44e-3, 3000),
    "square_ring_coarse_time": lambda: manifold_case.build_time(manifold_case.SQUARE_RING, 0.40e-3),
    "square_ring_medium_time": lambda: manifold_case.build_time(manifold_case.SQUARE_RING, 0.29e-3),
    "square_ring_slip_coarse_time": lambda: manifold_case.build_time(manifold_case.SQUARE_RING, 0.40e-3, slip=True),
    "square_ring_slip_medium_time": lambda: manifold_case.build_time(manifold_case.SQUARE_RING, 0.29e-3, slip=True),
    "demo_ring_coarse_time": lambda: manifold_case.build_time(_demo(), 0.60e-3),
    "demo_ring_medium_time": lambda: manifold_case.build_time(_demo(), 0.44e-3),
    "demo_even_coarse_time": lambda: _demo_shape(2, None, 0.60e-3),
    "demo_even_medium_time": lambda: _demo_shape(2, None, 0.44e-3),
    "demo_small_coarse_time": lambda: _demo_shape(2, SMALL_SIDE, 0.60e-3),
    "demo_small_medium_time": lambda: _demo_shape(2, SMALL_SIDE, 0.44e-3),
    "jet_sonic_coarse": lambda: plume_case.build_jet(SONIC, 30),
    "jet_sonic_medium": lambda: plume_case.build_jet(SONIC, 46),
    "jet_mach15_coarse": lambda: plume_case.build_jet(MACH15, 30),
    "jet_mach15_medium": lambda: plume_case.build_jet(MACH15, 46),
    **{f"jet_mach{m}_{n}": (lambda j=j, k=k: plume_case.build_jet(j, k)) for m, j in (("20", MACH20), ("25", MACH25), ("30", MACH30)) for n, k in (("medium", 46), ("fine", 68))},
    # search for the cause of the misses at Mach 2 to 3: one change each, coarse mesh (docs/verification/plume-cfd.md)
    "jet_mach20_coarse": lambda: plume_case.build_jet(MACH20, 30),
    "jet_mach20_inlet": lambda: plume_case.build_jet(replace(MACH20, mach=1.96, ratio=3.33), 30),
    "jet_mach20_domain": lambda: plume_case.build_jet(replace(MACH20, length=20.0, width=10.0), 30, passes=4.0),
    "jet_mach20_minmod": lambda: plume_case.build_jet(MACH20, 30, limiter="Minmod"),
    **{f"jet_mach{m}_laminar": (lambda j=j: plume_case.build_jet(j, 30, turbulence=False)) for m, j in (("20", MACH20), ("25", MACH25), ("30", MACH30))},
    "demo_plume_coarse": lambda: _demo_plume(30),
    "demo_startup": lambda: _demo_plume(20, startup=STARTUP),
    "demo_startup_fine": lambda: _demo_plume(40, startup=STARTUP_FINE),
    "demo_plume_medium": lambda: _demo_plume(44),
    "demo_bell_coarse": lambda: _demo_plume(30, **BELL),
    "demo_bell_medium": lambda: _demo_plume(44, **BELL),
}
if importlib.util.find_spec("manifold3d"):          # the [cad] extra
    for _n, _cell in (("coarse", collector_case.CELL_COARSE), ("medium", collector_case.CELL_MEDIUM)):
        CASES[f"demo_collector_{_n}"] = lambda cell=_cell: _demo_collector(f"demo_collector_c{round(cell * 1e6)}")
TITLES = {
    "duct_coarse": "Square duct and porous block, exact answers, 16 cells across",
    "duct_fine": "Square duct and porous block, exact answers, 32 cells across",
    "square_ring_coarse": "Square ring manifold, nine stubs, coarse mesh",
    "square_ring_medium": "Square ring manifold, nine stubs, medium mesh",
    "square_ring_fine": "Square ring manifold, nine stubs, fine mesh",
    "demo_ring_coarse": "Inlet ring of the demo engine, coarse mesh",
    "demo_ring_medium": "Inlet ring of the demo engine, medium mesh",
    "square_ring_coarse_time": "Square ring manifold, time-resolved, coarse mesh",
    "square_ring_medium_time": "Square ring manifold, time-resolved, medium mesh",
    "square_ring_slip_coarse_time": "Square ring manifold with slip walls in its porous blocks, time-resolved, coarse mesh",
    "square_ring_slip_medium_time": "Square ring manifold with slip walls in its porous blocks, time-resolved, medium mesh",
    "demo_ring_coarse_time": "Inlet ring of the demo engine, time-resolved, coarse mesh",
    "demo_ring_medium_time": "Inlet ring of the demo engine, time-resolved, medium mesh",
    "demo_even_coarse_time": "Demo engine ring optimised for even flow, time-resolved, coarse mesh",
    "demo_even_medium_time": "Demo engine ring optimised for even flow, time-resolved, medium mesh",
    "demo_small_coarse_time": "Demo engine ring optimised for small volume, time-resolved, coarse mesh",
    "demo_small_medium_time": "Demo engine ring optimised for small volume, time-resolved, medium mesh",
    "jet_sonic_coarse": "Free jet from a sonic nozzle, measured shock position, coarse mesh",
    "jet_sonic_medium": "Free jet from a sonic nozzle, measured shock position, medium mesh",
    "jet_mach15_coarse": "Free jet at Mach 1.5, measured shock position, coarse mesh",
    "jet_mach15_medium": "Free jet at Mach 1.5, measured shock position, medium mesh",
    **{f"jet_mach{m}_{n}": f"Free air jet, exit Mach number {m[0]}.{m[1]}, {n} mesh" for m in ("20", "25", "30") for n in ("medium", "fine")},
    "jet_mach20_coarse": "Free air jet, exit Mach number 2.0, coarse mesh",
    "jet_mach20_inlet": "Free air jet at Mach 2.0 with the largest Mach number error of the test nozzle, coarse mesh",
    "jet_mach20_domain": "Free air jet, exit Mach number 2.0, domain twice as long and wide, coarse mesh",
    "jet_mach20_minmod": "Free air jet, exit Mach number 2.0, more smearing scheme, coarse mesh",
    **{f"jet_mach{m}_laminar": f"Free air jet, exit Mach number {m[0]}.{m[1]}, without turbulence model, coarse mesh" for m in ("20", "25", "30")},
    "demo_collector_coarse": "Built-in fuel manifold of the demo engine, coarse mesh",
    "demo_collector_medium": "Built-in fuel manifold of the demo engine, medium mesh",
    "demo_plume_coarse": "Nozzle and plume of the demo engine, coarse mesh",
    "demo_plume_medium": "Nozzle and plume of the demo engine, medium mesh",
    "demo_startup": "Start-up of the nozzle and plume of the demo engine, with video",
    "demo_startup_fine": "Start-up of the nozzle and plume of the demo engine, finer mesh",
    "demo_bell_coarse": "Demo engine with the bell for a length of 290 mm, coarse mesh",
    "demo_bell_medium": "Demo engine with the bell for a length of 290 mm, medium mesh",
}
ENGINE_KINDS = {"manifold_ring": "Inlet ring manifold of this engine",
                "manifold_ring_time": "Inlet ring manifold of this engine, time-resolved",
                "nozzle_plume": "Nozzle and plume of this engine",
                "collector": "Built-in fuel manifold of this engine",
                "gas_side": "Gas side of this engine", "coolant": "One cooling channel of this engine",
                "injector_ox": "Oxidiser injector passage of this engine", "injector_fuel": "Fuel injector passage of this engine",
                "nozzle_startup": "Start-up of the nozzle and plume of this engine, with video"}
STARTUP = (0.8e-3, 4.0e-3, 120)             # s of pressure ramp, s of run, frames. A chosen ramp, not a valve model
STARTUP_FINE = (0.8e-3, 4.0e-3, 999)        # the stored demo video, a frame every 4 microseconds so that moving shocks glide
CELLS_ACROSS, ITERATIONS = 16, 3000         # header cells across, as in the coarse named rings
# what a form asks for with each kind: the mesh number, its usual value, and whether the length of the run is a number of iterations
ENGINE_INPUTS = {"manifold_ring": dict(cells="cells across the ring", cells_across=CELLS_ACROSS, iterations=ITERATIONS),
                 "manifold_ring_time": dict(cells="cells across the ring", cells_across=CELLS_ACROSS, iterations=None),
                 "nozzle_plume": dict(cells="cells across the exit radius", cells_across=plume_case.JUDGED // 2, iterations=None),
                 "collector": dict(cells="cells across the passage", cells_across=CELLS_ACROSS, iterations=None),
                 "gas_side": dict(cells="cells across the radius", cells_across=48, iterations=gas_case.ITERATIONS),
                 "coolant": dict(cells="cells across the channel", cells_across=8, iterations=coolant_case.ITERATIONS),
                 "injector_ox": dict(cells="cells across the hole or gap", cells_across=18, iterations=None),
                 "injector_fuel": dict(cells="cells across the hole or gap", cells_across=18, iterations=None),
                 "nozzle_startup": dict(cells="cells across the exit radius", cells_across=20, iterations=None)}


def _demo_orifice():
    cfg = demo_cfg()
    d = cfg.model_dump(mode="json", exclude_defaults=True)
    d.pop("injector")           # the demo's swirl injector needs a two-phase run, so plain holes stand in for it
    cfg = type(cfg).model_validate(dict(d, orifice_injector=dict(n_holes_ox=12, n_holes_fuel=12, cd_ox=0.75, cd_fuel=0.75)))
    return orifice_case.from_config(cfg, 12, "ox")


CASES.update(demo_gas_side_coarse=lambda: gas_case.from_config(demo_cfg(), 40), demo_coolant_coarse=lambda: coolant_case.from_config(demo_cfg(), 8),
             demo_coolant_medium=lambda: coolant_case.from_config(demo_cfg(), 12),
             demo_orifice_coarse=_demo_orifice)
TITLES.update(demo_gas_side_coarse="Gas side of the demo engine, coarse mesh", demo_coolant_coarse="One cooling channel of the demo engine, coarse mesh",
              demo_coolant_medium="One cooling channel of the demo engine, medium mesh",
              demo_orifice_coarse="One oxidiser hole of a plain-hole injector for the demo engine, coarse mesh")


def build(name):
    if name not in CASES and (COLLECTOR.fullmatch(name) or re.fullmatch(r"demo_collector_topology_c\d{3}", name)):
        case = _demo_collector(name)
        case.name = name
        return case
    if name not in CASES:
        raise of.OpenFOAMError(f"unknown case {name!r}. Known: {', '.join(CASES)}")
    case = CASES[name]()
    case.name = name
    return case


def build_engine(config, kind="manifold_ring", cells_across=None, iterations=None):
    """A case from an engine config (file path or EngineConfig). cells_across: mesh cells across the header side, or across the exit radius of
    the nozzle. A time-resolved case sets its own length, so `iterations` does not apply to it. Left out, both are those of ENGINE_INPUTS."""
    if kind not in ENGINE_KINDS:
        raise of.OpenFOAMError(f"unknown kind {kind!r}. Known: {', '.join(ENGINE_KINDS)}")
    cells_across = ENGINE_INPUTS[kind]["cells_across"] if cells_across is None else cells_across
    iterations = ENGINE_INPUTS[kind]["iterations"] or ITERATIONS if iterations is None else iterations
    if not 8 <= cells_across <= 64 or not 10 <= iterations <= 50_000:
        raise of.OpenFOAMError("cells across must be 8 to 64 and iterations 10 to 50000")
    if kind == "nozzle_plume":
        return plume_case.from_config(config, cells_across)
    if kind == "gas_side":
        return gas_case.from_config(config, cells_across, int(iterations))
    if kind == "coolant":
        return coolant_case.from_config(config, cells_across, int(iterations))
    if kind.startswith("injector_"):
        return orifice_case.from_config(config, cells_across, kind.split("_")[1])
    if kind == "nozzle_startup":
        return plume_case.from_config(config, cells_across, startup=STARTUP)
    if kind == "collector":
        c = collector_case.from_config(config)
        return collector_case.build(c, c.side / cells_across)
    ring = manifold_case.from_config(config)
    if kind == "manifold_ring_time":
        return manifold_case.build_time(ring, ring.side / cells_across)
    return manifold_case.build(ring, ring.side / cells_across, int(iterations), name=kind)


_KINDS = {"duct": duct_case, "manifold_ring": manifold_case, "manifold_ring_time": manifold_case,
          "jet": plume_case, "nozzle_plume": plume_case, "collector": collector_case,
          "gas_side": gas_case, "coolant": coolant_case, "injector": orifice_case}


def _module(folder):
    return _KINDS[of.status(folder)["meta"]["kind"]]


def read(folder):
    """Results of a finished or stopped run, by the kind written in job.json."""
    return _module(folder).read(folder)


def monitor(folder, points=400):
    """The quantities to watch while a case runs: {iteration: [...], series: [{name, quantity, unit, values}]}."""
    return _module(folder).monitor(folder, points)


def planes(folder):
    """Names and titles of the field pictures a case writes."""
    return [dict(name=p.name, title=p.title) for p in _module(folder).planes(folder)[0]]


def field(folder, plane):
    """Pressure and speed on one plane at the last written iteration (bsep_sim.cfd.fields.load)."""
    ps, rho = _module(folder).planes(folder)
    for p in ps:
        if p.name == plane:
            return fields.load(folder, p, rho, absolute=_module(folder) in (plume_case, gas_case))
    raise of.OpenFOAMError(f"unknown plane {plane!r}. Known: {', '.join(p.name for p in ps)}")


def outside_result(folder):
    """(document, {table name: text}) of a gas side, coolant or injector run, for Results > Outside results."""
    m = _module(folder)
    if m not in (gas_case, coolant_case, orifice_case):
        raise of.OpenFOAMError("only gas side, coolant and injector runs give a result file")
    return m.outside_result(folder)


def predict_case(case):
    """The 1-D or exact answer for a built case, available before the run."""
    if case.meta["kind"] == "duct":
        return dict(f_re=duct_case.exact_f_re(), porous_dp_pa=0.5 * duct_case.RHO * duct_case.F_POR * duct_case.U ** 2 * duct_case.L_POR)
    if case.meta["kind"] in ("jet", "nozzle_plume", "gas_side", "coolant", "injector"):
        return _KINDS[case.meta["kind"]].predict(case)
    if case.meta["kind"] == "collector":
        return dict(ring=case.meta["ring"], **collector_case.predict(collector_case.Collector(**case.meta["ring"])))
    ring = manifold_case.RingCase(**case.meta["ring"])
    return dict(ring=case.meta["ring"], q_stub=ring.q_stub, q_port=ring.q_port, cases=manifold_case.predict(ring))


def predict(name):
    return predict_case(build(name))


def describe(case, nprocs=4):
    """Size of a built case and what it needs, for a list or a form."""
    return dict(name=case.name, title=TITLES.get(case.name) or ENGINE_KINDS.get(case.name, case.name), kind=case.meta["kind"], cells=case.cells,
                iterations=case.end / case.dt, estimate=of.job_estimate(vars(case), nprocs))
