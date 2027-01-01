# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Engine configuration schema (single source of inputs for API, CLI and UI). SI units throughout.

Every field is an explicit input: nothing here is a design recommendation. Defaults exist only where the value is a
definition (e.g. standard sea-level pressure) or an explicit code choice documented in docs/models/engine-api.md.
"""
from __future__ import annotations

import math
import re
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, PrivateAttr, field_validator, model_validator

from bsep_sim.engine.migrate import CONFIG_VERSION
from bsep_sim.feed.spec import FeedSystem, LineNote, ManifoldShape, SupplyPath
from bsep_sim.igniter.spec import IgniterStage
from bsep_sim.injector.external import External
from bsep_sim.injector.layout import Layout
from bsep_sim.injector.types import Element, ElementType, check as _check_injector
from bsep_sim.materials.liner import LINERS
from bsep_sim.stability.high_frequency import HighFrequency


MAX_TIME = 3600.0            # s, the longest part of a transient profile: the profile is laid out on a fixed time step


class _M(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class PropellantComponent(_M):
    """One component of a user-defined propellant: formula with its assigned enthalpy, or the name of a record in CEA's thermo.inp."""
    formula: str | None = Field(None, description="chemical formula, for example C3H8O")
    enthalpy: float | None = Field(None, description="assigned enthalpy at T_ref, J/mol (enthalpy of formation plus the sensible part)")
    T_ref: float = Field(298.15, gt=0, description="temperature of that enthalpy, K")
    thermo_name: str | None = Field(None, description="record of CEA's thermo.inp in place of formula and enthalpy, for example CH3OH(L)")
    cp: float | None = Field(None, gt=0, description="liquid heat capacity, J/(kg K): carries the enthalpy from T_ref to the injection temperature")
    mass_fraction: float = Field(1.0, gt=0, le=1)

    @model_validator(mode="after")
    def _source(self):
        if self.thermo_name is None and (self.formula is None or self.enthalpy is None):
            raise ValueError("give formula and enthalpy, or thermo_name")
        if self.thermo_name is not None and (self.formula is not None or self.enthalpy is not None):
            raise ValueError("thermo_name replaces formula and enthalpy: give one or the other")
        return self

    def component(self, i=0):
        from bsep_sim.thermochem import userprop as up
        if self.thermo_name is not None:
            c = up.from_thermo(self.thermo_name)
        else:
            c = dict(name=f"component {i + 1}", formula=up.parse_formula(self.formula), h=self.enthalpy, T_ref=self.T_ref)
        return dict(c, w=self.mass_fraction, cp=self.cp)


class UserPropellant(_M):
    """A propellant that is not in the list: components, or the reactant lines of a CEA input (docs/models/propellants.md)."""
    name: str = Field(min_length=1, max_length=40)
    components: list[PropellantComponent] | None = Field(None, min_length=1, max_length=8)
    card: str | None = Field(None, description="CEA reactant lines (fuel/oxid NAME formula wt%= h,cal= t(k)=) in place of components")
    density: float | None = Field(None, gt=0, description="liquid density at the injector, kg/m3 (needed for injector sizing and tank volumes)")

    @model_validator(mode="after")
    def _check(self):
        if (self.components is None) == (self.card is None):
            raise ValueError("user propellant: give components or a card")
        self.spec
        return self

    @property
    def spec(self):
        from bsep_sim.thermochem import userprop as up
        return up.spec(self.name, up.from_card(self.card) if self.card is not None else [c.component(i) for i, c in enumerate(self.components)])


class Operating(_M):
    pc: float = Field(gt=0, description="chamber pressure, Pa (injector-end stagnation)")
    of: float = Field(gt=0, description="oxidiser/fuel mass ratio")
    eta_cstar: float = Field(gt=0, le=1.05, description="c* efficiency (input value)")
    p_amb: float = Field(101325.0, gt=0, description="ambient pressure, Pa")
    ipa_dfh_source: Literal["chao_rossini_1965", "snelson_skinner_1961", "parks_1950"] = "chao_rossini_1965"
    fuel_T: float = Field(293.15, gt=0, description="fuel injection temperature, K (after the jacket if fuel-cooled)")
    fuel_p: float | Literal["injector"] | None = Field(None, description="pressure at which the enthalpy of the fuel is taken, Pa, or injector for the pressure ahead "
                                                       "of the injector. None = 1 atm, except methane above 111.7 K, where it is the pressure ahead of the injector as long as that changes its state")
    fuel: Literal["IPA", "ETHANOL", "METHANE", "RP1", "USER"] = Field("IPA", description="USER: the block user_fuel. RP1: CEA RP-1 card, coolant properties "
                                                              "from an n-dodecane surrogate (UNVALIDATED)")
    fuel_water: float = Field(0.0, ge=0, lt=0.5, description="water mass fraction of the fuel stream (IPA or ETHANOL "
                              "blends): performance, sizing and feed only. Cooling unavailable (docs/models/propellants.md)")
    user_fuel: UserPropellant | None = Field(None, description="user-defined fuel, used when fuel is USER")
    user_oxidizer: UserPropellant | None = Field(None, description="user-defined oxidiser, used when oxidizer is USER")
    oxidizer: Literal["LOX", "N2O", "USER"] = Field("LOX", description="USER: the block user_oxidizer. N2O: self-pressurised, injected as saturated liquid at ox_T")
    ox_T: float | None = Field(None, gt=0, description="oxidiser injection temperature, K. None = CEA LOx at 90.17 K. "
                                                       "Required for N2O (tank temperature, below 309.5 K)")
    ox_p: float | None = Field(None, gt=0, description="oxidiser injection pressure, Pa. N2O: None or below p_sat(ox_T) "
                               "= saturated liquid at ox_T (enthalpy of the CEA card). LOX with ox_T: None = 1.2 times the chamber pressure")
    frozen: bool = Field(False, description="CEA nozzle expansion: False = shifting equilibrium")
    freeze_eps: float | None = Field(None, ge=1, description="freeze point: equilibrium to this area ratio, composition held from there on "
                                     "(1 = throat, None = no freeze point, not with frozen)")
    finite_area: bool = Field(False, description="finite-area combustor: the gas is heated while it moves, so the nozzle runs from a lower stagnation "
                              "pressure than the injector end (CEA, at the contraction ratio of the chamber)")

    @model_validator(mode="after")
    def _ox_state(self):
        if self.fuel_p is not None and self.fuel_p != "injector" and not (math.isfinite(self.fuel_p) and self.fuel_p > 0):
            raise ValueError("fuel_p must be a pressure above 0, or injector for the pressure ahead of the injector")
        if isinstance(self.fuel_p, float) and self.fuel_p < self.pc * (1 - 1e-6):          # 30 bar typed in the app arrives as 2999999.9999999995 Pa
            raise ValueError(f"fuel_p {self.fuel_p:g} Pa ({self.fuel_p / 1e5:.3g} bar) is below the chamber pressure of {self.pc / 1e5:g} bar, so the fuel could not flow in. A design file gives it in Pa")
        if self.fuel_p is not None and self.fuel in ("RP1", "USER"):
            raise ValueError(f"fuel_p has no effect on {self.fuel}: its enthalpy depends on the temperature only")
        if self.oxidizer == "N2O":
            if self.ox_T is None:
                raise ValueError("oxidizer N2O needs ox_T (tank temperature)")
            if not 182.4 < self.ox_T < 309.52:
                raise ValueError("oxidizer N2O: ox_T must be liquid, 182.4 K (triple point) < ox_T < 309.52 K (critical)")
        for sel, blk in (("fuel", "user_fuel"), ("oxidizer", "user_oxidizer")):
            if (getattr(self, sel) == "USER") != (getattr(self, blk) is not None):
                raise ValueError(f"{sel} USER and the block {blk} go together")
        if self.fuel_water and self.fuel not in ("IPA", "ETHANOL"):
            raise ValueError("fuel_water is defined for IPA and ETHANOL only")
        if self.frozen and self.freeze_eps is not None:
            raise ValueError("choose frozen (at the chamber) or freeze_eps, not both")
        return self

    _inj_over_pc: float = PrivateAttr(1.0)                 # pressure ahead of the injector over the chamber pressure, set by EngineConfig from the feed block

    def fuel_spec(self, T=None):
        """The fuel as thermochem.cea reads it, at temperature T (default fuel_T): name, water and the pressure of its enthalpy."""
        from bsep_sim.thermochem import cea
        if self.user_fuel:
            return self.user_fuel.spec
        p, T = self.fuel_p, self.fuel_T if T is None else T
        if p == "injector" or p is None and self.fuel == "METHANE" and cea.methane_needs_pressure(T, self.pc * self._inj_over_pc):
            p = f"x{self._inj_over_pc:g}"
        return cea.fuel_spec(self.fuel, self.fuel_water, p)

    @property
    def prop(self):
        ox_p = 1.2 * self.pc if self.ox_p is None and self.ox_T is not None and self.oxidizer == "LOX" else self.ox_p
        return dict(fuel=self.fuel_spec(),
                    ox=self.user_oxidizer.spec if self.user_oxidizer else self.oxidizer, ox_T=self.ox_T, ox_p=ox_p)


