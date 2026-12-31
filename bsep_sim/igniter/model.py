# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Igniter calculations (docs/models/igniter.md).

  torch()   throat, orifices, cold-flow pressure at the spark, ignition margin, heat output, times to ready
  assess()  the igniter against the engine: share of the main flow it can heat, propellant collected per millisecond of delay
  start()   the engine start on its feed lines with the igniter lit when it is ready
"""
from __future__ import annotations

import math

from bsep_sim.igniter import data as D
from bsep_sim.igniter import gas as G
from bsep_sim.igniter.spec import Charge, IgniterStage, Torch

BAR = 1e5
T95 = 3.0                                    # time constants to 95 % of a first-order rise: 1 - exp(-3) = 0.950


def _split(t: Torch):
    mf = t.mdot / (1.0 + t.of)
    mo = t.mdot - mf
    core = mo / t.of_core
    return dict(ox=mo, core=core, coolant=max(mf - core, 0.0), fuel=mf)


def cold_flow(t: Torch, area, cda_ox, cda_core, p_amb):
    """Flow through the torch before the spark: oxygen gas fills the chamber, liquid fuel takes no gas volume. Returns pressure, flows and core O/F."""
    liquid = t.fuel in ("IPA", "ETHANOL")
    Rox, Rf = G.R_U / G.MOLAR["O2"], G.R_U / G.MOLAR[t.fuel]
    p = p_amb
    for _ in range(60):
        mo = cda_ox * G.real_flux("O2", t.p_ox, t.T_ox, round(p, 1))[0]
        if liquid:
            mf = cda_core * math.sqrt(2.0 * G.density(t.fuel, t.T_fuel, t.p_fuel) * max(t.p_fuel - p, 0.0))
            m, R = mo, Rox
        else:
            mf = cda_core * G.real_flux(t.fuel, t.p_fuel, t.T_fuel, round(p, 1))[0]
            m, R = mo + mf, (mo * Rox + mf * Rf) / (mo + mf)
        q = G.vent_pressure(m, area, t.T_ox, R, 1.4, p_amb)
        if abs(q - p) < 1.0:
            break
        p = q
    return dict(p=q, ox=mo, core=mf, of_core=mo / mf, gas=m, R=R)


def torch(t: Torch, p_amb=101325.0):
    flags, w = [], _split(t)
    feeds = (t.T_fuel, t.p_fuel, t.T_ox, t.p_ox)
    core, mix = G.torch_gas(t.fuel, t.of_core, t.pc, *feeds), G.torch_gas(t.fuel, t.of, t.pc, *feeds)
    joined = t.coolant_joins == "chamber"
    thr = mix if joined else core
    m_thr = t.mdot if joined else w["ox"] + w["core"]
    cs = t.eta_cstar * thr.cstar
    At = m_thr * cs / t.pc
    # orifices
    gox, choked = G.real_flux("O2", t.p_ox, t.T_ox, t.pc)
    cda = dict(ox=w["ox"] / gox)
    liquid = t.fuel in ("IPA", "ETHANOL")
    if liquid:
        gf = math.sqrt(2.0 * G.density(t.fuel, t.T_fuel, t.p_fuel) * (t.p_fuel - t.pc))
    else:
        gf, fch = G.real_flux(t.fuel, t.p_fuel, t.T_fuel, t.pc)
        if not fch:
            flags.append("The fuel orifice is not choked: the torch chamber pressure changes the fuel flow")
    cda["core"], cda["coolant"] = w["core"] / gf, w["coolant"] / gf
    if not choked:
        flags.append("The oxygen orifice is not choked: the torch chamber pressure changes the oxygen flow")
    d_or = {k: math.sqrt(4.0 * v / t.cd / math.pi) for k, v in cda.items()}
    # spark
    try:
        cold = cold_flow(t, At, cda["ox"], cda["core"], p_amb)
    except ValueError as e:
        raise ValueError(f"no flow through the torch before the spark can be found, supplies at {t.p_ox / BAR:.2f} and {t.p_fuel / BAR:.2f} bar and torch at {t.pc / BAR:.2f} bar. "
                         "Raise the supply pressures") from e
    pd = cold["p"] * t.d_chamber
    lim, src, same = D.quench_limit(t.fuel, cold["of_core"], t.spark_energy)
    spark = dict(p_cold=cold["p"], of_core=cold["of_core"], pd=pd, limit=lim, margin=None if lim is None else pd / lim, source=src, same_fuel=same,
                 curve=D.quench_curve(t.fuel, t.spark_energy), scatter=D.QUENCH_SCATTER, power=t.spark_energy * t.spark_rate)
    if lim is None:
        flags.append(f"NOT CHECKED spark: no ignition limit is held at this point ({src})")
    else:
        if pd < lim:
            flags.append(f"SPARK: pressure x diameter {pd / D.LBF_IN:.2f} lbf/in is below the {lim / D.LBF_IN:.2f} lbf/in ignition limit at core O/F {cold['of_core']:.1f}")
        elif pd < D.QUENCH_SCATTER * lim:
            flags.append(f"The spark margin is small: within {D.QUENCH_SCATTER:g} times the ignition limit, where some tests of the source did not light")
        elif t.fuel == "ETHANOL" and not (t.spark_energy >= D.SCATTER_ENERGY * (1 - 1e-9) and D.QUENCH_BORE[0] * 0.999 <= t.d_chamber <= D.QUENCH_BORE[1] * 1.001):
            flags.append(f"The spark margin is outside its tests: the {D.QUENCH_SCATTER:g} rests on {D.SCATTER_ENERGY * 1e3:.0f} mJ sparks in {D.QUENCH_BORE[0] * 1e3:.1f} and {D.QUENCH_BORE[1] * 1e3:.1f} mm chambers")
        if not same:
            flags.append(f"The spark limit is UNVALIDATED for {t.fuel}. Its source: {src}")
    # heat and time
    V = t.volume
    tau_hot = V / (At * G.vdk(thr.gamma) ** 2 * cs)
    # emptying time constant of the cold gas: V / (A c* Gamma^2) with c* = sqrt(R T) / Gamma
    tau_cold = V / (At * G.vdk(1.4) * math.sqrt(cold["R"] * t.T_ox))
    rho_ox = G.CP.PropsSI("Dmass", "T", t.T_ox, "P", t.p_ox, "Oxygen")
    rho_f = G.density(t.fuel, t.T_fuel, t.p_fuel)
    arrive = dict(ox=t.ox_open + (t.fill_ox or 0.0) * rho_ox / cold["ox"], fuel=t.fuel_open + (t.fill_fuel or 0.0) * rho_f / (cold["core"] * (1.0 + cda["coolant"] / cda["core"])))
    mixed = max(arrive.values()) + T95 * tau_cold
    lights = max(mixed, t.spark_on) + 1.0 / t.spark_rate
    ready = lights + T95 * tau_hot
    blank = [n for n, v in (("oxygen", t.fill_ox), ("fuel", t.fill_fuel)) if v is None]
    if blank:
        flags.append(f"NOT CHECKED: no volume is entered for the torch {' and '.join(blank)} line, so the torch is ready later than shown")
    if t.off <= ready:
        flags.append("TIMING: the torch shuts before it reaches its pressure")
    out = dict(kind="torch", fuel=t.fuel, flows=w, mdot=t.mdot, throat=dict(area=At, d=math.sqrt(4.0 * At / math.pi), mdot=m_thr, cstar=cs, cstar_ideal=thr.cstar, T=thr.T),
               T_core=core.T, T_mix=mix.T, l_star=V / At, cda=cda, d_orifice=d_or, ox_choked=choked, cold=cold, spark=spark,
               times=dict(arrive_ox=arrive["ox"], arrive_fuel=arrive["fuel"], mixed=mixed, lights=lights, ready=ready, off=t.off, tau_cold=tau_cold, tau_hot=tau_hot),
               p_unchoke=t.pc * G.critical_ratio(thr.gamma), pc=t.pc)
    if At >= math.pi / 4.0 * t.d_chamber ** 2 * 1.0001:
        flags.append("TORCH: the throat is wider than its chamber: raise the torch pressure or the chamber diameter")
    if w["coolant"] > 0 and t.eta_cstar > D.ETA_TESTED[1]:
        flags.append(f"c* efficiency {t.eta_cstar:.2f} is above the {D.ETA_TESTED[0]:.2f} to {D.ETA_TESTED[1]:.2f} measured on a fuel-cooled oxygen/ethanol torch (CR-171884 Table XVIII)")
    flags.append("NOT CHECKED: the torch wall, no cooling or run time limit is calculated")
    return out, mix, flags


def device_flags(dev, p_amb):
    """What the igniter's own checks say, for every calculation that uses its times."""
    if isinstance(dev, Torch):
        return torch(dev, p_amb)[2]
    flags = []
    if not dev.source:
        flags.append("NOT CHECKED: the igniter energy has no source. Name the supplier's sheet or the test")
    if not dev.delay:
        flags.append("NOT CHECKED: the time from command to full output is 0, so the igniter is ready later than shown")
    return flags


