# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Engine messages as a reader should see them: no code names, no capitals for emphasis. The meaning and every warning stay."""
import re

KEEP = {"BSEP", "NASA", "PDMS", "LPBF", "IPSA", "NSGA", "EPDM", "JANAF", "NIST", "ASTM", "RPA", "AFRL", "DLR", "LCF", "AEDN"}
NAMES = [(r"`", ""), (r"\bcstar_hand_ratio\b", "the hand-check column"), (r"\bt_post\b", "post thickness"), (r"\bn_theta\b", "number of angular points"),
         (r" \(NaN\)", ""), (r"\bbsep_sim\.heat\.radiation\b", "the radiation model"), (r"\s*\(--no-band\)", " (not requested)"),
         (r"\bwrought_Haynes_plate\b", "wrought plate (Haynes)"), (r"\bwrought_Haynes\b", "wrought (Haynes)"), (r"\bwrought_SM_T5\b", "wrought (Special Metals)"),
         (r"\bconfig feed\.p_(fuel|ox)_delivery\b", r"the \1 delivery pressure set in this design"), (r"\bconfig feed\.p ox delivery\b", "the ox delivery pressure set in this design"),
         (r"\bconfig feed\.mdot[_ ](fuel|ox)[_ ]max\b", r"the largest \1 flow set in this design"), (r"\bthe ox (delivery|flow)", r"the oxidiser \1"), (r"\blargest ox flow", "largest oxidiser flow"),
         (r"\bT_wg\b", "hot wall"), (r"\bT_wc\b", "coolant-side wall"), (r"\bT_out\b", "coolant outlet temperature"), (r"\bT_sat\b", "saturation temperature")]
NAMES = [(re.compile(a), b) for a, b in NAMES]


_PATH = re.compile(r"\S*(?:/|\.(?:md|py|yaml|csv|json|h5)\b)\S*")


def plain(s: str) -> str:
    if not isinstance(s, str):
        return s
    held = []
    s = _PATH.sub(lambda m: held.append(m.group(0)) or "\x00%d\x00" % (len(held) - 1), s)
    up = s[:1].isupper()
    for rx, b in NAMES:
        s = rx.sub(b, s)
    s = re.sub(r"\b[A-Z]+(?:_[A-Z0-9]+)+\b", lambda m: m.group(0).replace("_", " ").lower(), s)
    s = re.sub(r"\b(?:NOT|ONLY|GAS|NEW)\b|\b[A-Z]{4,}\b", lambda m: m.group(0) if m.group(0) in KEEP else m.group(0).lower(), s)
    s = s[:1].upper() + s[1:] if (up or re.match(r"[a-z]{4,}", s)) and not s.startswith("\x00") else s
    return re.sub(r"\x00(\d+)\x00", lambda m: held[int(m.group(1))], s)
