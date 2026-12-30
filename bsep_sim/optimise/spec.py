# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Study specification (YAML <-> pydantic) and its checks at the boundary. A study moves design variables only: no model
constant, efficiency, heat-load table or stand limit may be a variable (heat load is varied by `cases`, never optimised)."""
from __future__ import annotations

import re
from pathlib import Path

import yaml
from pydantic import BaseModel, ConfigDict, Field, model_validator

from bsep_sim.textio import WORK

ROOT = WORK              # where a study's base config and results are looked for
SENSES, OPS = ("min", "max"), (">=", "<=")
CASE_KEYS = ("gas_side", "deposit", "gas_side_constant")
METHODS = ("grid", "lhs", "de", "refine", "nsga2")
BLOCKED = [(r"^operating\.(eta_cstar|ipa_dfh_source|frozen)$", "an efficiency or model choice"),
           (r"^(gas_side|deposit|losses|structures|film\.(psi_m_inj|psi_l|delta))(\.|$)", "a model constant or heat-load input (use `cases` for heat load)"),
           (r"^stated_errors(\.|$)", "a statement about an input"), (r"^gas_side_constant$", "a model constant (use `cases`)"), (r"^liner$", "a material data condition"),
           (r"^cooling\.\d+\.(correlation|roughness)$", "a model choice"),
           (r"^cooling\.\d+\.manifold\.(K_in|K_out|gammas|roughness)$", "a model constant"),
           (r"^feed\.path_(fuel|ox)(\.|$)", "a loss coefficient with its source"),
           (r"^feed\.(p_fuel_delivery|p_ox_delivery|mdot_fuel_max|mdot_ox_max)$", "a stand limit (use a constraint)")]


class _M(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Variable(_M):
    path: str = Field(description="dotted config path (cooling.0.helix_deg, operating.of) or @macro.param")
    low: float | None = None
    high: float | None = None
    kind: str = "float"
    choices: list | None = None
    label: str | None = None
    unit: str = ""
    scale: float = Field(1.0, description="config value = value x scale (so a spec can say bar for a Pa field)")
    start: float | None = Field(None, description="starting point for refine and DE seeding. The default is the config's value, else the middle")
    levels: int | None = Field(None, ge=2, description="grid levels for this variable")

    @model_validator(mode="after")
    def _check(self):
        if self.kind not in ("float", "int", "choice"):
            raise ValueError(f"variable {self.path}: kind must be float, int or choice, got {self.kind!r}")
        if self.kind == "choice":
            if not self.choices or len(self.choices) < 2:
                raise ValueError(f"variable {self.path}: kind choice needs at least two choices")
        else:
            if self.low is None or self.high is None:
                raise ValueError(f"variable {self.path}: low and high are required")
            if not self.low < self.high:
                raise ValueError(f"variable {self.path}: low ({self.low}) must be below high ({self.high})")
            if not self.scale > 0:
                raise ValueError(f"variable {self.path}: scale must be > 0")
        return self

    @property
    def title(self):
        return self.label or self.path

    def decode(self, u):
        """unit-interval gene -> value in the variable's own units."""
        u = min(max(float(u), 0.0), 1.0)
        if self.kind == "choice":
            return self.choices[min(int(u * len(self.choices)), len(self.choices) - 1)]
        v = self.low + u * (self.high - self.low)
        return int(round(v)) if self.kind == "int" else v

    def encode(self, v):
        if self.kind == "choice":
            return (self.choices.index(v) + 0.5) / len(self.choices)
        return (float(v) - self.low) / (self.high - self.low)

    def levels_list(self, n):
        if self.kind == "choice":
            return list(self.choices)
        n = self.levels or n
        vals = [self.low + i * (self.high - self.low) / (n - 1) for i in range(n)]
        return sorted({int(round(v)) for v in vals}) if self.kind == "int" else vals


class Objective(_M):
    metric: str
    sense: str = "min"
    weight: float = Field(1.0, gt=0)
    case: str = "worst"
    label: str | None = None

    @model_validator(mode="after")
    def _check(self):
        if self.sense not in SENSES:
            raise ValueError(f"objective {self.metric}: sense must be min or max, got {self.sense!r}")
        return self


