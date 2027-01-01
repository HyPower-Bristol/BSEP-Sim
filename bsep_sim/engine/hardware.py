# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Fixed hardware ("as-built engine file") for test-day prediction (docs/models/test-day.md).

A `Hardware` is a design frozen at one moment: contour (parametric from the config, or an imported x, r table),
cooling channels, liner, injector CdA of each side, line and orifice losses, the silica-layer assumption, the stand
and the limits with their sources, and the as-built measurements made since (throat diameter, cold-flow CdA,
jacket dp against flow). It is saved and loaded as YAML. Nothing here predicts a fire: bsep_sim.engine.offdesign
does that on a Hardware.

Rules held here:
  * every number carries its origin (`source` strings, or `designed` vs `measured`);
  * a designed CdA is the design flow over the mass flux of the injector sizing at the design point: sqrt(2 rho dp) for a liquid, the
    two-phase flux of bsep_sim.injector.n2o for N2O, so one injector has one area;
  * a measured CdA in a cold-flow fluid is carried to the propellant by the held model factor F
    (F = 1.000-1.003 for the held model); no hot-flow Reynolds or back-pressure effect is modelled;
  * limits are values with a cited source; where no source is held the limit is None and the check reports UNVALIDATED.
"""
from __future__ import annotations

import csv
import hashlib
import io
import json
import math
from pathlib import Path
from typing import Literal

import numpy as np
import yaml
from pydantic import BaseModel, ConfigDict, Field, model_validator

from bsep_sim.engine.config import Chamber, EngineConfig
from bsep_sim.engine.migrate import HARDWARE_VERSION, notice, upgrade
from bsep_sim.textio import load_yaml, read_user_text

P_STD = 101325.0
FORMAT = "bsep-as-built-engine/1"


class _M(BaseModel):
    model_config = ConfigDict(extra="forbid")


# --- fluids ------------------------------------------------------------------------------------------------------

def density(fluid: str, T: float, p: float) -> float:
    """Liquid density [kg/m3] of a propellant or test fluid at T [K], p [Pa] (the same models the march uses)."""
    f = fluid.upper()
    if f == "IPA":
        from bsep_sim.props import ipa
        T = ipa.check_cold(T)
        return float(ipa.state_Tp(T, p, allow_extrapolation=True).rho)
    if f in ("LOX", "O2", "OXYGEN"):
        from bsep_sim.props import oxygen
        return float(oxygen.state_Tp(T, p, allow_extrapolation=True).rho)
    if f == "N2O":                      # below its vapour pressure the liquid left after boiling, never the vapour
        from bsep_sim.props import n2o
        return float(n2o.liquid(T, p).rho)
    import CoolProp.CoolProp as CP
    from bsep_sim.props.fluids import COOLPROP
    name = COOLPROP.get(f)
    if name is None:
        raise ValueError(f"no density model for fluid {fluid!r} (IPA, LOX, WATER, ETHANOL, METHANE, RP1, N2O, N2)")
    return float(CP.PropsSI("D", "T", T, "P", p, name))


def orifice_flow(cda: float, rho: float, dp: float) -> float:
    """Incompressible orifice: mdot = CdA sqrt(2 rho dP)."""
    if not (cda > 0 and rho > 0 and dp >= 0):
        raise ValueError("orifice_flow needs CdA > 0, rho > 0, dp >= 0")
    return cda * math.sqrt(2.0 * rho * dp)


def orifice_dp(cda: float, rho: float, mdot: float) -> float:
    """dP = (mdot / CdA)^2 / (2 rho)."""
    if not (cda > 0 and rho > 0 and mdot >= 0):
        raise ValueError("orifice_dp needs CdA > 0, rho > 0, mdot >= 0")
    return (mdot / cda) ** 2 / (2.0 * rho)


def n2o_model(cfg) -> str:
    """The two-phase flux model the injector of this config is sized with."""
    return getattr(cfg.orifice_injector, "n2o_model", None) or getattr(cfg.injector, "n2o_model", None) or "nhne"


# --- schema ------------------------------------------------------------------------------------------------------

class CdAValue(_M):
    """An injector-circuit CdA, m2 (total of all elements of the circuit)."""
    value: float = Field(gt=0, description="m2")
    kind: str = Field("designed", description="'designed' (design flow / sqrt(2 rho dp)) or 'measured' (cold flow)")
    fluid: str = Field("", description="fluid it was measured or designed for")
    T: float | None = Field(None, gt=0, description="fluid temperature, K")
    dp: float | None = Field(None, gt=0, description="pressure drop it applies at, Pa (measured: the point or mean)")
    source: str = ""

    @model_validator(mode="after")
    def _kind(self):
        if self.kind not in ("designed", "measured"):
            raise ValueError("CdAValue.kind must be 'designed' or 'measured'")
        return self


class JacketDpPoint(_M):
    mdot: float = Field(gt=0, description="jacket flow, kg/s")
    dp: float = Field(gt=0, description="measured jacket pressure drop, Pa")
    fluid: str = "WATER"
    T: float = Field(293.15, gt=0, description="fluid temperature, K")
    p: float = Field(2e5, gt=0, description="jacket mean absolute pressure, Pa (cold-flow properties only)")


ChannelValue = float | list[tuple[float, float]] | None


class AsBuilt(_M):
    """Measurements made on the as-built part. Anything left None is taken from the design."""
    throat_diameter: float | None = Field(None, gt=0, description="measured throat diameter, m")
    throat_source: str = ""
    channel_width: ChannelValue = Field(None, description="measured channel width, m: one value (the same everywhere) or "
                                        "[(x m from the throat, + downstream, width m), ...] per station")
    channel_height: ChannelValue = Field(None, description="measured channel height (radial depth), m, as channel_width")
    wall_thickness: ChannelValue = Field(None, description="measured hot-wall (liner) thickness between gas and channel, m, "
                                         "as channel_width")
    roughness_ra: ChannelValue = Field(None, description="measured channel-surface Ra, m (not um), as channel_width. The "
                                       "march takes one Ra, so a per-station list is averaged (flagged)")
    roughness_kind: Literal["line", "areal_filtered", "areal"] | None = Field(None, description="what roughness_ra was measured as, see cooling.ra_kind. None = not known")
    channel_circuit: int = Field(0, ge=0, description="which cooling circuit the channel measurements belong to")
    channel_source: str = ""
    cda_fuel: CdAValue | None = None
    cda_ox: CdAValue | None = None
    cda_water_to_propellant: float = Field(1.0, gt=0, description="F: propellant CdA = F x water CdA (held model, "
                                           "1.000-1.003, no hot-flow test of it)")
    jacket_dp: list[JacketDpPoint] = Field(default_factory=list, description="measured jacket dp against flow")
    notes: str = ""

    @model_validator(mode="after")
    def _channels(self):
        for k in ("channel_width", "channel_height", "wall_thickness", "roughness_ra"):
            v = getattr(self, k)
            if isinstance(v, list):
                if len(v) < 2:
                    raise ValueError(f"{k}: a per-station list needs at least 2 stations")
                if any(b[0] <= a[0] for a, b in zip(v, v[1:])):
                    raise ValueError(f"{k}: station x must increase")
                if any(not y > 0 for _, y in v):
                    raise ValueError(f"{k}: values must be > 0")
            elif v is not None and not v > 0:
                raise ValueError(f"{k} must be > 0")
        return self

    @property
    def has_channels(self) -> bool:
        return any(getattr(self, k) is not None for k in ("channel_width", "channel_height", "wall_thickness", "roughness_ra"))


FUEL_HOLD_MIN = 2.0          # s, the fuel flows at least this long after the oxidiser closes at cut-off (AEL stand limits)


class Stand(_M):
    """Test-stand interface limits, absolute pressures. Defaults: AEL Race2Space ICD AEDN-1904 issue 2."""
    name: str = "AEL J1 (ICD AEDN-1904 issue 2)"
    p_fuel_max: float = Field(90e5 + P_STD, gt=0, description="max fuel delivery pressure, Pa abs")
    p_ox_max: float = Field(90e5 + P_STD, gt=0, description="max oxidiser delivery pressure, Pa abs")
    mdot_fuel_max: float | None = Field(1.4, gt=0, description="kg/s")
    mdot_ox_max: float | None = Field(3.0, gt=0, description="kg/s")
    fuel_tank_L: float | None = Field(11.5, gt=0, description="usable fuel volume, L (9 kg of IPA)")
    ox_tank_L: float | None = Field(157.0, gt=0, description="usable oxidiser volume, L")
    fuel_start_stop_kg: float = Field(1.0, ge=0, description="fuel lost to start, stop and purge")
    thrust_max: float | None = Field(10000.0, gt=0, description="N, thrust table (ICD p2)")
    source: dict[str, str] = Field(default_factory=lambda: {
        "p_fuel_max": "AEL ICD AEDN-1904 issue 2 p9: 90 bar(g) IPA, less at high flow (its Figure 9)",
        "p_ox_max": "AEL ICD AEDN-1904 issue 2 p8: 90 bar(g) LOx",
        "mdot_fuel_max": "AEL ICD AEDN-1904 issue 2 p9, Figure 9: J1 1.4 kg/s IPA at zero delivery pressure, falling to zero at 92 bar(g)",
        "mdot_ox_max": "AEL ICD AEDN-1904 issue 2 p8: 3 kg/s LOx",
        "fuel_tank_L": "AEL ICD AEDN-1904 issue 2 p9: 9 kg of IPA on J1, 11.5 L at 780 kg/m3",
        "ox_tank_L": "AEL ICD AEDN-1904 issue 2 p8: 180 kg of LOx, 157 L at 1150 kg/m3",
        "thrust_max": "AEL ICD AEDN-1904 issue 2 p2: thrust levels up to 10 kN"})


class Limits(_M):
    """Hardware limits. Each value is None when no source is held (the check then reports UNVALIDATED, never passes)."""
    T_wg_caution: float | None = Field(None, gt=0, description="K, hot-wall: above this the result leaves the held "
                                       "material data (UNVALIDATED beyond)")
    T_wg_limit: float | None = Field(None, gt=0, description="K, hot-wall hard limit")
    T_wg_ceiling: float | None = Field(None, gt=0, description="K, hot-wall bound of a liner without a strength limit (melting, or the "
                                       "design's own number): above it fails, below it reads NOT CHECKED")
    T_wc_limit: float | None = Field(None, gt=0, description="K, coolant-side wall (coking / boiling limit)")
    T_coolant_out_limit: float | None = Field(None, gt=0, description="K, coolant bulk outlet")
    pc_max: float | None = Field(None, gt=0, description="Pa, rated chamber pressure")
    chf_margin_min: float = Field(1.0, gt=0, description="minimum CHF / coolant heat flux (Meyer 1998)")
    chf_margin_caution: float = Field(1.2, gt=0, description="Meyer 1998 in-sample scatter +-20 %")
    separation_margin: float = Field(1.2, gt=0, description="pe / p_sep: SP-8120 sec 3.1.2.1.3 margin rule (20 %)")
    wall_2d_offset: float = Field(0.0, description="K added to the 1-D hot-wall result (2-D section offset, 0 = none). The hotter of this and the 2-D wall section counts")
    source: dict[str, str] = Field(default_factory=dict)


class Design(_M):
    """The design point the hardware was frozen at (for scaling guesses and the record)."""
    pc: float
    of: float
    eta_cstar: float
    mdot_fuel: float
    mdot_ox: float
    thrust: float | None = None
    p_jacket_out: float | None = None
    T_jacket_out: float | None = None
    dp_jacket: float | None = None
    dp_lines_fuel: float = 0.0
    dp_lines_ox: float = 0.0
    dp_orifice_fuel: float = 0.0
    dp_orifice_ox: float = 0.0
    rho_fuel_inj: float | None = None
    rho_ox_inj: float | None = None


class Hardware(_M):
    format: str = FORMAT
    schema_version: int = Field(HARDWARE_VERSION, ge=1, le=HARDWARE_VERSION, description="file schema version (bsep_sim.engine.migrate)")
    name: str
    config: EngineConfig = Field(description="frozen design: contour, channels, liner, gas-side basis, losses")
    r_t: float = Field(gt=0, description="design throat radius, m")
    design: Design
    cda_fuel: CdAValue | None = None
    cda_ox: CdAValue | None = None
    k_lines_fuel: float = Field(0.0, ge=0, description="engine-side line loss coefficient, Pa / (kg/s)^2")
    k_lines_ox: float = Field(0.0, ge=0, description="same, oxidiser")
    orifice_cda_fuel: float | None = Field(None, gt=0, description="fixed orifice between jacket outlet and injector, "
                                           "m2 (None = none)")
    orifice_cda_ox: float | None = Field(None, gt=0, description="m2")
    silica_thickness: float | None = Field(None, gt=0, description="m: the PDMS silica layer ASSUMED when pdms is on")
    silica_conductivity: float = Field(0.62, gt=0, description="W/(m K), Agena porous SiO2")
    closeout_thickness: float | None = Field(None, gt=0, description="m, channel closeout (start-up transient)")
    stand: Stand = Field(default_factory=Stand)
    limits: Limits = Field(default_factory=Limits)
    as_built: AsBuilt = Field(default_factory=AsBuilt)
    notes: str = ""
    frozen_from: str = ""

    # --- derived ------------------------------------------------------------------------------------------------
    @property
    def throat_area_design(self) -> float:
        return math.pi * self.r_t ** 2

    @property
    def throat_area(self) -> float:
        """m2: measured throat if given, else design."""
        d = self.as_built.throat_diameter
        return math.pi * d * d / 4.0 if d else self.throat_area_design

    @property
    def throat_basis(self) -> str:
        return ("measured throat diameter " + f"{self.as_built.throat_diameter * 1e3:.3f} mm "
                + (f"({self.as_built.throat_source})" if self.as_built.throat_source else "")
                if self.as_built.throat_diameter else f"design throat diameter {2e3 * self.r_t:.3f} mm")

    def effective_cda(self, side: str):
        """(CdA m2 or None, provenance string). `side` is 'fuel' or 'ox'. A measured value replaces the designed one."""
        m = getattr(self.as_built, f"cda_{side}")
        if m is not None:
            F = self.as_built.cda_water_to_propellant if m.fluid.upper() in ("WATER", "") else 1.0
            note = (f"measured {m.fluid or 'cold-flow'} CdA {m.value * 1e6:.2f} mm2"
                    + (f" at {m.T:.0f} K" if m.T else "") + (f" x F {F:g} to propellant" if F != 1.0 else "")
                    + (f" ({m.source})" if m.source else ""))
            return m.value * F, note
        d = getattr(self, f"cda_{side}")
        if d is None:
            return None, "no CdA (none designed or measured)"
        old = side == "ox" and any("injector" in x for x in self.old_n2o_area())
        return d.value, f"{d.kind} CdA {d.value * 1e6:.2f} mm2 ({d.source or d.kind})" + (". NOT CHECKED: earlier N2O formula, freeze it again" if old else "")

    def old_n2o_area(self, injector=True) -> list[str]:
        """Doubts about areas for N2O that an earlier version froze. The density of the vapour made them about three times too large, the
        liquid formula up to a fifth too small. The file is never changed. injector False: the injector area in use comes from a measurement."""
        o, d, out = self.config.operating, self.design, []
        if o.oxidizer != "N2O" or o.ox_T is None:
            return out
        from bsep_sim.injector import n2o
        c = self.cda_ox
        if injector and self.as_built.cda_ox is None and c is not None and c.kind == "designed" and c.dp and "two-phase" not in c.source:
            now = d.mdot_ox / n2o.flux(n2o_model(self.config), o.ox_T, d.pc + c.dp, d.pc, boil=True)
            carried = c.source.startswith("carried")            # sized for another design, so this one cannot give the area
            if carried or abs(c.value / now - 1.0) > 0.01:
                out.append(("oxidiser injector", c.value, None if carried else now))
        if self.orifice_cda_ox and d.dp_orifice_ox > 0:
            now = d.mdot_ox / math.sqrt(2.0 * density("N2O", o.ox_T, o.ox_p or o.pc * 1.2) * d.dp_orifice_ox)
            if abs(self.orifice_cda_ox / now - 1.0) > 0.01:
                out.append(("oxidiser orifice", self.orifice_cda_ox, now))
        return [f"NOT CHECKED: the {name} area in this hardware file ({v * 1e6:.2f} mm2) was frozen by an earlier version with another N2O formula. "
                + ("" if now is None else f"The same design gives {now * 1e6:.2f} mm2 now. ") + "Freeze it again" for name, v, now in out]

    def as_built_config(self):
        """(EngineConfig, notes): the frozen config with the measured channel width, height, wall thickness and Ra of the as-built
        block written into the cooling circuit `channel_circuit`; a single value replaces all three stations, a per-station list
        becomes the Station3 `points` table (x / r_t). Nothing measured: the frozen config itself and no notes."""
        ab = self.as_built
        if not ab.has_channels or self.config.cooling is None:
            return self.config, []
        from bsep_sim.engine.config import EngineConfig
        d = self.config.model_dump()
        if ab.channel_circuit >= len(d["cooling"]):
            raise ValueError(f"as_built.channel_circuit {ab.channel_circuit}: the hardware has {len(d['cooling'])} cooling circuit(s)")
        k = d["cooling"][ab.channel_circuit]
        rt = self.r_t
        notes = []
        src = f" ({ab.channel_source})" if ab.channel_source else ""
        for field_, key in (("channel_width", "width"), ("channel_height", "height"), ("wall_thickness", "wall")):
            v = getattr(ab, field_)
            if v is None:
                continue
            if isinstance(v, list):
                pts = [[x / rt, y] for x, y in v]
                k[key] = dict(chamber=v[0][1], throat=float(np.interp(0.0, [a for a, _ in v], [b for _, b in v])), exit=v[-1][1], points=pts)
                notes.append(f"as-built {key}: {len(v)} measured stations {min(y for _, y in v) * 1e3:.3f}-{max(y for _, y in v) * 1e3:.3f} mm "
                             f"(held beyond the ends){src}")
            else:
                k[key] = dict(chamber=v, throat=v, exit=v, points=None)
                notes.append(f"as-built {key} {v * 1e3:.3f} mm everywhere{src}")
        if ab.roughness_ra is not None:
            v = ab.roughness_ra
            ra = float(np.mean([y for _, y in v])) if isinstance(v, list) else float(v)
            k["ra"], k["ra_kind"] = ra, ab.roughness_kind
            notes.append(f"as-built Ra {ra * 1e6:.2f} um" + (" (mean of the per-station list: the march takes one Ra)" if isinstance(v, list) else "") + src)
        return EngineConfig.model_validate(d), notes

    def fingerprint(self) -> str:
        return hashlib.sha1(json.dumps(self.model_dump(mode="json"), sort_keys=True).encode()).hexdigest()[:16]

    def with_as_built(self, **kw) -> "Hardware":
        """Copy with as-built measurements replaced (the frozen design is untouched)."""
        return self.model_copy(update=dict(as_built=self.as_built.model_copy(update=kw)))

    # --- file ---------------------------------------------------------------------------------------------------
    def save(self, path) -> Path:
        p = Path(path)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text("# BSEP-Sim as-built engine file (bsep_sim.engine.hardware). Edit the as_built block after\n"
                     "# measuring. The frozen design block is the record of what was built.\n"
                     + yaml.safe_dump(self.model_dump(mode="json"), sort_keys=False, default_flow_style=None,
                                      width=120), encoding="utf-8")
        return p

    @classmethod
    def load(cls, path) -> "Hardware":
        from pydantic import ValidationError

        from bsep_sim.engine.io import ConfigError, format_validation_error
        p = Path(path)
        if not p.is_file():
            raise ConfigError(f"{path}: no such file")
        try:
            data = load_yaml(read_user_text(p))
        except yaml.YAMLError as e:
            raise ConfigError(f"{path}: not valid YAML: {e}") from e
        if not isinstance(data, dict) or data.get("format") != FORMAT:
            raise ConfigError(f"{path}: not an as-built engine file (format {FORMAT!r} missing)")
        data, changes = upgrade(data)
        notice(p, changes)
        try:
            return cls.model_validate(data)
        except ValidationError as e:
            raise ConfigError(f"{path}: {e.error_count()} problem(s)\n{format_validation_error(e)}") from e


# --- contour import ----------------------------------------------------------------------------------------------

def _check_contour(a: np.ndarray, path) -> np.ndarray:
    if len(a) < 10:
        raise ValueError(f"{path}: need at least 10 (x, r) rows, found {len(a)}")
    if np.any(np.diff(a[:, 0]) <= 0):
        raise ValueError(f"{path}: x must increase strictly")
    if np.any(a[:, 1] <= 0):
        raise ValueError(f"{path}: r must be > 0")
    i = int(np.argmin(a[:, 1]))
    if i in (0, len(a) - 1):
        raise ValueError(f"{path}: minimum radius at an end point. The contour must run injector to exit through a throat")
    if a[0, 1] < a[i, 1] * 1.05 or a[-1, 1] < a[i, 1] * 1.05:
        raise ValueError(f"{path}: chamber and exit radii must exceed the throat radius")
    return a


def read_contour_csv(path, unit: str = "m") -> np.ndarray:
    """Hot-wall contour from a CSV with columns x, r (any header names containing x and r; or two bare columns).
    unit: 'm', 'mm' or 'in'. Returns an (n, 2) array, x increasing. The throat (minimum radius) is re-zeroed to x = 0 later."""
    scale = {"m": 1.0, "mm": 1e-3, "in": 0.0254}.get(unit)
    if scale is None:
        raise ValueError("unit of a CSV must be 'm', 'mm' or 'in'")
    rows = []
    for ln in csv.reader(io.StringIO(read_user_text(path))):
        if not ln or ln[0].lstrip().startswith("#"):
            continue
        try:
            rows.append((float(ln[0]), float(ln[1])))
        except (ValueError, IndexError):
            if rows:
                raise ValueError(f"{path}: non-numeric row {ln}")
    return _check_contour(np.array(rows) * scale, path)


def read_contour_file(path, unit: str = "m", **dxf_kw) -> np.ndarray:
    """Hot-wall contour from a CSV (x, r) or an ASCII DXF (LINE, LWPOLYLINE, POLYLINE, ARC, SPLINE; see
    bsep_sim.geometry.export.read_dxf_contour for what it accepts and the errors it gives), by the file suffix. unit: 'm',
    'mm', 'in' (CSV) or 'm', 'mm', 'in', 'auto' (DXF; auto reads $INSUNITS and fails if the header has none)."""
    p = Path(path)
    if not p.is_file():
        raise ValueError(f"{path}: no such file")
    if p.suffix.lower() == ".dxf":
        from bsep_sim.geometry.export import read_dxf_contour
        return _check_contour(read_dxf_contour(p, unit=unit, **dxf_kw), path)
    return read_contour_csv(p, unit)


def throat_curvature_radius(xr: np.ndarray) -> float:
    """Local radius of curvature at the throat, 1/(2a) from a parabola r = r_t + a x^2 fitted over |x| <= 0.6 r_t
    (symmetric about the minimum). Bartz's r_curv; a fit to the points given, not a design value."""
    x, r = xr[:, 0], xr[:, 1]
    i = int(np.argmin(r))
    rt = r[i]
    sel = (x - x[i] <= 0.0) & (x - x[i] >= -0.6 * rt)          # upstream (convergent) side, as r1_over_rt
    if sel.sum() < 4:
        raise ValueError("too few contour points near the throat to fit its curvature")
    xx = x[sel] - x[i]
    A = np.column_stack([np.ones_like(xx), xx * xx])
    c = np.linalg.lstsq(A, r[sel], rcond=None)[0]
    if not c[1] > 0:
        raise ValueError("throat curvature fit failed (contour not convex at its minimum)")
    return float(1.0 / (2.0 * c[1]))


