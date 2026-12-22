# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Size limit on the folder of built meshes (tree.OUT). One build is one folder directly inside it, tagged with a marker file when the build starts.

After each build the builds used longest ago are removed until the total is under BSEP_CAD_CACHE_GB (default 10 GB). Only folders that carry the marker,
sit directly inside the output folder and are not links are ever removed: anything else there is left alone and reported as `other_bytes`. The build just
made and builds still running in another process are kept, so the total can stay over the limit when those alone exceed it.
"""
from __future__ import annotations

import json
import os
import shutil
import time
from pathlib import Path

MARK = "bsep_cad_build.json"
DEFAULT_GB = 10.0


def limit_bytes() -> int:
    v = os.environ.get("BSEP_CAD_CACHE_GB", "").strip()
    try:
        gb = float(v) if v else DEFAULT_GB
    except ValueError:
        gb = -1.0
    if not 0 < gb < 1e6:
        raise ValueError(f"BSEP_CAD_CACHE_GB = {v!r}: give the mesh cache limit in GB, a number above 0")
    return int(gb * 1e9)


def _size(d: Path) -> int:
    return sum(f.lstat().st_size for f in d.rglob("*") if not f.is_symlink() and f.is_file())


def _read(d: Path) -> dict | None:
    try:
        m = json.loads((d / MARK).read_text(encoding="utf-8"))
        return m if m.get("made_by") == "bsep_sim.cad" else None
    except (OSError, ValueError, AttributeError):
        return None


def _write(d: Path, m: dict):
    tmp = d / (MARK + ".tmp")
    tmp.write_text(json.dumps(m), encoding="utf-8")
    tmp.replace(d / MARK)


def _alive_windows(pid) -> bool:
    import ctypes
    from ctypes import wintypes
    k = ctypes.WinDLL("kernel32", use_last_error=True)
    k.OpenProcess.restype, k.OpenProcess.argtypes = wintypes.HANDLE, (wintypes.DWORD, wintypes.BOOL, wintypes.DWORD)
    k.WaitForSingleObject.restype, k.WaitForSingleObject.argtypes = wintypes.DWORD, (wintypes.HANDLE, wintypes.DWORD)
    k.CloseHandle.argtypes = (wintypes.HANDLE,)
    h = k.OpenProcess(0x00100000, False, pid)            # SYNCHRONIZE: enough to wait on the process
    if not h:
        return ctypes.get_last_error() != 87             # 87: no process has this number. Any other error, such as access denied, means that one exists
    try:
        return k.WaitForSingleObject(h, 0) == 0x102      # WAIT_TIMEOUT: it has not ended
    finally:
        k.CloseHandle(h)


def _alive(pid) -> bool:
    if not isinstance(pid, int) or pid <= 0:
        return False
    if os.name == "nt":      # os.kill(pid, 0) would end the process on Windows
        return _alive_windows(pid)
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except OSError:
        return True
    return True


def start(d: Path, **info):
    """Create the build folder and tag it as in use by this process."""
    d.mkdir(parents=True, exist_ok=True)
    _write(d, dict(made_by="bsep_sim.cad", used=time.time(), pid=os.getpid(), **info))


def used(d: Path):
    """Note that the build was used now and is no longer being written."""
    m = _read(d)
    if m:
        _write(d, dict(m, used=time.time(), pid=None))


def entries(root: Path) -> list[dict]:
    """The builds this feature made, longest unused first."""
    if not root.is_dir():
        return []
    out = []
    for d in root.iterdir():
        if d.is_symlink() or not d.is_dir():
            continue
        m = _read(d)
        if m:
            out.append(dict(m, dir=d, bytes=_size(d)))
    return sorted(out, key=lambda e: e.get("used", 0.0))


def prune(root: Path, keep: Path | None = None) -> list[str]:
    """Remove the builds used longest ago until the total is under the limit. Returns the names removed."""
    lim, es = limit_bytes(), entries(root)
    total, gone = sum(e["bytes"] for e in es), []
    for e in es:
        if total <= lim:
            break
        d = e["dir"]
        if (keep is not None and d.resolve() == keep.resolve()) or _alive(e.get("pid")) or d.parent.resolve() != root.resolve():
            continue
        shutil.rmtree(d)
        total -= e["bytes"]
        gone.append(d.name)
    return gone


def info(root: Path) -> dict:
    """Folder, size and limit for the CAD page."""
    es = entries(root)
    mine = {e["dir"].name for e in es}
    other = 0
    if root.is_dir():
        for d in root.iterdir():
            if d.name not in mine and not d.is_symlink() and not d.name.startswith("._"):
                other += _size(d) if d.is_dir() else d.lstat().st_size
    return dict(folder=str(root), builds=len(es), bytes=sum(e["bytes"] for e in es), other_bytes=other, limit_bytes=limit_bytes(), setting="BSEP_CAD_CACHE_GB")
