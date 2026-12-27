# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Run a named case on GitHub's free machines with .github/workflows/cfd.yml, follow it, and bring its results back into a job
folder. Uses the GitHub command-line program `gh` with the user's own login. Everything about such a run is public, so only
the named cases can go there.

The folder has the same job.json as a run on this machine, with `where: github`, `run_id` and `url`. GitHub shows no solver
output until a job ends, so the state while it runs is only queued or running and which part it is in."""

from __future__ import annotations

import gzip
import io
import json
import os
import re
import secrets
import shutil
import subprocess
import tarfile
import time
import zipfile
import zlib
from pathlib import Path

from . import cases
from . import openfoam as of

REPO, WORKFLOW, BRANCH = "HyPower-Bristol/BSEP-Sim", "cfd.yml", "main"
CHECK_S = 15.0              # seconds between two questions to GitHub about the same job
LISTED_S = 120.0            # seconds after which a run that was asked for shows in GitHub's list
LOCK = ".github.lock"
PART = ".github.part"       # results on their way into the job folder
MISSING = ("Running on GitHub needs the GitHub command-line program gh (cli.github.com), logged in with `gh auth login`, and write "
           f"access to {REPO}.")


class NoAnswer(of.OpenFOAMError):
    """A request that GitHub may have taken, although no answer to it came back."""


LOST = re.compile(r"HTTP 5\d\d|\bEOF\b|time(d )?[- ]?out|deadline exceeded|connection (was )?(reset|closed|aborted)|broken pipe|forcibly closed", re.I)


def available():
    return shutil.which("gh") is not None


def _api(*args):
    exe = shutil.which("gh")
    if not exe:
        raise of.OpenFOAMError(MISSING)
    try:
        r = subprocess.run([exe, "api", *args], capture_output=True, stdin=subprocess.DEVNULL, timeout=300)
    except subprocess.TimeoutExpired:
        raise NoAnswer("GitHub did not answer in time") from None
    if r.returncode:
        why = re.sub(r"\?\S+", "", r.stderr.decode(errors="replace")).strip()          # download addresses carry a signature
        if LOST.search(why):
            raise NoAnswer(f"GitHub gave no clear answer: {why[-400:]}")
        raise of.OpenFOAMError(f"GitHub refused the request: {why[-400:]}")
    return r.stdout


def _get(path):
    return json.loads(_api(path))


def _claim(folder):
    """True while this caller alone may start or fetch the job in `folder`, see openfoam.claim."""
    return of.claim(folder, LOCK)


def start(folder):
    """Start the case written in `folder` on GitHub."""
    of.status(folder)
    with _claim(folder) as mine:
        if not mine:
            raise of.OpenFOAMError("this case is being sent to GitHub already")
        return _start(folder)


def _start(folder):
    job = of.status(folder)
    if job["name"] not in cases.CASES:
        raise of.OpenFOAMError("Runs on GitHub are public, so only the named cases can go there. Run this one on your own computer")
    if job["state"] != "written":
        raise of.OpenFOAMError("only a case that has not been run can be sent to GitHub")
    before, tag = dict(job), "job-" + secrets.token_hex(6)
    job.pop("note", None)
    job.update(where="github", state="queued", tag=tag, checked=0.0, asked=time.time(), sent=False)
    of._save(folder, job)               # first, so a program that ends here does not leave a run that nobody knows of
    try:
        _api("-X", "POST", f"repos/{REPO}/actions/workflows/{WORKFLOW}/dispatches", "-f", f"ref={BRANCH}",
             "-f", f"inputs[cases]={job['name']}", "-f", f"inputs[tag]={tag}")
    except NoAnswer as e:               # it may be running: stay queued, and the next looks search for its tag
        job.update(asked=time.time(), note=f"{e}. The run may have started, so it is looked for on GitHub. If it is not there after {LISTED_S / 60:.0f} minutes, the case can be started again")
        of._save(folder, job)
        return job
    except of.OpenFOAMError:
        of._save(folder, before)
        raise
    job["sent"] = True
    of._save(folder, job)
    return job


def sync(folder, force=False):
    """Bring job.json up to date with the run on GitHub, and fetch the results once it has ended. Returns the job."""
    job = of.status(folder)
    if job.get("where") != "github" or job["state"] not in ("queued", "running"):
        return job
    if not force and time.time() - job.get("checked", 0.0) < CHECK_S:
        return job
    with _claim(folder) as mine:
        return _sync(folder) if mine else of.status(folder)         # another request is at it: the last known state


def _sync(folder):
    job = of.status(folder)
    if job["state"] not in ("queued", "running"):                   # it ended while this request waited for its turn
        return job
    job["checked"] = time.time()
    if "run_id" not in job:
        runs = _get(f"repos/{REPO}/actions/workflows/{WORKFLOW}/runs?event=workflow_dispatch&per_page=100")["workflow_runs"]
        hit = next((r for r in runs if job["tag"] in r["display_title"]), None)
        if hit is None:
            waited = time.time() - job.setdefault("asked", time.time())     # a job of the older code has no such time: count from now
            if not job.get("sent", True) and waited > LISTED_S:         # the program ended between writing this down and asking GitHub
                job = {k: v for k, v in job.items() if k not in ("where", "tag", "checked", "asked", "sent")}
                job.update(state="written", note="The last start did not reach GitHub. The case can be started again")
            elif waited > 10 * LISTED_S:
                job.update(state="failed", error="GitHub never listed a run for this job. Make a new job")
            of._save(folder, job)
            return job
        job.update(run_id=hit["id"], url=hit["html_url"])
        job.pop("note", None)
    run = _get(f"repos/{REPO}/actions/runs/{job['run_id']}")
    if run["status"] != "completed":
        now = next((j for j in _get(f"repos/{REPO}/actions/runs/{job['run_id']}/jobs?per_page=100")["jobs"] if j["status"] == "in_progress"), None)
        job["state"] = "running" if now else "queued"
        job["stage"] = now["name"] if now else ""
        of._save(folder, job)
        return job
    keep = {k: job[k] for k in ("where", "tag", "run_id", "url", "created") if k in job}
    try:
        got = _fetch(folder, job["run_id"], job["name"])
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
    Path(folder).mkdir(parents=True, exist_ok=True)
    with _claim(folder) as mine:
        if not mine:
            raise of.OpenFOAMError("the results are being fetched already")
        return _fetch(folder, run_id, case)


def _fetch(folder, run_id, case):
    if not re.fullmatch(r"[a-z0-9_]+", case) or not re.fullmatch(r"[0-9]+", str(run_id)):
        raise of.OpenFOAMError("give a run number and a case name")
    arts = _get(f"repos/{REPO}/actions/runs/{run_id}/artifacts?per_page=100")["artifacts"]
    hit = sorted((a for a in arts if re.fullmatch(rf"results-{case}-part\d+", a["name"]) and not a["expired"]), key=lambda a: a["name"])
    if not hit:
        raise of.OpenFOAMError(f"run {run_id} has no results for {case}. They are kept for 7 days")
    blob, part = _api(f"repos/{REPO}/actions/artifacts/{hit[-1]['id']}/zip"), Path(folder) / PART
    try:
        with zipfile.ZipFile(io.BytesIO(blob)) as z:
            packed = z.read("history.tar.gz")
        with gzip.open(io.BytesIO(packed)) as g:            # to its end, where the checksum is: tarfile stops before it
            while g.read(1 << 20):
                pass
        with tarfile.open(fileobj=io.BytesIO(packed), encoding="utf-8") as t:
            job = json.load(t.extractfile("job.json"))
            if job["name"] != case:
                raise of.OpenFOAMError(f"the results of run {run_id} are for {job['name']}")
            shutil.rmtree(part, ignore_errors=True)         # left by a program that was ended while it unpacked
            t.extractall(part, members=[m for m in t.getmembers() if m.name != "job.json"], filter="data")
            for p in sorted(part.rglob("*")):               # all of it is good: into the job folder, beside what is there
                if p.is_file():
                    to = Path(folder) / p.relative_to(part)
                    to.parent.mkdir(parents=True, exist_ok=True)
                    os.replace(p, to)
    except of.OpenFOAMError:
        raise
    except (KeyError, ValueError, TypeError, AttributeError, EOFError, OSError, RuntimeError, zlib.error, zipfile.BadZipFile, tarfile.TarError) as e:
        raise of.OpenFOAMError(f"the results of run {run_id} could not be unpacked: {e}") from e
    finally:
        shutil.rmtree(part, ignore_errors=True)
    job.update(where="github", run_id=int(run_id), url=f"https://github.com/{REPO}/actions/runs/{run_id}")
    of._save(folder, job)
    return job
