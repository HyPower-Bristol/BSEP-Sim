# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Near-critical coolant regime screening (flags, not predictions).

Source: R. C. Hendricks, R. J. Simoneau, R. V. Smith, NASA TM X-52612 / 19710003560 (survey of near-critical heat
transfer), printed pp.18-19: region IV (near-critical) is 0.8 < P/Pc < 3 with bulk temperature from T_sat at
P/Pc = 0.8 up to about T* (the transposed/pseudo-critical temperature, cp maximum on the isobar). In region IV
Dittus-Boelter-type correlations "do not correlate" and wall-temperature spikes / impairment are reported
(Powell LOX and N2). Boundaries were drawn for hydrogen and are stated "probably reasonable" for other fluids.
A second flag marks a wall-to-bulk film that straddles T* (Eckert parameter (T* - Tb)/(Tw - Tb) in (0, 1), Eq 21).
"""

from __future__ import annotations

import numpy as np
from scipy.optimize import minimize_scalar


def t_pseudocritical(cp_of_t, t_lo, t_hi, n=400):
    """Temperature of the cp maximum on an isobar, searched in [t_lo, t_hi]. Raises if the maximum is on a bound."""
    if not t_hi > t_lo:
        raise ValueError("t_hi must exceed t_lo")
    ts = np.linspace(t_lo, t_hi, n)
    cps = np.array([cp_of_t(t) for t in ts])
    i = int(np.nanargmax(cps))
    if i in (0, n - 1):
        raise ValueError("cp maximum lies on the search bound: no pseudo-critical point in range")
    r = minimize_scalar(lambda t: -cp_of_t(t), bounds=(ts[i - 1], ts[i + 1]), method="bounded",
                        options={"xatol": 1e-3})
    return float(r.x)


def region_iv(p_over_pc, t_bulk, t_sat_08pc, t_star):
    """Hendricks region IV: 0.8 < P/Pc < 3 and T_sat(0.8 Pc) <= T_bulk <= T*."""
    return bool(0.8 < p_over_pc < 3.0 and t_sat_08pc <= t_bulk <= t_star)


def film_straddles(t_bulk, t_wall, t_star):
    """True when T_bulk < T* < T_wall (heated wall)."""
    return bool(t_bulk < t_star < t_wall)
