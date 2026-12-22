# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Reader for Airborne Engineering (AEL) DAQ HDF5 files, format v2.

Format reference: AEDN-1406 Issue 3 (2024-02-15), "DAQ HDF5 File Format v2",
data/r2s_drive/Test-stand_interface/AEL_daq_file_format.pdf. Section numbers in
comments refer to that document.

Read-only. Raw values are returned exactly as stored; nothing is interpolated,
filtered or filled. Problems are reported (QA flags, exceptions), never hidden.
"""
from __future__ import annotations

import ast
import json
from dataclasses import dataclass
from pathlib import Path

import h5py
import numpy as np

SUPPORTED_VERSION = 2
JSON_ATTRS = ("template", "template_variables", "analysis_metadata", "project_metadata")


class AELFormatError(ValueError):
    """File does not follow AEDN-1406 v2 where the reader depends on it."""


class AELReadError(RuntimeError):
    """A channel exists but its datasets cannot be read (e.g. checksum failure)."""


@dataclass(frozen=True)
class Channel:
    id: str
    name: str
    units: str
    groups: tuple[str, ...]
    time: np.ndarray
    data: np.ndarray


def _str(v):
    if isinstance(v, bytes):
        return v.decode("utf-8", "replace")
    if isinstance(v, np.generic):
        return v.item()
    return v


def _decode_structured(raw: str):
    """AEL writes some attributes as JSON and some as Python-literal dicts."""
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        return ast.literal_eval(raw)


class AELFile:
    def __init__(self, path: str | Path):
        self.path = Path(path)
        self._h = h5py.File(self.path, "r")
        try:
            self._check_structure()
        except Exception:
            self._h.close()
            raise
        self._groups_of = self._invert_groups()

    def __enter__(self):
        return self

    def __exit__(self, *_exc):
        self.close()

    def close(self):
        self._h.close()

    def _check_structure(self):
        version = _str(self._h.attrs.get("version"))
        if version is None or int(version) != SUPPORTED_VERSION:
            raise AELFormatError(f"{self.path}: version {version!r}, reader supports {SUPPORTED_VERSION} (s4.1)")
        if "channels" not in self._h:
            raise AELFormatError(f"{self.path}: no /channels group (s4.5)")

    def _invert_groups(self) -> dict[str, tuple[str, ...]]:
        out: dict[str, list[str]] = {}
        for gid, grp in self._h.get("groups", {}).items():
            for cid in grp.keys():
                out.setdefault(cid, []).append(gid)
        return {cid: tuple(sorted(g)) for cid, g in out.items()}

    @property
    def meta(self) -> dict:
        """File attributes (s4.4). Structured attributes are decoded; a value that
        cannot be decoded is kept as the raw string and listed in meta['_decode_errors']."""
        m = {k: _str(v) for k, v in self._h.attrs.items()}
        errors = []
        for key in JSON_ATTRS:
            raw = m.get(key)
            if isinstance(raw, str) and raw.strip():
                try:
                    m[key] = _decode_structured(raw)
                except (ValueError, SyntaxError) as e:
                    errors.append(f"{key}: {e}")
        if errors:
            m["_decode_errors"] = errors
        return m

    @property
    def atmospheric_pressure_pa(self) -> float | None:
        """Optional attribute in bar (s4.4); None when the file does not record it.
        No default is assumed: the reduction protocol must state its ambient source."""
        v = self._h.attrs.get("atmospheric_pressure")
        return None if v is None else float(v) * 1e5

    @property
    def channel_ids(self) -> list[str]:
        return sorted(self._h["channels"].keys())

    @property
    def groups(self) -> dict[str, list[str]]:
        return {gid: sorted(grp.keys()) for gid, grp in self._h.get("groups", {}).items()}

    def info(self, cid: str) -> dict:
        g = self._h["channels"][cid]
        return {
            "id": cid,
            "name": _str(g.attrs.get("name", "")),
            "units": _str(g.attrs.get("units", "")),
            "groups": self._groups_of.get(cid, ()),
        }

    def timing(self, cid: str) -> dict:
        """dict(samples, rate, start, end, even): samples per second from the first and the last time. Only the ends and one stretch of the time vector are read, so
        a long file stays on disk. even: the median step of that stretch agrees with the mean step within 1 %. Unreadable: samples None."""
        none = dict(samples=None, rate=None, start=None, end=None, even=None)
        try:
            t = self._h["channels"][cid]["time"]
            n = int(t.shape[0])
            if n < 2:
                return dict(none, samples=n)
            a, b, part = float(t[0]), float(t[n - 1]), np.asarray(t[:min(n, 5000)], float)
        except (OSError, KeyError, IndexError):
            return none
        if not (np.isfinite([a, b]).all() and b > a):
            return dict(none, samples=n)
        rate = (n - 1) / (b - a)
        return dict(samples=n, rate=rate, start=a, end=b, even=bool(abs(float(np.median(np.diff(part))) * rate - 1) < 0.01))

    def channel(self, cid: str) -> Channel:
        if cid not in self._h["channels"]:
            raise KeyError(f"{self.path.name}: no channel {cid!r}")
        g = self._h["channels"][cid]
        try:
            t = g["time"][()]
            d = g["data"][()]
        except (OSError, KeyError) as e:
            raise AELReadError(f"{self.path.name}:{cid}: {e}") from e
        if t.shape != d.shape:
            raise AELFormatError(f"{self.path.name}:{cid}: time {t.shape} vs data {d.shape} (s4.6)")
        i = self.info(cid)
        return Channel(cid, i["name"], i["units"], i["groups"], t, d)

    def config(self) -> dict[str, str | None]:
        """Configuration files (s4.8). Value is None where the content is redacted
        (empty or whitespace only). Some files store a git diff here instead of the
        file; callers must check before parsing."""
        out = {}
        for name, ds in self._h.get("config", {}).items():
            v = ds[()]
            if isinstance(v, np.ndarray):
                v = v.reshape(-1)[0] if v.size else b""
            text = _str(v)
            out[name] = text if text.strip() else None
        return out

    def qa(self) -> dict[str, list[str]]:
        """Per-channel QA flags. Empty list means no flag raised."""
        flags: dict[str, list[str]] = {}
        for cid in self.channel_ids:
            f: list[str] = []
            try:
                c = self.channel(cid)
            except (AELReadError, AELFormatError) as e:
                flags[cid] = [f"unreadable: {e}"]
                continue
            if not c.units:
                f.append("no_units")
            if c.time.size == 0:
                f.append("empty")
            else:
                if c.time.size > 1 and np.any(np.diff(c.time) <= 0):
                    f.append("time_not_increasing")
                if np.issubdtype(c.data.dtype, np.number):
                    fin = np.isfinite(c.data)
                    n_bad = int(c.data.size - fin.sum())
                    if n_bad:
                        f.append(f"nonfinite:{n_bad}")
                    if fin.any() and np.ptp(c.data[fin]) == 0:
                        f.append("constant")
            flags[cid] = f
        return flags


# AEL unit strings seen in the R2S-25 files (data/h5_index) -> SI.
_SCALE = {
    "N": 1.0, "Nm": 1.0, "kg/s": 1.0, "kg/m3": 1.0, "V": 1.0, "K": 1.0,
    "bar(a)": 1e5, "mbar(d)": 100.0, "mm": 1e-3, "mV": 1e-3, "mA": 1e-3, "L": 1e-3,
    "deg": np.pi / 180.0,
}


def to_si(values: np.ndarray, units: str, p_atm_pa: float | None = None) -> np.ndarray:
    """Convert AEL engineering units to SI. Pressures come back absolute in Pa,
    except mbar(d), which is a differential. bar(g) needs p_atm_pa; there is no default."""
    v = np.asarray(values, dtype=float)
    if units == "bar(g)":
        if p_atm_pa is None:
            raise ValueError("bar(g) to absolute needs p_atm_pa; no default ambient pressure is assumed")
        return v * 1e5 + p_atm_pa
    if units == "degC":
        return v + 273.15
    if units in _SCALE:
        return v * _SCALE[units]
    raise ValueError(f"no SI conversion for AEL unit {units!r}")
