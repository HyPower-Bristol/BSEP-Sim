# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""The warnings known to be harmless, one by one. Everything else reaches the user."""
from __future__ import annotations

import warnings


def known():
    """Filter the known warnings in this process. Call it at the start of a command or a worker."""
    # rocketcea/Isp.py bisects for the exit pressure from a pressure ratio near zero, so its first steps divide by zero
    warnings.filterwarnings("ignore", message=r"(divide by zero|invalid value) encountered in scalar", category=RuntimeWarning, module=r"rocketcea\.Isp")