class Chamber(_M):
    thrust: float | None = Field(None, gt=0, description="sea-level thrust target, N (sizes the throat)")
    r_t: float | None = Field(None, gt=0, description="throat radius, m (alternative to thrust)")
    eps: float = Field(gt=1, description="nozzle exit area ratio")
    contraction: float = Field(gt=1, description="chamber/throat area ratio")
    l_star: float = Field(gt=0, description="characteristic length, m")
    theta_conv_deg: float = Field(gt=0, lt=90)
    r_cu_over_rt: float = Field(ge=0, description="chamber-to-cone arc radius / r_t")
    r1_over_rt: float = Field(gt=0, description="upstream throat radius / r_t")
    r2_over_rt: float = Field(ge=0, description="downstream throat radius / r_t")
    divergent: Literal["parabola", "cone", "tic", "toc"] = Field("parabola", description="parabola: Rao's parabolic bell. toc: thrust-optimised "
                                                                  "contour. tic: truncated ideal contour. cone: straight cone")
    alpha_deg: float | None = Field(None, description="cone half-angle (cone only)")
    theta_n_deg: float | None = Field(None, description="parabola: wall angle after the throat arc. Leave both angles out to take them "
                                                        "from Rao's chart (SP-125 Fig 4-14)")
    theta_e_deg: float | None = Field(None, description="parabola: wall angle at the exit")
    l_frac: float | None = Field(None, gt=0, le=1.2, description="bell length fraction of the 15 deg cone")
    moc_gamma: float | None = Field(None, gt=1.0, lt=1.7, description="gamma for the MOC contour (tic and toc); None = CEA "
                                    "frozen chamber gamma, the value the 2-D Euler check uses")
    moc_start: Literal["transonic", "uniform"] = Field("transonic", description="start of the characteristic net (tic): the curved "
                                                       "transonic flow of the throat arc, or uniform flow at Mach 1.01")
    contour_file: str | None = Field(None, description="name of the file contour_xr was read from (a record only)")
    lambda_div: float | None = Field(None, gt=0, le=1.0, description="divergence efficiency GIVEN for an imported or "
                                     "modified contour (bsep_sim.nozzle.extension sets it, with its basis, for a "
                                     "nozzle extension, cut-back or swap); None = the parabola Fig 4-12 node, or none")
    contour_xr: list[tuple[float, float]] | None = Field(None, min_length=10, description="imported hot-wall contour "
                                                         "[[x, r], ...] m, x increasing; throat = minimum radius, "
                                                         "re-zeroed to x = 0 (bsep_sim.engine.hardware); replaces the "
                                                         "parametric contour (the parametric fields are then unused)")

    @model_validator(mode="after")
    def _check(self):
        if (self.thrust is None) == (self.r_t is None):
            raise ValueError("give exactly one of thrust or r_t")
        if self.divergent == "parabola" and not self.contour_xr:
            if self.l_frac is None:
                raise ValueError("parabola needs l_frac")
            if (self.theta_n_deg is None) != (self.theta_e_deg is None):
                raise ValueError("give both theta_n_deg and theta_e_deg, or neither to take them from the chart")
            if self.theta_n_deg is None:
                from bsep_sim.geometry.bell_angles import rao_chart
                rao_chart(self.eps, self.l_frac)          # raises outside the chart
        if self.divergent == "cone" and self.alpha_deg is None:
            raise ValueError("cone needs alpha_deg")
        if self.divergent in ("tic", "toc") and (self.l_frac is None or not self.r2_over_rt > 0):
            raise ValueError(f"{self.divergent} needs l_frac and r2_over_rt > 0")
        if (self.divergent == "toc" or (self.divergent == "tic" and self.moc_start == "transonic")) and self.r1_over_rt < 0.6:
            raise ValueError(f"{self.divergent} needs r1_over_rt of 0.6 or more: the transonic throat solution does not hold for a sharper throat"
                             + (". moc_start: uniform goes without it. A cooled engine then needs gas_side.model: integral" if self.divergent == "tic" else ""))
        if self.contour_xr is not None:
            xs = [p[0] for p in self.contour_xr]
            if any(not (math.isfinite(x) and math.isfinite(r)) for x, r in self.contour_xr):
                raise ValueError("contour_xr: x and r must be finite")
            if any(b <= a for a, b in zip(xs, xs[1:])):
                raise ValueError("contour_xr: x must increase strictly")
            if any(r <= 0 for _, r in self.contour_xr):
                raise ValueError("contour_xr: every radius must be > 0")
            rs = [p[1] for p in self.contour_xr]
            k = rs.index(min(rs))
            if k in (0, len(rs) - 1) or rs[0] <= rs[k] or rs[-1] <= rs[k]:
                raise ValueError("contour_xr: the throat (minimum radius) must lie inside the contour, with a larger radius at both ends")
            got = (rs[-1] / rs[k]) ** 2
            if abs(self.eps / got - 1) > 0.02:
                raise ValueError(f"eps {self.eps:g} does not match the imported contour, which has {got:.3f}")
        return self


def _check_points(pts, low):
    if pts is not None:
        if any(b[0] <= a[0] for a, b in zip(pts, pts[1:])):
            raise ValueError("points: x must increase")
        if any(not v > low for _, v in pts):
            raise ValueError(f"points: values must be > {low:g}")


class Station3(_M):
    """A channel dimension given at the chamber, throat and exit; linear in local wall radius between them. `points`
    replaces all three with a piecewise-linear profile along the axis, held constant beyond its ends."""
    chamber: float = Field(gt=0)
    throat: float = Field(gt=0)
    exit: float = Field(gt=0)
    points: list[tuple[float, float]] | None = Field(None, min_length=2, description="[[x / throat radius, value], ...]"
                                                     ", x increasing (throat 0, + downstream); None = chamber/throat/exit")

    @model_validator(mode="after")
    def _points(self):
        _check_points(self.points, 0.0)
        return self


Where = Literal["injector", "throat", "exit"] | float


class Manifold(_M):
    """Ring inlet and outlet headers of one single-pass circuit (bsep_sim.heat.manifold; docs/models/engine-sequence-api.md).
    Square headers unless inlet_dh / outlet_dh are given. gammas are the tee momentum-recovery bounds, all run, worst
    reported. K_in, K_out: sharp-edged entry (textbook 0.5) and Borda-Carnot exit (1.0), on the channel dynamic head."""
    inlet_area: float = Field(gt=0, description="inlet header flow area, m2")
    outlet_area: float = Field(gt=0, description="outlet header flow area, m2")
    inlet_dh: float | None = Field(None, gt=0, description="inlet header hydraulic diameter, m. None = sqrt(area)")
    outlet_dh: float | None = Field(None, gt=0, description="outlet header hydraulic diameter, m. None = sqrt(area)")
    ports_in: int = Field(1, ge=1)
    ports_out: int = Field(1, ge=1)
    port_offset_deg: float = Field(0.0, description="angle of the first port from the first channel, deg")
    gammas: list[float] = Field([0.0, 1.0], min_length=1, description="side-flow axial momentum fractions (0..1)")
    K_in: float = Field(0.5, ge=0)
    K_out: float = Field(1.0, ge=0)
    roughness: float = Field(0.0, ge=0, description="header equivalent sand-grain roughness, m")

    @model_validator(mode="after")
    def _check(self):
        if any(not 0.0 <= g <= 1.0 for g in self.gammas):
            raise ValueError("manifold gammas must lie in [0, 1]")
        if self.inlet_dh is None:
            self.inlet_dh = math.sqrt(self.inlet_area)
        if self.outlet_dh is None:
            self.outlet_dh = math.sqrt(self.outlet_area)
        return self


class RoughnessOrientation(_M):
    """Coolant-channel roughness by print orientation (bsep_sim.heat.roughness_orientation): each face of the channel (liner,
    closeout, plain side, roof facets) gets Ra from the angle of its normal to the build direction, and ks from Stimpson 2016
    Eq 9. Needs helix, and `cooling.build`; replaces `cooling.ra` / `roughness` in the friction. UNVALIDATED for printed hardware."""
    curve: Literal["composite", "stimpson2016", "raeymaekers2025_2c", "kasperovich2021_lsm", "kasperovich2021_lsm_opt"] = Field(
        "composite", description="published Ra(xi) table. See docs/models/heat-roughness-orientation.md")
    points: list[tuple[float, float]] | None = Field(None, min_length=2, description="[[xi deg, Ra m], ...] replaces curve. xi is "
                                                     "the angle between the outward face normal and the build direction")
    mix: Literal["ra", "ks", "f"] = Field("ra", description="ra: Eq 9 of the perimeter-weighted Ra (basis of Eq 9); ks: mean "
                                          "of per-face ks; f: mean of per-face friction factors")


