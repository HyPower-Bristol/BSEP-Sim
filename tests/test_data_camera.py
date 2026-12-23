# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""A camera clip on the clock of the test record (docs/models/camera-clip.md). Clips are written here byte by byte, or by ffmpeg where it is there."""
import json
import shutil
import struct
import subprocess
from pathlib import Path

import numpy as np
import pytest
import yaml

from bsep_sim.data import camera as cm, example_log as X

ROOT = Path(__file__).resolve().parents[1]


def box(kind, *parts):
    b = b"".join(parts)
    return struct.pack(">I4s", 8 + len(b), kind) + b


def mp4(steps, scale=1000, order=None, media=b"\0" * 5000, sound=True):
    """An MP4 file with one picture track of frames that last `steps` ticks. order: extra delay of each frame between the order they are stored in and shown."""
    full = struct.pack(">I", 0)

    def track(kind, d, tb, extra=b""):
        stts = box(b"stts", full, struct.pack(">I", len(d)), b"".join(struct.pack(">II", 1, int(x)) for x in d))
        entry = struct.pack(">I4s", 86, b"avc1") + b"\0" * 24 + struct.pack(">HH", 320, 240) + b"\0" * 50
        stsd = box(b"stsd", full, struct.pack(">I", 1), entry)
        return box(b"trak", box(b"mdia", box(b"mdhd", full, struct.pack(">IIIII", 0, 0, tb, int(sum(d)), 0)), box(b"hdlr", full, struct.pack(">I", 0), kind, b"\0" * 13), box(b"minf", box(b"stbl", stsd, stts, extra))))
    ctts = b"" if order is None else box(b"ctts", full, struct.pack(">I", len(order)), b"".join(struct.pack(">II", 1, int(x)) for x in order))
    made = 2082844800 + 1_780_000_000                                       # 1904 to 1970, then 2026-05-28
    tracks = ([track(b"soun", [1024] * 20, 48000)] if sound else []) + [track(b"vide", steps, scale, ctts)]
    return box(b"ftyp", b"isom\0\0\2\0") + box(b"mdat", media) + box(b"moov", box(b"mvhd", full, struct.pack(">IIII", made, 0, 1000, 0)), *tracks)


def clip(step=0.04, n=200):
    return cm.Clip(np.arange(n) * step)


def test_frame_times_of_a_clip_written_by_hand(tmp_path):
    steps = [33, 34, 33, 600, 33, 34, 33]
    f = tmp_path / "a.mp4"
    f.write_bytes(mp4(steps))
    c = cm.read(f)
    assert c.t == pytest.approx(np.cumsum([0] + steps[:-1]) / 1000) and c.codec == "avc1" and c.size == (320, 240) and c.created.startswith("2026-05-28")
    assert any("1 gaps" in x and "600 ms at 0.100 s" in x for x in c.flags)
    f.write_bytes(mp4([10] * 6, order=[10, 30, 0, 0, 20, 0]))                       # shown as 1 3 4 2 6 5
    assert cm.read(f).t == pytest.approx(np.arange(6) / 100)
    big = struct.pack(">I4sQ", 1, b"mdat", 16 + 100) + b"\0" * 100
    f.write_bytes(big + mp4([20] * 5)[16:])
    assert len(cm.read(f).t) == 5


def test_what_is_no_clip_is_refused(tmp_path):
    f = tmp_path / "a.mp4"
    whole = mp4([33] * 50)
    for b, word in ((b"only text, no clip here", "no MP4"), (whole[:3000], "cut off|header"), (mp4([]), "fragmented"), (mp4([33]), "fewer than 2")):
        f.write_bytes(b)
        with pytest.raises(ValueError, match=word):
            cm.read(f)
    i = whole.index(b"stts")
    f.write_bytes(whole[:i + 8] + struct.pack(">I", 2 ** 31) + whole[i + 12:])                    # a table that claims two billion entries
    with pytest.raises(ValueError, match="cut short"):
        cm.read(f)
    f.write_bytes(whole[:i + 12] + struct.pack(">I", 2 ** 31) + whole[i + 16:])
    with pytest.raises(ValueError, match="more than"):
        cm.read(f)


