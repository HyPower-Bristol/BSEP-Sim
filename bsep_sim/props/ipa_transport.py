# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""2-propanol (IPA) viscosity and thermal conductivity: Chung et al. 1988 with Scalabrin-Stringari density.

No reference transport correlation exists for 2-propanol (checked JPCRD/IJT, 2026-12). The Chung
method is predictive: its coefficients were regressed on other fluids (2-propanol is in neither
Table III nor Table V of Chung 1988); the only 2-propanol-specific input is the association factor
kappa (Table I), which Chung 1984 obtained from dilute-gas viscosity at 393-573 K.

Inputs (each from a cited source, fixed before any comparison with transport data):
  Tc = 508.3 K, rho_c = 271 kg/m3, M = 60.096 g/mol   Gude & Teja 1995 via Scalabrin 2009 Table 1
  omega = 0.667714                                   Scalabrin 2009 Table 1 (from its Eq. 47)
  dipole = 1.66 D                                    NSRDS-NBS 10 (Nelson, Lide, Maryott 1967)
  kappa = 0.143453                                   Chung 1988 Table I
  beta: no 2-propanol value published (Chung 1984 tabulates other alcohols); the acentric-factor
        correlation of Chung 1988 Eq. (9) is used, as the method prescribes absent a fitted value.
  ideal-gas Cv: Scalabrin 2009 Eq. (53), Table 15.