class Cooling(_M):
    """One coolant circuit. layout 'single': one pass over [x_from, x_to] in `direction`.
    layout 'up_and_back': two interleaved legs of n_channels/2 each over the same span; the first leg runs in
    `direction`, the second returns, so inlet and outlet manifolds sit at the same end.
    layout 'multi_pass': `passes` interleaved legs of n_channels/passes each, alternating direction (serpentine); the
    whole circuit flow passes through every leg in series. 'up_and_back' is multi_pass with passes = 2."""
    coolant: Literal["IPA", "LOX", "WATER", "ETHANOL", "METHANE", "RP1"]
    mdot: float | None = Field(None, gt=0, description="coolant mass flow, kg/s; required for WATER (external "
                               "coolant); for a propellant it replaces propellant flow x flow_fraction")
    n_channels: int = Field(ge=2, description="channels around the circumference in this circuit's span")
    layout: Literal["single", "up_and_back", "multi_pass"] = "single"
    passes: int = Field(3, ge=2, le=6, description="number of interleaved legs for layout multi_pass")
    x_from: Where = Field("injector", description="span start: name or x [m] from the throat (+ downstream)")
    x_to: Where = Field("exit", description="span end")
    width: Station3 = Field(description="circumferential channel width, m")
    height: Station3 = Field(description="channel height, m")
    wall: Station3 = Field(description="hot-wall (liner) thickness, m")
    helix_deg: float = Field(0.0, ge=0, lt=80, description="constant channel angle to the generatrix, deg")
    helix_points: list[tuple[float, float]] | None = Field(None, min_length=2, description="[[x / throat radius, angle deg], "
                                                           "...]: angle varying along the axis. Replaces helix_deg")
    split_outside: tuple[float, float] | None = Field(None, description="[x1, x2] / throat radius: each channel is split in "
                                                      "two upstream of x1 and downstream of x2 (n_channels counts them "
                                                      "unsplit, at the throat); single layout only")
    roughness: float = Field(0.0, ge=0, description="equivalent sand-grain roughness, m")
    ra: float | None = Field(None, ge=0, le=50e-6, description="measured arithmetic roughness Ra, m: ks from Stimpson "
                             "2016 Eq 9 (LPBF channels); replaces roughness")
    ra_kind: Literal["line", "areal_filtered", "areal"] | None = Field(None, description="what `ra` was measured as: line (Ra along a line), areal_filtered (Sa of a scanned "
                                                                       "surface after a waviness filter) or areal (Sa without a filter, closest to the quantity of Eq 9); None = not "
                                                                       "known. It decides the flag of a smooth channel, the march does not depend on it")
    roof_gable_deg: float = Field(0.0, ge=0, lt=60, description="printed-roof gable angle, deg (teardrop channel); "
                                  "steady march only, the transient and wall-stress models keep the rectangle")
    roof_overhang_deg: float | None = Field(None, gt=0, lt=80, description="channel roof shaped along the engine so that no "
                                            "roof face is closer than this to horizontal, deg. Replaces roof_gable_deg")
    roof_overhang_points: list[tuple[float, float]] | None = Field(None, min_length=2, description="[[x / throat radius, deg], ...]: the roof "
                                                                  "overhang limit varying along the axis (the printed 3-D channel needs more than the "
                                                                  "slope rule gives where the wall curves); replaces the number in roof_overhang_deg, which stays the switch")
    roof_shape: Literal["gable", "parallelogram"] = Field("gable", description="section of a roof_overhang_deg channel: gable (roof wall bent about an "
                                                          "apex, liner floor narrowed) or parallelogram (both side walls lean the same way by the smaller roof "
                                                          "angle, floor keeps its full width)")
    roof_helix_at: Literal["liner", "closeout"] = Field("liner", description="radius at which the roof angle sees the helix: a constant-pitch helix is "
                                                         "steeper at the closeout than at the liner, so 'closeout' sizes the roof for the steeper angle")
    build: Literal["nozzle_up", "nozzle_down"] = Field("nozzle_up", description="print direction, used with roof_overhang_deg and roughness_orientation")
    roughness_orientation: RoughnessOrientation | None = Field(None, description="Ra of each channel face from its print angle. "
                                                               "None = one ra / roughness for the whole channel")
    corner_fillet: float = Field(0.0, ge=0, description="channel corner radius, m (steady march only)")
    direction: Literal["counter", "co"] = "counter"
    p_in: float | None = Field(None, gt=0, description="coolant inlet pressure, Pa. None = solved so the jacket outlet "
                               "meets the injector requirement Pc (1 + dp_inj/Pc) from `feed`")
    T_in: float = Field(gt=0, description="coolant inlet temperature, K")
    flow_fraction: float = Field(1.0, gt=0, le=1.0, description="fraction of that propellant's flow through the jacket")
    correlation: Literal["dittus_boelter", "spencer_rousar", "liu_winterton"] = Field("dittus_boelter", description="heat transfer to the coolant. liu_winterton adds boiling at the "
                                                                                      "channel floor where the wall is above the boiling point, with the critical heat flux beside it "
                                                                                      "(docs/models/heat-flow-boiling.md). UNVALIDATED for every coolant but water")
    curvature: Literal["none", "taylor"] = Field("none", description="path-curvature factor of a helical or contoured channel on the coolant h at "
                                                 "the liner face and on friction (Taylor 1968 and 1970 after Ito, bsep_sim.heat.curvature); UNVALIDATED for "
                                                 "liquid coolants")
    n_stations: int = Field(150, ge=20)
    manifold: Manifold | None = Field(None, description="ring inlet/outlet headers (single layout only)")

    @model_validator(mode="after")
    def _check(self):
        _check_points(self.helix_points, 0.0)
        _check_points(self.roof_overhang_points, 0.0)
        if self.roof_overhang_points and any(a >= 80 for _, a in self.roof_overhang_points):
            raise ValueError("roof_overhang_points: angles must be < 80 deg")
        if self.helix_points and any(a >= 80 for _, a in self.helix_points):
            raise ValueError("helix_points: angles must be < 80 deg")
        if self.split_outside is not None and (self.layout != "single" or not self.split_outside[0] < 0 < self.split_outside[1]):
            raise ValueError("split_outside needs layout 'single' and x1 < 0 < x2")
        if self.manifold is not None and self.layout != "single":
            raise ValueError("manifold is supported for layout 'single' only")
        if self.correlation == "liu_winterton" and self.coolant not in ("IPA", "ETHANOL", "WATER"):
            raise ValueError(f"correlation liu_winterton: no critical heat flux is held for {self.coolant}, so boiling is not taken into account")
        if self.coolant == "WATER" and (self.mdot is None or self.p_in is None):
            raise ValueError("WATER coolant needs mdot and p_in")
        at = [{"injector": -math.inf, "throat": 0.0, "exit": math.inf}.get(v, v) for v in (self.x_from, self.x_to)]
        if at[0] > at[1]:
            raise ValueError(f"x_from ({self.x_from}) is downstream of x_to ({self.x_to}): give the end nearer the injector first, and the flow direction with `direction`")
        if self.n_channels % self.n_legs:
            raise ValueError(f"{self.layout} needs n_channels divisible by {self.n_legs}")
        return self

    @property
    def n_legs(self):
        return {"single": 1, "up_and_back": 2}.get(self.layout, self.passes)


class Flange(_M):
    """Bolted joint loaded by the jacket pressure end load (bsep_sim.structures.survival.flange_check)."""
    seal_diameter: float = Field(gt=0, description="effective seal diameter, m")
    n_bolts: int = Field(gt=0)
    bolt_stress_area: float = Field(gt=0, description="tensile stress area of one bolt, m2")
    bolt_proof_strength: float = Field(gt=0, description="bolt proof strength, Pa")
    bolt_uts: float = Field(gt=0, description="bolt ultimate tensile strength, Pa")
    gasket_load: float | None = Field(None, ge=0, description="seal compression load, N (0 for a self-energising O-ring). Blank: the bolts read NOT CHECKED")
    preload_stress: float | None = Field(None, gt=0, description="bolt preload stress, Pa (for the separation margin)")


class ORing(_M):
    """O-ring in a face groove (bsep_sim.structures.joints)."""
    section: float = Field(gt=0, description="cross-section diameter of the ring, m")
    groove_depth: float = Field(gt=0, description="m")
    groove_width: float = Field(gt=0, description="m")
    T_max: float | None = Field(None, gt=0, description="highest temperature its supplier allows, K")


class Joint(_M):
    """Bolted joint of the chamber, for example injector to chamber (bsep_sim.structures.joints, docs/models/structures-joints.md)."""
    label: str = Field(description="for example injector to chamber")
    bore: float = Field(gt=0, description="inner diameter of the flange, m")
    seal_diameter: float = Field(gt=0, description="diameter that the pressure acts on, m")
    bolt_circle: float = Field(gt=0, description="m")
    outer_diameter: float = Field(gt=0, description="m")
    thickness: float | None = Field(None, gt=0, description="flange thickness, m (None = only the thickness that would pass)")
    mate_thickness: float | None = Field(None, gt=0, description="thickness of the other part under the bolt head, m (None = the same)")
    bolt: Literal["M3", "M4", "M5", "M6", "M8", "M10", "M12", "M16"] | None = Field(None, description="coarse metric thread")
    n_bolts: int | None = Field(None, ge=3, description="number of bolts, evenly spread")
    bolt_yield: float = Field(gt=0, description="yield or proof strength of the bolt, Pa")
    bolt_uts: float = Field(gt=0, description="ultimate tensile strength of the bolt, Pa")
    bolt_material: str = Field("IN718", description="material for its modulus and expansion")
    torque: float | None = Field(None, gt=0, description="tightening torque of a lubricated bolt, N m (None = preload_fraction)")
    preload_fraction: float = Field(0.65, gt=0, le=1, description="nominal preload over the yield load (NASA TM-106943)")
    preload_spread: float = Field(0.25, ge=0, lt=1, description="preload uncertainty: 0.25 for a hand torque wrench on a lubricated bolt, 0.05 with load-sensing bolts")
    load_plane: float = Field(0.5, ge=0, le=1, description="distance between the loading planes over the grip length")
    pressure: float | None = Field(None, gt=0, description="gauge pressure inside the seal, Pa (None = the highest of structures.meop_g and the fuel and oxidiser delivery pressures)")
    gasket_load: float | None = Field(None, ge=0, description="load the seal needs, N in all (0 for an O-ring in a groove)")
    T_flange: float | None = Field(None, gt=0, description="flange temperature in service, K")
    T_bolt: float | None = Field(None, gt=0, description="bolt temperature in service, K")
    T_seal: float | None = Field(None, gt=0, description="seal temperature in service, K (None = T_flange)")
    o_ring: ORing | None = None

    @model_validator(mode="after")
    def _order(self):
        if not self.bore < self.seal_diameter < self.bolt_circle < self.outer_diameter:
            raise ValueError("joint: give diameters in the order bore < seal_diameter < bolt_circle < outer_diameter")
        if self.bolt_uts < self.bolt_yield:
            raise ValueError("joint: bolt_uts is below bolt_yield")
        from bsep_sim.materials import registry
        registry.get(self.bolt_material)
        return self


class Flaw(_M):
    """Flaw in the hot face of the liner (bsep_sim.structures.crack, docs/models/structures-crack.md)."""
    depth: float | None = Field(None, gt=0, description="depth, m: the largest that your inspection can miss, or that your prints have")
    aspect: float = Field(1.0, gt=0, le=1, description="depth over half the surface length (1 = half circle)")


class PrintStrain(_M):
    """Inherent strain of the print (bsep_sim.structures.print_strain, docs/models/structures-print-strain.md)."""
    strain: float | None = Field(None, gt=-0.05, lt=0.05, description="inherent strain in the plane of a layer, negative for shrinking, measured on a coupon of your machine and treatment")
    along: float = Field(0.0, gt=-0.05, lt=0.05, description="inherent strain in the direction of the print, from layer to layer")
    tolerance: float | None = Field(None, gt=0, description="largest movement of the bore that you accept, m")


class InjectorPlate(_M):
    """Flat circular injector face plate under feed pressure (injector.plate)."""
    radius: float = Field(gt=0, description="radius to the edge that holds it, m")
    thickness: float = Field(gt=0, description="m")
    T: float | None = Field(None, gt=0, description="plate temperature for the allowables, K. Blank: shown at T_start, reads NOT CHECKED")
    material: Literal[LINERS] | None = Field(None, description="plate material condition. Blank: shown for the liner's, reads NOT CHECKED")
    edge: Literal["clamped", "simple"] | None = Field(None, description="how the edge is held. Blank: the worse of the two")
    ligament_efficiency: float | None = Field(None, gt=0, le=1, description="share of metal between the holes, (pitch - hole) / pitch. Blank: from the element layout")
    behind: Literal["ox", "fuel"] | None = Field(None, description="propellant behind the plate. Blank: the one at the higher delivery pressure")


class InjectorDome(_M):
    """Propellant dome over the back of the injector, flat or half an ellipsoid (injector.plate)."""
    radius: float = Field(gt=0, description="inner radius at the rim, m")
    thickness: float = Field(gt=0, description="wall thickness, m")
    height: float | None = Field(None, gt=0, description="inner height, m: the radius for a hemisphere, half of it for a 2:1 head. Blank: a flat plate")
    T: float | None = Field(None, gt=0, description="wall temperature for the allowables, K. Blank: shown at T_start, reads NOT CHECKED")
    material: Literal[LINERS] | None = Field(None, description="material condition. Blank: shown for the liner's, reads NOT CHECKED")
    behind: Literal["ox", "fuel"] | None = Field(None, description="propellant in the dome. Blank: the one at the higher delivery pressure")

    @model_validator(mode="after")
    def _shape(self):
        if self.height is not None and self.height > self.radius * (1 + 1e-9):
            raise ValueError("injector_dome.height: at most the radius, which is a hemisphere")
        return self


