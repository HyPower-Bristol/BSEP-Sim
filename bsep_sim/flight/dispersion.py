# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Monte Carlo dispersion driver.

The module supplies sampling machinery only. There are NO default input distributions: every dispersed input and its
distribution (including correlations, which are not modelled unless the user's model function imposes them) is a user
input; the spread of the outputs is conditional on those inputs and on the model's own (separately reported)
validation status. Sampling is by pseudo-random draws or Latin hypercube ([McKay, Beckman and Conover 1979] via
scipy.stats.qmc). Standard errors reported are Monte Carlo sampling errors of the statistics only (std/sqrt(n) for the
mean), not model uncertainty.

Landing ellipses: bivariate-Gaussian fit by sample mean and covariance of the impact points, axes along the
eigenvectors with semi-axes k sqrt(lambda_i) (k-sigma contour); Gaussianity is assumed, not tested.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Callable, Mapping

import numpy as np
from scipy import stats
from scipy.stats import qmc


class Distribution:
    """Wrapper around a frozen scipy.stats distribution; `ppf` allows Latin hypercube sampling."""

    def __init__(self, frozen, label: str):
        self.frozen = frozen
        self.label = label

    def sample(self, rng: np.random.Generator, n: int) -> np.ndarray:
        return self.frozen.rvs(size=n, random_state=rng)

    def ppf(self, u: np.ndarray) -> np.ndarray:
        return self.frozen.ppf(u)

    def __repr__(self):
        return self.label


def Normal(mean: float, sd: float) -> Distribution:
    if sd <= 0:
        raise ValueError("sd must be positive")
    return Distribution(stats.norm(mean, sd), f"Normal({mean}, {sd})")


def Uniform(lo: float, hi: float) -> Distribution:
    if hi <= lo:
        raise ValueError("hi must exceed lo")
    return Distribution(stats.uniform(lo, hi - lo), f"Uniform({lo}, {hi})")


def Triangular(lo: float, mode: float, hi: float) -> Distribution:
    if not (lo <= mode <= hi) or hi <= lo:
        raise ValueError("need lo <= mode <= hi, lo < hi")
    return Distribution(stats.triang((mode - lo) / (hi - lo), lo, hi - lo), f"Triangular({lo}, {mode}, {hi})")


def TruncNormal(mean: float, sd: float, lo: float, hi: float) -> Distribution:
    if sd <= 0 or hi <= lo:
        raise ValueError("invalid truncated normal")
    return Distribution(stats.truncnorm((lo - mean) / sd, (hi - mean) / sd, mean, sd),
                        f"TruncNormal({mean}, {sd}, [{lo}, {hi}])")


def LogNormal(mu_log: float, sigma_log: float) -> Distribution:
    if sigma_log <= 0:
        raise ValueError("sigma_log must be positive")
    return Distribution(stats.lognorm(sigma_log, scale=math.exp(mu_log)), f"LogNormal({mu_log}, {sigma_log})")


def FromScipy(frozen, label: str = "scipy") -> Distribution:
    return Distribution(frozen, label)


@dataclass
class DispersionResult:
    inputs: dict
    outputs: dict
    failures: list                 # (run index, message)
    n: int
    seed: int
    sampling: str

    @property
    def n_ok(self) -> int:
        return self.n - len(self.failures)

    def stats(self, name: str, percentiles=(5, 50, 95)) -> dict:
        x = self.outputs[name]
        x = x[np.isfinite(x)]
        if len(x) < 2:
            raise ValueError(f"fewer than 2 successful runs for {name}")
        d = {"n": len(x), "mean": float(np.mean(x)), "std": float(np.std(x, ddof=1)),
             "mean_standard_error": float(np.std(x, ddof=1) / math.sqrt(len(x)))}
        for p in percentiles:
            d[f"p{p}"] = float(np.percentile(x, p))
        return d

    def landing_ellipse(self, xname: str, yname: str, k: float = 1.0) -> dict:
        return landing_ellipse(self.outputs[xname], self.outputs[yname], k)


def landing_ellipse(x: np.ndarray, y: np.ndarray, k: float = 1.0) -> dict:
    ok = np.isfinite(x) & np.isfinite(y)
    if ok.sum() < 3:
        raise ValueError("need at least 3 points")
    pts = np.column_stack([x[ok], y[ok]])
    mean = pts.mean(axis=0)
    cov = np.cov(pts.T, ddof=1)
    w, v = np.linalg.eigh(cov)
    order = np.argsort(w)[::-1]
    w, v = w[order], v[:, order]
    return {"center": mean, "cov": cov, "semi_axes": k * np.sqrt(w), "major_axis_angle_rad": math.atan2(v[1, 0], v[0, 0]),
            "k_sigma": k, "n": int(ok.sum())}


def monte_carlo(model: Callable[[Mapping[str, float]], Mapping[str, float]],
                distributions: Mapping[str, Distribution], n: int, seed: int,
                sampling: str = "random", catch: tuple = (ValueError, ArithmeticError)) -> DispersionResult:
    """Run `model(params) -> {output_name: scalar}` for n draws of the user's `distributions`.

    A run that raises one of `catch` (the flight model raises ValidityError / AtmosphereRangeError, subclasses of
    ValueError, outside its validity) is recorded in `failures` with NaN outputs and is never dropped silently;
    inspect `failures` before interpreting statistics.
    """
    if not distributions:
        raise ValueError("no input distributions given: the driver has no defaults by design")
    if n < 2:
        raise ValueError("n must be >= 2")
    names = list(distributions)
    rng = np.random.default_rng(seed)
    if sampling == "random":
        draws = {k: np.asarray(distributions[k].sample(rng, n), float) for k in names}
    elif sampling == "lhs":
        u = qmc.LatinHypercube(d=len(names), seed=rng).random(n)
        draws = {k: np.asarray(distributions[k].ppf(u[:, i]), float) for i, k in enumerate(names)}
    else:
        raise ValueError("sampling must be 'random' or 'lhs'")
    outs: dict = {}
    failures = []
    for i in range(n):
        params = {k: float(draws[k][i]) for k in names}
        try:
            res = model(params)
        except catch as e:
            failures.append((i, f"{type(e).__name__}: {e}"))
            res = None
        if res is not None:
            for k, v in res.items():
                outs.setdefault(k, np.full(n, np.nan))[i] = float(v)
    for k in outs:
        pass
    return DispersionResult(draws, outs, failures, n, seed, sampling)


def trajectory_summary(traj, rocket_wind=None) -> dict:
    """Scalar outputs of a Trajectory commonly dispersed: apogee, apogee time, rail-exit speed, ground range at apogee.
    Max Mach / q need atmosphere evaluation: use trajectory.diagnostics for those."""
    out = {"apogee_m": traj.apogee, "t_apogee_s": traj.events["apogee"]["t"]}
    if "rail_exit" in traj.events:
        out["rail_exit_speed_ms"] = traj.events["rail_exit"]["v"]
    i = int(np.argmax(traj.pos[:, 2]))
    out["downrange_east_m"] = float(traj.pos[i, 0])
    out["downrange_north_m"] = float(traj.pos[i, 1])
    return out