@pytest.mark.skipif(shutil.which("ffmpeg") is None or shutil.which("ffprobe") is None, reason="needs ffmpeg")
@pytest.mark.parametrize("name,args", [("b.mp4", ["-c:v", "mpeg4", "-bf", "2"]), ("vfr.mp4", ["-vf", "select='not(between(n,60,95))*not(eq(mod(n,7),3))'", "-fps_mode", "vfr", "-c:v", "mpeg4"]), ("m.mov", ["-c:v", "mjpeg"]), ("a.avi", ["-c:v", "mjpeg", "-r", "25"])])
def test_frame_times_against_ffprobe(tmp_path, name, args):
    f = str(tmp_path / name)
    r = subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "testsrc=size=160x120:rate=60:duration=3", *args, f], capture_output=True, text=True, encoding="utf-8")
    if r.returncode:
        pytest.skip("this ffmpeg cannot write the clip")
    o = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v", "-show_entries", "frame=best_effort_timestamp_time", "-of", "json", f], capture_output=True, text=True, encoding="utf-8", check=True)
    p = np.array([float(x["best_effort_timestamp_time"]) for x in json.loads(o.stdout)["frames"]])
    assert cm.read(f).t == pytest.approx(p - p[0], abs=2e-6)


def test_offset_and_speed_by_hand():
    c = clip()                                                              # 40 ms per frame. Frame 50 at 2.00 s first shows it: it happened at 1.98 +- 0.02 s
    f = cm.fit(c, [(2.0, 5.0, "a")])
    assert (f.offset, f.rate) == pytest.approx((3.02, 1.0)) and f.error[0] == pytest.approx(0.02) and any("one event fixes the offset" in x for x in f.flags)
    f = cm.fit(c, [(2.0, 5.0, "a"), (6.0, 9.004, "b")])
    assert f.rate == pytest.approx(4.004 / 4) and f.offset == pytest.approx(5.0 - 1.98 * 1.001) and any("two events" in x for x in f.flags)
    slow = cm.fit(c, [(2.0, 5.0, "a")], slow=8)
    assert slow.rate == 0.125 and slow.error[0] == pytest.approx(0.0025)
    t, e = slow.to_record(3.98)
    assert (t, e) == pytest.approx((5.25, 0.0025))
    f = cm.fit(c, [(1.0, 5.0, "a"), (4.0, 8.0, "b"), (7.0, 11.3, "c")])
    assert any(x.startswith("NOT CHECKED:") and "off the line of the others" in x for x in f.flags)
    good = cm.fit(c, [(1.0, 5.0, "a"), (4.0, 8.01, "b"), (7.0, 11.0, "c")])
    assert not any("off the line" in x or "two events" in x for x in good.flags)
    assert any("light and chamber pressure" in x for x in cm.fit(c, [(2.0, 5.0, "Ignition, 10 %")]).flags)
    for pairs, word in (([], "at least one"), ([(0.0, 1.0)], "first frame"), ([(2.0, 5.0), (3.0, 4.0)], "same order"), ([(2.0, 5.0), (2.01, 5.1)], "same frame"), ([(2.0, 5.0), (2.04, 5.05)], "too close together")):
        with pytest.raises(ValueError, match=word):
            cm.fit(c, pairs)


def test_the_error_holds_in_every_trial():
    """Clips with uneven frames, clocks apart by any offset, at three speeds. Events at any moment, seen from the next frame on. No converted time may be off by more than it says."""
    rng = np.random.default_rng(0)
    tried = 0
    for _ in range(800):
        t = np.cumsum(rng.choice([0.03, 0.033, 0.1], 200))
        a, b, n = rng.uniform(-5, 5), rng.choice([1, 1.0002, 0.125]), rng.integers(1, 5)
        true = np.sort(rng.uniform(t[3], t[-3], n))
        seen = [t[np.searchsorted(t, x)] for x in true]
        try:
            f = cm.fit(cm.Clip(t), [(s, a + b * x) for s, x in zip(seen, true)], slow=1 / b if n == 1 else None)
        except ValueError:
            continue
        x = np.sort(rng.uniform(t[1], t[-1], 5))
        marks = cm.markers(f, [(*cm.frame_event(t, t[np.searchsorted(t, v)]), "m") for v in x])
        assert all(abs(m["t"] - a - b * v) <= m["error"] + 1e-9 for m, v in zip(marks, x))
        tried += 1
    assert tried > 700


def test_the_flash():
    t = np.arange(100) / 25
    y = np.where(t >= 1.6, 180.0, 12.0) + np.random.default_rng(0).normal(0, 0.5, 100)
    assert cm.flash(t, y) == pytest.approx(1.6)
    assert cm.flash(t, np.full(100, 12.0)) is None and cm.flash(t, 12 + np.random.default_rng(1).normal(0, 0.5, 100)) is None


