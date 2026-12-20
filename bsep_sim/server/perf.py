# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Result-identical speed-ups applied once when the server (or a worker) starts."""
from __future__ import annotations

import functools

_done = False


def install():
    """Memoise thermochem.cea.ipa_card_enthalpy (a pure function of its arguments that costs about 8 ms per call and is
    called five times per analyze). The return values are the same floats; tests/test_server.py checks it."""
    global _done
    if _done:
        return
    from bsep_sim.thermochem import cea
    cea.ipa_card_enthalpy = functools.lru_cache(maxsize=512)(cea.ipa_card_enthalpy)
    _done = True