WORD = dict(fuel="fuel", ox="oxidiser")


def late(ready, opens, arrives):
    """Flags for an igniter ready at `ready`: against the first propellant in the chamber, both of them, and the first main valve. Both dicts are by side."""
    got = {s: t for s, t in arrives.items() if t is not None}
    flags = []
    if len(got) < 2:
        flags.append("NOT CHECKED: " + " and ".join(WORD[s] for s in arrives if s not in got) + " does not reach the chamber in this run, so the igniter time is not fully compared")
    first = min(got, key=got.get, default=None)
    if first and ready > got[first]:
        flags.append(f"TIMING: the igniter is ready at {ready * 1e3:.0f} ms, {1e3 * (ready - got[first]):.0f} ms after the {WORD[first]} reaches the chamber at {got[first] * 1e3:.0f} ms")
        if len(got) == 2 and ready > max(got.values()):
            flags.append(f"TIMING: the igniter is ready {1e3 * (ready - max(got.values())):.0f} ms after both propellants reach the chamber")
    s = min(opens, key=opens.get)
    if ready > opens[s] and not flags:
        flags.append(f"The igniter is ready {1e3 * (ready - opens[s]):.0f} ms after the {WORD[s]} main valve starts to open. If it fails to light, propellant is already on its way to the chamber")
    return flags


