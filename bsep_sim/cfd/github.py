# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Run a named case on GitHub's free machines with .github/workflows/cfd.yml, follow it, and bring its results back into a job
folder. Uses the GitHub command-line program `gh` with the user's own login. Everything about such a run is public, so only
the named cases can go there.

The folder has the same job.json as a run on this machine, with `where: github`, `run_id` and `url`. GitHub shows no solver
output until a job ends, so the state while it runs is only queued or running and which part it is in."""

from __future__ import annotations

import io
import json
import re
import secrets
import shutil
import subprocess
import tarfile
import time
import zipfile
from pathlib import Path

from . import cases
from . import openfoam as of

REPO, WORKFLOW, BRANCH = "HyPower-Bristol/BSEP-Sim", "cfd.yml", "main"
CHECK_S = 15.0              # seconds between two questions to GitHub about the same job
MISSING = ("Running on GitHub needs the GitHub command-line program gh (cli.github.com), logged in with `gh auth login`, and write "
           f"access to {REPO}.")


def available():
    return shutil.which("gh") is not None


def _api(*args):
    exe = shutil.which("gh")
    if not exe:
        raise of.OpenFOAMError(MISSING)
    try:
        r = subprocess.run([exe, "api", *args], capture_output=True, stdin=subprocess.DEVNULL, timeout=300)
    except subprocess.TimeoutExpired:
        raise of.OpenFOAMError("GitHub did not answer in time") from None
    if r.returncode:
        why = re.sub(r"\?\S+", "", r.stderr.decode(errors="replace")).strip()          # download addresses carry a signature
        raise of.OpenFOAMError(f"GitHub refused the request: {why[-400:]}")
    return r.stdout


def _get(path):
    return json.loads(_api(path))


def start(folder):
    """Start the case written in `folder` on GitHub."""
    job = of.status(folder)
    if job["name"] not in cases.CASES:
        raise of.OpenFOAMError("Runs on GitHub are public, so only the named cases can go there. Run this one on your own computer")
    if job["state"] != "written":
        raise of.OpenFOAMError("only a case that has not been run can be sent to GitHub")
    tag = "job-" + secrets.token_hex(6)
    _api("-X", "POST", f"repos/{REPO}/actions/workflows/{WORKFLOW}/dispatches", "-f", f"ref={BRANCH}",
         "-f", f"inputs[cases]={job['name']}", "-f", f"inputs[tag]={tag}")
    job.update(where="github", state="queued", tag=tag, checked=0.0)
    of._save(folder, job)
    return job


def sync(folder, force=False):
    """Bring job.json up to date with the run on GitHub, and fetch the results once it has ended. Returns the job."""
    job = of.status(folder)
    if job.get("where") != "github" or job["state"] not in ("queued", "running"):
        return job
    if not force and time.time() - job.get("checked", 0.0) < CHECK_S:
        return job
    job["checked"] = time.time()
    if "run_id" not in job:
        runs = _get(f"repos/{REPO}/actions/workflows/{WORKFLOW}/runs?event=workflow_dispatch&per_page=50")["workflow_runs"]
        hit = next((r for r in runs if job["tag"] in r["display_title"]), None)
        if hit is None:
            of._save(folder, job)
            return job
        job.update(run_id=hit["id"], url=hit["html_url"])
    run = _get(f"repos/{REPO}/actions/runs/{job['run_id']}")
    if run["status"] != "completed":
        now = next((j for j in _get(f"repos/{REPO}/actions/runs/{job['run_id']}/jobs?per_page=100")["jobs"] if j["status"] == "in_progress"), None)
        job["state"] = "running" if now else "queued"
        job["stage"] = now["name"] if now else ""
        of._save(folder, job)
        return job
    keep = {k: job[k] for k in ("where", "tag", "run_id", "url", "created") if k in job}
    try:
        got = fetch(folder, job["run_id"], job["name"])
    except of.OpenFOAMError as e:
        job.update(state="failed", error=f"the run ended as {run['conclusion']} and left no results: {e}")
        of._save(folder, job)
        return job
    got.update(keep)
    if got["state"] == "running":                       # the machine was taken away before the runner could write the end
        got.update(state="failed", error=f"the run ended as {run['conclusion']} before the solver did")
    of._save(folder, got)
    return got


def cancel(folder):
    job = sync(folder, force=True)
    if job["state"] not in ("queued", "running"):
        return
    if "run_id" not in job:
        raise of.OpenFOAMError("GitHub has not listed this run yet, try again in a minute")
    _api("-X", "POST", f"repos/{REPO}/actions/runs/{job['run_id']}/cancel")


def fetch(folder, run_id, case):
    """Unpack the results of one case of a workflow run into `folder`, from its last part. Returns its job.json."""
    if not re.fullmatch(r"[a-z0-9_]+", case) or not re.fullmatch(r"[0-9]+", str(run_id)):
        raise of.OpenFOAMError("give a run number and a case name")
    arts = _get(f"repos/{REPO}/actions/runs/{run_id}/artifacts?per_page=100")["artifacts"]
    hit = sorted((a for a in arts if re.fullmatch(rf"results-{case}-part\d+", a["name"]) and not a["expired"]), key=lambda a: a["name"])
    if not hit:
        raise of.OpenFOAMError(f"run {run_id} has no results for {case}. They are kept for 7 days")
    blob = _api(f"repos/{REPO}/actions/artifacts/{hit[-1]['id']}/zip")
    try:
        with zipfile.ZipFile(io.BytesIO(blob)) as z, tarfile.open(fileobj=io.BytesIO(z.read("history.tar.gz")), encoding="utf-8") as t:
            Path(folder).mkdir(parents=True, exist_ok=True)
            t.extractall(folder, filter="data")
    except (KeyError, zipfile.BadZipFile, tarfile.TarError) as e:
        raise of.OpenFOAMError(f"the results of run {run_id} could not be unpacked: {e}") from e
    job = of.status(folder)
    if job["name"] != case:
        raise of.OpenFOAMError(f"the results of run {run_id} are for {job['name']}")
    job.update(where="github", run_id=int(run_id), url=f"https://github.com/{REPO}/actions/runs/{run_id}")
    of._save(folder, job)
    return job
