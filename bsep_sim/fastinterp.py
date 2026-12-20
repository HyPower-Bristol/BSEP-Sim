# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Scalar linear interpolation without numpy's argument handling.

np.interp spends about two thirds of a scalar call in Python-level checks (asarray, iscomplexobj, period). The compiled routine it ends in
is the same one called here, so the values are identical. xp and fp must be float64 arrays. Falls back to np.interp if numpy's private
module is not found."""
from __future__ import annotations

import numpy as np

try:
    from numpy._core._multiarray_umath import interp as _c_interp
except ImportError:                                    # numpy < 2
    try:
        from numpy.core._multiarray_umath import interp as _c_interp
    except ImportError:
        _c_interp = None


if _c_interp is None:
    def interp(x, xp, fp):
        return np.interp(x, xp, fp)
else:
    def interp(x, xp, fp):
        """np.interp(x, xp, fp) for a scalar x; xp, fp float64 arrays."""
        return _c_interp(x, xp, fp, None, None)
