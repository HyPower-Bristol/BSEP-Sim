# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Build the PicoGK generator outside the repository and run parts of it.

The sources stay in bsep_sim/cad/picogk. The project and its obj/bin live under ~/picogk-builds/bsep (BSEP_CAD_BUILD), since native binaries and large files
do not belong in the repository. Needs the .NET SDK in ~/.dotnet (or on PATH) and the PicoGK NuGet package (2.3.0, osx-arm64 native library inside).
"""
from __future__ import annotations

import json
import os
import platform
import shutil
import subprocess
import time
from pathlib import Path

SRC = Path(__file__).resolve().parent / "picogk"
BUILD = Path(os.environ.get("BSEP_CAD_BUILD", Path.home() / "picogk-builds" / "bsep"))


PICOGK = "2.3.0"                                                      # the version in picogk/Bsep.csproj


class ToolchainError(RuntimeError):
    pass


def dotnet() -> str:
    for c in (Path.home() / ".dotnet" / "dotnet", shutil.which("dotnet")):
        if c and Path(c).exists():
            return str(c)
    raise ToolchainError("no .NET SDK found (looked in ~/.dotnet and on PATH); install .NET 9 and rerun")


def doctor() -> dict:
    """What is installed: SDKs, runtimes, the PicoGK package, the built dll. `missing` lists what stops a build and what to install, `ok` is True without any;
    `note` says what the first build will download."""
    try:
        d = dotnet()
    except ToolchainError:
        d = None
    run = lambda *a: subprocess.run([d, *a], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60).stdout.strip().splitlines() if d else []
    pk = Path(os.environ.get("NUGET_PACKAGES") or Path.home() / ".nuget" / "packages") / "picogk"
    r = dict(dotnet=d, sdks=run("--list-sdks"), runtimes=[x for x in run("--list-runtimes") if "NETCore" in x],
             picogk_packages=sorted(x.name for x in pk.iterdir()) if pk.exists() else [], target="net9.0", picogk_used=PICOGK,
             built=(BUILD / "bin" / "bsepcad.dll").exists(), build_dir=str(BUILD))
    major = lambda rows, k: {int(x.split()[k].split(".")[0]) for x in rows if len(x.split()) > k and x.split()[k][0].isdigit()}
    miss = []
    if not any(v >= 9 for v in major(r["sdks"], 0)) or 9 not in major(r["runtimes"], 1):
        miss.append(dict(what=".NET 9 SDK", fix="Install the .NET 9 SDK from dotnet.microsoft.com/download/dotnet/9.0. It is looked for in ~/.dotnet and on the PATH. Then reload this page."))
    if (platform.system(), platform.machine().lower()) not in (("Darwin", "arm64"), ("Windows", "amd64")):
        miss.append(dict(what=f"PicoGK for {platform.system()} {platform.machine()}", fix=f"PicoGK {PICOGK} runs on Apple silicon Macs and 64-bit Windows only. Build the parts on one of those."))
    note = "" if PICOGK in r["picogk_packages"] else f"PicoGK {PICOGK} is not on this computer yet. The first build downloads it from NuGet and needs an internet connection."
    return dict(r, ok=not miss, missing=miss, note=note)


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


def run_part(params_json, part, out_dir, voxel=0.2, window=None, tag=None, with_parts=None, ctx=None, timeout=6 * 3600, reuse=False, add=None, cut=None):
    """Run one part build; poll ctx.check() so a cancel kills the dotnet process. Returns the part's report dict (stl path, volume, bbox)."""
    dll = build()
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    cmd = [dotnet(), str(dll), "--params", str(params_json), "--part", part, "--out", str(out_dir), "--voxel", str(voxel)]
    for flag, f in (("--add", add), ("--cut", cut)):
        if f:
            cmd += [flag, str(f)]
    if window:
        cmd += ["--window", f"{window[0]},{window[1]}"]
    if tag:
        cmd += ["--tag", tag]
    suffix = "_" + tag if tag else ""
    if with_parts:
        cmd += ["--with", ",".join(with_parts)]
        suffix = "_ctx"
    log = out_dir / f"{part}{suffix}.log"
    rep_f = out_dir / f"{part}{suffix}.json"
    if reuse and rep_f.exists() and rep_f.stat().st_mtime >= dll.stat().st_mtime:
        rep = json.loads(rep_f.read_text(encoding="utf-8"))
        if Path(rep["stl"]).is_file():
            return rep                                         # the mesh of an earlier build with this exact params file and generator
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
