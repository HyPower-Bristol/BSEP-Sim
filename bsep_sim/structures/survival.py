# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Structural survival checks that sit beside the yield/life screen: S10 proof and burst, S11 buckling under coolant
over-pressure, E23 throat growth, S15/H21 trapped liquid and soak-back, S13 flange bolts, S14 injector plate and dome (injector/plate.py). SI units.
(S12 creep: creep.py. S16 printed IN718: printed.py.) Docs: docs/models/structures-survival.md. All results are UNVALIDATED
for printed IN718 chambers: no proof, burst, buckling or throat-growth test of one is held.

Pressures are GAUGE (ambient outside) unless named abs. Material properties come from allowables.py (named IN718 conditions
chosen by the config) or the registry (bsep_sim.materials.registry) for any other liner; a printed condition (printed.py) scales
Sy, Su and elongation. Temperatures above a table's end are held at the end value and flagged.

S10  FACTORS: NASA JSC 65828 Rev. A (2011, public NTRS 20110023499), Table 3.3.1.6-1, "pressurized hardware", minimum factors:
     other pressure components: proof 1.5 x MDP (yield factor 1.0), design burst 2.5 x MDP (ultimate 1.4 for combined loads);
     lines and fittings under 1.5 in OD: proof 1.5, burst 4.0; metallic pressure vessels: proof 1.5, burst 2.0. The jacket is
     flow hardware, not a storage vessel, so the component class (2.5) is the default; tube headers use 4.0 under 38 mm OD.
     Proof 1.5 is also the figure of Aerospace TR-RS-2023-00005 ([4.1.1-10], pointing at ANSI/AIAA S-080A Table 1; the
     S-080A table itself is paywalled and not held) and of AEL ICD AEDN-1665 issue 8 p9 (test to at least 1.5 x working
     pressure when personnel may be in the bay). NASA-STD-5012 (liquid engines) is the standard JSC 65828 STR0046 points to for
     engines under 6000 lbf, but its text is not retrievable (the NASA download returns a web page): its factors are NOT used.
     MDP/MEOP: the highest pressure the jacket can see = delivery pressure at the stand interface (zero-flow, valve closed);
     transient surge (water hammer, valve closing) is NOT modelled: pass it in `meop`.
     Proof is at room T (T_start) against Sy(T_start): no yield. Burst is at the OPERATING wall temperatures of the steady march
     against Su(T) of each member, primary (pressure) stress only, with the gas pressure of the firing subtracted.
     Members (pressure only, thermal stress is secondary and excluded): closeout hoop (thin cylinder p r/t, upper bound, the ribs
     and liner take part of it), closeout panel between ribs (clamped strip, elastic p l^2/(2 t^2) at proof, plastic collapse
     4 Su t^2/l^2 at burst: fully plastic clamped strip, M_p = Su t^2/4, collapse w l^2/16 = M_p), liner ligament (same, with the
     COOLANT pressure and the gas pressure absent at proof: the cold pressure test), ribs (tension p (l+w)/w, the repo's form,
     which is conservative by (l+w)/l against p l/w).
S11  Liner under external (coolant) over-pressure, three scenarios; start-up: cold wall, coolant at MDP, gas at ambient; shutdown:
     steady wall temperatures, coolant at MDP, gas at ambient; steady: firing p_c(x) - p_g(x).
     (a) ligament between ribs as a clamped strip column (Timoshenko & Gere, Theory of Elastic Stability: plate strip, both loaded
     edges clamped, sigma_E = pi^2 E t^2 / (3 (1 - nu^2) l^2)), Johnson inelastic curve above sigma_E = Sy/2, beam-column bending
     amplification 1/(1 - sigma_c/sigma_E), linear interaction sigma_c/sigma_cr + sigma_b/Sy <= 1. Membrane compression
     the membrane compression is that of the closeout + rib composite ring, (p phi h + p_g r)/A, which is tension for every
     scenario here (the liner, tied to the closeout by ribs about 100x stiffer than its own ring, carries no net ring compression
     from the coolant): the primary margin is then the bending margin of the strip. The closeout-restraint membrane compression
     (secondary) is compared with the elastic sigma_E as a reserve factor, not combined with bending. The through-thickness
     gradient stress is bending-type and is excluded.
     (b) the liner with NO rib support: NASA SP-8007 (1968) Sec 4.2.3 lateral external pressure, eq (14) with the correlation
     factor 0.75 (minimum over the buckle aspect ratio) and the oval-mode eq (19) with 0.90 (floor: n = 2); the larger is used. It is shown only
     to expose the dependence of the thin liner on the rib/closeout ties: MS < 0 here means the liner relies on them.
     (c) the liner as a ring on the elastic foundation of the rib ties in series with the closeout hoop membrane: q_cr =
     min over n >= 2 of (n^2 - 1) E I / R^3 + k R / (n^2 - 1) (ring result of Timoshenko & Gere plus the foundation strain energy,
     derived here and checked by the hand calc; the foundation term is not checked against the book), times 0.75 (SP-8007
     correlation factor, applied by analogy: not stated for this case). k = 1/(R_rib^-1 + R_co^-1), k_rib = E w/((l + w) h),
     k_co = E t_co / r_o^2.
E23  Throat growth: free hot-face thermal strain eps(T_wg) (upper bound) and the closeout-restrained mean ring strain eps0 of
     chamber_wall.py (liner, ribs, closeout share one strain); pressure-induced elastic strain is not added; the permanent growth
     from ratcheting is NOT computed (the 2-D slice gives a local hot-face drift, not the mean ring strain). Effect on Pc and
     thrust at FIXED flow and c*: Pc ~ 1/A_t, thrust from the CEA Cf at the new Pc and area ratio.
S15/H21  Trapped IPA in a closed rigid jacket: p2 = p_IPA_EoS(T2, rho0) from the Scalabrin-Stringari equation of state (isochoric,
     exact for the model); with jacket compliance, rho shrinks by the closeout thin-cylinder volume strain p r/(E t)(5/2 - 2 nu).
     T2 from the lumped adiabatic equalisation of one rib pitch (liner, rib, closeout, coolant in the channel): an UPPER bound on
     the coolant heating (no heat loss, no gas-side cooling). IPA only; liquid IPA only (T2 below 600 K, p below 50 MPa).
S13  Flange bolts: load = p pi/4 D_seal^2 (+ gasket load); bolt stress vs the bolt's proof/ultimate strength; separation margin
     if a preload stress is given. S14: injector/plate.py. Kept here to check it, clamped plate, Roark Table 11.2 case 10a: sigma_edge =
     3 p a^2 / (4 t^2), sigma_centre = 3 (1 + nu) p a^2 / (8 t^2), w_max = 3 (1 - nu^2) p a^4 / (16 E t^3).
     Inputs are optional config blocks; the default is "not set".