def _imported_chamber(xr: np.ndarray, base: Chamber | None) -> Chamber:
    """A Chamber block for an imported contour. The parametric fields are placeholders derived from the table and are
    not used (analysis.build_contour takes contour_xr); eps, contraction, r_t and L* are real values from the table."""
    x, r = xr[:, 0], xr[:, 1]
    i = int(np.argmin(r))
    rt = float(r[i])
    xs = x - x[i]
    rc, re = float(r[0]), float(r[-1])
    vol = float(np.trapezoid(math.pi * r[: i + 1] ** 2, xs[: i + 1]))
    l_star = vol / (math.pi * rt ** 2)
    alpha = math.degrees(math.atan((re - rt) / max(xs[-1], 1e-9)))
    return Chamber(r_t=rt, eps=(re / rt) ** 2, contraction=(rc / rt) ** 2, l_star=l_star, theta_conv_deg=30.0,
                   r_cu_over_rt=0.0, r1_over_rt=throat_curvature_radius(xr) / rt, r2_over_rt=0.382,
                   divergent="cone", alpha_deg=min(max(alpha, 1.0), 60.0),
                   contour_xr=[(float(a), float(b)) for a, b in xr])


def import_contour(cfg: EngineConfig, path, unit: str | None = None, **dxf_kw) -> EngineConfig:
    """The design with its gas-side wall replaced by the one in a CSV or DXF file. Throat, area ratio, contraction and L* are read from the file
    and thrust follows from them. unit None: millimetres for a CSV, the drawing's own unit for a DXF."""
    unit = unit or ("auto" if Path(path).suffix.lower() == ".dxf" else "mm")
    ch = _imported_chamber(read_contour_file(path, unit, **dxf_kw), cfg.chamber)
    d = cfg.model_dump()
    d["chamber"] = {**ch.model_dump(), "contour_file": Path(path).name}
    return EngineConfig.model_validate(d)


