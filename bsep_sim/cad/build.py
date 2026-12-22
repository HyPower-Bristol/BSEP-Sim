# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Build the PicoGK generator off the exFAT drive and run parts of it.

The sources stay in bsep_sim/cad/picogk; the project, obj/bin and full-resolution meshes live under ~/picogk-builds/bsep (native binaries and large
files never go on the drive). Needs the .NET SDK in ~/.dotnet (or on PATH) and the PicoGK NuGet package (2.3.0, osx-arm64 native library inside).
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import time
from pathlib import Path

SRC = Path(__file__).resolve().parent / "picogk"
BUILD = Path(os.environ.get("BSEP_CAD_BUILD", Path.home() / "picogk-builds" / "bsep"))


class ToolchainError(RuntimeError):
    pass


def dotnet() -> str:
    for c in (Path.home() / ".dotnet" / "dotnet", shutil.which("dotnet")):
        if c and Path(c).exists():
            return str(c)
    raise ToolchainError("no .NET SDK found (looked in ~/.dotnet and on PATH); install .NET 9 and rerun")


def doctor() -> dict:
    """What is installed: SDKs, runtimes, the PicoGK package, the built dll."""
    d = dotnet()
    run = lambda *a: subprocess.run([d, *a], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60).stdout.strip().splitlines()
    pk = Path.home() / ".nuget" / "packages" / "picogk"
    return dict(dotnet=d, sdks=run("--list-sdks"), runtimes=[r for r in run("--list-runtimes") if "NETCore" in r],
                picogk_packages=sorted(x.name for x in pk.iterdir()) if pk.exists() else [], target="net9.0", picogk_used="2.3.0",
                built=(BUILD / "bin" / "bsepcad.dll").exists(), build_dir=str(BUILD))


def source_hash() -> str:
    import hashlib
    h = hashlib.sha256()
    for f in sorted(SRC.glob("*.cs")):
        if not f.name.startswith("._"):
            h.update(f.name.encode() + f.read_bytes())
    return h.hexdigest()[:8]


def build(force=False) -> Path:
    """Copy the sources off the drive and `dotnet build` (incremental). Returns the dll path; raises ToolchainError with the compiler output on failure."""
    proj = BUILD / "proj"
    proj.mkdir(parents=True, exist_ok=True)
    for f in list(SRC.glob("*.cs")) + list(SRC.glob("*.csproj")):
        if not f.name.startswith("._"):
            dst = proj / f.name
            if not dst.exists() or dst.read_bytes() != f.read_bytes():
                shutil.copy2(f, dst)
    for stale in proj.glob("*.cs"):
        if not (SRC / stale.name).exists():
            stale.unlink()
    dll = BUILD / "bin" / "bsepcad.dll"
    if force or not dll.exists() or dll.stat().st_mtime < max(f.stat().st_mtime for f in proj.glob("*")):
        r = subprocess.run([dotnet(), "build", str(proj / "Bsep.csproj"), "-c", "Release", "-o", str(BUILD / "bin"), "-v", "q", "--nologo"], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=900)
        if r.returncode:
            raise ToolchainError((r.stdout + r.stderr)[-3000:])
    return dll


def run_part(params_json, part, out_dir, voxel=0.2, window=None, tag=None, with_parts=None, ctx=None, timeout=7200, reuse=False):
    """Run one part build; poll ctx.check() so a cancel kills the dotnet process. Returns the part's report dict (stl path, volume, bbox)."""
    dll = build()
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    cmd = [dotnet(), str(dll), "--params", str(params_json), "--part", part, "--out", str(out_dir), "--voxel", str(voxel)]
    if window:
        cmd += ["--window", f"{window[0]},{window[1]}"]
    if tag:
        cmd += ["--tag", tag]
    suffix = "_" + tag if tag else ""
    if with_parts:
        cmd += ["--with", ",".join(with_parts)]
        suffix = "_ctx"
    log = out_dir / f"{part}{suffix}.log"
    if reuse and (out_dir / f"{part}{suffix}.json").exists() and (out_dir / f"{part}{suffix}.json").stat().st_mtime >= dll.stat().st_mtime:
        return json.loads((out_dir / f"{part}{suffix}.json").read_text(encoding="utf-8"))      # the mesh of an earlier build with this exact params file and generator
    t0 = time.time()
    with open(log, "w", encoding="utf-8") as fh:
        pr = subprocess.Popen(cmd, stdout=fh, stderr=subprocess.STDOUT)
        try:
            while pr.poll() is None:
                if ctx is not None:
                    ctx.check()
                if time.time() - t0 > timeout:
                    raise ToolchainError(f"{part} build exceeded {timeout} s")
                time.sleep(0.5)
        finally:
            if pr.poll() is None:
                pr.kill()
                pr.wait()
    if pr.returncode:
        raise ToolchainError(f"{part} build failed (exit {pr.returncode}); log {log}:\n" + log.read_text(encoding="utf-8")[-1500:])
    return json.loads((out_dir / f"{part}{suffix}.json").read_text(encoding="utf-8"))
