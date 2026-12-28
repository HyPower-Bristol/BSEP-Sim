# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""What must not leave this computer: folders of its user, keys and passwords.

`cleaned` takes the folders out of a text that the program wrote. `found` lists what is left in any file, and a file with a hit is not shared."""
from __future__ import annotations

import re
from pathlib import Path

from bsep_sim.textio import WORK

_FILE = r"\.(?:csv|txt|md|json|ya?ml|html?|svg|png|jpe?g|webp|pdf|xlsx?|h5|hdf5|dxf|stl|step|log|zip|py|mp4)\s"          # the end of a file name, so the words after it are no folder
_PART = rf"(?:(?!{_FILE})[^\"'<>|\n\r\t,;/\\])+"
_ROOTS = r"(?:[A-Za-z]/(?:Users|home)|run/media|Users|users|home|root|Volumes|private|tmp|var|mnt|media|opt|srv|workspace|data|scratch|work|net|nfs|shared|storage|cluster|lustre|gpfs)"
_VARS = r"(?:%(?:USERPROFILE|HOMEPATH|HOMEDRIVE|HOMESHARE|USERNAME|APPDATA|LOCALAPPDATA|TEMP|TMP|OneDrive\w*)%|\$\{?(?:HOME|USER|LOGNAME|TMPDIR|env:\w+)\b\}?)"
PATHS = [re.compile(p) for p in (
    r"(?i:file|smb|cifs|nfs|afp|sftp|scp|ssh|dav|davs):/+[^\s\"'<>|,;]+",
    rf"(?<![\w/])(?:\.\./)+{_ROOTS}/(?:{_PART}/)*[^\s\"'<>|,;/\\]*",                   # ../../Users/name/file.csv
    rf"(?<![\w\\])(?:\.\.\\{{1,2}})+(?:Users|home)\\(?:{_PART}\\{{1,2}})*[^\s\"'<>|,;/\\]*",
    rf"{_VARS}(?:[/\\]{{1,2}}(?:{_PART}[/\\]{{1,2}})*[^\s\"'<>|,;/\\]*)?",                # %USERPROFILE%\file.csv, $HOME/file.csv
    rf"(?<![\w.~/-])/{_ROOTS}/(?:{_PART}/)*[^\s\"'<>|,;/\\]*",                      # /home/name/a folder/file.csv
    rf"(?<![\w.~/+<-])(?<!url\()/\w[\w.-]{{2,}}/(?:{_PART}/)+[^\s\"'<>|,;/\\]*",                # /projects/engine/runs/file.csv: any other root with two folders or more
    rf"(?<!\w)[A-Za-z]:\\{{1,2}}(?:{_PART}\\{{1,2}})*[^\s\"'<>|,;/\\]*",            # C:\Users\name\file.csv, also as JSON writes it
    rf"(?<!\w)[A-Za-z]:/(?!/)(?:{_PART}/)*[^\s\"'<>|,;/\\]*",
    rf"(?<![\w\\])\\\\(?:{_PART}\\{{1,2}})+[^\s\"'<>|,;/\\]*",                       # \\server\share
    rf"(?<!\w)~/(?:{_PART}/)*[^\s\"'<>|,;/\\]*")]
IN_BINARY = [PATHS[0], PATHS[1], PATHS[4], re.compile(r"[A-Za-z]:\\+(?:Users|Documents and Settings)\\"), re.compile(r"\\\\[\w.-]{2,}\\+[\w$ .-]{3,}")]          # fewer, since packed numbers look like short paths
_LABEL = r"(?<![\w-])[\w-]*(?:passwor[dt]|passwd|pwd|passphrase|passcode|secret|credential|token|api[_ -]?key|access[_ -]?key|private[_ -]?key)s?(?:[_-]+[^\W_]+)*"
_ALONE = re.compile(rf"(?i)^\W*(?:\w+\W+){{0,3}}{_LABEL}\W*$")          # a line that is only a label, with the value on the next one
SECRETS = [(re.compile(p), what) for p, what in (
    (r"-----BEGIN [A-Z ]*PRIVATE KEY-----", "a private key"),
    (r"\b(?:gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,})", "a GitHub token"),
    (r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b", "a cloud access key"),
    (r"\bglpat-[A-Za-z0-9_-]{16,}", "a GitLab token"),
    (r"\bhf_[A-Za-z0-9]{20,}", "a Hugging Face token"),
    (r"\bnpm_[A-Za-z0-9]{20,}", "an npm token"),
    (r"\bpypi-[A-Za-z0-9_-]{20,}", "a PyPI token"),
    (r"\beyJ[A-Za-z0-9_-]{8,}\.eyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]*", "a login token (JWT)"),
    (r"\b(?:sk|pk|xox[abprs])[-_][A-Za-z0-9_-]{16,}", "an access key"),
    (r"\bAIza[0-9A-Za-z_-]{30,}", "an access key"),
    (rf"(?i){_LABEL}[\"'*_`]*\s*(?:[:=]+>?|\bis\b|\bare\b)\s*[\"'*_`]*[^\s\"',;*`]{{4,}}", "a password or key"),
    (r"(?i)\bBearer\s+[A-Za-z0-9._~+/-]{16,}", "an access token"),
    (r"[a-z][a-z0-9+.-]*://[^\s/:@]+:[^\s/@]+@", "a login in an address"))]


SEARCHED = ("Searched for: folders of a user and network drives, private keys, tokens of GitHub, GitLab, Hugging Face, npm, PyPI, Google, Amazon and Slack, login tokens, "
            "and a word such as password, secret, token or key with a value behind it or on the next line. A list like this misses some. Names of people, email addresses and "
            "text inside compressed files are not searched. Look at every file and at your notes before you send them.")


def _own():
    """The folders of this user and of this program, as they can be written, longest first."""
    out = set()
    for p in (Path.home(), WORK):
        for q in (p, p.resolve()):
            if len(q.parts) > 1:                     # never the root of the disk
                s = str(q)
                out |= {s, s.replace("\\", "/"), s.replace("\\", "\\\\")}
    return sorted(out, key=len, reverse=True)


_END = r"\s(?![^\"'<>|,;/\\\n]*[^\s:\"'<>|,;/\\][/\\])"          # a space that ends a path. The one in "my notes/file.csv" is inside a folder name


def _last(m) -> str:
    return next((x for x in reversed(re.split(r"[/\\]+", m if isinstance(m, str) else m.group(0))) if x and not x.endswith(":") and x != ".." and not re.fullmatch(_VARS, x)), "")


def cleaned(text: str) -> str:
    """The text with the name of the file in place of every path on this computer."""
    for own in _own():
        text = re.sub(re.escape(own) + rf"(?:[/\\]+{_PART})*?(?=[/\\]*[^\s\"'<>|,;/\\]*(?:[\"'<>|,;]|$|{_END}))[/\\]*", "", text, flags=re.M)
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


def _text(data: bytes):
    """The text of a file in UTF-8, UTF-16 or UTF-32, or None for a binary file."""
    for mark, code in ((b"\xff\xfe\0\0", "utf-32"), (b"\0\0\xfe\xff", "utf-32"), (b"\xff\xfe", "utf-16"), (b"\xfe\xff", "utf-16")):
        if data.startswith(mark):
            return data.decode(code, errors="replace")
    head = data[:4096]
    if b"\0" not in head:
        return data.decode("utf-8-sig", errors="replace")
    even, odd = head[::2].count(0), head[1::2].count(0)                    # UTF-16 without its mark: every other byte of plain text is zero
    if len(head) > 7 and max(even, odd) > 0.35 * len(head) and min(even, odd) < 0.02 * len(head):
        return data.decode("utf-16-le" if odd > even else "utf-16-be", errors="replace")
    return None


def found(data: bytes) -> list[str]:
    """What must not be shared in a file: `line 3: a password or key`. The thing itself is never repeated. A binary file is searched too,
    but compressed parts of it cannot be read here."""
    text = _text(data)
    binary = text is None
    lines = text.splitlines() if not binary else [s.decode("ascii") for s in re.findall(rb"[\x20-\x7e]{6,}", data)] + [s.decode("utf-16-le") for s in re.findall(rb"(?:[\x20-\x7e]\0){6,}", data)]
    out, label = [], False
    for n, line in enumerate(lines, 1):
        where = "" if binary else f"line {n}: "
        out += [where + what for rx, what in SECRETS if rx.search(line)]
        if line.strip():
            word = line.strip().strip("\"'`*")
            if label and len(word) >= 4 and not re.search(r"\s", word) and re.search(r"\w", word):
                out.append(where + "a password or key")
            label = not binary and len(line) < 80 and bool(_ALONE.match(line))
        if any(own in line for own in _own()) or any(rx.search(line) for rx in (IN_BINARY if binary else PATHS)):
            out.append(where + "a folder of this computer")
    return list(dict.fromkeys(out))
