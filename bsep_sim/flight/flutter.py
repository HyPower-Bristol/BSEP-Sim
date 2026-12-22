# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Fin flutter screening after Martin, NACA TN 4197 (1958), "Summary of Flutter Experiences as a Guide to the
Preliminary Design of Lifting Surfaces on Missiles" (NTRS 19930085030).

What the source provides (and the scope it states)
  * A crude empirical criterion for wing bending-torsion flutter only (p.3 abstract: "Crude criteria ... to permit
    a rapid estimate ... of the probability of the occurrence of flutter"; p.2: "any simple criterion should not be
    considered as perfectly general"). It separates missile wings that flew/were tunnel-tested without flutter
    (open symbols, M up to at least 1.3) from those that failed (solid symbols) in Fig. 3. The shaded band is "a
    probable division based on the existing data" (p.6): it is NOT a published numeric criterion or margin.
  * Eq (18)/(19): (V_f/a)^2 = G_E / [X (lambda+1)/2 (p/p0)], X = 39.3 A^3 / ((t/c)^3 (A+2)) psi, where A is the
    exposed aspect ratio of ONE wing panel (span^2/panel area), t/c the streamwise thickness ratio, lambda the taper
    ratio, G_E the effective shear modulus (psi) (G_E = 6 (JG)/(c t^3) from a measured torsional stiffness parameter
    for built-up fins; the material shear modulus for solid fins). Derived with gamma = 1.4 (air), epsilon = 0.25
    (section CG distance behind the quarter chord) and n = 2 for the aspect ratio correction (p.14).
  * The Fig. 3 ordinate is (p/p0)((lambda+1)/2) X; the abscissa is G_E. Points above the band are in the flutter
    region.
Here: `fin_flutter_screen` evaluates the ordinate and compares with the centre line of the band, digitised from
Fig. 3 (reading resolution about +/-0.1 decade, band about 0.15 decade wide; CSV
data/extracted/flight/Martin1958_TN4197_fig3_boundary_figure_digitised.csv). The band width used as the
"marginal" zone is the digitising uncertainty plus the source's drawn band, not a statistical interval. A result
near or inside the band needs an independent aeroelastic analysis or test, as the source itself says.
Not covered: stall flutter (p.7-8), pitch-bending (body-motion) flutter, control-surface or panel flutter, fins with
the section CG far from mid-chord (a correction "may be required", p.14), thermal softening, root flexibility.
Inputs outside Fig. 3/Fig. 4 axes raise.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

# Fig. 3 band centre, TN 4197 PDF p.21: (G_E psi, ordinate psi), digitised; reading resolution ~ +/-0.1 decade.
_FIG3 = np.array([
    [5.0e4, 1.5e4], [1.0e5, 3.0e4], [2.0e5, 6.5e4], [5.0e5, 1.5e5],
    [1.0e6, 3.0e5], [2.0e6, 6.5e5], [5.0e6, 1.7e6], [1.0e7, 3.6e6]])
_BAND_HALF_DECADES = 0.075          # drawn band ~0.15 decade wide (CSV header); the digitising error is larger
A_RANGE = (0.5, 3.0)                # Fig. 4 abscissa
TC_RANGE = (0.01, 0.10)             # Fig. 4 curves, 1 to 10 percent
GE_RANGE = (5.0e4, 1.0e7)           # Fig. 3 abscissa extent of the digitised band


class FlutterScopeError(ValueError):
    """Input outside the axes of the source's Fig. 3 / Fig. 4."""


def martin_X(aspect_ratio_panel: float, thickness_ratio: float) -> float:
    """Eq (19): X = 39.3 A^3 / ((t/c)^3 (A + 2)), psi. A of one exposed panel; t/c streamwise (fraction, 0.04 = 4 %)."""
    A, tc = aspect_ratio_panel, thickness_ratio
    if not (A_RANGE[0] <= A <= A_RANGE[1]):
        raise FlutterScopeError(f"panel aspect ratio {A} outside Fig. 4 range {A_RANGE}")
    if not (TC_RANGE[0] <= tc <= TC_RANGE[1]):
        raise FlutterScopeError(f"thickness ratio {tc} outside Fig. 4 range {TC_RANGE}")
    return 39.3 * A ** 3 / (tc ** 3 * (A + 2.0))


def boundary_ordinate(shear_modulus_psi: float) -> float:
    """Centre of the Fig. 3 band at G_E (log-log interpolation)."""
    if not (GE_RANGE[0] <= shear_modulus_psi <= GE_RANGE[1]):
        raise FlutterScopeError(f"G_E {shear_modulus_psi:.3g} psi outside Fig. 3 range {GE_RANGE}")
    return float(10 ** np.interp(math.log10(shear_modulus_psi), np.log10(_FIG3[:, 0]), np.log10(_FIG3[:, 1])))


@dataclass
class FlutterScreen:
    X_psi: float
    ordinate_psi: float
    boundary_psi: float
    ratio: float                    # ordinate / band centre; > 1 is toward the flutter region
    status: str                     # 'below band (no flutter in the data)', 'inside band (marginal)', 'above band (flutter region)'
    vf_over_a: float                # sqrt(G_E / ordinate), eq (18)
    notes: str = ("Martin 1958 bending-torsion criterion only. Crude empirical band, no flutter speed. "
                  "Independent aeroelastic check required near or above the band.")


def fin_flutter_screen(aspect_ratio_panel: float, thickness_ratio: float, taper_ratio: float,
                       shear_modulus_psi: float, pressure_ratio: float = 1.0) -> FlutterScreen:
    """Screen a fin panel against Martin's Fig. 3. `pressure_ratio` = p/p0 at the flight condition (1 for sea-level,
    ground-launched, as the source's worked example); use the pressure at the Mach-critical part of the flight."""
    if not (0.0 <= taper_ratio <= 1.0):
        raise ValueError("taper ratio lambda = tip/root chord must be in [0, 1]")
    if pressure_ratio <= 0:
        raise ValueError("p/p0 must be positive")
    X = martin_X(aspect_ratio_panel, thickness_ratio)
    ordinate = pressure_ratio * (taper_ratio + 1.0) / 2.0 * X
    b = boundary_ordinate(shear_modulus_psi)
    ratio = ordinate / b
    lo, hi = 10 ** -_BAND_HALF_DECADES, 10 ** _BAND_HALF_DECADES
    if ratio > hi:
        status = "above band (flutter region)"
    elif ratio >= lo:
        status = "inside band (marginal)"
    else:
        status = "below band (no flutter in the data)"
    return FlutterScreen(X, ordinate, b, ratio, status, math.sqrt(shear_modulus_psi / ordinate))
