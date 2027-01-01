# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Run everything the design report needs from one EngineConfig. No physics here: each part calls the product
function that owns it (analysis.analyze / transient / startup_stress, engine.band, injector.design, the registry)."""
from __future__ import annotations

import time
import multiprocessing
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass, field


LEFT_OUT = "Start-up and shutdown were not calculated for this report"          # the user asked for a report without them
BAND_LEFT_OUT = "not run for this report"


@dataclass
class ReportData:
    cfg: object
    res: object
    config_path: str | None = None
    band: object | None = None
    band_note: str = ""
    run: object | None = None               # analysis.TransientRun
    transient_note: str = ""
    stress: list | None = None
    stress_note: str = ""
    injector: dict | None = None
    injector_note: str = ""
    sens: object | None = None              # optimise.sensitivity.SensitivityResult with the stated ranges
    sens_note: str = ""
    registry: list = field(default_factory=list)
    registry_note: str = ""
    timings: dict = field(default_factory=dict)


class _Here:
    """Stands in for the process pool where there can be none: a worker of the app is a daemon process and may not start others. The jobs
    then run one after the other in the worker itself, so a report adds no process and a cancel leaves none behind."""

    class _Done:
        def __init__(self, value):
            self.value = value

        def result(self):
            return self.value

    def submit(self, f, *a):
        return self._Done(f(*a))

    def shutdown(self):
        pass


def _pool():
    """Two processes for the transient and its threshold run, or none inside a daemon."""
    return _Here() if multiprocessing.current_process().daemon else ProcessPoolExecutor(max_workers=2)


def _transient_job(res, tc):
    from bsep_sim import quiet
    quiet.known()
    from bsep_sim.engine.analysis import transient
    try:
        return transient(res, tc), None
    except ValueError as e:
        return None, str(e)


def _threshold_job(cfg_dict, scale, tc):
    """Transient at the threshold gas scale: its start-up overshoot (firing peak minus steady T_wg) is added to the
    steady threshold."""
    from bsep_sim import quiet
    quiet.known()
    from bsep_sim.engine.analysis import analyze, transient
    from bsep_sim.engine.config import EngineConfig
    try:
        run = transient(analyze(EngineConfig.model_validate(cfg_dict), gas_scale=scale), tc)
        return dict(scale=scale, overshoot_K=run.summary["Twg_overshoot_K"], Twg_peak_K=run.summary["Twg_peak_K"],
                    Twg_steady_K=run.summary["Twg_steady_K"]), None
    except (ValueError, RuntimeError) as e:
        return None, str(e)


def build(cfg, config_path=None, band=True, transient=True, workers=None, progress=None, sensitivity=False) -> ReportData:
    """cfg: EngineConfig. band/transient False skip those parts (stated in the report). progress(str) gets one line
    per stage."""
    from bsep_sim.engine.analysis import analyze, startup_stress
    from bsep_sim.engine.config import Transient
    say = progress or (lambda s: None)
    t0 = time.time()
    say("analysis: CEA, contour, coolant march, structures")
    res = analyze(cfg)
    d = ReportData(cfg, res, config_path)
    d.timings["analysis_s"] = time.time() - t0

    fut, pool, th_fut = None, None, None
    if not transient:
        d.transient_note = LEFT_OUT
    elif cfg.cooling is None:
        d.transient_note = "not run: no cooling block"
    else:
        tc = cfg.transient
        d.transient_note = ((f"config transient block, {tc.profile} profile"
                             + (f" ({tc.ael_file}: the measured stand start and shutdown applied to this engine's "
                                "nominal values)" if tc.profile == "ael" else "")) if tc is not None else
                            "schema-default ramp profile (the config has no transient block): oxidiser lead 0.5 s, "
                            "Pc ramp 0.25 s, burn 5 s, shutdown ramp 0.1 s, no fuel lag, jacket outlet open to the "
                            "chamber")
        if tc is None:
            tc = Transient()
        say("transient: start-up, firing, shutdown")
        pool = _pool()
        fut = pool.submit(_transient_job, res, tc)

    if not band:
        d.band_note = BAND_LEFT_OUT
    elif cfg.cooling is None:
        d.band_note = "not run: no cooling block"
    else:
        from bsep_sim.engine.band import residual_band
        say("residual band: re-analysis on the gas-side scale grid")
        t = time.time()
        d.band = residual_band(cfg, base=res, workers=workers)
        d.timings["band_s"] = time.time() - t
        if not d.band.applicable:
            d.band_note = "; ".join(d.band.flags)
        th = d.band.threshold
        if pool is not None and th is not None and th.get("scale") == th.get("scale") and th["scale"] < 1.0:
            say("start-up overshoot at the threshold gas scale (background)")
            th_fut = pool.submit(_threshold_job, cfg.model_dump(mode="json"), th["scale"], tc)

    if cfg.injector is None:
        d.injector_note = "no injector block in the config"
    else:
        from bsep_sim.injector import design
        say("injector: swirl element sizing")
        try:
            d.injector = design.size(res)
        except ValueError as e:
            d.injector_note = f"not sized: {e}"

    if not sensitivity:
        d.sens_note = "Not run for this report."
    else:
        from bsep_sim.optimise import sensitivity as sv
        say("what-if sensitivity: one input at a time")
        try:
            d.sens = sv.sensitivity(cfg, ipa_table=True, workers=workers or 4, ranges=True,
                                    progress=lambda i, n: say(f"what-if sensitivity: run {i} of {n}") if i % 5 == 0 else None)
        except ValueError as e:
            d.sens_note = f"Not run: {e}"

    say("verification registry")
    try:
        from bsep_sim.validation import registry
        d.registry = registry.run_all()
    except Exception as e:                  # the report still stands without it; say why
        d.registry_note = f"registry not available: {type(e).__name__}: {e}"

    if fut is not None:
        say("waiting for the transient")
        t = time.time()
        d.run, err = fut.result()
        if th_fut is not None:
            from bsep_sim.engine.band import tensile_edge, threshold
            st, th_err = th_fut.result()
            if st is not None:
                d.band.threshold_startup = dict(threshold(d.band.points, tensile_edge(cfg), st["overshoot_K"]),
                                                transient=st, profile=d.transient_note)
            else:
                d.band.flags.append(f"residual threshold: start-up overshoot not evaluated ({th_err})")
        pool.shutdown()
        d.timings["transient_wait_s"] = time.time() - t
        if err:
            d.transient_note = f"not run: {err}"
        elif cfg.structures is None:
            d.stress_note = "not run: no structures block"
        else:
            try:
                d.stress = startup_stress(res, d.run)
            except ValueError as e:
                d.stress_note = f"not run: {e}"
    d.timings["total_s"] = time.time() - t0
    return d