class Structures(_M):
    """Wall margin screen (bsep_sim.structures). Required factors are user inputs: no standard's value is assumed."""
    tensile_condition: str = "wrought_SM_T19"
    modulus_condition: str = "wrought_SM_T4"
    expansion_condition: str = "wrought_SM_T5"
    skip_life_without_ra: bool = Field(False, description="tensile table without RA: report yield and shakedown, "
                                       "LCF life not assessed (NaN), and the run continues")
    T_start: float = Field(293.15, gt=0, description="uniform pre-fire temperature of the cycle definition, K")
    closeout_thickness: float | None = Field(None, gt=0, description="channel closeout thickness, m: adds the "
                                             "closeout-restraint membrane to the yield screen. None leaves it out "
                                             "(screen then non-conservative at the hot face)")
    RA_pct: float | None = Field(None, gt=0, le=100, description="reduction of area if the tensile table has none")
    required_sf_yield: float | None = Field(None, gt=0)
    required_cycles: float | None = Field(None, gt=0)
    meop_g: float | None = Field(None, gt=0, description="survival checks: max expected operating pressure of the jacket, Pa "
                                 "gauge. None = feed.p_fuel_delivery - ambient (zero-flow delivery pressure)")
    relief_g: float | None = Field(None, gt=0, description="opening pressure of a relief valve on the cooling jacket, Pa gauge. Needed when meop_g is below "
                                   "the supply pressure. Its area is not worked out")
    proof_factor: float | None = Field(None, gt=0, description="proof factor x MEOP. None = 1.5 (NASA JSC 65828 Table 3.3.1.6-1)")
    burst_factor: float | None = Field(None, gt=0, description="design burst factor x MEOP. None = 2.5 (same table, pressure components)")
    printed: Literal["wrought", "lpbf_HIP_HT_Sufiiarov2022", "lpbf_STDA_Li2024", "lpbf_ST_Li2024", "lpbf_AB_Li2024"] = Field(
        "wrought", description="survival checks: material condition. Wrought = the tables as they are (default), others scale "
                               "Sy, Su, elongation by held LPBF/wrought ratios (bsep_sim.structures.printed)")
    n_fires: int | None = Field(None, ge=1, description="fires to survive. Blank: creep is shown for 3 and reads NOT CHECKED")
    burn_time: float | None = Field(None, gt=0, description="seconds at steady wall temperature per fire. Blank: creep is shown for 5 s and reads NOT CHECKED")
    header_wall: float | None = Field(None, gt=0, description="inlet/outlet header wall thickness, m (needs cooling.manifold)")
    flange: "Flange | None" = None
    joints: list[Joint] | None = Field(None, min_length=1, description="bolted joints to check and size")
    injector_plate: "InjectorPlate | None" = None
    flaw: "Flaw | None" = None
    print_strain: "PrintStrain | None" = None
    injector_dome: "InjectorDome | None" = None


class Feed(_M):
    """Feed-pressure budget at the stand interface (absolute pressures). Engine-side line/valve losses are inputs:
    no default value is assumed; the budget reports the margin left for them when they are zero. Losses of the inlet
    fitting, the manifolds and the turns that are blank in path_fuel and path_ox are listed as not included."""
    p_fuel_delivery: float = Field(gt=0, description="max fuel delivery pressure at the interface, Pa abs")
    p_ox_delivery: float = Field(gt=0, description="max oxidiser delivery pressure at the interface, Pa abs")
    dp_inj_over_pc_fuel: float = Field(gt=0)
    dp_inj_over_pc_ox: float = Field(gt=0)
    dp_lines_fuel: float = Field(0.0, ge=0)
    dp_lines_ox: float = Field(0.0, ge=0)
    dp_lines_note_fuel: LineNote | None = Field(None, description="what is not checked about dp_lines_fuel, set with a loss taken from the feed system")
    dp_lines_note_ox: LineNote | None = Field(None, description="same, oxidiser")
    dp_orifice_fuel: float = Field(0.0, ge=0, description="drop across an orifice between jacket outlet and injector, "
                                                          "Pa (raises jacket pressure, e.g. to keep IPA supercritical)")
    dp_orifice_ox: float = Field(0.0, ge=0)
    path_fuel: SupplyPath | None = Field(None, description="fuel losses in the inlet fitting, manifolds and turns (docs/models/supply-losses.md)")
    path_ox: SupplyPath | None = Field(None, description="same, oxidiser")
    mdot_fuel_max: float | None = Field(None, gt=0)
    mdot_ox_max: float | None = Field(None, gt=0)


class Deposit(_M):
    """Silicone-additive (PDMS) SiO2 deposit as a gas-side series resistance (bsep_sim.heat.deposit). Uniform layer;
    UNVALIDATED for wall temperature (flagged). Published k 0.62 W/(m K) (Agena porous layer), thickness 30-140 um."""
    thickness: float = Field(ge=0, le=1e-3, description="deposit thickness, m (published 30-140 um), 0 for no layer")
    conductivity: float = Field(0.62, gt=0, description="deposit conductivity, W/(m K) (Agena porous SiO2 0.62)")


class GasRoughness(_M):
    """Hot-gas-side wall roughness (bsep_sim.heat.roughness; Norris-form factor on the Bartz coefficient). Give exactly one of
    ks (sand-grain), k_rms or ra (converted with Flack and Schultz 2010 Eq 27, errors +113 %/+106 % at 2.5/5.0 um rms and -28 % at
    26.4 um; skewness unknown for printed walls). Optional finished (smooth) region. UNVALIDATED for combustion gas."""
    ks: float | None = Field(None, ge=0, le=500e-6, description="equivalent sand-grain roughness ks, m")
    k_rms: float | None = Field(None, ge=0, le=200e-6, description="rms roughness height, m (ks by Flack-Schultz Eq 27)")
    ra: float | None = Field(None, ge=0, le=100e-6, description="arithmetic mean roughness Ra, m (k_rms = sqrt(pi/2) Ra, Gaussian)")
    skewness: float = Field(0.0, gt=-1, description="height skewness Sk for the Flack-Schultz conversion (printed walls unknown)")
    finished_from: Where | None = Field(None, description="start of a finished (smooth, ks = 0) hot-wall region: name or x [m] from the throat")
    finished_to: Where | None = Field(None, description="end of the finished region")
    smooth_below: Literal["nikuradse_5", "boldman_20", "none"] = Field(
        "nikuradse_5", description="hydraulically smooth criterion: ks+ < 5 (Nikuradse), ks+ < 20 (sublayer height, Boldman 1970) or none")

    @model_validator(mode="after")
    def _one(self):
        if sum(v is not None for v in (self.ks, self.k_rms, self.ra)) != 1:
            raise ValueError("give exactly one of ks, k_rms, ra")
        if (self.finished_from is None) != (self.finished_to is None):
            raise ValueError("finished_from and finished_to go together")
        return self


class GasSide(_M):
    """Hot-gas heat load relative to Bartz: h = Bartz x scale x ratio(x / r_t). ratio_table is a CFD/Bartz coefficient
    ratio (data/gas_side/*.csv, columns x_over_rt, h_ratio) computed for one engine and carried to others by x/r_t:
    an extrapolation away from that engine's pressure, size and mixture (flagged). None of these is a fit."""
    scale: float = Field(1.0, gt=0, description="multiplier on Bartz (1 = as published, 0.247 = the 2.3x case)")
    ratio_table: str | None = Field(None, description="CSV path relative to the repository: CFD/Bartz ratio along x/r_t")
    ratio_smooth: bool = Field(False, description="use the table with the points that sit off their neighbours replaced by the line between them (bsep_sim.heat.pointcheck); the raw table is the default")
    radiation: bool = Field(False, description="add H2O and CO2 gas radiation to the wall heat flux "
                            "(Kirchberger et al. 2008 correlation, bsep_sim.heat.radiation); off by default, UNVALIDATED")
    roughness: GasRoughness | None = Field(None, description="rough hot wall (off by default); UNVALIDATED for combustion gas")
    model: Literal["bartz", "integral"] = Field(
        "bartz", description="gas-side model: Bartz Eq 7 (default) or the integral boundary-layer march from the injector face "
        "(Elliott, Bartz and Silver method as described in Bartz 1965, bsep_sim.heat.gas_integral)")
    integral_cf: Literal["adiabatic", "film"] = Field(
        "adiabatic", description="integral model skin-friction property basis: adiabatic-wall (JPL TR 32-415 'properties as in Ref. 11') or film temperature")
    integral_n: float = Field(0.1, ge=0, le=0.25, description="integral model Stanton interaction exponent n (Bartz 1965 selected 0.1, limits 0 and 0.25)")
    integral_re_theta0: float = Field(425.0, gt=0, description="integral model: momentum-thickness Reynolds number at the injector face "
                                      "(425 = start of the Coles table, an assumption for a combustor face)")


class Coating(_M):
    """Thermal-barrier coating on the hot face as a gas-side series layer between any deposit and the metal
    (bsep_sim.heat.deposit.DepositGas). k and thickness are inputs (plasma-sprayed YSZ 0.6-1.0 W/(m K): data/extracted/survival/
    zirconia_chamber_coatings.csv). Bond-line temperature = metal hot face + q t_bond / k_bond; compared with the user's
    limits when given, none is assumed. Not in the wall-stress model; no spall or delamination model."""
    thickness: float = Field(gt=0, le=1e-3, description="coating thickness, m")
    conductivity: float = Field(gt=0, description="coating conductivity, W/(m K)")
    bond_thickness: float = Field(0.0, ge=0, le=500e-6, description="bond coat thickness, m (0 = bond line at the metal)")
    bond_conductivity: float | None = Field(None, gt=0, description="bond coat conductivity, W/(m K); needed if bond_thickness > 0")
    bond_T_limit: float | None = Field(None, gt=0, description="bond-line temperature limit, K (user's, none assumed)")
    surface_T_limit: float | None = Field(None, gt=0, description="coating surface temperature limit, K (user's, none assumed)")

    @property
    def resistance(self) -> float:
        """Coating and bond coat in series, m^2 K/W."""
        return self.thickness / self.conductivity + (self.bond_thickness / self.bond_conductivity if self.bond_thickness > 0 else 0.0)

    @model_validator(mode="after")
    def _bond(self):
        if self.bond_thickness > 0 and self.bond_conductivity is None:
            raise ValueError("bond_thickness > 0 needs bond_conductivity")
        return self