"""

from __future__ import annotations

import math

from bsep_sim.props import chung, ipa

DIPOLE_D = 1.66
KAPPA = 0.143453
FLUID = chung.Fluid(
    Tc=ipa.TC, Vc=ipa.M / ipa.RHOC * 1e6, omega=ipa.OMEGA, M=ipa.M * 1e3,
    dipole=DIPOLE_D, kappa=KAPPA, beta=chung.beta_nonpolar(ipa.OMEGA),
)


def cv_ideal(T):
    """Ideal-gas isochoric heat capacity [J/(mol K)] from the a^ig of Scalabrin 2009 Eq. (53)."""
    f1, f, g = ipa._F[0], ipa._F[1:], ipa._G[1:]
    s = sum(fi * (gi / T) ** 2 * math.exp(gi / T) / (math.exp(gi / T) - 1) ** 2 for fi, gi in zip(f, g))
    return ipa.R * (f1 - 1 + s)


def viscosity_Trho(T, rho_mol, fluid=FLUID):
    """Viscosity [Pa s] at T [K], molar density [mol/m3]."""
    return chung.viscosity(fluid, T, rho_mol * 1e-6)


def conductivity_Trho(T, rho_mol, fluid=FLUID):
    """Thermal conductivity [W/(m K)] at T [K], molar density [mol/m3]."""
    return chung.conductivity(fluid, T, rho_mol * 1e-6, cv_ideal(T))


def viscosity(T, p, phase=None, allow_extrapolation=False):
    return viscosity_Trho(T, ipa.density(T, p, phase, allow_extrapolation))


def conductivity(T, p, phase=None, allow_extrapolation=False):
    return conductivity_Trho(T, ipa.density(T, p, phase, allow_extrapolation))


# --- PC-SAFT entropy scaling (Lotgering-Lin, Fischer, Hopp, Gross, Ind. Eng. Chem. Res. 57 (2018) 4095,
# doi 10.1021/acs.iecr.7b04871). 2-propanol record exactly as in feos-org/feos parameters/pcsaft/loetgeringlin2018.json
# (copy in data/external/feos-parameters/). Evaluated with feos (Rehner, Gross et al.); density is the PC-SAFT density
# of this parameter set, as the method defines. Held-out validation: docs/models/props-ipa-transport.md.
LL2018_RECORD = (
    '{"identifier": {"cas": "67-63-0", "name": "2-propanol", "smiles": "CC(C)O"}, "molarweight": 60.096, '
    '"m": 4.0249, "sigma": 2.918, "epsilon_k": 198.5953, "mu": 1.6608, '
    '"viscosity": [-0.847, -1.0735, 0.2102, -0.0624], '
    '"association_sites": [{"na": 1.0, "nb": 1.0, "kappa_ab": 0.03, "epsilon_k_ab": 1871.8788}]}'
)
ES_VALIDATED_T = (273.15, 403.13)   # K, held-out data span (Kerscher 2024, Moreau 2021)
ES_VALIDATED_P = 100e6              # Pa
_ES_EOS = None


def _es_eos():
    global _ES_EOS
    if _ES_EOS is None:
        import feos
        rec = feos.PureRecord.from_json_str(LL2018_RECORD)
        _ES_EOS = feos.EquationOfState.pcsaft(feos.Parameters.new_pure(rec))
    return _ES_EOS


def viscosity_es(T, p=None, allow_extrapolation=False):
    """Viscosity (Pa s) of 2-propanol by PC-SAFT entropy scaling (LL2018). p None = saturated liquid.

    Raises outside the held-out validated span (liquid, 273-403 K, p <= 100 MPa) unless allow_extrapolation.
    """
    import si_units as si
    import feos
    if not T > 0:
        raise ValueError("T must be > 0")
    eos = _es_eos()
    if p is None:
        s = feos.PhaseEquilibrium.pure(eos, T * si.KELVIN).liquid
    else:
        if not p > 0:
            raise ValueError("p must be > 0")
        s = feos.State(eos, temperature=T * si.KELVIN, pressure=p * si.PASCAL, density_initialization="liquid")
    outside = not (ES_VALIDATED_T[0] <= T <= ES_VALIDATED_T[1]) or (p is not None and p > ES_VALIDATED_P)
    if outside and not allow_extrapolation:
        raise ValueError(f"T={T} K, p={p} Pa outside the held-out validated span {ES_VALIDATED_T} K, "
                         f"p <= {ES_VALIDATED_P / 1e6:g} MPa (liquid); pass allow_extrapolation=True")
    return float(s.viscosity() / (si.PASCAL * si.SECOND))


# Below 280 K: Perry's Chemical Engineers' Handbook, 8th ed. (2008), Table 2-313 (viscosity, Pa s, 185.26 to 355.3 K) and Table 2-315 (conductivity, W/(m K), 185.26 to 425 K)
_MU_COLD = (-8.8918, 2357.6, -0.91376)
_K_COLD = (0.20161, -0.00021529)


def _mu_cold(T):
    a, b, c = _MU_COLD
    return math.exp(a + b / T + c * math.log(T))


def liquid_viscosity(T, p):
    """Viscosity (Pa s) of the liquid for every use in the software: `viscosity_es`, and from 255 to 280 K its value at 280 K with the change of the handbook equation."""
    T = ipa.snap_cold(T)
    if ipa.T_COLD <= T < ipa.T_MIN:
        return viscosity_es(ipa.T_MIN, p, allow_extrapolation=True) * _mu_cold(T) / _mu_cold(ipa.T_MIN)
    return viscosity_es(T, p, allow_extrapolation=True)


def liquid_conductivity(T, p):
    """Thermal conductivity (W/(m K)) of the liquid for every use in the software: `conductivity_ethanol_cs`, joined to the handbook equation below 280 K in the same way."""
    T = ipa.snap_cold(T)
    if ipa.T_COLD <= T < ipa.T_MIN:
        a, b = _K_COLD
        return conductivity_ethanol_cs(ipa.T_MIN, p, allow_extrapolation=True) * (a + b * T) / (a + b * ipa.T_MIN)
    return conductivity_ethanol_cs(T, p, allow_extrapolation=True)


# Thermal conductivity: Hopp & Gross 2019 (IECR 58:20441) group-contribution entropy scaling on the homosegmented
# GC PCP-SAFT of Sauer, Stavrou & Gross 2014 (IECR 53:14854). 2-propanol = 2 CH3 + 1 >CH + 1 OH.
SAUER2014_HOMO = {  # m, sigma (A), epsilon/k (K), molar mass (g/mol): Sauer 2014 Tables 2, 3 (image-checked)
    "CH3": (0.61198, 3.7202, 229.90, 15.0345),
    ">CH": (0.14304, 4.8597, 347.64, 13.01854),
    "OH": (0.40200, 3.2859, 488.66, 17.00734),
}
SAUER2014_OH_ASSOC = (2517.0, 0.006825)   # epsilon_AB/k (K), kappa_AB; 2B sites, mu_OH = 0 (Table 3)
HOPP2019_S1 = {  # A, B, C per group: Hopp & Gross 2019 SI Table S1 (image-checked); D_OH = 0.0038
    "CH3": (-0.022767, -0.271017, 0.631023),
    ">CH": (0.073479, 0.268006, -0.715219),
    "OH": (0.095944, 0.227526, 1.182451),
}
HOPP2019_D_OH = 0.0038
IPA_GROUPS = ("CH3", "CH3", ">CH", "OH")
GC_P_MAX = 100e6   # Pa: data above excluded from the source's regression
_GC_EOS = None


def gc_record():
    """Pure record built by the Vijande/Sauer homosegmented mixing rules and Hopp 2019 Eq 6."""
    import json
    seg = [SAUER2014_HOMO[g] for g in IPA_GROUPS]
    m = sum(s[0] for s in seg)
    sigma = (sum(s[0] * s[1] ** 3 for s in seg) / m) ** (1 / 3)
    eps = sum(s[0] * s[2] for s in seg) / m
    abc = [sum(HOPP2019_S1[g][k] for g in IPA_GROUPS) for k in range(3)]
    d = len(IPA_GROUPS) * HOPP2019_D_OH   # Eq 6: D_i = n^t D_OH
    return json.dumps({
        "identifier": {"name": "2-propanol (GC)"}, "molarweight": sum(s[3] for s in seg),
        "m": m, "sigma": sigma, "epsilon_k": eps,
        "association_sites": [{"na": 1.0, "nb": 1.0, "epsilon_k_ab": SAUER2014_OH_ASSOC[0],
                               "kappa_ab": SAUER2014_OH_ASSOC[1]}],
        "thermal_conductivity": abc + [d],
    })


def _gc_eos():
    global _GC_EOS
    if _GC_EOS is None:
        import feos
        _GC_EOS = feos.EquationOfState.pcsaft(feos.Parameters.new_pure(feos.PureRecord.from_json_str(gc_record())))
    return _GC_EOS


def conductivity_gc(T, p, allow_extrapolation=False):
    """Thermal conductivity (W/m K) of 2-propanol, Hopp & Gross 2019 GC entropy scaling. UNVALIDATED: no held-out
    2-propanol data exist in the sources read (the source's 4.6 % AAD over 396 DDB points is in-sample).

    Raises for p > 100 MPa and within 10 % of the critical T and p (both excluded from the source's regression)
    unless allow_extrapolation. The phase is the stable one at (T, p).
    """
    import si_units as si
    import feos
    if not (T > 0 and p > 0):
        raise ValueError("T and p must be > 0")
    near_crit = abs(T - ipa.TC) < 0.1 * ipa.TC and abs(p - ipa.PC) < 0.1 * ipa.PC
    if (p > GC_P_MAX or near_crit) and not allow_extrapolation:
        raise ValueError(f"T={T} K, p={p} Pa: outside the source's regression domain "
                         f"(p <= 100 MPa, outside 10 % of Tc, pc); pass allow_extrapolation=True")
    s = feos.State(_gc_eos(), temperature=T * si.KELVIN, pressure=p * si.PASCAL)
    return float(s.thermal_conductivity() / (si.WATT / si.METER / si.KELVIN))


# Thermal conductivity by corresponding states on ethanol (assumption: ethanol behaves like IPA). Ethanol lambda (Assael et al. 2013 JPCRD reference correlation, via CoolProp) is mapped at equal reduced
# T and p and scaled to one measured IPA point (Ogiwara 1982, 293.18 K, 0.1 MPa). Absolute ethanol lambda is 23-25 %
# above IPA, so only the shape is borrowed. Held-out on the other 6 Ogiwara points (293-323 K): +0.09..+1.37 %.
CS_ANCHOR = (293.18, 101325.0, 0.1336)   # T K, p Pa, lambda W/m K (Ogiwara 1982 Table 1)
CS_VALIDATED_T = (293.18, 323.08)        # K, held-out span at 0.1 MPa
_CS_SCALE = None


_ETH_CRIT = None


def _eth_lambda(T, p):
    global _ETH_CRIT
    import CoolProp.CoolProp as CP
    if _ETH_CRIT is None:           # constants of the fluid: looked up once (each PropsSI call costs about 0.1 ms)
        _ETH_CRIT = (CP.PropsSI("Tcrit", "Ethanol"), CP.PropsSI("pcrit", "Ethanol"))
    tce, pce = _ETH_CRIT
    return CP.PropsSI("L", "T", T * tce / ipa.TC, "P", p * pce / ipa.PC, "Ethanol")


def conductivity_ethanol_cs(T, p, allow_extrapolation=False):
    """Thermal conductivity (W/m K) of 2-propanol: anchored ethanol corresponding-states shape (see above).

    Held-out validated only for liquid at 293-323 K, 0.1 MPa; raises outside unless allow_extrapolation. Beyond that
    span it rests on the ethanol-similarity assumption and is UNVALIDATED.
    """
    global _CS_SCALE
    if not (T > 0 and p > 0):
        raise ValueError("T and p must be > 0")
    outside = not (CS_VALIDATED_T[0] <= T <= CS_VALIDATED_T[1]) or abs(p - 101325.0) > 1e4
    if outside and not allow_extrapolation:
        raise ValueError(f"T={T} K, p={p} Pa outside the held-out span {CS_VALIDATED_T} K at 0.1 MPa. "
                         "Pass allow_extrapolation=True")
    if _CS_SCALE is None:
        _CS_SCALE = CS_ANCHOR[2] / _eth_lambda(CS_ANCHOR[0], CS_ANCHOR[1])
    return _CS_SCALE * _eth_lambda(T, p)