"""
from __future__ import annotations

import dataclasses
import math
from dataclasses import dataclass

import numpy as np

from bsep_sim.props.fluids import FUEL_COOLANTS

from . import allowables as al
from . import chamber_wall as cw
from . import checks
from . import rupture
from . import creep as cr
from . import printed as pr
from bsep_sim.injector import plate

STANDARD = "NASA JSC 65828 Rev. A (2011), Table 3.3.1.6-1"
FACTORS = {"component": (1.5, 2.5), "line_small": (1.5, 4.0), "vessel": (1.5, 2.0)}   # (proof, burst) x MDP
GAMMA_LATERAL, GAMMA_OVAL, GAMMA_RING = 0.75, 0.90, 0.75     # SP-8007 eqs (20), (21); (c) by analogy
LINE_SMALL_OD = 0.038                                           # m, JSC 65828: lines and fittings under 1.5 in OD


# ------------------------------------------------------------------------------------------------ properties
class Props:
    """Tensile, E, nu, thermal strain for one config: IN718 named conditions (+ printed ratio) or a registry liner."""

    def __init__(self, cfg, printed=pr.DEFAULT):
        from bsep_sim.materials import registry
        s = cfg.structures
        self.liner = cfg.liner
        self.mat = registry.structural(cfg.liner)
        self.printed = printed
        if self.mat is not None:
            self.mat.reset()
            self.tc = self.mc = self.ec = cfg.liner
            if printed != pr.DEFAULT:
                raise ValueError("printed (LPBF) IN718 knockdowns apply to IN718 liners only")
        else:
            self.tc, self.mc, self.ec = s.tensile_condition, s.modulus_condition, s.expansion_condition
        self.lo, self.hi = al.range_K(self.tc)
        self.T_start = s.T_start
        self.held_above = False
        self._out = set()

    def take(self):
        """Names of the properties used outside the temperatures they are held for since the last call. Poisson's ratio is left out: one
        room-temperature value moves these results by a few percent only."""
        out, self._out = sorted(self._out), set()
        return out

    def _see(self, prop, name, T, strict):
        """Note a property that is used outside its data. strict(T) raises ValueError there."""
        if self.mat is not None:
            ok = self.mat.prop(prop).inside(T)
        else:
            try:
                strict(T)
                ok = True
            except ValueError:
                ok = False
        if not ok:
            self._out.add(name)

    def tensile(self, T):
        Tc = min(max(T, self.lo), self.hi) if self.mat is None else T
        if self.mat is None and T > self.hi:
            self.held_above = True
        ten = al.tensile(Tc, self.tc, True)
        if self.printed != pr.DEFAULT:
            ten = pr.apply(ten, T, self.printed, self.tc)
            if ten["extrapolated"]:
                self._out.add("printed strength ratio")
        return ten

    def Sy(self, T):
        self._see("yield", "yield strength", T, lambda t: al.tensile(t, self.tc))
        return self.tensile(T)["Sy"]

    def Su(self, T):
        self._see("uts", "tensile strength", T, lambda t: al.tensile(t, self.tc))
        return self.tensile(T)["Su"]

    def E(self, T):
        self._see("E", "Young's modulus", T, lambda t: al.youngs_modulus(t, self.mc))
        return al.youngs_modulus(T, self.mc, True)

    def nu(self, T):
        return al.poisson(T, True, self.mc if self.mat is not None else None)

    def strain(self, T):
        self._see("thermal_strain", "thermal expansion", T, lambda t: al.thermal_strain(t, False, self.ec))
        return al.thermal_strain(T, True, self.ec) - al.thermal_strain(self.T_start, True, self.ec)


@dataclass
class Sec:
    x: float
    r: float
    l: float          # channel width normal to the channel (ligament span)
    h: float
    t: float
    land: float
    t_co: float
    Twg: float
    Twc: float
    Tb: float
    pc: float         # coolant, Pa abs, steady march
    pg: float         # gas static, Pa abs
    meop: float | None = None        # of its own circuit, Pa gauge. None: the one given to the check
    coolant: str = ""


def circuit_meop(cfg, coolant):
    """(maximum expected pressure [Pa gauge], where it comes from) of a circuit: structures.meop_g, or the delivery pressure of the propellant in it."""
    s, f = cfg.structures, cfg.feed
    if s.meop_g is not None:
        return s.meop_g, "structures.meop_g"
    side = "ox" if coolant == cfg.operating.oxidizer else "fuel" if coolant == cfg.operating.fuel or (coolant == "ETHANOL" and "ETHANOL" in str(cfg.operating.fuel)) else None
    if f is None or side is None:
        raise ValueError("MEOP: set structures.meop_g" + (" or a feed block" if f is None else f", no propellant tank feeds the {coolant} circuit"))
    return getattr(f, f"p_{side}_delivery") - cfg.operating.p_amb, f"feed.p_{side}_delivery - ambient"


def sections(res):
    from bsep_sim.engine import analysis
    pgf = analysis.gas_static_pressure(res)
    t_co = res.config.structures.closeout_thickness
    out = []
    hot = {(i, j): T for i, j, T in analysis.hot_faces(res)}          # hottest metal of the hot face, None where the section cannot be solved
    for ic, c in enumerate(res.circuits):
        meop = circuit_meop(res.config, c["cfg"].coolant)[0]
        for il, leg in enumerate(c["legs"]):
            a = leg.arrays()
            Th = a["T_wg"] if hot[ic, il] is None else hot[ic, il]
            for i in range(len(a["x"])):
                x = float(a["x"][i])
                r = float(res.contour.radius(x))
                l, h, t, _, land, _, _ = c["channels"].section(x, r)
                out.append(Sec(x, r, l, h, t, land, t_co, float(Th[i]), float(a["T_wc"][i]), float(a["T_b"][i]),
                               float(a["p"][i]), float(pgf(x)), meop, c["cfg"].coolant))
    return out


# ------------------------------------------------------------------------------------------------ S10
def collapse_pressure(flow_stress, t, span):
    """Fully plastic clamped-clamped strip under uniform pressure: 4 sigma t^2 / l^2 (limit analysis)."""
    return 4.0 * flow_stress * t * t / (span * span)


def header_hoop(p, d, t):
    """Thin round header or line: p d / (2 t)."""
    return p * d / (2.0 * t)


def _min_row(rows):
    return _lowest(rows, lambda r: r["MS"])


def _lowest(rows, key):
    """The row with the lowest value. A value that is no number comes first: min() alone would pass over it."""
    return next((r for r in rows if math.isnan(key(r))), None) or min(rows, key=key)


def proof_burst(secs, P, *, meop, proof_f, burst_f, p_amb, T_start):
    """Per member: minimum margin of safety over the stations. meop gauge [Pa]. Returns dict member -> dict(
    proof=dict(MS, x, stress, allow, p_yield), burst=dict(MS, x, stress_or_pressure, allow)). MS_proof = Sy/sigma - 1 at the
    proof pressure (no yield); MS_burst = Su/sigma - 1 (or collapse pressure / burst pressure - 1) at the design burst pressure."""
    sy0 = P.Sy(T_start)
    acc = {k: dict(proof=[], burst=[]) for k in ("closeout_hoop", "closeout_panel", "liner_ligament", "rib", "ring_composite")}
    for s in secs:
        own = meop if s.meop is None else s.meop
        pp, pb = proof_f * own, burst_f * own
        pg = s.pg - p_amb if s.pg >= p_amb or math.isnan(s.pg) else 0.0
        r_o = s.r + s.t + s.h + 0.5 * s.t_co
        Tm = 0.5 * (s.Twg + s.Twc)
        su_co, su_l, su_r = P.Su(s.Tb), P.Su(Tm), P.Su(s.Twc)
        # proof, cold, no gas
        hoop = cw.thin_cylinder_hoop(pp, r_o, s.t_co)
        panel = cw.ligament_bending(pp, s.l, s.t_co)[0]
        lig = cw.ligament_bending(pp, s.l, s.t)[0]
        rib = cw.rib_tension(pp, s.l, s.land)
        for k, sg in (("closeout_hoop", hoop), ("closeout_panel", panel), ("liner_ligament", lig), ("rib", rib)):
            acc[k]["proof"].append(dict(MS=sy0 / sg - 1.0, x=s.x, stress=sg, allow=sy0, p_yield=pp * sy0 / sg))
        # burst, operating temperatures, gas present
        acc["closeout_hoop"]["burst"].append(dict(MS=su_co / cw.thin_cylinder_hoop(pb, r_o, s.t_co) - 1.0, x=s.x,
                                                  stress=cw.thin_cylinder_hoop(pb, r_o, s.t_co), allow=su_co))
        pc_ = collapse_pressure(su_co, s.t_co, s.l)
        acc["closeout_panel"]["burst"].append(dict(MS=pc_ / pb - 1.0, x=s.x, stress=pb, allow=pc_))
        dpl = pb - pg
        pc_ = collapse_pressure(su_l, s.t, s.l)
        acc["liner_ligament"]["burst"].append(dict(MS=pc_ / dpl - 1.0, x=s.x, stress=dpl, allow=pc_))
        sr = cw.rib_tension(dpl, s.l, s.land)
        acc["rib"]["burst"].append(dict(MS=su_r / sr - 1.0, x=s.x, stress=sr, allow=su_r))
        # composite ring: closeout + ribs carry the net hoop force p phi h + p_g r (liner left out: hot, soft)
        A = s.t_co + s.h * s.land / (s.l + s.land)
        phi = s.l / (s.l + s.land)
        sc_p, sc_b = pp * phi * s.h / A, (pb * phi * s.h + pg * s.r) / A
        su_c = P.Su(0.5 * (s.Twc + s.Tb))
        acc["ring_composite"]["proof"].append(dict(MS=sy0 / sc_p - 1.0, x=s.x, stress=sc_p, allow=sy0, p_yield=pp * sy0 / sc_p))
        acc["ring_composite"]["burst"].append(dict(MS=su_c / sc_b - 1.0, x=s.x, stress=sc_b, allow=su_c))
    return {k: dict(proof=_min_row(v["proof"]), burst=_min_row(v["burst"])) for k, v in acc.items()}


def header_checks(res, P, proof_f, burst_f_line, burst_f_comp, T_start):
    """Inlet and outlet header of every circuit with a manifold block AND structures.header_wall; round-tube form."""
    s = res.config.structures
    out = {}
    for ic, c in enumerate(res.circuits):
        m = c["cfg"].manifold
        if m is None or s.header_wall is None:
            continue
        meop = circuit_meop(res.config, c["cfg"].coolant)[0]
        for name, area, dh in (("inlet", m.inlet_area, m.inlet_dh), ("outlet", m.outlet_area, m.outlet_dh)):
            d = math.sqrt(4.0 * area / math.pi)
            leg = c["legs"][0].arrays()
            Tb = float(leg["T_b"][0] if name == "inlet" else leg["T_b"][-1])
            line = d + 2 * s.header_wall < LINE_SMALL_OD
            bf = burst_f_line if line else burst_f_comp
            sy0, su = P.Sy(T_start), P.Su(Tb)
            sp, sb = header_hoop(proof_f * meop, d, s.header_wall), header_hoop(bf * meop, d, s.header_wall)
            out[f"c{ic}_{name}_header"] = dict(proof=dict(MS=sy0 / sp - 1.0, x=float("nan"), stress=sp, allow=sy0,
                                                          p_yield=proof_f * meop * sy0 / sp),
                                               burst=dict(MS=su / sb - 1.0, x=float("nan"), stress=sb, allow=su),
                                               burst_factor=bf, note="round-tube equivalent of the header area. Square "
                                               "headers bend at the flats and are worse (UNVALIDATED)")
    return out


# ------------------------------------------------------------------------------------------------ S11
def sp8007_lateral_pcr(E, nu, r, t, L, gamma=GAMMA_LATERAL, gamma_oval=GAMMA_OVAL):
    """NASA SP-8007 lateral external pressure, simply supported cylinder: min over the buckle aspect ratio of eq (14) with the
    correlation factor gamma (eq 20) and the oval-mode eq (19) with gamma_oval (eq 21). The continuous minimum of (14) lets the
    circumferential wave number fall below the physical n = 2, which is the oval mode; the oval value is therefore a floor and
    the LARGER of the two is returned (Fig. 4 of SP-8007 leaves the eq (15) line upward where n would fall below 2). Pa."""
    D = E * t ** 3 / (12.0 * (1.0 - nu ** 2))
    Z = L * L / (r * t) * math.sqrt(1.0 - nu ** 2)
    b2 = np.logspace(-4, 4, 20001)
    ky = float(np.min((1.0 / b2) * ((1.0 + b2) ** 2 + 12.0 / math.pi ** 4 * gamma ** 2 * Z ** 2 / (1.0 + b2) ** 2)))
    p14 = ky * math.pi ** 2 * D / (L * L * r)
    p19 = gamma_oval * E / (4.0 * (1.0 - nu ** 2)) * (t / r) ** 3
    return dict(p=max(p14, p19), p_multilobe=p14, p_oval=p19, Z=Z, ky=ky, mode="oval" if p19 >= p14 else "multi-lobe")


def ring_on_foundation_pcr(E, nu, t, R, k, gamma=GAMMA_RING, n_max=400):
    """min over n >= 2 of (n^2 - 1) E I / R^3 + k R / (n^2 - 1), I = t^3 / (12 (1 - nu^2)) per unit width, k [Pa/m], times gamma."""
    EI = E * t ** 3 / (12.0 * (1.0 - nu ** 2))
    n = np.arange(2, n_max)
    q = (n ** 2 - 1.0) * EI / R ** 3 + k * R / (n ** 2 - 1.0)
    i = int(np.argmin(q))
    return dict(p=float(gamma * q[i]), p_theory=float(q[i]), n=int(n[i]))


def strip_euler(E, nu, t, l):
    """sigma_E of a plate strip with both loaded edges clamped (buckling coefficient 4): pi^2 E t^2 / (3 (1 - nu^2) l^2)."""
    return math.pi ** 2 * E * t * t / (3.0 * (1.0 - nu ** 2) * l * l)


def johnson(sy, sE):
    return sE if sE <= 0.5 * sy else sy * (1.0 - sy / (4.0 * sE))


def ring_membrane(dp_c, p_g, s):
    """Net hoop membrane stress of the closeout + rib composite [Pa, tension +] from the coolant pressure dp_c (over the channel
    fraction phi, acting over the channel height h) and the gas pressure p_g on the liner: (p phi h + p_g r) / A. The liner,
    pushed inward by the coolant and tied to the closeout by ribs about 100x stiffer than its own ring, carries no net ring
    compression from the coolant pressure."""
    A = s.t_co + s.h * s.land / (s.l + s.land)
    return (dp_c * s.l / (s.l + s.land) * s.h + p_g * s.r) / A


def ligament_buckling(dp, s, P, T_wg, T_wc, sigma_mm=0.0, p_g=0.0):
    """(MS_primary, RF_secondary, detail). MS_primary: clamped ligament strip under the transverse pressure dp with the membrane
    compression of the composite ring (zero when ring_membrane is tension), beam-column amplification and the linear
    interaction with Johnson's curve. RF_secondary = elastic sigma_E / |closeout-restraint membrane stress| (secondary, elastic
    value, > 1 means the thermal membrane compression cannot buckle the strip elastically; yield and shakedown, not buckling,
    limit it: chamber_wall.py melan_hot, cyclic.py)."""
    Tm = 0.5 * (T_wg + T_wc)
    E, nu, sy = P.E(Tm), P.nu(Tm), P.Sy(max(T_wg, Tm))
    sE = strip_euler(E, nu, s.t, s.l)
    scr = johnson(sy, sE)
    sb0 = cw.ligament_bending(abs(dp), s.l, s.t)[0]
    sc = max(-ring_membrane(dp if dp > 0 else 0.0, p_g, s), 0.0)
    u = sc / scr + sb0 / (1.0 - sc / sE) / sy
    rf = sE / abs(sigma_mm) if sigma_mm < 0 else math.inf
    return 1.0 / u - 1.0, rf, dict(sigma_E=sE, sigma_cr=scr, Sy=sy, sigma_b=sb0, sigma_c=sc, sigma_mm=sigma_mm)


def tie_stiffness(s, P):
    """Series radial stiffness [Pa/m] of the rib ties and the closeout hoop membrane per unit liner area."""
    Er = P.E(0.5 * (s.Twc + s.Tb))
    Ec = P.E(s.Tb)
    k_rib = Er * s.land / ((s.l + s.land) * s.h)
    r_o = s.r + s.t + s.h + 0.5 * s.t_co
    k_co = Ec * s.t_co / r_o ** 2
    return 1.0 / (1.0 / k_rib + 1.0 / k_co)


def buckling(secs, P, ws_fn, *, meop, p_amb, T_start):
    """Three scenarios x (ligament strip, unsupported liner, liner on ties). ws_fn(s, T_wg, T_wc, dp) -> closeout membrane stress."""
    L = max(s.x for s in secs) - min(s.x for s in secs)
    scen = {"startup": dict(dp=lambda s: meop if s.meop is None else s.meop, hot=False), "shutdown": dict(dp=lambda s: meop if s.meop is None else s.meop, hot=True),
            "steady": dict(dp=lambda s: s.pc - s.pg, hot=True)}
    res = {}
    for name, c in scen.items():
        lig_p, lig_c, ring, shell = [], [], [], []
        for s in secs:
            dp = c["dp"](s)
            Twg, Twc = (s.Twg, s.Twc) if c["hot"] else (T_start, T_start)
            Tb = s.Tb if c["hot"] else T_start
            s2 = Sec(s.x, s.r, s.l, s.h, s.t, s.land, s.t_co, Twg, Twc, Tb, s.pc, s.pg)
            smm = ws_fn(s2, dp) if c["hot"] else 0.0
            a, b, d = ligament_buckling(dp, s2, P, Twg, Twc, smm, max(s.pg - p_amb, 0.0) if name == "steady" else 0.0)
            lig_p.append((a, s.x)), lig_c.append((b, s.x))
            Tm = 0.5 * (Twg + Twc)
            E, nu = P.E(Tm), P.nu(Tm)
            R = s.r + 0.5 * s.t
            rg = ring_on_foundation_pcr(E, nu, s.t, R, tie_stiffness(s2, P))
            ring.append((rg["p"] / dp - 1.0, s.x, rg))
            sh = sp8007_lateral_pcr(E, nu, s.r, s.t, L)
            shell.append((sh["p"] / dp - 1.0, s.x, sh))
        res[name] = dict(ligament_primary=_lowest(lig_p, lambda z: z[0]), ligament_secondary_RF=_lowest(lig_c, lambda z: z[0]), ring_on_ties=_lowest(ring, lambda z: z[0]),
                         unsupported_liner=_lowest(shell, lambda z: z[0]))
    return res


# ------------------------------------------------------------------------------------------------ E23
def mean_ring_strain(s, P):
    """eps0 shared by liner, ribs and closeout (chamber_wall.py closeout mismatch), strain from T_start."""
    A = (s.t * (s.l + s.land), s.land * s.h, s.t_co * (s.l + s.land))
    e = (P.strain(0.5 * (s.Twg + s.Twc)), P.strain(0.5 * (s.Twc + s.Tb)), P.strain(s.Tb))
    return sum(a * x for a, x in zip(A, e)) / sum(A)


def throat_growth(res, secs, P):
    """dict of the throat radius growth and its effect on Pc and thrust at fixed mass flow and c*."""
    from bsep_sim.thermochem import cea
    o, ch = res.config.operating, res.config.chamber
    st = min(secs, key=lambda s: abs(s.x))
    se = max(secs, key=lambda s: s.x)
    e_free, e_ring = P.strain(st.Twg), mean_ring_strain(st, P)
    ee_ring = mean_ring_strain(se, P)
    out = dict(x=st.x, r_cold=st.r, T_wg=st.Twg, eps_free=e_free, eps_ring=e_ring, eps_exit_ring=ee_ring)
    for tag, e in (("ring", e_ring), ("free", e_free)):
        ee = ee_ring if tag == "ring" else P.strain(se.Twg)
        a_ratio = (1.0 + e) ** 2
        pc_n = o.pc / a_ratio
        eps_n = ch.eps * ((1.0 + ee) / (1.0 + e)) ** 2
        p0 = cea.performance(o.pc, o.of, ch.eps, o.ipa_dfh_source, frozen=o.frozen, p_amb_pa=o.p_amb, fuel_T=o.fuel_T, **o.prop)
        p1 = cea.performance(pc_n, o.of, eps_n, o.ipa_dfh_source, frozen=o.frozen, p_amb_pa=o.p_amb, fuel_T=o.fuel_T, **o.prop)
        f0 = res.mdot * o.eta_cstar * p0.cstar * p0.cf_amb
        f1 = res.mdot * o.eta_cstar * p1.cstar * p1.cf_amb
        out[tag] = dict(dr=e * float(res.contour.r_t), area_ratio=a_ratio, pc=pc_n, dpc_frac=pc_n / o.pc - 1.0,
                        eps=eps_n, thrust=f1, dthrust_frac=f1 / f0 - 1.0)
    return out


# ------------------------------------------------------------------------------------------------ S15 / H21
def trapped_pressure(T0, p0, T2, compliance=0.0):
    """Pressure [Pa] of liquid IPA closed in at (T0, p0) and heated to T2: isochoric through the EoS; compliance [1/Pa] is the
    volume strain per unit pressure of the container (density shrinks by compliance (p - p0)). IPA 255-600 K, <= 50 MPa: the
    result is capped at 50 MPa (the EoS limit) and then means 'at least'."""
    from bsep_sim.props import ipa
    rho0 = ipa.state_Tp(T0, p0).rho / ipa.M
    lo, hi = p0, 50e6
    f = lambda p: ipa.liquid_pressure(T2, rho0 * (1.0 - compliance * (p - p0))) - p      # noqa: E731
    if f(hi) > 0:
        return hi
    for _ in range(80):
        mid = 0.5 * (lo + hi)
        lo, hi = (mid, hi) if f(mid) > 0 else (lo, mid)
    return 0.5 * (lo + hi)


def heating_to_reach(T0, p0, p_target, compliance=0.0):
    """Temperature rise [K] of closed-in liquid IPA that raises its pressure from p0 to p_target (isochoric / with compliance)."""
    lo, hi = T0, 599.0
    if trapped_pressure(T0, p0, hi, compliance) < p_target:
        return float("nan")
    for _ in range(60):
        mid = 0.5 * (lo + hi)
        lo, hi = (mid, hi) if trapped_pressure(T0, p0, mid, compliance) < p_target else (lo, mid)
    return 0.5 * (lo + hi) - T0


def equalised_temperature(s, cp_w, rho_w, T_cool, cp_c, rho_c):
    """Adiabatic equalisation of one rib pitch (per unit axial length): liner, rib, closeout, coolant in the channel."""
    m = {"liner": s.t * (s.l + s.land) * rho_w, "rib": s.land * s.h * rho_w, "closeout": s.t_co * (s.l + s.land) * rho_w}
    T = {"liner": 0.5 * (s.Twg + s.Twc), "rib": 0.5 * (s.Twc + s.Tb), "closeout": s.Tb}
    mc = s.l * s.h * rho_c
    num = sum(m[k] * cp_w(T[k]) * T[k] for k in m) + mc * cp_c * T_cool
    den = sum(m[k] * cp_w(T[k]) for k in m) + mc * cp_c
    return num / den


def soak_heating(res, closeout):
    """Largest warming [K] of the coolant at any station when the jacket is closed in at cut-off and the heat in its metal spreads evenly, with none lost. None
    without a jacket. For a march whose config holds no structures block. The same balance as trapped_liquid, for any coolant with property data."""
    from bsep_sim.engine.config import Structures
    from bsep_sim.feed.relief import fluid
    from bsep_sim.materials import liner as lm
    if not res.circuits:
        return None
    cp_w, rho_w = lm.thermal_mass(res.config.liner)
    cfg = res.config.model_copy(update=dict(structures=Structures(closeout_thickness=closeout, meop_g=1e5)))      # sections() asks for a pressure, which this does not use
    out = []
    for s in sections(dataclasses.replace(res, config=cfg)):
        rho, _, cp = fluid(s.coolant).pT(s.Tb, s.pc)
        out.append(equalised_temperature(s, cp_w, rho_w, s.Tb, cp, rho) - s.Tb)
    return max(out)


def trapped_liquid(res, secs, P, p_amb, targets):
    """Station-wise: coolant bulk heated by the equalised wall; trapped pressure rigid and with the closeout compliance; the
    heating that reaches each pressure in `targets` {name: Pa abs} at the coldest station (rigid). Stations whose equalised
    temperature reaches 600 K (the EoS limit, above IPA's 508 K critical point) are counted in `beyond_eos`."""
    from bsep_sim.materials import liner as lm
    from bsep_sim.props import ipa
    secs = [s for s in secs if s.coolant == "IPA"]
    if not secs:
        return dict(note="IPA coolant only")
    cp_w, rho_w = lm.thermal_mass(res.config.liner)
    rows = []
    for s in secs:
        if not ipa.T_COLD <= s.Tb < 600.0:
            continue
        st = ipa.state_Tp(s.Tb, s.pc)
        T2 = equalised_temperature(s, cp_w, rho_w, s.Tb, st.cp, st.rho)
        if T2 >= 600.0:
            rows.append(dict(x=s.x, T0=s.Tb, T2=T2, p_rigid=float("nan"), p_compliant=float("nan"), valid=False))
            continue
        comp = s.r / (P.E(s.Tb) * s.t_co) * (2.5 - 2.0 * P.nu(s.Tb))
        rows.append(dict(x=s.x, T0=s.Tb, T2=T2, p_rigid=trapped_pressure(s.Tb, s.pc, T2), valid=True,
                         p_compliant=trapped_pressure(s.Tb, s.pc, T2, comp)))
    ok = [r for r in rows if r["valid"]]
    w = max(ok, key=lambda r: r["T2"] - r["T0"]) if ok else None
    cold = min(secs, key=lambda q: q.Tb)
    h = {k: heating_to_reach(cold.Tb, cold.pc, v) for k, v in targets.items()}
    return dict(rows=rows, worst=w, beyond_eos=len(rows) - len(ok), heating_to_reach=h, T_cold=cold.Tb, p_cold=cold.pc,
                capped=bool(w and w["p_rigid"] >= 50e6 - 1.0))


# ------------------------------------------------------------------------------------------------ S13 / S14
def flange_check(p, d_seal, n_bolts, bolt_area, bolt_proof, bolt_uts, gasket_load=0.0, preload_stress=None):
    """Bolt tension from the pressure end load plus gasket load, shared equally. Returns dict(load, stress, MS_proof, MS_uts,
    separation_margin) (separation margin: preload / (load per bolt / A) - 1, only if preload_stress is given)."""
    F = p * math.pi / 4.0 * d_seal ** 2 + gasket_load
    sig = F / (n_bolts * bolt_area)
    out = dict(load=F, stress=sig, MS_proof=bolt_proof / sig - 1.0, MS_uts=bolt_uts / sig - 1.0, separation_margin=None)
    if preload_stress is not None:
        out["separation_margin"] = preload_stress / sig - 1.0
    return out


def clamped_plate(p, a, t, E, nu, Sy):
    """Clamped circular plate, uniform pressure (Roark Table 11.2 case 10a)."""
    s_edge = 3.0 * p * a * a / (4.0 * t * t)
    s_c = 3.0 * (1.0 + nu) * p * a * a / (8.0 * t * t)
    w = 3.0 * (1.0 - nu ** 2) * p * a ** 4 / (16.0 * E * t ** 3)
    return dict(sigma_edge=s_edge, sigma_centre=s_c, deflection=w, MS_yield=Sy / s_edge - 1.0)


# ------------------------------------------------------------------------------------------------ driver
def assess(res):
    """Run every check that the config has inputs for. Returns a dict (also stored by analysis as res.survival)."""
    cfg = res.config
    s = cfg.structures
    if s is None or s.closeout_thickness is None:
        raise ValueError("survival checks need a structures block with closeout_thickness")
    P = Props(cfg, s.printed)
    secs = sections(res)
    p_amb = cfg.operating.p_amb
    f_pr, f_bu = FACTORS["component"]
    f_pr = s.proof_factor or f_pr
    f_bu = s.burst_factor or f_bu
    f_line = max(FACTORS["line_small"][1], f_bu)
    meop, basis = max(circuit_meop(cfg, c["cfg"].coolant) for c in res.circuits)        # the highest of the circuits, for what they share
    T0 = s.T_start
    beyond = {}                                              # group of checks: properties used outside their data
    P.Sy(T0)
    beyond["proof"] = P.take()
    out = dict(standard=STANDARD, printed=s.printed, meop=meop, meop_basis=basis, proof_factor=f_pr, burst_factor=f_bu, standard_factors=FACTORS["component"],
               proof_pressure=f_pr * meop, burst_pressure=f_bu * meop, flags=[])
    pbm = proof_burst(secs, P, meop=meop, proof_f=f_pr, burst_f=f_bu, p_amb=p_amb, T_start=T0)
    beyond["burst"] = P.take()
    pbm.update(header_checks(res, P, f_pr, f_line, f_bu, T0))
    beyond["header"] = P.take()
    out["proof_burst"] = pbm
    out["max_proof_pressure"] = min(v["proof"]["p_yield"] for v in pbm.values())
    out["min_MS_proof"] = checks._worst((v["proof"]["MS"] for v in pbm.values()), min)
    out["min_MS_burst"] = checks._worst((v["burst"]["MS"] for v in pbm.values()), min)

    def smm(s_, dp):
        ws = cw.wall_stress(p_coolant=s_.pc, p_gas=s_.pg, T_wg=s_.Twg, T_wc=s_.Twc, t=s_.t, ell=s_.l, w=s_.land, r=s_.r,
                            E=P.E(0.5 * (s_.Twg + s_.Twc)), nu=P.nu(0.5 * (s_.Twg + s_.Twc)),
                            alpha=_alpha(P, 0.5 * (s_.Twg + s_.Twc)), T_closeout=s_.Tb, T_start=T0, t_closeout=s_.t_co, h=s_.h,
                            tensile_condition=P.tc, allow_extrapolation=True)
        return ws.sigma_mismatch
    out["buckling"] = buckling(secs, P, smm, meop=meop, p_amb=p_amb, T_start=T0)
    beyond["buckling"] = P.take()
    out["throat_growth"] = throat_growth(res, secs, P)
    ipa = [q.meop for q in secs if q.coolant == "IPA"]
    own = min(ipa) if ipa else meop
    try:
        out["trapped"] = trapped_liquid(res, secs, P, p_amb, dict(proof=p_amb + f_pr * own, MEOP=p_amb + own))
    except ValueError as e:                                  # a state outside the IPA equation must not stop the pressure checks
        out["trapped"] = dict(note=f"NOT CHECKED: {e}")
    out["creep"] = creep_screen(secs, P, s)
    st = min(secs, key=lambda q: abs(q.x))
    out["throat_station"] = st
    tight = _lowest(secs, lambda q: q.meop - (q.pc - p_amb))                              # the circuit closest to its own maximum
    out["running_pressure"], out["running_meop"] = tight.pc - p_amb, tight.meop
    out["optional"], out["joints"] = {}, {}
    if s.flange is not None:
        f = s.flange
        at = {k: flange_check(q * meop, f.seal_diameter, f.n_bolts, f.bolt_stress_area, f.bolt_proof_strength, f.bolt_uts, f.gasket_load or 0.0,
                              f.preload_stress) for k, q in dict(meop=1.0, proof=f_pr, burst=f_bu).items()}
        out["optional"]["flange"] = at["meop"]
        over = math.inf if f.preload_stress is None else f.bolt_proof_strength / f.preload_stress - 1.0        # tightened past the proof strength
        out["joints"]["flange"] = dict(MS=over if over < 0 else min(at["proof"]["MS_proof"], at["burst"]["MS_uts"]), overtightened=over < 0, separation=at["proof"]["separation_margin"],
                                       blank=[] if f.gasket_load is not None else ["structures.flange.gasket_load"])
    out["joints"].update(plate.assess(res, (f_pr, f_bu), T0))
    out["props_held_above_table"] = P.held_above
    out["supply"] = supply_check(cfg, res.circuits, meop)
    P.take()
    out["load_split"] = checks.load_split(secs, P, p_amb, T0)
    beyond["wall"] = P.take()
    out["sizing"] = checks.sizing(secs, P, res, meop=meop, factors=(f_pr, f_bu, f_line), T_start=T0)
    out["beyond"] = beyond
    out["checklist"] = checks.checklist(out, res)
    if P.mat is not None:
        out["extrapolated_props"] = {p: n for p, n in P.mat.extrap.items() if n}
    return out


def _alpha(P, T):
    T0 = P.T_start
    return (P.strain(T) - P.strain(T0)) / (T - T0) if abs(T - T0) > 1.0 else al.mean_cte(T, True, P.ec)


def creep_screen(secs, P, s):
    """Per station: steady hot-face T held for n_fires x burn_time; stress = primary (ligament bending or ring) and the hot face
    at yield (thermal-stress bound). Returns the worst-station rows."""
    need = checks.fires_needed(s)
    n, burn = 3 if need is None else math.ceil(need), s.burn_time or 5.0
    blank = [f"structures.{k}" for k, v in (("n_fires", need), ("burn_time", s.burn_time)) if v is None]
    liner, in718, rows = P.liner, P.mat is None, []
    for q in secs:
        dp = q.pc - q.pg
        sb = cw.ligament_bending(abs(dp), q.l, q.t)[0]
        ring = abs(dp) * q.r / (q.t + q.h * q.land / (q.l + q.land) + q.t_co)
        sp_ = max(sb, ring)
        sy = P.Sy(q.Twg)
        none = dict(fraction=float("nan"), strain=float("nan"), t_r=float("nan"), basis="no IN718 data used for this liner")
        a = cr.steady(q.Twg, max(sp_, 1e6), n * burn) if in718 else none
        b = cr.steady(q.Twg, max(sy, sp_), n * burn) if in718 else none
        known = math.isfinite(q.Twg) and math.isfinite(sy) and math.isfinite(sp_)
        held = rupture.screen(liner, q.Twg, max(sy, sp_), n * burn) if known else dict(hours=None, inside=False, why="no wall temperature or stress at a station", fraction=None, spread=rupture.spread(liner))
        if in718 and held["fraction"] is not None and b["fraction"] > held["fraction"]:
            held["fraction"], held["hours"] = b["fraction"], b["t_r"] / 3600        # the shorter of the two lives held for IN718
        if P.printed != pr.DEFAULT:
            held["inside"], held["why"] = False, "no rupture test is held for printed IN718, the wrought tests are shown"
        rows.append(dict(x=q.x, T=q.Twg, sigma_primary=sp_, sigma_yield=sy, fraction_primary=a["fraction"],
                         fraction_hotface=b["fraction"], strain_primary=a["strain"],
                         t_r_hotface=b["t_r"], basis=b["basis"], liner=held))
    w = max(rows, key=lambda r: r["fraction_hotface"]) if in718 else max(rows, key=lambda r: r["T"])
    # the worst station of the liner's own tests. One station without an answer leaves the whole wall without one, unless another fails
    known = [r for r in rows if r["liner"]["fraction"] is not None and math.isfinite(r["liner"]["fraction"])]
    top = max(known, key=lambda r: r["liner"]["fraction"]) if known else None
    open_ = [r for r in rows if r["liner"]["fraction"] is None or not r["liner"]["inside"]]
    # a station that uses up its life, the spread of the tests counted, is shown before one that is only open
    pick = top if top is not None and (top["liner"]["fraction"] * (top["liner"]["spread"] if top["liner"]["inside"] else 1.0) >= 1 or not open_) else next((r for r in open_ if math.isnan(r["T"])), None) or max(open_, key=lambda r: r["T"])
    show = pick["liner"]
    # the hottest station is the one outside the tests, and another can still use more of its life: the value is the highest along the engine
    if top is not None and show["fraction"] is not None and top["liner"]["fraction"] > show["fraction"]:
        show = dict(top["liner"], inside=False, why=(show["why"] or "a station is outside the rupture tests") + f". The highest life used is at x = {top['x'] * 1e3:.0f} mm, {top['T']:.0f} K"
                    + (f", where {top['liner']['why']}" if top["liner"]["why"] and top["liner"]["why"] != show["why"] else ""))
        pick = top
    return dict(n_fires=n, burn_time=burn, blank=blank, worst=w, T_max=max(r["T"] for r in rows), liner_screen=dict(show, x=pick["x"], T=pick["T"], stress=max(pick["sigma_yield"], pick["sigma_primary"])),
                above_data_K=max(max(r["T"] for r in rows) - cr.T_DATA[1], 0.0) if in718 else 0.0, rows=rows)


def supply_check(cfg, circuits, meop):
    """MEOP against the pressure that the supply can put on the jacket: with a valve closed behind it, the jacket sees the full delivery pressure.
    -> dict(supply, side, inside, relief, status, why), pressures gauge [Pa]. status is PASS (MEOP covers the supply) or NOT CHECKED, with
    the reason in `why`. A relief valve does not close the row, because its area is not worked out here. supply is None for a coolant that the feed block does not
    supply. Without a feed block the feed pressure has a row of its own: None, unless the relief valve would open in firing."""
    if not circuits:
        return None
    p_amb, relief, feed = cfg.operating.p_amb, cfg.structures.relief_g, cfg.feed
    inside = max(float(c["p_in"]) for c in circuits) - p_amb
    bar = lambda p: f"{p / 1e5:.2f} bar(g)"                                                                     # noqa: E731
    own = [c["cfg"].coolant for c in circuits if c["cfg"].coolant != "LOX" and c["cfg"].coolant not in FUEL_COOLANTS]
    if feed is None or own:
        supply, side = None, own[0].lower() if own else None
    else:
        supply, side = max(((feed.p_ox_delivery, "oxidiser") if c["cfg"].coolant == "LOX" else (feed.p_fuel_delivery, "fuel")) for c in circuits)
        supply -= p_amb
    out = dict(supply=supply, side=side, inside=inside, relief=relief, status="PASS", why="")
    if relief is not None and relief <= inside:
        return dict(out, status="NOT CHECKED", why=f"the relief valve at {bar(relief)} would open in firing, where the jacket holds {bar(inside)}")
    if feed is None:
        return None
    if own:
        low = f"the feed block does not supply the {side} in the jacket, so the pressure that a closed valve puts on it is not known"
        fix = "Fit a relief valve that opens below the MEOP (structures.relief_g)"
    elif meop >= supply * (1 - 1e-9):
        return out
    else:
        low = f"the MEOP of {bar(meop)} is below the {bar(supply)} of the {side} supply, which a closed valve puts on the jacket"
        fix = f"Raise structures.meop_g to {math.ceil(supply / 1e4 - 1e-9) / 10:.1f} bar(g) or more, or fit a relief valve that opens below the MEOP (structures.relief_g)"
    if relief is None:
        return dict(out, status="NOT CHECKED", why=f"{low}. {fix}")
    if relief >= meop:
        return dict(out, status="NOT CHECKED", why=f"{low}, and the relief valve opens at {bar(relief)}, not below the MEOP of {bar(meop)}")
    return dict(out, status="NOT CHECKED", why=f"{low}. The relief valve opens at {bar(relief)}, {(meop - relief) / 1e5:.2f} bar below the MEOP. Its area is not worked out here, "
                "and it has to pass the full flow of the supply before the jacket reaches the MEOP")


def summary_keys(o):
    """Float summary entries (analysis.summary, prefix surv_)."""
    b = o["buckling"]
    g = o["throat_growth"]
    k = dict(surv_meop_g_Pa=o["meop"], surv_proof_Pa_g=o["proof_pressure"], surv_burst_Pa_g=o["burst_pressure"],
             surv_max_proof_Pa_g=o["max_proof_pressure"], surv_min_MS_proof=o["min_MS_proof"], surv_min_MS_burst=o["min_MS_burst"],
             surv_MS_buckle_startup=b["startup"]["ligament_primary"][0], surv_MS_buckle_shutdown=b["shutdown"]["ligament_primary"][0],
             surv_MS_buckle_steady=b["steady"]["ligament_primary"][0],
             surv_MS_ring_on_ties_min=min(v["ring_on_ties"][0] for v in b.values()),
             surv_MS_unsupported_liner_min=min(v["unsupported_liner"][0] for v in b.values()),
             surv_throat_growth_ring=g["eps_ring"], surv_throat_growth_free=g["eps_free"], surv_pc_change_ring=g["ring"]["dpc_frac"],
             surv_thrust_change_ring=g["ring"]["dthrust_frac"], surv_creep_fraction_hotface=o["creep"]["worst"]["fraction_hotface"],
             surv_creep_fraction_primary=o["creep"]["worst"]["fraction_primary"])
    t = o["trapped"]
    if "heating_to_reach" in t:
        k["surv_trapped_K_to_MEOP"] = t["heating_to_reach"]["MEOP"]
    return {a: float(v) for a, v in k.items()}


def flags(o):
    """Plain-language flags for the engine result."""
    f = []
    pb = o["proof_burst"]
    gov_p = min(pb, key=lambda k: pb[k]["proof"]["MS"])
    gov_b = min(pb, key=lambda k: pb[k]["burst"]["MS"])
    f.append(f"SURVIVAL: MEOP {o['meop'] / 1e5:.1f} bar(g) ({o['meop_basis']}); proof {o['proof_factor']:g}x = "
             f"{o['proof_pressure'] / 1e5:.1f} bar(g) at room temperature, design burst {o['burst_factor']:g}x = "
             f"{o['burst_pressure'] / 1e5:.1f} bar(g) at operating temperature ({o['standard']}); MS proof "
             f"{o['min_MS_proof']:.2f} ({gov_p}), MS burst {o['min_MS_burst']:.2f} ({gov_b}); first yield in proof at "
             f"{o['max_proof_pressure'] / 1e5:.0f} bar(g); transient surge not modelled; UNVALIDATED for printed IN718")
    sup = o.get("supply")
    if sup and sup["status"] != "PASS":
        f.append(f"SURVIVAL: NOT CHECKED against the supply pressure: {sup['why']}")
    if o["printed"] == pr.DEFAULT:
        f.append("SURVIVAL: material is the WROUGHT table (structures.printed = wrought); printed LPBF Sy, Su and elongation "
                 "differ (bsep_sim.structures.printed): no wrought allowable is a printed allowable")
    else:
        f.append(f"SURVIVAL: printed condition {o['printed']}: Sy, Su, elongation scaled by held LPBF/wrought ratios, capped at "
                 "1. No RA, LCF, creep or build-direction strength is held for it")
    if o["min_MS_proof"] < 0 or o["min_MS_burst"] < 0:
        f.append(f"SURVIVAL: NEGATIVE margin on proof or burst ({gov_p}, {gov_b})")
    b = o["buckling"]
    neg = [f"{sc} {k}" for sc, d in b.items() for k in ("ligament_primary", "ring_on_ties") if d[k][0] < 0]
    if neg:
        f.append("SURVIVAL: NEGATIVE buckling margin: " + ", ".join(neg))
    u = min(d["unsupported_liner"][0] for d in b.values())
    if u < 0:
        f.append(f"SURVIVAL: a liner with no rib/closeout support would buckle under the coolant over-pressure (MS {u:.2f}, "
                 "NASA SP-8007): the liner depends on the rib ties and the closeout")
    c = o["creep"]
    if c["above_data_K"] > 0:
        f.append(f"SURVIVAL: creep screen: hot wall {c['T_max']:.0f} K is {c['above_data_K']:.0f} K above the highest held rupture "
                 "test (1173 K, wrought, 25-150 MPa); rupture life is an Arrhenius extrapolation")
    k = o["checklist"]
    if k["failed"]:
        f.append("SURVIVAL: FAIL: " + ", ".join(checks.said(r) for r in k["rows"] if r["status"] == checks.FAIL))
    if k["not_checked"]:
        f.append("SURVIVAL: NOT CHECKED: " + ", ".join(q[0].lower() + q[1:] for q in k["not_checked"]))
    t = o["trapped"]
    if "heating_to_reach" in t:
        f.append(f"SURVIVAL: closed-in IPA reaches MEOP after {t['heating_to_reach']['MEOP']:.1f} K of heating (isochoric, EoS): a "
                 "jacket closed at both ends after cut-off needs relief or an open outlet. Soak-back heating bound in "
                 "docs/models/structures-survival.md")
    return f