def published():
    """The published igniters that lit an engine, with their flow share."""
    return [dict(name=x["name"], share_lo=x["flow"][0] / x["engine"], share_hi=x["flow"][1] / x["engine"], delay=x["delay"], source=x["source"]) for x in D.LIT]


def assess(res, stage: IgniterStage):
    """`res` is an EngineResult of the design point."""
    from bsep_sim.feed.transient import burnt_gas, ignition_pressure
    cfg = res.config
    o, dev = cfg.operating, stage.device
    mf, mo = float(res.mdot_fuel), float(res.mdot_ox)
    m = mf + mo
    T_ox = o.ox_T or 90.17
    ait = D.AIT_AIR.get(o.fuel)
    T_ig = stage.T_ignite or ait
    if isinstance(dev, Torch):
        tor, mix, flags = torch(dev, o.p_amb)
        # gas temperature goes with c*^2, so the share of the heat that reaches the gas is taken as eta^2
        heat = dev.eta_cstar ** 2 * G.heat_given(mix, T_ig) if T_ig else None
        power = None if heat is None else heat * dev.mdot
        ready, off, mdot = tor["times"]["ready"], dev.off, dev.mdot
    else:
        flags, tor, heat = device_flags(dev, o.p_amb), None, None
        power, ready, off, mdot = dev.energy / dev.duration, dev.fire_at + dev.delay, dev.fire_at + dev.delay + dev.duration, (dev.mass / dev.duration if dev.mass else None)
    need = None
    if T_ig:
        try:
            need = (mf * G.heat_taken(o.fuel, o.fuel_T, T_ig, o.p_amb) + mo * G.heat_taken(o.oxidizer, T_ox, T_ig, o.p_amb)) / m
        except ValueError as e:
            flags.append(f"NOT CHECKED: the heat the main flow needs is not calculated, {e}")
    else:
        flags.append(f"NOT CHECKED: no autoignition temperature is held for {o.fuel}, so the share of the engine flow the igniter heats is not calculated. Enter the temperature to reach")
    eng = dict(mdot=m, mdot_fuel=mf, mdot_ox=mo, T_ignite=T_ig, T_source="entered" if stage.T_ignite else "autoignition in air at 1 atm, NASA/TM-2020-5004683 Table 7.0-1" if ait else None,
               T_oxygen=[list(x) for x in D.AIT_OXYGEN.get(o.fuel, ())], heat_need=need, power=power, heat_per_kg=heat, flow_share=None if mdot is None else mdot / m,
               heat_share=None if None in (need, power) else power / (need * m), energy=power * (off - ready) if power else None)
    if mdot is None:
        flags.append("NOT CHECKED: no charge mass is entered, so its flow is not compared with igniters that lit an engine")
    if tor and mdot / m < D.LIT_LOWEST:
        flags.append(f"Torch flow is {100 * mdot / m:.2f} % of the engine flow, below the smallest published share that lit an engine ({100 * D.LIT_LOWEST:.2f} %)")
    # collected propellant per second of delay at the full flow, and the delay that reaches a pressure if it all burns at once
    burn, V = m, float(res.contour.chamber_volume())          # at the mixture the engine burns, so all of it counts
    per_kg = ignition_pressure(1.0, *burnt_gas(o.pc, o.of, cfg.chamber.eps, o.ipa_dfh_source, fuel_T=o.fuel_T, **o.prop), V, 0.0)
    lim = stage.p_limit or o.pc
    late = dict(collect=burn, volume=V, bound_per_kg=per_kg, p_limit=lim, mass_limit=(lim - o.p_amb) / per_kg, delay_limit=(lim - o.p_amb) / per_kg / burn,
                delay=stage.delay, checked=bool(stage.delay), mass=None, p_bound=None)
    if lim <= o.p_amb:
        raise ValueError("the pressure limit at ignition is not above the ambient pressure")
    if stage.delay:
        late.update(mass=burn * stage.delay, p_bound=o.p_amb + burn * stage.delay * per_kg)
    else:
        flags.append(f"NOT CHECKED: no ignition delay above 0 is entered, so late ignition was not checked. {late['delay_limit'] * 1e3:.2f} ms at full flow reaches the limit")
    if stage.delay and stage.delay > late["delay_limit"]:
        flags.append(f"HARD START: {stage.delay * 1e3:.1f} ms at full flow collects {late['mass'] * 1e3:.1f} g. Burnt at once it gives {late['p_bound'] / BAR:.0f} bar, above the "
                     f"{lim / BAR:.0f} bar limit (even pressure, a wave can go higher, UNVALIDATED)")
    if tor and dev.pc < o.pc:
        flags.append(f"The torch runs at {dev.pc / BAR:.0f} bar, below the {o.pc / BAR:.0f} bar engine: shut or purge it before the engine pressure passes {tor['p_unchoke'] / BAR:.1f} bar")
    flags.append("Whether the igniter lights this engine is UNVALIDATED: the heat share and the published flow shares are guides")
    return dict(kind=dev.kind, torch=tor, engine=eng, delay=late, ready=ready, off=off, published=published(), checks=_checks(dev, tor, o.p_amb), flags=flags)


