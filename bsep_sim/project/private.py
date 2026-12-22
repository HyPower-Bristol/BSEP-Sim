# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""What must not leave this computer: folders of its user, keys and passwords.

`cleaned` takes the folders out of a text that the program wrote. `found` lists what is left in any file, and a file with a hit is not shared."""
from __future__ import annotations

import re
from pathlib import Path

from bsep_sim.textio import WORK

_PART = r"[^\"'<>|\n\r\t,;/\\]+"
_ROOTS = r"(?:Users|home|root|Volumes|private|tmp|var|mnt|media|opt|srv|workspace)"
PATHS = [re.compile(p) for p in (
    r"file:/+[^\s\"'<>|,;]+",
    rf"(?<![\w.~/-])/{_ROOTS}/(?:{_PART}/)*[^\s\"'<>|,;/\\]*",                      # /home/name/a folder/file.csv
    rf"(?<!\w)[A-Za-z]:\\{{1,2}}(?:{_PART}\\{{1,2}})*[^\s\"'<>|,;/\\]*",            # C:\Users\name\file.csv, also as JSON writes it
    rf"(?<!\w)[A-Za-z]:/(?!/)(?:{_PART}/)*[^\s\"'<>|,;/\\]*",
    rf"(?<![\w\\])\\\\(?:{_PART}\\{{1,2}})+[^\s\"'<>|,;/\\]*",                       # \\server\share
    rf"(?<!\w)~/(?:{_PART}/)*[^\s\"'<>|,;/\\]*")]
IN_BINARY = [*PATHS[:2], re.compile(r"[A-Za-z]:\\+(?:Users|Documents and Settings)\\"), re.compile(r"\\\\[\w.-]{2,}\\+[\w$ .-]{3,}")]          # fewer, since packed numbers look like short paths
SECRETS = [(re.compile(p), what) for p, what in (
    (r"-----BEGIN [A-Z ]*PRIVATE KEY-----", "a private key"),
    (r"\b(?:gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,})", "a GitHub token"),
    (r"\bAKIA[0-9A-Z]{16}\b", "a cloud access key"),
    (r"\b(?:sk|pk|xox[abprs])[-_][A-Za-z0-9_-]{16,}", "an access key"),
    (r"\bAIza[0-9A-Za-z_-]{30,}", "an access key"),
    (r"(?i)\b(?:password|passwd|pwd|secret|api[_ -]?key|access[_ -]?token|auth[_ -]?token)\b[\"']?\s*[:=]\s*[\"']?[^\s\"',;]{4,}", "a password or key"),
    (r"(?i)\bBearer\s+[A-Za-z0-9._~+/-]{16,}", "an access token"),
    (r"[a-z][a-z0-9+.-]*://[^\s/:@]+:[^\s/@]+@", "a login in an address"))]


def _own():
    """The folders of this user and of this program, as they can be written, longest first."""
    out = set()
    for p in (Path.home(), WORK):
        for q in (p, p.resolve()):
            if len(q.parts) > 1:                     # never the root of the disk
                s = str(q)
                out |= {s, s.replace("\\", "/"), s.replace("\\", "\\\\")}
    return sorted(out, key=len, reverse=True)


def _last(m) -> str:
    return next((x for x in reversed(re.split(r"[/\\]+", m if isinstance(m, str) else m.group(0))) if x and not x.endswith(":")), "")


def cleaned(text: str) -> str:
    """The text with the name of the file in place of every path on this computer."""
    for own in _own():
        text = re.sub(re.escape(own) + rf"(?:[/\\]+{_PART})*?(?=[/\\]*[^\s\"'<>|,;/\\]*(?:[\s\"'<>|,;]|$))[/\\]*", "", text)
    for rx in PATHS:
        text = rx.sub(_last, text)
    return text


def cleaned_data(o):
    """cleaned() for every text inside a dict or list."""
    if isinstance(o, dict):
        return {k: cleaned_data(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [cleaned_data(v) for v in o]
    return cleaned(o) if isinstance(o, str) else o


def found(data: bytes) -> list[str]:
    """What must not be shared in a file: `line 3: a password or key`. The thing itself is never repeated. A binary file is searched too,
    but compressed parts of it cannot be read here."""
    binary = b"\0" in data[:4096]
    lines = [s.decode("ascii") for s in re.findall(rb"[\x20-\x7e]{6,}", data)] if binary else data.decode("utf-8", errors="replace").splitlines()
    out = []
    for n, line in enumerate(lines, 1):
        where = "" if binary else f"line {n}: "
        out += [where + what for rx, what in SECRETS if rx.search(line)]
        if any(own in line for own in _own()) or any(rx.search(line) for rx in (IN_BINARY if binary else PATHS)):
            out.append(where + "a folder of this computer")
    return list(dict.fromkeys(out))