class ChannelFault(_M):
    """One blocked, partly blocked or rougher channel (analysis.channel_fault). flow_loss: the faulty channel passes
    (1 - flow_loss) of the mean flow of the others, set by an added local loss; or ra: that channel's roughness Ra [m]
    replaces the circuit's. Ideal headers (no ring loss): flow redistributes by the common channel pressure drop."""
    circuit: int = Field(0, ge=0)
    flow_loss: list[float] = Field(default_factory=list, description="fractions in (0, 1)")
    ra: list[float] = Field(default_factory=list, description="alternative channel Ra values, m")

    @model_validator(mode="after")
    def _chk(self):
        if any(not 0 < f < 1 for f in self.flow_loss):
            raise ValueError("flow_loss fractions must be in (0, 1); a fully blocked channel is not modelled")
        if not (self.flow_loss or self.ra):
            raise ValueError("give flow_loss and/or ra")
        return self


class Screens(_M):
    """Optional survival screens in analyze(); each off by default."""
    axial_conduction: bool = Field(False, description="axial conduction fin screen at the throat (bsep_sim.heat.axial)")
    ipa_decomposition: bool = Field(False, description="IPA decomposition exposure along the jacket (bsep_sim.heat.decomposition)")
    supercritical_regime: bool = Field(False, description="buoyancy and acceleration groups of the coolant above its critical pressure "
                                       "(bsep_sim.heat.curvature)")
    head_end: bool = Field(False, description="wall heat flux near the injector from a chamber measured with LOx/ethanol and GOx/ethanol, beside the march (bsep_sim.heat.head_end)")
    wall_section: bool = Field(False, description="hot-wall temperature from 2-D conduction in the wall section, beside the 1-D wall of the "
                               "march (bsep_sim.heat.wall_section)")


class Film(_M):
    """Fuel film (SP-8124 App. A/B, bsep_sim.heat.film). operating.of stays the OVERALL O/F; the core burns at
    of/(1 - fraction). Held-out CR-171714 validation does not support the film credit (docs/models/heat-film.md):
    every result with a film is UNVALIDATED and flagged so."""
    fraction: float = Field(gt=0, lt=0.5, description="film flow as a fraction of total fuel flow")
    x_injection: Where = "injector"
    state: Literal["gas", "liquid"] = Field("gas", description="liquid needs X_e inside SP-8124 Fig B-1")
    t_inj: float = Field(293.15, gt=0, description="film injection temperature, K")
    psi_m_inj: float = Field(3.5, description="SP-8124 p87 entrainment multiplier at injection, 3-4 (gas film)")
    psi_l: float = Field(0.04, description="SP-8124 p87 liquid-film downstream constant, 0.025-0.06")
    delta: float = Field(1.0, description="SP-8124 p87 liquid-film constant, 1.0-1.6 orifice, 0.4 swirl")
    performance_penalty: bool = Field(True, description="two-stream-tube c*/Isp penalty (unmixed film, upper bound)")
    slot_height: float | None = Field(None, gt=0, description="gas film: equivalent slot height s_i (film flow area / "
                                                             "circumference), m")
    u_c: float | None = Field(None, gt=0, description="gas film: coolant injection velocity, m/s")

    @model_validator(mode="after")
    def _gas_inputs(self):
        if self.state == "gas" and (self.slot_height is None or self.u_c is None):
            raise ValueError("gas film needs slot_height and u_c (injector design inputs, no default assumed)")
        return self


class Transient(_M):
    """Start-up, firing and shutdown of cooling circuit 0 (analysis.transient; docs/models/engine-sequence-api.md).
    Time zero is the start of the Pc rise (ramp) or the first Pc > 5 (AEL channel units) sample.
    ramp profile: oxidiser flow rises 0 -> 1 over pc_ramp starting ox_lead before t = 0; fuel (coolant) flow and Pc
    rise 0 -> 1 over [0, pc_ramp]; all hold until `burn`; Pc and oxidiser fall to 0 over shutdown_ramp; the fuel
    flow falls the same way but starts fuel_lag after Pc passes below 50 %.
    ael profile: the measured Pc, fuel and oxidiser flow channels of an AEL HDF5 file, each normalised by its own mean
    over 2.0-4.5 s after Pc first exceeds 5 (channel units) and applied to the engine's nominal values; `burn`
    holds the steady part so cut-off falls at `burn` s (longer than measured only).
    table profile: the user's own time table (bsep_sim.engine.profile): Pc and the flows as fractions of nominal (or in bar and
    kg/s), linear between rows; `burn` is not used, cut-off is where Pc falls below 50 %.
    All profiles: coolant outlet pressure p_out = Pc(t) + dp_inj (mdot/mdot0)^2, floored at 1 atm, where dp_inj is
    the steady jacket-outlet pressure minus Pc (injector dP plus any orifice). The AEL injector-pressure channel
    (channels.inj_p) is deliberately NOT used for p_out, so start-up does not depend on another stand's plumbing."""
    profile: Literal["ramp", "ael", "table"] = "ramp"
    ox_lead: float = Field(0.5, ge=0, le=MAX_TIME, description="ramp: oxidiser flow leads t = 0 by this, s")
    pc_ramp: float = Field(0.25, gt=0, le=MAX_TIME, description="ramp: rise time of Pc and flows, s")
    burn: float | None = Field(None, gt=0, le=MAX_TIME, description="ramp: time Pc starts to fall, s (default 5.0); ael: stretch "
                                                       "the steady part so cut-off is at this time, None = as measured")
    shutdown_ramp: float = Field(0.1, gt=0, le=MAX_TIME)
    fuel_lag: float = Field(0.0, ge=0, le=MAX_TIME, description="coolant flow held at nominal this long after Pc < 50 %, s")
    p_hold: float = Field(101325.0, gt=0, description="floor on the jacket outlet pressure, Pa abs: 1 atm = open to "
                                                      "the chamber. Higher = a back-pressure (relief) element at the "
                                                      "jacket outlet that keeps the coolant pressurised at shutdown")
    t_after: float | None = Field(None, gt=0, le=MAX_TIME, description="time simulated after cut-off, s. None = until the coolant left in the jacket "
                                                          "cannot get hotter or boils, at least 6 s. The longest run is 60 s in both cases")
    soak_time: float | None = Field(None, gt=0, le=3600, description="heat soak-back and boil-off of the coolant left in the jacket: seconds "
                                    "simulated after the coolant flow has stopped, at the pressure p_hold (None = off)")
    ael_file: str | None = Field(None, description="ael: HDF5 path")
    channels: dict[str, str] = Field({"pc": "PTX101", "fuel_mdot": "M730", "ox_mdot": "M801", "inj_p": "PTX105"},
                                     description="ael: channel ids for pc, fuel_mdot, ox_mdot (inj_p is not used)")
    n_stations: int = Field(40, ge=10)
    n_liner: int = Field(5, ge=2)
    closeout_thickness: float | None = Field(None, gt=0, description="m. None = structures.closeout_thickness")
    re_turb: float = Field(1.0e4, gt=2300)
    table: dict[str, list[float]] | None = Field(None, description="table: columns against time, s (t, and any of pc, "
                                                 "fuel, ox as fractions of nominal, or pc_bar, fuel_kg_s, ox_kg_s); see "
                                                 "bsep_sim.engine.profile")
    table_file: str | None = Field(None, description="table: CSV path (header row of those column names)")

    @model_validator(mode="after")
    def _check(self):
        if self.profile != "table" and (self.table is not None or self.table_file is not None):
            raise ValueError("table and table_file are for profile 'table'")
        if self.profile == "table":
            if (self.table is None) == (self.table_file is None):
                raise ValueError("profile 'table' needs exactly one of table or table_file")
            if self.ael_file is not None:
                raise ValueError("ael_file is for profile 'ael'")
            if self.table is not None:
                from bsep_sim.engine.profile import check_columns
                check_columns(self.table)
        elif self.profile == "ramp":
            if self.ael_file is not None:
                raise ValueError("ael_file is for profile 'ael'")
            if self.burn is None:
                self.burn = 5.0
        else:
            if self.ael_file is None:
                raise ValueError("profile 'ael' needs ael_file")
            missing = {"pc", "fuel_mdot", "ox_mdot"} - set(self.channels)
            extra = set(self.channels) - {"pc", "fuel_mdot", "ox_mdot", "inj_p"}
            if missing or extra:
                raise ValueError(f"channels: missing {sorted(missing)}, unknown {sorted(extra)}")
        return self


class Injector(_M):
    """Injector elements. `type` selects the element: coax_swirl (default) is described here, the others take their inputs
    from `element` (injector/types.py, docs/models/injector-types.md).
    coax_swirl: ox-centred bi-swirl coaxial elements (injector/design.py): inner LOx swirler sized by swirl.size (inviscid),
    outer fuel swirler by swirl.size_outer_stage_fixed_core around the LOx post; the friction model is then run on the
    sized geometry. Element choices are inputs; the defaults are the E4 heritage values (E4 Test document Table 2)."""
    n_elements: int = Field(ge=1, le=1000, description="number of elements (no default: a design choice)")
    type: ElementType = Field("coax_swirl", description="element type")
    element: Element | None = Field(None, description="inputs of the types other than coax_swirl")
    cone_ox_deg: float = Field(120.7, ge=1, le=179, description="inner (LOx) full spray cone angle, deg (E4: 120.7)")
    n_inlets_ox: int = Field(2, ge=1, le=60, description="LOx tangential inlets per element (E4: 2)")
    n_inlets_fuel: int = Field(3, ge=1, le=60, description="fuel tangential inlets per element (E4: 3)")
    rbar_in_ox: float = Field(1.0, gt=0, description="LOx inlet arm radius / nozzle radius")
    rbar_in_fuel: float = Field(1.0, gt=0, description="fuel inlet arm radius / nozzle radius")
    t_post: float | None = Field(None, gt=0, description="LOx post wall + clearance, m, needed for coax_swirl (not "
                                 "dimensioned on the E4 drawing: no heritage value, so no default)")
    resize_to_friction: bool = Field(True, description="also scale each swirler so the friction model gives the "
                                                       "design pressure drop")
    layout: Layout | None = Field(None, description="face layout, recess, tolerance, seals and ports (injector/layout.py)")
    external: External | None = Field(None, description="a finished injector to use in place of the sized one "
                                                        "(injector/external.py)")
    high_frequency: HighFrequency | None = Field(None, description="inputs of the high-frequency instability screen, with "
                                                 "cavities and baffles (stability/high_frequency.py)")

    @model_validator(mode="after")
    def _type_inputs(self):
        bad = _check_injector(self)
        if bad:
            raise ValueError("injector: " + "; ".join(bad))
        return self