@pytest.fixture
def files(tmp_path):
    (tmp_path / X.NAME).write_text(X.text(), encoding="utf-8")
    (tmp_path / "map.yaml").write_text(yaml.safe_dump(dict(X.MAP, tare_window=list(X.MAP["tare_window"]))), encoding="utf-8")
    (tmp_path / "c.mp4").write_bytes(mp4([33] * 280))
    return tmp_path


def test_command_line(files, capsys):
    from bsep_sim.cli import main
    from bsep_sim.data.daq_cli import read_map
    c, rec = str(files / "c.mp4"), [str(files / X.NAME), "--map", str(files / "map.yaml"), "--p-amb", "1.002"]
    assert main(["clip", c]) == 0 and "280 frames" in capsys.readouterr().out
    new = str(files / "new.yaml")
    assert main(["clip", c, *rec, "--pair", "1.32:Ignition", "--pair", "6.336:Shutdown", "--mark", "2.97:hot spot", "--write-map", new]) == 0
    out = capsys.readouterr().out
    assert "record time =" in out and "hot spot" in out
    m = read_map(new).markers[-1]
    assert m.name == "Camera: hot spot" and m.t == pytest.approx(3.024 + (2.9535 - 1.3035) * (8.056 - 3.024) / (6.3195 - 1.3035), abs=2e-3)
    assert main(["clip", c, str(files / X.NAME), "--map", new, "--p-amb", "1.002"]) == 0 and "hot spot" not in capsys.readouterr().out               # never tied to itself
    for bad, word in ((["--pair", "1.3:Nothing"], "0 events"), (["--pair", "x:Ignition"], "give the clip time"), (["--mark", "1.3:x"], "at least one --pair")):
        assert main(["clip", c, *rec, *bad]) == 1 and word in capsys.readouterr().err


def test_task_and_page(tmp_path, monkeypatch):
    from bsep_sim.server import inputs, store, tier3
    monkeypatch.setattr(inputs, "ROOT", tmp_path)
    monkeypatch.setattr(inputs, "DATA", tmp_path / "data")
    monkeypatch.setenv("BSEP_DATA_PRIVATE", str(tmp_path / "data"))

    class Ctx:
        def progress(self, *a): pass
    (tmp_path / "data").mkdir()
    ex = tier3.TASKS["testdata_example"](None, {}, Ctx())
    b = mp4([33] * 280)
    head = store.save_upload("c.clip", b[b.index(b"moov") - 4:])["path"]
    run = lambda **k: tier3.TASKS["testdata_clip"](None, dict(path=ex["path"], map=ex["map"], p_amb=ex["p_amb"], clip=head, **k), Ctx())                    # noqa: E731
    d = run()
    assert d["frames"] == 280 and d["fit"] is None and list(d["events"].values()) == sorted(d["events"].values()) and json.dumps(d, allow_nan=False)
    d = run(pairs=[dict(clip=1.32, record=3.024, name="Ignition")], marks=[dict(clip=2.97, name="hot spot")])
    assert d["marks"][0]["t"] == pytest.approx(3.024 + 1.65) and d["fit"]["pairs"][0]["error"] == pytest.approx(0.0165)
    for bad in (dict(pairs=[dict(clip=1.32)]), dict(pairs="x"), dict(pairs=[dict(clip=0.0, record=1.0)]), dict(pairs=[dict(clip=1.32, record=3.0)], slow=-1)):
        with pytest.raises(inputs.InputError):
            run(**bad)
    with pytest.raises(inputs.InputError):
        tier3.TASKS["testdata_clip"](None, dict(path=ex["path"], map=ex["map"], p_amb=ex["p_amb"], clip="../secret.clip"), Ctx())
    web = ROOT / "bsep_sim/web"
    assert "test_clip.js" in (web / "cae/index.html").read_text(encoding="utf-8") and "camera-clip/#fit" in (web / "js/wikimap.js").read_text(encoding="utf-8")
    assert '<a id="fit">' in (ROOT / "docs/models/camera-clip.md").read_text(encoding="utf-8")


def test_a_refused_task_is_told_to_the_page():
    """A request over the size limit names its task, so that the page does not wait for it."""
    from fastapi.testclient import TestClient

    from bsep_sim.server.app import create_app
    with TestClient(create_app(workers=1)) as c, c.websocket_connect("/ws") as ws:
        ws.receive_json()
        ws.send_json(dict(type="run", v=1, task="testdata_clip", params=dict(clip="x" * 5000)))
        m = ws.receive_json()
        assert m["type"] == "error" and m["where"] == "task:testdata_clip"
