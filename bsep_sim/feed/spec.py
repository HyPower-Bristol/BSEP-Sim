# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Input schema of the feed system (config block `feed_system`, or a file of its own). SI units, absolute pressures."""
from __future__ import annotations

from typing import Annotated, Literal, Union

from pydantic import BaseModel, ConfigDict, Field, model_validator

DRAWN_TUBE_ROUGHNESS = 5e-6 * 0.3048     # m, SP-125 Table 7-3 "Drawn tubing with very clean surface", 0.000005 ft
VENTURI_RECOVERY = 0.8                   # SP-125 p. 299: flow set by the inlet for a pressure differential of 20 % of the inlet pressure or more


class _M(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class Pipe(_M):
    kind: Literal["pipe"] = "pipe"
    name: str = ""
    d: float = Field(gt=0, description="inside diameter, m")
    length: float = Field(gt=0, description="m")
    roughness: float = Field(DRAWN_TUBE_ROUGHNESS, ge=0, description="absolute roughness, m")
    dz: float = Field(0.0, description="outlet height minus inlet height along the thrust axis, m")
    wall: float | None = Field(None, gt=0, description="wall thickness, m, for the wave speed (None: rigid wall, the highest wave speed)")
    E: float | None = Field(None, gt=0, description="Young's modulus of the wall, Pa (needed with wall)")
    nu: float = Field(0.3, ge=0, lt=0.5, description="Poisson's ratio of the wall")

    @model_validator(mode="after")
    def _wall(self):
        if self.wall is not None and self.E is None:
            raise ValueError("a pipe with a wall thickness needs E")
        return self


class Fitting(_M):
    kind: Literal["fitting"] = "fitting"
    name: str = ""
    type: Literal["entrance", "elbow_90", "elbow_90_medium", "elbow_90_long", "elbow_45", "tee"]
    d: float = Field(gt=0, description="inside diameter the loss coefficient refers to, m")
    count: int = Field(1, ge=1)


class Valve(_M):
    kind: Literal["valve"] = "valve"
    name: str = ""
    type: Literal["ball", "butterfly", "gate", "poppet", "venturi", "check_poppet", "check_swing"]
    d: float = Field(gt=0, description="bore the loss coefficient refers to, m")
    opening: float | None = Field(None, gt=0, description="ball and butterfly: degrees, 90 = open. gate: fraction, 1 = open. None = open")


class Change(_M):
    kind: Literal["change"] = "change"
    name: str = ""
    d_in: float = Field(gt=0, description="m")
    d_out: float = Field(gt=0, description="m")


class Loss(_M):
    """Any part with a supplier's figure: a flow coefficient K_v, or a loss coefficient K on a bore d."""
    kind: Literal["loss"] = "loss"
    name: str = ""
    kv: float | None = Field(None, gt=0, description="m3/h of water at 1 bar drop (K_v = 0.865 C_v)")
    K: float | None = Field(None, ge=0)
    d: float | None = Field(None, gt=0, description="bore for K, m")

    @model_validator(mode="after")
    def _one(self):
        if (self.kv is None) == (self.K is None) or (self.K is not None and self.d is None):
            raise ValueError("give kv, or K with d")
        return self


class Filter(_M):
    """Clean drop from the supplier at one flow, scaled to the working flow."""
    kind: Literal["filter"] = "filter"
    name: str = ""
    dp_ref: float = Field(gt=0, description="clean pressure drop at the reference flow, Pa")
    mdot_ref: float = Field(gt=0, description="kg/s")
    rho_ref: float = Field(gt=0, description="density of the reference fluid, kg/m3")
    law: Literal["turbulent", "laminar"] = Field("turbulent", description="turbulent: dp ~ rho Q^2. laminar: dp ~ mu Q (needs mu_ref)")
    mu_ref: float | None = Field(None, gt=0, description="viscosity of the reference fluid, Pa s")
    dirt_factor: float = Field(1.0, ge=1.0, description="multiplier on the clean drop for a loaded element")

    @model_validator(mode="after")
    def _mu(self):
        if self.law == "laminar" and self.mu_ref is None:
            raise ValueError("a laminar filter needs mu_ref")
        return self


class Orifice(_M):
    kind: Literal["orifice"] = "orifice"
    name: str = ""
    cda: float = Field(gt=0, description="discharge coefficient times area, m2")
    source: str = Field("", max_length=200, description="where the area comes from: a drawing, a water test or a fire")


class Venturi(_M):
    kind: Literal["venturi"] = "venturi"
    name: str = ""
    d_throat: float = Field(gt=0, description="m")
    cd: float = Field(gt=0, le=1.0, description="discharge coefficient in cavitating flow (supplier or calibration)")
    recovery: float = Field(VENTURI_RECOVERY, gt=0, lt=1, description="highest outlet/inlet pressure ratio that still cavitates")


Part = Annotated[Union[Pipe, Fitting, Valve, Change, Loss, Filter, Orifice, Venturi], Field(discriminator="kind")]


class PathLoss(_M):
    """One loss between the delivery point and the chamber. Give one of `fitting` (a coefficient of the table), `K`, or `dp` measured
    at `mdot_ref`. A coefficient refers to the velocity head in `bore`. A turn with a blank bore uses the head in the channels."""
    fitting: Literal["entrance", "elbow_90", "elbow_90_medium", "elbow_90_long", "elbow_45", "tee", "exit"] | None = Field(
        None, description="published coefficient: SP-125 Table 7-4, or exit = Borda-Carnot loss of the whole velocity head")
    K: float | None = Field(None, ge=0, le=1e4, description="loss coefficient from another source")
    dp: float | None = Field(None, ge=0, description="measured total pressure drop at mdot_ref, Pa")
    mdot_ref: float | None = Field(None, gt=0, description="flow dp was measured at, kg/s")
    rho_ref: float | None = Field(None, gt=0, description="density of the test liquid, kg/m3 (None: the propellant)")
    bore: float | None = Field(None, gt=0, description="bore the coefficient refers to, m (a passage of another shape: the round bore of the same area)")
    paths: int = Field(1, ge=1, le=10_000, description="equal passages side by side that share the flow, for example 2 for the two arms of a ring")
    source: str | None = Field(None, max_length=300, description="where K or dp comes from (needed with K and dp)")

    @model_validator(mode="after")
    def _one(self):
        if sum(v is not None for v in (self.fitting, self.K, self.dp)) != 1:
            raise ValueError("give one of fitting, K and dp")
        if (self.dp is None) != (self.mdot_ref is None):
            raise ValueError("dp and mdot_ref go together")
        if self.rho_ref is not None and self.dp is None:
            raise ValueError("rho_ref goes with dp")
        if self.fitting is None and not (self.source or "").strip():
            raise ValueError("K and dp need a source")
        return self


class LineNote(_M):
    """What is not checked about a line loss of the pressure budget that came from the feed system. It holds for that value only."""
    dp: float = Field(ge=0, description="the line loss it belongs to, Pa")
    text: str = Field(min_length=1, max_length=600)


class SupplyPath(_M):
    """Losses between the delivery point and the chamber that the jacket march and the injector drop leave out
    (docs/models/supply-losses.md). A blank one is listed as not included and the supply pressure reads NOT CHECKED."""
    inlet_fitting: PathLoss | None = Field(None, description="fitting that brings the propellant into the engine, whole flow")
    inlet_manifold: PathLoss | None = Field(None, description="jacket inlet ring, from the fitting to the channels. Leave blank with a cooling.manifold block")
    turn_in: PathLoss | None = Field(None, description="turn and entry from the inlet ring into the channels")
    pass_turn: PathLoss | None = Field(None, description="each turn between two passes of a jacket with more than one")
    turn_out: PathLoss | None = Field(None, description="exit and turn out of the channels")
    injector_manifold: PathLoss | None = Field(None, description="passage or dome from the jacket outlet, or from the inlet fitting, to the injector holes")

    @model_validator(mode="after")
    def _bores(self):
        for k in ("inlet_fitting", "inlet_manifold", "injector_manifold"):
            v = getattr(self, k)
            if v is not None and v.dp is None and v.bore is None:
                raise ValueError(f"{k} needs the bore its coefficient refers to")
        return self


class Tank(_M):
    volume: float = Field(gt=0, description="total tank volume, m3")
    liquid: float = Field(gt=0, description="liquid volume at the start, m3")
    p: float = Field(gt=0, description="gas pressure at the start (the regulator set pressure when regulated), Pa abs")
    T: float | None = Field(None, gt=0, description="liquid temperature, K (None: the engine's propellant temperature)")
    unusable: float = Field(0.0, ge=0, lt=1, description="fraction of the liquid that stays in the tank and lines")
    head: float = Field(0.0, description="height of the liquid surface above the first part, m")

    @model_validator(mode="after")
    def _gas(self):
        if self.liquid >= self.volume:
            raise ValueError("the tank needs gas volume: liquid must be less than volume")
        return self


class Regulator(_M):
    dp_min: float = Field(0.0, ge=0, description="smallest inlet minus outlet pressure at which it still holds its set pressure, Pa")
    droop: float = Field(0.0, ge=0, description="fall of the outlet pressure below the set pressure while flowing, Pa")
    cda: float | None = Field(None, gt=0, description="effective flow area (Cd A) fully open, m2. Checked against the area needed")


class Side(_M):
    tank: Tank
    line: list[Part] = Field(min_length=1, description="parts in flow order, tank outlet to engine inlet")
    pressurisation: Literal["regulated", "blowdown"] = "regulated"
    regulator: Regulator = Field(default_factory=Regulator)
    gas_T: float = Field(293.15, gt=0, description="gas temperature in the tank at the start, K")
    rating: float | None = Field(None, gt=0, description="pressure rating of the line, Pa abs. Checked against the start and stop peaks")
    collapse: float = Field(1.0, ge=1.0, description="gas drawn / gas needed with no heat loss to the propellant")
    line_factor: float = Field(1.0, gt=0, le=20, description="measured over calculated loss of the pipes, fittings, valves and filters. Orifices, venturis and height are left out")
    line_factor_source: str = Field("", max_length=200, description="the fire or test the factor comes from")
    line_factor_flow: tuple[float, float] | None = Field(None, description="lowest and highest flow the factor was measured at, kg/s")


class Bottle(_M):
    volume: float = Field(gt=0, description="m3")
    p: float = Field(gt=0, description="gas pressure in the full bottle at the start, Pa abs")
    T: float = Field(293.15, gt=0, description="K")


class SideEvent(_M):
    """Main valve of one side. Times in s from the start (or stop) command."""
    valve: int | None = Field(None, ge=0, description="index of the main valve in the line (None: the first ball, butterfly, gate or poppet valve)")
    open_at: float = Field(0.0, ge=0)
    open_time: float = Field(0.05, ge=0, description="stroke time, shut to open. The effective area is linear in time")
    close_at: float = Field(0.0, ge=0)
    close_time: float = Field(0.05, ge=0, description="stroke time, open to shut")
    volume: float | None = Field(None, ge=0, description="volume to fill after the listed pipes: jacket, manifold and dome, m3 (None: not counted, and the "
                                 "hard-start screen is not run)")


class Start(_M):
    fuel: SideEvent = Field(default_factory=SideEvent)
    ox: SideEvent = Field(default_factory=SideEvent)
    ignition_at: float | None = Field(None, ge=0, description="igniter lit, s from the start command (None: taken as lit from 0, and the hard-start screen is not run)")
    ignition_delay: float | None = Field(None, ge=0, description="time both propellants are in the chamber with the igniter lit before they burn, s (None or 0: "
                                         "taken as 0, and the hard-start screen is not run)")
    duration: float = Field(1.0, gt=0, le=20, description="length of the start run, and of the stop run after the last valve is shut, s")


class Trapped(_M):
    """Line segment that can be shut in full of liquid between two closed valves."""
    name: str = "Segment"
    side: Literal["fuel", "ox"]
    volume: float = Field(gt=0, description="m3")
    p: float = Field(gt=0, description="pressure when shut in, Pa abs")
    T: float | None = Field(None, gt=0, description="liquid temperature when shut in, K (None: the tank liquid)")
    T_env: float = Field(gt=0, description="hottest the segment can get, K")
    limit: float = Field(gt=0, description="highest pressure the segment may see, Pa abs")
    heat: float | None = Field(None, gt=0, description="heat flow into the segment, W")
    gas: float = Field(0.0, ge=0, lt=1, description="share of the volume that is gas when shut in")
    relief: float | None = Field(None, gt=0, description="opening pressure of the relief valve, Pa abs (None: no relief)")
    relief_cda: float | None = Field(None, gt=0, description="effective area of the relief valve, m2")
    d: float | None = Field(None, gt=0, description="inside diameter, m (for the growth of the wall)")
    wall: float | None = Field(None, gt=0, description="wall thickness, m (None: rigid wall)")
    E: float | None = Field(None, gt=0, description="Young's modulus of the wall, Pa")
    nu: float = Field(0.3, ge=0, lt=0.5)
    alpha: float = Field(0.0, ge=0, description="linear thermal expansion of the wall, 1/K")

    @model_validator(mode="after")
    def _ok(self):
        if self.wall is not None and (self.E is None or self.d is None):
            raise ValueError("a segment with a wall thickness needs d and E")
        if self.limit <= self.p:
            raise ValueError("the limit must be above the pressure when shut in")
        return self


class ManifoldShape(_M):
    """Ring manifold at one end of a single-pass jacket (docs/models/manifold-shape.md). Square section, widest at the ports."""
    ring: Literal["inlet", "outlet"] = "inlet"
    target: float = Field(0.02, gt=0, lt=1, description="largest (max - min) / mean of the channel flows")
    side_max: float = Field(0.015, gt=0, description="largest side of the section, m")
    side_min: float = Field(0.0015, gt=0, description="smallest side of the section, m")
    ports_max: int = Field(2, ge=1, le=6, description="ring sizes are found for 1 port up to this many")
    side_port: float | None = Field(None, gt=0, description="side at a port, m (None: find the smallest ring)")
    side_end: float | None = Field(None, gt=0, description="side midway between ports, m (None: constant section)")
    ports: int = Field(1, ge=1, le=6, description="number of ports when side_port is given")
    gammas: list[float] = Field([0.0, 1.0], min_length=1, max_length=5, description="share of the ring speed the channel flow keeps, 0 to 1. Every value is run")
    K_in: float = Field(0.5, ge=0, description="channel entry loss on its dynamic head (sharp edge)")
    K_out: float = Field(1.0, ge=0, description="channel exit loss on its dynamic head")
    roughness: float = Field(0.0, ge=0, description="sand-grain roughness of the ring, m")

    @model_validator(mode="after")
    def _ok(self):
        if self.side_min >= self.side_max:
            raise ValueError("the smallest side must be below the largest side")
        if any(not 0.0 <= g <= 1.0 for g in self.gammas):
            raise ValueError("gammas must lie between 0 and 1")
        if self.side_end is not None and (self.side_port is None or self.side_end > self.side_port):
            raise ValueError("the ring is widest at its ports: side_end must not be above side_port")
        return self


class Metal(_M):
    """A lump of metal that the chill-down has to cool: a valve body, a filter housing or a manifold."""
    name: str = ""
    at: int = Field(ge=0, description="index of the line part it sits at")
    mass: float = Field(gt=0, description="kg")
    material: Literal["SS304", "AL6061"] = "SS304"


class Chill(_M):
    """Chill-down of the oxidiser line with its own liquid, boiled off through a vent."""
    p: float = Field(gt=0, description="line pressure while it chills, Pa abs")
    vent_cda: float = Field(gt=0, description="effective area the gas leaves through, m2")
    past_valve: bool = Field(False, description="false: up to the main valve, with a bleed there. true: the whole line, gas leaves through the engine")
    wall: float | None = Field(None, gt=0, description="wall of the pipes that hold no wall thickness of their own, m")
    material: Literal["SS304", "AL6061"] = Field("SS304", description="material of the pipes")
    metal: list[Metal] = Field(default_factory=list)
    T_start: float = Field(293.15, gt=100, lt=350, description="temperature of the metal before the chill, K")
    time: float | None = Field(None, gt=0, le=86400, description="planned chill time, s (None: only the lower bound is known, and the chill is reported as not checked)")


class Purge(_M):
    p: float = Field(gt=0, description="purge supply pressure, Pa abs")
    cda: float = Field(gt=0, description="effective area of the purge line, m2")
    T: float = Field(293.15, gt=0, description="K")
    volumes: float = Field(gt=0, le=1000, description="volumes of gas passed before the start and after the liquid is out")


class Sequence(_M):
    """Order of a test around the start block. Times count from the start command. docs/models/sequence.md"""
    chill: Chill | None = None
    purge_fuel: Purge | None = None
    purge_ox: Purge | None = None
    hold: float = Field(ge=0, le=36000, description="wait between the end of the chill and purge and the start command, s")
    burn: float = Field(gt=0, le=36000, description="start command to stop command, s")


class FirePoint(_M):
    """Steady readings of one propellant line in a fire or a flow test. Blank errors leave the result without an uncertainty."""
    mdot: float = Field(gt=0, description="kg/s")
    p_tank: float = Field(gt=0, description="gas pressure in the tank, Pa abs")
    p_engine: float = Field(gt=0, description="static pressure at the engine inlet, in the bore of the last part, Pa abs")
    T: float | None = Field(None, gt=0, description="liquid temperature, K (None: the tank liquid)")
    head: float | None = Field(None, description="height of the liquid surface above the first part at that time, m (None: the height at the start)")
    p_orifice_in: float | None = Field(None, gt=0, description="pressure ahead of the orifice, Pa abs")
    p_orifice_out: float | None = Field(None, gt=0, description="pressure behind the orifice once it has settled, same bore, Pa abs")
    err_mdot: float | None = Field(None, ge=0, lt=1, description="stated error of the flow, share of it")
    err_p: float | None = Field(None, ge=0, description="stated error of each pressure, Pa")

    @model_validator(mode="after")
    def _ok(self):
        if (self.p_orifice_in is None) != (self.p_orifice_out is None):
            raise ValueError("give both orifice pressures or none")
        if self.p_orifice_in is not None and self.p_orifice_in <= self.p_orifice_out:
            raise ValueError("the pressure ahead of the orifice must be above the one behind it")
        return self


class Fire(_M):
    name: str = Field(min_length=1, max_length=120, description="test and window the readings come from. It becomes the source of the calibrated inputs")
    fuel: FirePoint | None = None
    ox: FirePoint | None = None


class FeedSystem(_M):
    fuel: Side
    ox: Side
    gas: Literal["N2", "HE"] = "N2"
    bottle: Bottle | None = Field(None, description="pressurant bottle shared by the regulated tanks (None: unlimited supply)")
    gas_model: Literal["adiabatic", "isothermal"] = Field("adiabatic", description="heat exchange of the stored and tank gas: none, or "
                                                          "enough to hold the start temperature. The real case lies between")
    start: Start | None = Field(None, description="valve times for the start and stop transients")
    sequence: Sequence | None = Field(None, description="purge, chill-down, start and shutdown order")
    fires: list[Fire] = Field(default_factory=list, max_length=50, description="measured fires to calibrate the lines from")
    trapped: list[Trapped] = Field(default_factory=list, description="segments that can be shut in full of liquid")
    accel: float = Field(9.80665, ge=0, description="acceleration along the thrust axis, m/s2")