class OrificeInjector(_M):
    """Plain-orifice injector (bsep_sim.injector.orifice; docs/models/injector-n2o.md). Oxidiser and fuel each through
    n round holes at the feed block's pressure drops. Cd are inputs (published: Dyer 2007 0.66; Waxman 2013 0.6-0.8
    for N2O by inlet geometry). N2O flow model: nhne (Dyer/Solomon, default), spi or hem; all three are reported."""
    n_holes_ox: int = Field(ge=1, le=100_000)
    n_holes_fuel: int = Field(ge=1, le=100_000)
    cd_ox: float = Field(ge=1e-3, le=1)
    cd_fuel: float = Field(ge=1e-3, le=1)
    cd_source: str | None = Field(None, description="where the discharge coefficients come from, for example a cold-flow test")
    n2o_model: Literal["nhne", "spi", "hem"] = "nhne"


class InjectorFace(_M):
    """Injector face heat flux and steady face-plate temperature (bsep_sim.heat.injector_face; docs/models/heat-injector-face.md). Needs an
    injector or orifice_injector block and a feed block. The fuel stands behind the plate."""
    thickness: float = Field(gt=0, le=0.1, description="face plate thickness between the fuel gallery and the chamber, m")
    material: Literal[LINERS] | None = Field(None, description="plate material condition (None = the liner)")
    gallery_height: float | None = Field(None, gt=0, description="height of the fuel gallery behind the plate, m (sets the back-face coefficient)")
    h_back: float | None = Field(None, gt=0, description="back-face coefficient, W/(m2 K), in place of gallery_height")
    heat_flux: float | None = Field(None, gt=0, description="gas-side heat flux on the face, W/m2 (None = range from the OMS platelet injector data)")
    T_limit: float | None = Field(None, gt=0, description="plate temperature limit, K (the user's, none assumed)")

    @model_validator(mode="after")
    def _one_back(self):
        if (self.gallery_height is None) == (self.h_back is None):
            raise ValueError("injector_face needs exactly one of gallery_height and h_back")
        return self


class Uncooled(_M):
    """Chamber without a coolant jacket, for short fires (bsep_sim.heat.uncooled; docs/models/heat-uncooled.md). Replaces the cooling block. With a film
    block the heat sink is film-cooled only."""
    concept: Literal["heat_sink", "radiation", "ablative"]
    thickness: Station3 = Field(description="wall thickness at the chamber, throat and exit, m")
    material: Literal[LINERS] | None = Field(None, description="wall material condition (None = the liner); not for ablative")
    conductivity: float | None = Field(None, gt=0, description="another material: conductivity, W/(m K), with cp and density")
    cp: float | None = Field(None, gt=0, description="another material: heat capacity, J/(kg K)")
    density: float | None = Field(None, gt=0, description="another material: density, kg/m3")
    burn: float = Field(5.0, gt=0, le=600, description="burn time, s (heat sink and ablative)")
    T_start: float = Field(293.15, gt=0, description="wall temperature before the fire, K")
    emissivity: float | None = Field(None, gt=0, le=1, description="outer surface emissivity (needed for radiation, optional for the heat sink)")
    T_limit: float | None = Field(None, gt=0, description="wall temperature limit, K (None = the limit of the material. A higher value does not raise that limit)")
    n_stations: int = Field(41, ge=10, le=400)

    @model_validator(mode="after")
    def _check(self):
        user = [self.conductivity, self.cp, self.density]
        if any(v is not None for v in user) and (None in user or self.material is not None):
            raise ValueError("another material needs conductivity, cp and density together, and no material name")
        if self.concept == "radiation" and self.emissivity is None:
            raise ValueError("a radiation-cooled wall needs the emissivity of its outer surface (no default assumed)")
        return self


class NozzleLosses(_M):
    """Delivered-Isp losses beyond divergence (bsep_sim.nozzle.losses, bsep_sim.nozzle.kinetics; docs/models/nozzle-losses.md).
    Off unless this block is present. Both losses are UNVALIDATED for LOx/IPA."""
    boundary_layer: bool = Field(True, description="friction and heat-transfer loss (Powell TM 33-548 App. A with the Bartz "
                                 "1955 integral momentum equation)")
    kinetics: bool = Field(True, description="finite-rate recombination loss (GRI-Mech 3.0 rates, quasi-1D)")
    t_wall_over_t0: float | None = Field(None, gt=0, lt=1, description="hot-wall / stagnation temperature for the boundary "
                                         "layer when there is no cooling block (with a regen march its T_wg is used)")


LIMIT_KEYS = ("min", "max", "unit", "label", "source", "metric", "material", "note")          # of one entry of EngineConfig.limits
ALLOWANCE = "allowance"          # of limits.print_height: what is printed outside the gas path, m


NO_SOURCE = re.compile(r"\W*((no|without|un)[ -]?(known|source|sourced|reference)?|none( known| given| held)?|unknown|(a |my |our |best |rough |educated )*(guess|guessed|guesstimate|estimate|estimated|assumption|assumed)|"
                       r"not (known|given|stated|available)|n/?a|tb[cd]|todo|to do|xxx+|source|sources?|test|tests?|experience|engineering judge?ment|judge?ment|rule of thumb|[\W\d_]*)\W*")


class StatedError(_M):
    """Error of one measured or manufactured input, as its source states it. Carried by `bsep sensitivity` and `bsep uncertainty` only."""
    input: str = Field(description="input name of the what-if table: pc, of, eta_cstar, channel_width, ...")
    plus_minus: float = Field(gt=0, description="half width, in the unit of the what-if table (bar, mm, um, K, N), or in percent of the value")
    percent: bool = Field(False, description="plus_minus is in percent of the value")
    kind: Literal["standard", "limit"] = Field("limit", description="standard: one standard uncertainty. limit: the value is inside +- plus_minus")
    source: str = Field(min_length=4, description="where the number is stated: data sheet, calibration certificate, inspection report")

    @model_validator(mode="after")
    def _known(self):
        from bsep_sim.optimise.sensitivity import INPUTS
        if NO_SOURCE.fullmatch(self.source.strip().lower()):
            raise ValueError(f"{self.input}: {self.source!r} is not a source. Name the data sheet, the certificate or the report that states the error, or leave the entry out")
        if self.input not in INPUTS:
            raise ValueError(f"unknown input '{self.input}'. Choose from {', '.join(INPUTS)}")
        if INPUTS[self.input].integer:
            raise ValueError(f"{self.input} is a count and has no measurement error")
        if self.input == "gas_scale":
            raise ValueError("gas_scale is the multiplier of the gas-side model. Its error is that of the model, which comes from the held residuals, and a stated measurement error does not replace it")
        return self


# design limits by name, with the side each one needs ("either": a minimum, a maximum or both)
LIMIT_SIDES = {"T_wg_max": "max", "T_wg_melt": "max", "fuel_p_margin": "min", "ox_p_margin": "min", "l_star": "either", "liner_min": "min", "channel_min": "min", "rib_min": "min", "rib_max": "max", "roof_min": "min", "closeout_min": "min",
               "print_height": "max", "throat_diameter": "min", "exit_diameter": "max", "length": "max"}


def check_limits(limits):
    """Refuse a limit that would never be checked: a name nothing reads, or an entry without its number. Returns the limits."""
    import difflib
    import math
    for name, e in (limits or {}).items():
        if name not in LIMIT_SIDES:
            near = difflib.get_close_matches(str(name), LIMIT_SIDES, 1, 0.6)
            raise ValueError(f"{name}: no such limit" + (f", did you mean {near[0]}?" if near else "") + " Known limits: " + ", ".join(LIMIT_SIDES))
        if e is None:
            continue            # takes a limit of the profile away
        side = LIMIT_SIDES[name]
        want = "a minimum or a maximum (min, max)" if side == "either" else f"a {side}imum ({side})"
        if not isinstance(e, dict):
            raise ValueError(f"{name}: write it as {{{'min' if side == 'either' else side}: number, unit: ..., source: ...}}, not as {e!r}")
        given = {s: e.get(s) for s in ("min", "max") if e.get(s) is not None}
        for s, v in given.items():
            if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v):
                raise ValueError(f"{name}.{s}: expected a number")
        if not given or (side != "either" and side not in given):
            other = [k for k in e if k not in ("min", "max", "unit", "label", "source", "metric", "material", "allowance")]
            if name == "T_wg_max" and not given and not other:
                continue        # the wall is held to the limit of its liner all the same (server/compute.merged_limits)
            raise ValueError(f"{name}: needs {want}" + (f", {', '.join(map(str, other))} is not read" if other else ""))
    return limits


class FittingPort(_M):
    size: Literal["1/4", "3/8", "1/2", "3/4"] = Field(description="tube and thread size, inches")
    thread: Literal["NPT", "BSPP"] = "NPT"
    file: str | None = Field(None, description="maker STL or STEP file name in the local fittings folder, or None for the plain shape")
    flip: bool = False


class Fittings(_M):
    """Coolant port fittings. Size and thread set the tapped ports of the CAD parts and the 3-D view. No solver reads them."""
    inlet: FittingPort | None = None
    outlet: FittingPort | None = None


class Collector(_M):
    """How the fuel leaves the cooling jacket, in the 3-D view and the CAD parts. No solver reads it."""
    route: Literal["port", "manifold"] = "port"
    side: float | None = Field(None, gt=0, le=0.05, description="side of the ring passage at a transfer passage, m. None = from the channel flow area")
    side_end: float | None = Field(None, gt=0, le=0.05, description="side midway between transfer passages, m. None = 60 % of side")
    blend: float | None = Field(None, ge=0, le=0.02, description="blend radius where a transfer passage leaves the ring, m. None = up to 2 mm")
    passages: int | None = Field(None, ge=1, le=6, description="transfer passages into the injector. None = 4")
    bore: float | None = Field(None, gt=0, le=0.03, description="diameter of a transfer passage where it leaves the ring, m. None = the passages carry the channel flow area")
    angle: float | None = Field(None, ge=0, le=10, description="half angle at which a transfer passage opens towards the injector, deg. None = straight")

    version: Literal["topology"] | None = Field(None, description="topology: the stored topology-optimised shape (demo engine only) in place of the settings above")
    temperature: float | None = Field(None, gt=0, le=1500, description="temperature of the manifold shell for its strength check, K. Blank: NOT CHECKED")

    @model_validator(mode="after")
    def _taper(self):
        if self.side and self.side_end and self.side_end > self.side:
            raise ValueError("the ring is widest at its transfer passages: side_end must not be above side")
        return self


