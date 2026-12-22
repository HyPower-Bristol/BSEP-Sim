# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Index every AEL-format HDF5 file under data/: file attributes, test template, and per-channel metadata.

Output: data/h5_index/<file>.json (full) and data/h5_index/SUMMARY.tsv (one row per file).
Read-only on the source files. Needs h5py and numpy.
"""
import json
import pathlib
import sys

import h5py
import numpy as np

ROOT = pathlib.Path(__file__).resolve().parents[1] / "data"
OUT = ROOT / "h5_index"


def s(v):
    if isinstance(v, bytes):
        return v.decode("utf-8", "replace")
    if isinstance(v, np.generic):
        return v.item()
    return v


def index_file(path):
    rec = {"file": str(path.relative_to(ROOT)), "errors": []}
    with h5py.File(path, "r") as h:
        rec["attrs"] = {k: s(v) for k, v in h.attrs.items()}
        for key in ("template", "template_variables", "project_metadata", "analysis_metadata"):
            raw = rec["attrs"].get(key)
            if isinstance(raw, str) and raw.strip().startswith("{"):
                try:
                    rec["attrs"][key] = json.loads(raw)
                except json.JSONDecodeError as e:
                    rec["errors"].append(f"{key}: {e}")
        chans = {}
        for cid, grp in h.get("channels", {}).items():
            c = {k: s(v) for k, v in grp.attrs.items()}
            try:
                t = grp["time"][()]
                c["n"] = int(t.size)
                if t.size > 1:
                    c["t0"], c["t1"] = float(t[0]), float(t[-1])
                    c["fs_hz"] = float(1.0 / np.median(np.diff(t)))
                d = grp["data"][()]
                if d.size and np.issubdtype(d.dtype, np.number):
                    fin = d[np.isfinite(d)]
                    c["min"], c["max"] = (float(fin.min()), float(fin.max())) if fin.size else (None, None)
                    c["n_nonfinite"] = int(d.size - fin.size)
            except Exception as e:  # corrupt chunk: record it, keep indexing other channels
                c["error"] = repr(e)
                rec["errors"].append(f"{cid}: {e!r}")
            chans[cid] = c
        rec["channels"] = chans
        rec["groups"] = {g: sorted(h["groups"][g].keys()) for g in h.get("groups", {})}
    return rec


def is_h5(p):
    if p.name.startswith("._") or not p.is_file():
        return False
    with open(p, "rb") as f:
        return f.read(8) == b"\x89HDF\r\n\x1a\n"


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    files = sorted(p for p in ROOT.rglob("*") if OUT not in p.parents and is_h5(p))
    rows = []
    for p in files:
        try:
            r = index_file(p)
        except Exception as e:
            rows.append((str(p.relative_to(ROOT)), "UNREADABLE", repr(e), "", "", "", ""))
            continue
        (OUT / (p.name + ".json")).write_text(json.dumps(r, indent=1, default=str), encoding="utf-8")
        a = r["attrs"]
        tmpl = a.get("template")
        tname = tmpl.get("name") if isinstance(tmpl, dict) else ""
        tv = a.get("template_variables")
        tv = json.dumps(tv) if isinstance(tv, dict) else ""
        dur = max((c.get("t1", 0) for c in r["channels"].values()), default=0)
        rows.append((r["file"], a.get("name", ""), a.get("summary", ""), tname, f"{dur:.1f}",
                     str(len(r["channels"])), f"{len(r['errors'])} errors" if r["errors"] else "", tv))
    with open(OUT / "SUMMARY.tsv", "w", encoding="utf-8") as fh:
        fh.write("file\tname\tsummary\ttemplate\tt_end_s\tn_channels\terrors\ttemplate_variables\n")
        for row in rows:
            fh.write("\t".join(str(x).replace("\t", " ").replace("\n", " ") for x in row) + "\n")
    print(f"{len(files)} files indexed")


if __name__ == "__main__":
    sys.exit(main())
