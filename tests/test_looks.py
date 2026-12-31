# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""The look of the 3-D view (config `look`) is saved with the design and changes no result."""
import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest
import yaml

from bsep_sim.engine.config import EngineConfig

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "bsep_sim" / "web"


def demo():
    return yaml.safe_load((ROOT / "configs" / "demo_3kN_40bar.yaml").read_text(encoding="utf-8"))


def test_the_look_is_off_by_default_and_checked():
    assert EngineConfig.model_validate(demo()).look is None
    assert EngineConfig.model_validate(dict(demo(), look="full")).look == "full"
    with pytest.raises(ValueError):
        EngineConfig.model_validate(dict(demo(), look="shiny"))


def test_the_look_changes_no_result():
    from bsep_sim.engine.analysis import analyze
    a, b = (analyze(EngineConfig.model_validate(dict(demo(), **extra))) for extra in ({}, {"look": "full"}))
    assert repr(a.perf) == repr(b.perf)


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_video_formats_follow_what_the_browser_records():
    """MP4 first for a video made from held frames, WebM first for a live one, and MP4 where that is all there is (WebKit)."""
    src = (WEB / "js" / "core.js").read_text(encoding="utf-8")
    fn = src[src.index("const videoTypes"):]
    fn = fn[:fn.index("\n};") + 3]
    run = """
globalThis.window = globalThis; globalThis.HTMLCanvasElement = class { captureStream() {} };
const can = (...a) => { globalThis.MediaRecorder = { isTypeSupported: t => a.includes(t) }; return [videoTypes()[0], videoTypes(true)[0]]; };
const H = 'video/mp4;codecs=avc1.640028', V8 = 'video/webm;codecs=vp8';
const out = [can(H, 'video/mp4', V8), can(V8, 'video/webm'), can(H, 'video/mp4'), can()];
delete globalThis.MediaRecorder; out.push(videoTypes());
console.log(JSON.stringify(out));"""
    out = json.loads(subprocess.run(["node", "-e", fn + run], capture_output=True, text=True, encoding="utf-8", check=True, timeout=60).stdout)
    high, vp8 = "video/mp4;codecs=avc1.640028", "video/webm;codecs=vp8"
    assert out == [[high, vp8], [vp8, vp8], [high, "video/mp4"], [None, None], []]


def test_a_recording_that_comes_out_empty_is_not_reported_as_saved():
    """WebKit accepts H.264 High and writes a file with no frames, so the next format is tried and an empty file is an error."""
    looks = (WEB / "cae" / "js" / "looks.js").read_text(encoding="utf-8")
    assert "if (b.size > 1000) return b; empty.push(type);" in looks and "the recording is empty" in looks
    assert "captureStream(2 * fps)" in looks      # a third of the frames are lost in Firefox at the rate of the video itself


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_the_narrow_colour_key_runs_from_low_to_high():
    src = (WEB / "cae" / "js" / "view.js").read_text(encoding="utf-8")
    a = src.index("  const swatch = ")
    b = src.index("\n", src.index("const SLIM = 500"))
    run = "const NB = () => 2, palN = () => ['#0000ff', '#ff0000'];" + src[a:b] + "console.log(legStrip('Mach', 0, 4, v => v.toFixed(1)))"
    out = subprocess.run(["node", "-e", run], capture_output=True, text=True, encoding="utf-8", check=True, timeout=60).stdout
    assert "to right,#0000ff" in out and [float(x) for x in re.findall(r"<span>([\d.]+)</span>", out)] == [0, 1, 2, 3, 4]