def _checks(dev, tor, p_amb):
    """The same numbers by a second route."""
    if tor is None:
        return []
    out = []

    def chk(q, sim, hand, unit, how):
        out.append(dict(quantity=q, sim=float(sim), hand=float(hand), unit=unit, ratio=float(hand) / float(sim), method=how))
    R, g = G.R_U / G.MOLAR["O2"], 1.4
    chk("Oxygen orifice area", tor["cda"]["ox"], tor["flows"]["ox"] / G.flux(dev.p_ox, dev.T_ox, R, g, dev.pc), "m2", "perfect gas, gamma 1.4")
    mix = G.torch_gas(dev.fuel, dev.of, dev.pc, dev.T_fuel, dev.p_fuel, dev.T_ox, dev.p_ox)
    thr = tor["throat"]
    gs = mix if dev.coolant_joins == "chamber" else G.torch_gas(dev.fuel, dev.of_core, dev.pc, dev.T_fuel, dev.p_fuel, dev.T_ox, dev.p_ox)
    chk("Torch c*, ideal", thr["cstar_ideal"], math.sqrt(gs.R * gs.T) / G.vdk(gs.gamma), "m/s", "sqrt(R T) / Gamma with the chamber gas held fixed")
    return out


def start(hw, fs, stage: IgniterStage, progress=None):
    """Engine start on the feed lines with the igniter lit when it is ready. Returns (Transient, igniter times)."""
    from bsep_sim.feed import transient as X
    if fs.start is None:
        raise ValueError("the feed system has no start block (valve times)")
    dev = stage.device
    if isinstance(dev, Torch):
        tor, _, _ = torch(dev, hw.config.operating.p_amb)
        ready, off, p_no = tor["times"]["ready"], dev.off, tor["p_unchoke"]
    else:
        ready, off, p_no = dev.fire_at + dev.delay, dev.fire_at + dev.delay + dev.duration, None
    st = fs.start.model_copy(update=dict(ignition_at=ready, ignition_delay=stage.delay or None))
    r = X.run(hw, fs.model_copy(update=dict(start=st)), "start", progress=progress)
    s, at = r.summary, {k: d["arrives"] for k, d in r.summary["sides"].items()}
    flags = late(ready, {k: getattr(fs.start, k).open_at for k in at}, at)
    both = None if None in at.values() else max(at.values())
    out = dict(ready=ready, off=off, arrives=at, both_arrive=both, lead=None if both is None else both - ready, t_ignition=s["t_ignition"], t_90=s["t_90"], p_unchoke=p_no, t_unchoke=None)
    if s["t_ignition"] is not None and off < s["t_ignition"]:
        flags.append("TIMING: the igniter is off before the engine lights")
    if p_no is not None:
        over = [float(t) for t, p in zip(r.t, r.series["pc"]) if p > p_no]
        if over:
            out["t_unchoke"] = over[0]
            if off > over[0]:
                flags.append(f"TIMING: the engine pressure passes {p_no / BAR:.1f} bar at {over[0] * 1e3:.0f} ms while the torch is on: chamber gas can enter the torch without a purge")
    r.flags = list(dict.fromkeys(flags + device_flags(dev, hw.config.operating.p_amb) + r.flags))
    return r, out
