# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""CoolProp, loaded at its first use. Loading it takes seconds, and `bsep --help` and most checks of a file need no fluid property."""


class _CoolProp:
    def __getattr__(self, name):
        import CoolProp.CoolProp as real
        return getattr(real, name)


CP = _CoolProp()