class Constraint(_M):
    metric: str
    op: str
    limit: float
    label: str | None = None
    case: str = "worst"

    @model_validator(mode="after")
    def _check(self):
        if self.op not in OPS:
            raise ValueError(f"constraint {self.metric}: op must be >= or <=, got {self.op!r}")
        from bsep_sim.optimise.metrics import RAW
        named = RAW.get(self.metric.removeprefix("summary:")) if self.metric.startswith("summary:") else None
        if named:
            raise ValueError(f"constraint {self.metric}: use {named}. A limit on the raw value leaves out the checks that belong to it")
        return self


class Method(_M):
    name: str = "de"
    seed: int = 1
    levels: int = Field(5, ge=2, description="grid: levels per variable")
    samples: int = Field(64, ge=2, description="lhs: number of designs")
    popsize: int = Field(10, ge=4, description="de and nsga2: population = popsize x number of variables (de), popsize (nsga2)")
    maxiter: int = Field(20, ge=1, description="de generations")
    generations: int = Field(20, ge=1, description="nsga2 generations")
    refine: str | None = Field(None, description="after the search: coordinate or nelder_mead from the best design")
    refine_evals: int = Field(60, ge=1)
    max_evals: int = Field(3000, ge=1, description="refuse a grid larger than this")
    tol: float = 1e-4
    closest_evals: int = Field(0, ge=0, description="designs spent after the search on the feasible design closest to the starting one (0 = only look through the designs tried)")

    @model_validator(mode="after")
    def _check(self):
        if self.name not in METHODS:
            raise ValueError(f"method {self.name!r} unknown. Choose from {METHODS}")
        if self.refine not in (None, "coordinate", "nelder_mead"):
            raise ValueError("refine must be coordinate or nelder_mead")
        return self


class Verify(_M):
    set: dict = Field(default_factory=dict, description="config paths changed for the final check (e.g. more stations)")
    ipa_table: bool = False


class StudySpec(_M):
    name: str
    description: str = ""
    base: str | dict | None = Field(None, description="engine config path (repo-relative or absolute), or an inline config dict")
    set: dict = Field(default_factory=dict, description="dotted path -> value, applied to the base before the study")
    variables: list[Variable]
    objectives: list[Objective] = Field(min_length=1)
    constraints: list[Constraint] = Field(default_factory=list)
    cases: dict[str, dict] = Field(default_factory=dict, description="named heat-load cases: blocks gas_side / deposit / gas_side_constant replacing the base's")
    stated_ranges: bool | list[str] = Field(False, description="true, or a list of inputs: every design is also run at each corner of the ranges that have a source, "
                                            "and a goal or limit takes the worst of them (docs/models/global-sensitivity.md)")
    macros: dict[str, dict] = Field(default_factory=dict, description="fixed parameters of design macros")
    metric_params: dict[str, dict] = Field(default_factory=dict, description="parameters of derived metrics (e.g. pressure-margin allowances)")
    record: list[str] = Field(default_factory=list, description="extra metrics to store for every design")
    method: Method = Field(default_factory=Method)
    ipa_table: bool = Field(False, description="tabulated IPA properties (about 25x faster, checked in docs/models/optimise.md)")
    reference: dict[str, float] = Field(default_factory=dict, description="variable values of an existing design to evaluate first")
    sens_step: float = Field(0.05, gt=0, le=0.5, description="one-at-a-time step as a fraction of the variable range")
    verify: Verify | None = None

    @model_validator(mode="after")
    def _check(self):
        paths = [v.path for v in self.variables]
        if len(set(paths)) != len(paths):
            raise ValueError("duplicate variable path: " + ", ".join(p for p in set(paths) if paths.count(p) > 1))
        if not self.variables:
            raise ValueError("a study needs at least one variable")
        for n, c in self.cases.items():
            bad = set(c) - set(CASE_KEYS)
            if bad:
                raise ValueError(f"case {n}: only {CASE_KEYS} may differ between cases. Found {sorted(bad)}")
        if self.stated_ranges and self.cases:
            raise ValueError("give cases or stated_ranges: the corners of the ranges are the cases")
        for r in self.reference:
            if r not in paths:
                raise ValueError(f"reference: {r} is not a study variable")
        return self

    @classmethod
    def from_yaml(cls, path):
        p = Path(path)
        if not p.is_file():
            raise ValueError(f"{path}: no such file")
        try:
            d = yaml.safe_load(p.read_text(encoding="utf-8"))
        except yaml.YAMLError as e:
            raise ValueError(f"{path}: not valid YAML ({str(e).splitlines()[0] if str(e) else e}, quote text that contains a colon)") from None
        if not isinstance(d, dict):
            raise ValueError(f"{path}: not a study spec (expected a mapping)")
        if isinstance(d.get("base"), str):
            b = Path(d["base"])
            for cand in ([b] if b.is_absolute() else [p.parent / b, ROOT / b]):
                if cand.is_file():
                    d["base"] = str(cand)
                    break
        from pydantic import ValidationError
        try:
            return cls.model_validate(d)
        except ValidationError as e:
            raise ValueError(f"{path}: " + _fmt(e)) from None

    def to_yaml(self):
        return yaml.safe_dump(self.model_dump(mode="json", exclude_defaults=False), sort_keys=False)

    def base_dict(self):
        if isinstance(self.base, dict):
            d = yaml.safe_load(yaml.safe_dump(self.base))
        elif self.base:
            p = Path(self.base)
            p = p if p.is_absolute() else ROOT / p
            if not p.is_file():
                raise ValueError(f"base config {self.base}: no such file")
            d = yaml.safe_load(p.read_text(encoding="utf-8"))
        else:
            raise ValueError("the spec has no base config")
        for k, v in self.set.items():
            set_path(d, k, v)
        return d


