# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""One word for a list of flags of the feed and igniter models. A flag that opens with one of FAILED is a check that failed. One that opens with NOT CHECKED is a
check that did not run or that rests on a blank input."""
from __future__ import annotations

FAILED = ("FEED", "START", "STOP", "SEQUENCE", "SPARK", "TORCH", "TIMING", "HARD START", "MANIFOLD", "TRAPPED", "CALIBRATION")


def _opens(flag, words):
    return any(flag.startswith(w) and not flag[len(w):len(w) + 1].isalnum() for w in words)


def verdict(flags):
    """dict(verdict = 'fail' | 'not checked' | 'ok', why = the first flag behind it)."""
    for word, words in (("fail", FAILED), ("not checked", ("NOT CHECKED",))):
        hit = [f for f in flags if _opens(f, words)]
        if hit:
            return dict(verdict=word, why=hit[0], count=len(hit))
    return dict(verdict="ok", why="", count=0)