# --- freeze -----------------------------------------------------------------------------------------------------

def _design_analysis(cfg: EngineConfig):
    from bsep_sim.engine.analysis import analyze
    from bsep_sim.engine.offdesign import IPATableWide
    if cfg.cooling is None:
        return analyze(cfg.model_copy(update=dict(losses=None)), run_regen=False)
    try:
        return analyze(cfg, ipa_table=IPATableWide)
    except (ValueError, RuntimeError):
        return analyze(cfg)


def freeze(source, *, name: str | None = None, contour_csv=None, contour_unit: str = "m",
           cda_fuel: float | CdAValue | None = None, cda_ox: float | CdAValue | None = None,
           as_built: AsBuilt | None = None, stand: Stand | None = None, limits: Limits | None = None,
           silica_thickness: float | None = None, closeout_thickness: float | None = None,
           design_result=None, notes: str = "") -> Hardware:
    """Freeze a design into a Hardware. `source` is an EngineConfig or an EngineResult (its config and, if it has a
    regen result, its jacket numbers are used; otherwise the design point is analysed here).

    contour_csv: import a hot-wall contour (CSV x, r or an ASCII DXF) instead of the parametric one. The throat radius, area ratio,
    contraction and L* in the stored config are then those of the table.
    cda_fuel / cda_ox: m2 (or CdAValue). None = designed from the config's feed block (design flow over
    sqrt(2 rho dp_inj), dp_inj = dp_inj_over_pc x Pc, rho at the injector inlet, or over the two-phase flux for N2O); None without a feed block = unknown
    (predictions then need the jacket outlet pressure from the crew)."""
    from bsep_sim.engine.analysis import EngineResult
    res = source if isinstance(source, EngineResult) else design_result
    cfg = source.config if isinstance(source, EngineResult) else source
    if not isinstance(cfg, EngineConfig):
        raise TypeError("freeze needs an EngineConfig or an EngineResult")
    if contour_csv is not None:
        xr = read_contour_file(contour_csv, contour_unit)
        cfg = cfg.model_copy(update=dict(chamber=_imported_chamber(xr, cfg.chamber)))
        res = None
    if res is None or (cfg.cooling is not None and getattr(res, "circuits", None) is None):
        res = _design_analysis(cfg)
    o, f = cfg.operating, cfg.feed
    r_t = float(res.contour.r_t)
    mf, mo = float(res.mdot_fuel), float(res.mdot_ox)
    c0 = res.circuits[0] if getattr(res, "circuits", None) else None
    p_out = T_out = dpj = rho_f = None
    if o.fuel_water:
        raise ValueError("fixed-hardware models are not available for water-blend fuels (no honest blend density)")
    if "USER" in (o.fuel, o.oxidizer):
        raise ValueError("fixed-hardware models are not available for user-defined propellants (no density model over temperature and pressure)")
    if c0 is not None and c0["cfg"].coolant in ("IPA", "ETHANOL", "METHANE", "RP1"):
        p_out, T_out, dpj = float(c0["p_out"]), float(c0["T_out"]), float(c0["p_in"] - c0["p_out"])
        rho_f = density(o.fuel, T_out, p_out)
    elif c0 is None or c0["cfg"].coolant == "WATER":
        rho_f = density(o.fuel, o.fuel_T, max(o.pc * 1.2, 1e5))
    ox_T = o.ox_T if o.ox_T is not None else 90.17
    rho_o = density("LOX" if o.oxidizer == "LOX" else "N2O", ox_T, o.ox_p or o.pc * 1.2)
    if c0 is not None and c0["cfg"].coolant == "LOX":
        rho_o = density("LOX", float(c0["T_out"]), float(c0["p_out"]))

    def _cda(given, mdot, dp_ratio, rho, side):
        if isinstance(given, CdAValue):
            return given
        if given is not None:
            return CdAValue(value=float(given), kind="designed", source="given")
        if f is None:
            return None
        if rho is None:
            raise ValueError(f"the injector flow area of the {side} side needs a jacket that carries the fuel. This one carries {c0['cfg'].coolant}")
        dp = dp_ratio * o.pc
        if side == "ox" and o.oxidizer == "N2O":
            from bsep_sim.injector import n2o
            m = n2o_model(cfg)
            G = n2o.flux(m, ox_T, o.pc + dp, o.pc, boil=True)
            return CdAValue(value=mdot / G, kind="designed", fluid="N2O", T=ox_T, dp=dp,
                            source=f"design flow {mdot:.4g} kg/s, dp {dp / 1e5:.3g} bar = {dp_ratio:g} Pc, two-phase N2O flux {G:.0f} kg/m2 s ({m.upper()})")
        return CdAValue(value=mdot / math.sqrt(2.0 * rho * dp), kind="designed",
                        fluid=o.fuel if side == "fuel" else o.oxidizer,
                        dp=dp, source=f"design flow {mdot:.4g} kg/s, dp {dp / 1e5:.3g} bar = {dp_ratio:g} Pc, rho {rho:.1f} kg/m3")

    cf = _cda(cda_fuel, mf, f.dp_inj_over_pc_fuel if f else 0, rho_f, "fuel")
    co = _cda(cda_ox, mo, f.dp_inj_over_pc_ox if f else 0, rho_o, "ox")
    st = stand
    if st is None:
        st = Stand()
        if f is not None:
            st = Stand(name="from the config feed block", p_fuel_max=f.p_fuel_delivery, p_ox_max=f.p_ox_delivery,
                       mdot_fuel_max=f.mdot_fuel_max, mdot_ox_max=f.mdot_ox_max,
                       source={"p_fuel_max": "config feed.p_fuel_delivery (design delivery pressure, stand confirmation "
                                             "may be pending)",
                               "p_ox_max": "config feed.p_ox_delivery",
                               "mdot_fuel_max": "config feed.mdot_fuel_max", "mdot_ox_max": "config feed.mdot_ox_max",
                               "fuel_tank_L": "AEL ICD AEDN-1904 issue 2 p9: 9 kg of IPA", "ox_tank_L": "AEL ICD AEDN-1904 issue 2 p8: 180 kg of LOx",
                               "thrust_max": "AEL ICD AEDN-1904 issue 2 p2"})
    lim = limits if limits is not None else default_limits(cfg)
    dk = dict(pc=o.pc, of=o.of, eta_cstar=o.eta_cstar, mdot_fuel=mf, mdot_ox=mo, thrust=float(res.thrust),
              p_jacket_out=p_out, T_jacket_out=T_out, dp_jacket=dpj, rho_fuel_inj=rho_f, rho_ox_inj=rho_o)
    k_lf = k_lo = 0.0
    orif_f = orif_o = None
    if f is not None:
        dk.update(dp_lines_fuel=f.dp_lines_fuel, dp_lines_ox=f.dp_lines_ox, dp_orifice_fuel=f.dp_orifice_fuel,
                  dp_orifice_ox=f.dp_orifice_ox)
        k_lf, k_lo = f.dp_lines_fuel / mf ** 2, f.dp_lines_ox / mo ** 2
        if f.dp_orifice_fuel > 0:
            orif_f = mf / math.sqrt(2.0 * rho_f * f.dp_orifice_fuel)
        if f.dp_orifice_ox > 0:
            orif_o = mo / math.sqrt(2.0 * rho_o * f.dp_orifice_ox)
    sil = silica_thickness
    if sil is None and cfg.deposit is not None:
        sil = cfg.deposit.thickness
    co_t = closeout_thickness or (cfg.structures.closeout_thickness if cfg.structures else None) or \
        (cfg.transient.closeout_thickness if cfg.transient else None)
    return Hardware(name=name or cfg.name, config=cfg, r_t=r_t, design=Design(**dk), cda_fuel=cf, cda_ox=co,
                    k_lines_fuel=k_lf, k_lines_ox=k_lo, orifice_cda_fuel=orif_f, orifice_cda_ox=orif_o,
                    silica_thickness=sil, silica_conductivity=cfg.deposit.conductivity if cfg.deposit else 0.62,
                    closeout_thickness=co_t, stand=st, limits=lim, as_built=as_built or AsBuilt(), notes=notes,
                    frozen_from=(f"{cfg.name}. Design point Pc {o.pc / 1e5:g} bar, O/F {o.of:g}"
                                 + (". Imported contour" if contour_csv else "")))


