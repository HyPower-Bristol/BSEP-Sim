# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Inputs of the igniter (docs/models/igniter.md). SI units, times in s from the start command."""
from __future__ import annotations

from typing import Annotated, Literal, Union

from pydantic import BaseModel, ConfigDict, Field, model_validator


class _M(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class Torch(_M):
    """Spark-lit torch on gaseous oxygen. A lean core burns at the spark and the rest of the fuel cools the tube."""
    kind: Literal["torch"] = "torch"
    fuel: Literal["IPA", "ETHANOL", "METHANE", "H2"] = Field("IPA", description="IPA and ethanol enter as liquids, methane and hydrogen as gases")
    mdot: float = Field(gt=0, description="total torch flow, kg/s")
    of: float = Field(gt=0, description="overall O/F")
    of_core: float = Field(gt=0, description="O/F of the core at the spark plug, before the cooling fuel joins")
    coolant_joins: Literal["chamber", "outlet"] = Field("chamber", description="where the cooling fuel meets the core: ahead of the torch throat or at its outlet")
    pc: float = Field(gt=0, description="torch chamber pressure while it burns, Pa abs")
    eta_cstar: float = Field(gt=0, le=1.0, description="c* efficiency of the torch")
    d_chamber: float = Field(gt=0, description="inside diameter of the torch chamber at the spark plug, m")
    volume: float = Field(gt=0, description="gas volume of the torch chamber up to its throat, m3")
    p_fuel: float = Field(gt=0, description="fuel supply pressure at the torch orifices, Pa abs")
    p_ox: float = Field(gt=0, description="oxygen supply pressure at the torch orifice, Pa abs")
    T_fuel: float = Field(293.15, gt=0, description="K")
    T_ox: float = Field(293.15, gt=160, description="K (oxygen gas)")
    cd: float = Field(1.0, gt=0, le=1.0, description="discharge coefficient of the orifices. 1 gives effective areas")
    spark_energy: float = Field(gt=0, description="energy of one spark, J")
    spark_rate: float = Field(gt=0, description="sparks per second")
    ox_open: float = Field(0.0, ge=0, description="torch oxygen valve opens")
    fuel_open: float = Field(0.0, ge=0, description="torch fuel valve opens")
    spark_on: float = Field(0.0, ge=0)
    fill_ox: float | None = Field(None, ge=0, description="volume between the oxygen valve and the torch chamber, m3 (None: not counted, and said so)")
    fill_fuel: float | None = Field(None, ge=0, description="volume between the fuel valve and the torch chamber, m3 (None: not counted, and said so)")
    off: float = Field(1.0, gt=0, description="torch valves shut")

    @model_validator(mode="after")
    def _ok(self):
        if self.of_core < self.of:
            raise ValueError("the O/F at the spark must be at least the overall O/F, because the cooling fuel only adds fuel")
        if min(self.p_fuel, self.p_ox) <= self.pc:
            raise ValueError("the supply pressures must be above the torch chamber pressure")
        if self.off <= max(self.ox_open, self.fuel_open, self.spark_on):
            raise ValueError("the torch shuts before it has opened")
        return self


class Charge(_M):
    """Igniter described by what it releases: a pyrotechnic charge, a hypergolic slug or a spark in the main chamber. The heat comes from its supplier or test."""
    kind: Literal["pyrotechnic", "hypergolic", "spark"]
    energy: float = Field(gt=0, description="heat released in total, J")
    duration: float = Field(gt=0, description="time over which it is released, s")
    mass: float | None = Field(None, gt=0, description="mass of the charge or slug, kg")
    fire_at: float = Field(0.0, ge=0, description="command time, s")
    delay: float = Field(0.0, ge=0, description="command to full output, s")
    source: str = Field("", max_length=200, description="where the energy comes from")


Igniter = Annotated[Union[Torch, Charge], Field(discriminator="kind")]


class IgniterStage(_M):
    device: Igniter
    delay: float | None = Field(None, ge=0, le=5, description="time both propellants are in the main chamber with the igniter lit before they burn, s (None or 0: the "
                                "late-ignition check is not run)")
    T_ignite: float | None = Field(None, gt=200, lt=1500, description="temperature the main propellants must reach, K (None: published autoignition temperature in air)")
    p_limit: float | None = Field(None, gt=0, description="highest main chamber pressure allowed at ignition, Pa abs (None: the steady chamber pressure)")