class BodyRibs(_M):
    count: int = Field(4, ge=1, le=24)
    start: float = Field(0.55, ge=0, le=0.95, description="first end, as a fraction of the length from the injector face")
    end: float = Field(0.8, ge=0.05, le=1, description="second end, as a fraction of the length")
    height: float = Field(0.004, ge=0.001, le=0.02, description="height off the wall, m")
    width: float = Field(0.003, ge=0.0015, le=0.01, description="thickness, m")
    bridge: bool = Field(True, description="straight outer edge across the throat")


class Body(_M):
    """Outside features of the body, in the preview and the CAD parts. No solver reads them."""
    ribs: BodyRibs | None = None
    scallop: float | None = Field(None, gt=0, le=0.015, description="depth of the flange scallops, m")
    fillet: float = Field(0.003, ge=0, le=0.01, description="blend radius where a rib meets the wall, m")
    temperature: float | None = Field(None, gt=0, le=1500, description="flange temperature for its strength check, K. Blank: NOT CHECKED")
    flange_t: float | None = Field(None, ge=0.004, le=0.03, description="flange thickness, m. None = 8 mm")
    bolts: int | None = Field(None, ge=4, le=36, description="flange bolts. None = 6")
    ring_ribs: int | None = Field(None, ge=0, le=120, description="thin ribs round each manifold ring in the full render. A look that the CAD parts leave out. None = by the size of the wall, 0 = none")
    rib_load: float | None = Field(None, gt=0, le=1e6, description="axial load the outside ribs are checked to carry by themselves, N. Blank: the thrust")


class Isogrid(_M):
    """A rib pattern on the outer shell, outside the channel closeout, which is never cut into. No solver reads it."""
    mode: Literal["look", "functional"] = Field("functional", description="look: appearance only, NOT CHECKED. functional: mass, buckling and stress of the ribbed shell")
    pattern: Literal["iso", "ortho", "diamond", "hex"] = Field("iso", description="triangles, rectangles, diamonds or hexagons (hexagons are a look only)")
    cells: int = Field(24, ge=6, le=80, description="cells around the engine. A cell's width follows the wall radius, so the throat cells are smaller")
    aspect: float = Field(1.0, ge=0.4, le=3, description="rectangles: cell length along the engine over its width")
    angle: float = Field(45.0, ge=20, le=70, description="diamonds: angle of the ribs from the engine axis, deg")
    twist: float = Field(0.0, ge=-45, le=45, description="pattern spiralled about the axis, deg")
    rib_w: float = Field(0.0015, ge=0.0008, le=0.008, description="rib thickness, m")
    rib_h: float = Field(0.003, ge=0.0005, le=0.012, description="rib height above the skin, m")
    skin: float = Field(0.0, ge=0, le=0.005, description="skin added on top of the channel closeout, m")
    fillet: float = Field(0.0008, ge=0, le=0.004, description="blend radius at the foot of a rib, m")
    node_d: float = Field(0.0, ge=0, le=0.012, description="diameter of a round boss where ribs cross, m. 0 is none")
    self_support: bool = Field(True, description="45 degree underside on ribs that would overhang when printed injector face down")
    start: float = Field(0.05, ge=0, le=1, description="first end of the pattern, fraction of the length from the injector face")
    end: float = Field(0.95, ge=0, le=1, description="second end, fraction of the length")
    throat_gap: float = Field(0.0, ge=0, le=0.4, description="length left plain each side of the throat, fraction of the engine length")
    fade: float = Field(0.008, ge=0, le=0.05, description="distance over which ribs die out at the mount lugs and engraved marks, m")
    axial_load: float | None = Field(None, gt=0, le=1e7, description="compression along the engine, N. Blank: the thrust")
    moment: float = Field(0.0, ge=0, le=1e6, description="bending moment on the shell, N m")
    pressure: float = Field(0.0, ge=0, le=3e7, description="internal pressure the shell alone is asked to hold, Pa. 0: left to the liner and channel ribs")
    temperature: float = Field(400.0, ge=250, le=1200, description="shell temperature for stiffness and yield, K")
    safety: float = Field(1.5, ge=1, le=4, description="factor on every load")
    stiffness: float = Field(2.0, ge=1, le=50, description="least mass search: bending stiffness wanted, times the plain shell")


class Mount(_M):
    """How the engine is held. No solver reads it. Its strength is checked on the page (structures/mount_checks.py, UNVALIDATED)."""
    type: Literal["lugs", "struts", "plate", "gimbal", "trunnion"] = Field("lugs", description="kind of mount")
    station: float = Field(0.45, ge=0.05, le=0.9, description="lug bore centre, or the pivot of a trunnion, as a fraction of the length from the injector face")
    actuator_station: float = Field(0.25, ge=0.05, le=0.9, description="actuator lug of a trunnion mount, as a fraction of the length")
    angle: float = Field(45.0, ge=0, le=360, description="angle of the first lug, pin or frame hole about the axis, deg")
    count: int = Field(2, ge=1, le=12, description="lugs, struts or frame bolts")
    bore: float = Field(0.008, ge=0.003, le=0.03, description="lug bore or frame hole diameter, m")
    lug_t: float = Field(0.006, ge=0.003, le=0.02, description="lug plate thickness, m")
    reach: float = Field(0.018, ge=0.008, le=0.06, description="lug bore centre out from the wall, m")
    fillet: float = Field(0.005, ge=0, le=0.01, description="blend radius where a lug meets the wall, m")
    plate_t: float = Field(0.008, ge=0.004, le=0.025, description="thickness of the thrust plate or gimbal ring, m")
    plate_radius: float | None = Field(None, gt=0, le=0.3, description="outer radius of the thrust plate, m. None = from the flange")
    rise: float = Field(0.05, ge=0.02, le=0.3, description="height above the flange of the gimbal pivot and of the vehicle ends of struts and actuators, m")
    frame_radius: float = Field(0.09, ge=0.02, le=0.5, description="radius of the vehicle ring the struts go to, m")
    pivot_d: float = Field(0.01, ge=0.004, le=0.03, description="pivot pin diameter, m")
    rod_d: float = Field(0.012, ge=0.004, le=0.05, description="strut or actuator diameter, m")
    anchor_radius: float | None = Field(None, gt=0, le=0.5, description="radius of the vehicle end of each actuator, m. None = clear of the flange at full swing")
    swing: float = Field(5.0, ge=0, le=15, description="largest swing of a gimbal or trunnion mount, deg each way")
    load_factor: float = Field(1.0, ge=1, le=20, description="strength checks: factor on the thrust for the start transient or flight loads. Safety factors come on top")
    temperature: float | None = Field(None, gt=0, le=1500, description="temperature of the printed lugs and pins, K. Blank: their strength is NOT CHECKED")
    actuator_force: float | None = Field(None, gt=0, le=1e6, description="largest force an actuator can push, N (its stall force). Blank: what it loads is NOT CHECKED")
    part_yield: float | None = Field(None, gt=0, description="yield strength of the separate steel or aluminium parts and pins at service temperature, Pa. Blank: NOT CHECKED")
    part_uts: float | None = Field(None, gt=0, description="their ultimate tensile strength, Pa")
    part_E: float | None = Field(None, gt=0, description="their Young's modulus, Pa, for buckling")
    load_share: float = Field(1.0, ge=1, le=3, description="strength checks: load of the busiest lug, strut or screw over an equal share")
    pin_clamp: float = Field(0.0, ge=0, le=1e6, description="clamp force of the pin bolt on the lug seating faces, N (0: a pin that does not clamp)")
    vibration_asd: float | None = Field(None, gt=0, le=10, description="flat random vibration level, g2/Hz. Blank: covered by load_factor only")
    natural_frequency: float | None = Field(None, gt=0, le=5000, description="lowest natural frequency of the engine on its mount, Hz")
    vibration_q: float = Field(10.0, ge=1, le=100, description="amplification at that frequency (10 is the usual assumption)")
    engine_mass: float | None = Field(None, gt=0, le=1e4, description="mass of the engine that shakes on the mount, kg")
    bolt_proof: float | None = Field(None, gt=0, description="proof strength of the frame bolts of a thrust plate, Pa (class 8.8: 580 MPa). Blank: NOT CHECKED")
    bolt_uts: float | None = Field(None, gt=0, description="their tensile strength, Pa (class 8.8: 800 MPa)")
    vehicle_t: float | None = Field(None, gt=0, le=0.1, description="thickness of the vehicle's bracket, yoke cheek, bearing or bulkhead at the joint, m. Blank: NOT CHECKED")
    vehicle_yield: float | None = Field(None, gt=0, description="yield strength of that vehicle part, Pa")
    vehicle_uts: float | None = Field(None, gt=0, description="its ultimate tensile strength, Pa")


class Mark(_M):
    on: bool = True
    text: str | None = Field(None, min_length=1, max_length=40, description="lettering, if there is no `svg`")
    svg: str | None = Field(None, max_length=60000, description="a logo or pattern as the text of an SVG file")
    art: Literal["streams", "band", "bridge", "plate", "contour", "rosette"] | None = Field(None, description="our own artwork (cad/artwork.py) in place of `text` and `svg`. plate: the numbers of this design")
    place: Literal["chamber", "nozzle", "flange", "exit", "lug", "ring", "exit_ring"] = Field("chamber", description="exit (the nozzle end face), lug, ring and exit_ring (the round of a manifold ring) are drawn in the full render only")
    mode: Literal["raised", "cut"] = "raised"
    size: float = Field(0.012, ge=0.002, le=0.08, description="height of the mark, m")
    depth: float = Field(0.0005, ge=0.0001, le=0.002, description="height off the surface or depth into it, m")
    station: float = Field(0.5, ge=0, le=1, description="centre along the place, 0 at the injector end")
    angle: float = Field(90.0, ge=0, le=360, description="centre about the axis, deg")
    tilt: float = Field(0.0, ge=-180, le=180, description="turn of the mark on the surface, deg")
    copies: int = Field(1, ge=0, le=48, description="equal copies about the axis, for a pattern. 0: as many as fit")

    @model_validator(mode="after")
    def _drawn(self):
        if not self.text and not self.svg and not self.art:
            raise ValueError("a mark needs `text`, `svg` or `art`")
        return self


class Engraving(_M):
    """Lettering, logos and patterns on the outside of the body, in the preview, the CAD parts and the full render. No solver reads them."""
    marks: list[Mark] = Field(default_factory=list, max_length=20)
    min_stroke: float = Field(0.0005, ge=0.0001, le=0.003, description="thinnest stroke or gap the printer resolves, m (a workshop setting)")
    temperature: float | None = Field(None, gt=0, le=1500, description="temperature of the wall under cut marks for its strength check, K. Blank: NOT CHECKED")
    max_depth: float = Field(0.001, ge=0.0002, le=0.002, description="tallest raised or deepest cut mark before a warning, m (a workshop setting)")