def default_limits(cfg: EngineConfig) -> Limits:
    """Limits for a liner, each with its source. IN718: 1033 K is the top of every held IN718 creep, rupture and LCF
    dataset (docs/sources/structures/in718-failure-data-2026-12-16.md sec 6); 1255 K is the end of the held IN718
    tensile data. Other liners: the end of the held conductivity data is the
    caution and the limit is the one of the materials registry, where it holds one. The design's own hot-wall limit replaces the hard
    limit when it is stricter (engine/wall_limit.py)."""
    from bsep_sim.engine.wall_limit import wall_limit
    from bsep_sim.materials import liner as lm
    src = {}
    if cfg.liner.startswith("IN718"):
        src["T_wg_caution"] = "top of the held IN718 creep/rupture/LCF data, 1033 K (docs/sources/structures/in718-failure-data-2026-12-16.md sec 6)"
        src["T_wg_limit"] = "1255 K: end of the held IN718 tensile data"
        caut, hard = 1033.0, 1255.0
    else:
        from bsep_sim.materials import registry
        m = registry.get(cfg.liner)
        hi = lm.get(cfg.liner).T_range[1]
        hard = m.T_wg_limit
        caut = hi if hard is None else min(hi, hard)
        src["T_wg_caution"] = f"top of the held {cfg.liner} conductivity data, {hi:.0f} K (bsep_sim.materials.liner)" \
            if caut == hi else f"{caut:.0f} K: the limit below ({cfg.liner} conductivity data run to {hi:.0f} K)"
        src["T_wg_limit"] = f"{hard:.0f} K: {m.T_wg_limit_basis} (bsep_sim.materials.registry)" if hard is not None \
            else f"no hard limit held for this liner: UNVALIDATED ({m.T_wg_limit_basis})"
    w, ceiling = wall_limit(cfg), None
    if w.limit is not None and w.limit != hard:
        hard, src["T_wg_limit"] = w.limit, f"{w.limit:.0f} K: {w.source}; {w.note}" if w.note else f"{w.limit:.0f} K: {w.source}"
        if caut > hard:
            caut, src["T_wg_caution"] = hard, f"{hard:.0f} K: the design's own limit"
    elif w.unused:
        hard = w.limit
        src["T_wg_limit"] = f"{src['T_wg_limit']}; {w.note}" if hard is not None else w.note
    if hard is None and w.ceiling is not None:
        ceiling, src["T_wg_ceiling"] = w.ceiling, f"{w.ceiling:.0f} K: {w.ceiling_source}"
    src["T_coolant_out_limit"] = "no source held (IPA coking/decomposition limit UNVALIDATED)"
    src["T_wc_limit"] = "no source held (IPA coking/decomposition limit UNVALIDATED)"
    src["pc_max"] = f"design chamber pressure of the frozen hardware, {cfg.operating.pc / 1e5:g} bar (rated = designed)"
    src["chf_margin_min"] = "Meyer 1998 CHF correlation: margin < 1 = burnout (bsep_sim.heat.boiling)"
    src["chf_margin_caution"] = "Meyer 1998 in-sample scatter +-20 % (bsep_sim.heat.boiling)"
    src["separation_margin"] = "NASA SP-8120 sec 3.1.2.1.3: exit wall pressure at least 20 % above the separation pressure"
    return Limits(T_wg_caution=caut, T_wg_limit=hard, T_wg_ceiling=ceiling, pc_max=cfg.operating.pc, source=src)