def _fmt(e):
    return "; ".join(f"{'.'.join(str(x) for x in err['loc']) or 'spec'}: {err['msg']}" for err in e.errors())


# --- config paths ------------------------------------------------------------------------------------------------------

def get_path(d, path):
    for seg in path.split("."):
        d = d[int(seg)] if isinstance(d, list) else d[seg]
    return d


BELL = {f"chamber.{k}" for k in ("eps", "l_frac", "theta_n_deg", "theta_e_deg", "r2_over_rt", "divergent", "alpha_deg")}


def set_path(d, path, value):
    segs = path.split(".")
    for i, seg in enumerate(segs[:-1]):
        nxt = d[int(seg)] if isinstance(d, list) else d.get(seg)
        if nxt is None:
            if isinstance(d, list):
                raise ValueError(f"path {path}: no list entry {seg}")
            nxt = d[seg] = {}
        d = nxt
    if isinstance(d, list):
        d[int(segs[-1])] = value
    else:
        old = d.get(segs[-1])
        d[segs[-1]] = value
        if path in BELL and old != value and d.get("lambda_div") is not None:
            d["lambda_div"] = None          # the stored shape loss belongs to the bell it was worked out for


_SCHEMA = None


def _variants(node, defs):
    if "$ref" in node:
        return _variants(defs[node["$ref"].rsplit("/", 1)[1]], defs)
    out = []
    for k in ("anyOf", "allOf", "oneOf"):
        for n in node.get(k, []):
            out += _variants(n, defs)
    return out or [node]


def check_path(path):
    """None if `path` is a field of EngineConfig, else the reason it is not. Also returns the node types for numeric checks."""
    global _SCHEMA
    if _SCHEMA is None:
        from bsep_sim.engine.config import EngineConfig
        _SCHEMA = EngineConfig.model_json_schema()
    nodes = _variants(_SCHEMA, _SCHEMA.get("$defs", {}))
    for seg in path.split("."):
        nxt = []
        for n in nodes:
            if seg.isdigit() and "items" in n:
                nxt += _variants(n["items"], _SCHEMA["$defs"])
            elif not seg.isdigit() and seg in n.get("properties", {}):
                nxt += _variants(n["properties"][seg], _SCHEMA["$defs"])
        if not nxt:
            return f"{path}: unknown config path (no '{seg}' there; `bsep schema` lists every field)"
        nodes = nxt
    return None if any(n.get("type") in ("number", "integer", None) or "enum" in n for n in nodes) else f"{path}: not a number or choice"


def check_variable_path(v: Variable, macros):
    if v.path.startswith("@"):
        name, _, par = v.path[1:].partition(".")
        m = macros.get(name)
        if m is None:
            return f"variable {v.path}: unknown macro '{name}'; available: {sorted(macros)}"
        if par not in m.params:
            return f"variable {v.path}: macro '{name}' has no parameter '{par}'; it has {sorted(m.params)}"
        return None
    for pat, why in BLOCKED:
        if re.match(pat, v.path):
            return f"variable {v.path}: not allowed, {why}. The optimiser may only choose design variables"
    return check_path(v.path)