class InputMode(_M):
    """How the app treats one input: the ends of a Range or a Limit, or the value of a Target, in SI."""
    state: Literal["fixed", "solve", "range", "limit", "target"]
    stage: str | None = Field(None, pattern=r"^[a-z]+$")
    k: str | None = Field(None, pattern=r"^\w+$")
    core: str | None = Field(None, pattern=r"^\w+$")
    min: float | None = None
    max: float | None = None
    value: float | None = None
    n: int | None = Field(None, ge=2, le=100)
    pts: bool | None = None
    auto: bool | None = None
    choices: list[str | float | bool | None] | None = None


class Modes(_M):
    inputs: dict[str, InputMode] = {}
    core: dict[str, InputMode] = Field({}, description="Solve, Fixed or Target of the core quantities")
    at: dict[str, float] = Field({}, description="values of the core quantities that `core` belongs to. With other values in the file, `core` is left out")


class EngineConfig(_M):
    schema_version: int = Field(CONFIG_VERSION, ge=1, le=CONFIG_VERSION, description="file schema version (bsep_sim.engine.migrate); "
                                "older files are upgraded on load, `bsep migrate FILE` shows how")
    name: str
    operating: Operating
    chamber: Chamber
    cooling: list[Cooling] | None = Field(None, min_length=1)
    feed: "Feed | None" = None
    feed_system: FeedSystem | None = Field(None, description="tanks, lines, valves and pressurant bottle (bsep_sim.feed); used by `bsep feed` only")
    manifold_shape: ManifoldShape | None = Field(None, description="shape of the jacket ring manifold (bsep_sim.feed.manifold); used by `bsep manifold` and the Feed stage")
    igniter: IgniterStage | None = Field(None, description="igniter and its timing (bsep_sim.igniter); used by `bsep igniter` and the Igniter stage")
    structures: Structures | None = None
    film: Film | None = None
    deposit: Deposit | None = None
    coating: Coating | None = Field(None, description="thermal-barrier coating layer with bond-line check (off by default)")
    channel_fault: ChannelFault | None = Field(None, description="one blocked or rougher channel what-if (off by default)")
    screens: Screens | None = None
    fittings: Fittings | None = Field(None, description="coolant inlet and outlet fittings: they set the tapped ports of the CAD parts and are drawn in place (off by default)")
    collector: Collector | None = Field(None, description="how the fuel leaves the jacket: outside port (default) or built-in manifold, in the 3-D view and the CAD parts")
    body: Body | None = Field(None, description="outside ribs and a scalloped flange (off by default)")
    isogrid: Isogrid | None = Field(None, description="rib pattern on the outer shell (off by default)")
    mount: Mount | None = Field(None, description="how the engine is held: lugs, struts, plate, gimbal or trunnion (off by default)")
    engraving: Engraving | None = Field(None, description="lettering, logos and patterns on the body, raised or cut (off by default)")
    look: Literal["simple", "metal", "full"] | None = Field(None, description="look of the 3-D view, pictures and videos (default metal). Display only: no solver reads it")
    modes: Modes | None = Field(None, description="Range, Limit, Target and Solve of the inputs in the app. Kept for the app only: no solver reads it")
    gas_side: GasSide | None = None
    transient: Transient | None = None
    injector: Injector | None = None
    orifice_injector: OrificeInjector | None = None
    injector_face: InjectorFace | None = Field(None, description="injector face heat flux and plate temperature (off by default)")
    losses: NozzleLosses | None = None
    uncooled: Uncooled | None = Field(None, description="chamber without a jacket: heat sink, radiation-cooled or ablative wall (in place of cooling)")
    limits_profile: str | None = Field(None, description="named set of design limits that travel with this design (server: lpbf_in718); "
                                       "None = no limits beyond the feed margin")
    limits: dict | None = Field(None, description="design limits by name: {T_wg_max: {max, unit, label, source}, rib_min: {min, ...}}. "
                                "Overrides the profile. A null entry removes one. T_wg_max: `material` names the liner it was "
                                "measured on. For another liner the limit held for that liner is used")
    stated_errors: list[StatedError] | None = Field(None, description="errors of the inputs with their source. No error is assumed for an input that is not listed")
    liner: Literal[LINERS] = Field("IN718", description="liner material CONDITION (bsep_sim.materials.liner names, "
                                   "properties and sources in bsep_sim.materials.registry). IN718 conditions use the "
                                   "structures.*_condition tables. Every other condition takes its structural properties "
                                   "from the registry and says 'no data for <property>' where none is held")
    gas_side_constant: Literal["bartz_1957", "bartz_1965"] = Field(
        "bartz_1957", description="Bartz Eq 7 constant: 0.026 (1957, default) or 0.0225 (Bartz 1965, CR-62615); "
                                  "published alternatives, neither tuned (docs/models/heat-gas-side.md)")

    @field_validator("limits")
    @classmethod
    def _limit_numbers(cls, v):
        """min and max of every entry as numbers, and no key that nothing reads. The entries are free-form, so nothing else reads `1e-3` (text in
        YAML 1.1) as the number it is, or finds a misspelt key."""
        out = {}
        for name, e in (v or {}).items():
            if e is not None and not isinstance(e, dict):
                raise ValueError(f"{name}: {e!r} is no limit. Give the number and what it is, for example {name}: {{max: 900}}, or null to remove a limit")
            e = dict(e) if isinstance(e, dict) else e
            known = LIMIT_KEYS + ((ALLOWANCE,) if name == "print_height" else ())
            odd = [k for k in e if k not in known] if isinstance(e, dict) else []
            if odd:
                raise ValueError(f"{name}: unknown key {', '.join(map(repr, odd))}, one of {', '.join(known)}")
            for k in ("min", "max", ALLOWANCE) if isinstance(e, dict) else ():
                x = e.get(k)
                if x is None:
                    continue
                try:
                    n = math.nan if isinstance(x, bool) else float(x)
                except (TypeError, ValueError):
                    n = math.nan
                if not math.isfinite(n):
                    raise ValueError(f"{name}.{k} = {x!r} is not a number")
                if n < 0 and k == "min" and name in ("fuel_p_margin", "ox_p_margin"):
                    raise ValueError(f"{name}.min = {x!r} Pa is below 0: an engine with a negative spare pressure is short of supply. Give 0 or more")
                e[k] = n if isinstance(x, str) else x
            out[name] = e
        return None if v is None else out

    @field_validator("limits_profile")
    @classmethod
    def _known_profile(cls, v):
        if v:
            from bsep_sim.server.compute import PROFILES
            if v not in PROFILES:
                raise ValueError(f"unknown limits profile {v!r}, one of {', '.join(sorted(PROFILES))}")
        return v

    @property
    def fuel_supply_T(self) -> float:
        """Temperature at which the fuel reaches the engine, K: the inlet of the jacket that it cools, else its injection temperature."""
        k = next((k for k in self.cooling or [] if k.coolant == self.operating.fuel), None)
        return float(k.T_in if k is not None else self.operating.fuel_T)

    @model_validator(mode="before")
    @classmethod
    def _one_circuit(cls, d):
        if isinstance(d, dict) and isinstance(d.get("cooling"), dict):
            d = {**d, "cooling": [d["cooling"]]}
        if isinstance(d, dict) and isinstance(d.get("deposit"), dict) and isinstance(d["deposit"].get("thickness"), (int, float)) and d["deposit"]["thickness"] == 0:
            d = {**d, "deposit": None}          # a layer of no thickness is no layer: nothing then relies on it
        return d

    @field_validator("limits")
    @classmethod
    def _limits_are_checked(cls, v):
        return check_limits(v)

    @model_validator(mode="after")
    def _one_error_each(self):
        n = [e.input for e in self.stated_errors or []]
        if len(set(n)) != len(n):
            raise ValueError("stated_errors: " + ", ".join(sorted({x for x in n if n.count(x) > 1})) + " is listed more than once")
        return self

    @model_validator(mode="after")
    def _injector_inlet(self):
        self.operating = self.operating.model_copy()          # another engine may be built from the same object
        self.operating._inj_over_pc = 1.0 + self.feed.dp_inj_over_pc_fuel if self.feed is not None else 1.0
        return self

    @model_validator(mode="after")
    def _size_limits(self):
        from bsep_sim.engine.size_limits import normalise
        self.limits = normalise(self.limits)
        return self

    @model_validator(mode="after")
    def _liner(self):
        if self.uncooled is not None and self.cooling:
            raise ValueError("uncooled replaces the cooling block: give one or the other")
        for k in self.cooling or []:
            if k.coolant == "ETHANOL" and self.operating.fuel != "ETHANOL":
                raise ValueError("ETHANOL coolant needs operating.fuel ETHANOL")
            if k.coolant == "IPA" and self.operating.fuel != "IPA":
                raise ValueError("IPA coolant needs operating.fuel IPA")
            path = None if self.feed is None or k.coolant == "WATER" else self.feed.path_ox if k.coolant == "LOX" else self.feed.path_fuel
            twice = [n for n in ("inlet_manifold", "turn_in", "turn_out") if getattr(path, n, None) is not None]
            if k.manifold is not None and twice:
                raise ValueError(f"the cooling.manifold block already works out {', '.join(twice)}: leave them blank in the feed path")
            if k.coolant == "LOX" and self.operating.oxidizer != "LOX":
                raise ValueError("LOX coolant needs operating.oxidizer LOX")
            if k.coolant in ("METHANE", "RP1") and self.operating.fuel != k.coolant:
                raise ValueError(f"{k.coolant} coolant needs operating.fuel {k.coolant}")
            if k.coolant in ("IPA", "ETHANOL", "METHANE", "RP1") and self.operating.fuel_water:
                raise ValueError("cooling with a water blend is unavailable: no honest blend transport properties "
                                 "(docs/models/propellants.md); use neat fuel or remove the cooling block")
        if self.injector is not None and self.injector.type == "coax_swirl" and (
                self.operating.oxidizer != "LOX" or self.operating.fuel not in ("IPA", "ETHANOL") or self.operating.fuel_water):
            raise ValueError("the swirl injector is coded for LOX with neat IPA or ETHANOL. Use orifice_injector or another "
                             "injector.type")
        if self.injector is not None and self.operating.fuel_water:
            raise ValueError("injector sizing needs the fuel density: none is held for water blends")
        if self.injector is not None and self.orifice_injector is not None:
            raise ValueError("give one of injector or orifice_injector")
        if self.film is not None and self.operating.fuel != "IPA":
            raise ValueError("the film model is coded for IPA only")
        return self

    def deg(self, v):
        return None if v is None else math.radians(v)
