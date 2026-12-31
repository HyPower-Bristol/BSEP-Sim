"""The build-up video of an engine as one command that can be stopped and carried on.

    python -m bsep_sim.cad.film design.yaml folder [--size 1920 1080] [--samples 32] [--frames 1200]

Every frame is kept in folder/film_frames. Ctrl+C pauses; the same command carries on with the next frame, and joins the frames into folder/film.mp4 at the end.
It runs at low priority. Delete a frame to have it rendered again, and folder/ready to have the engine built again with it.
"""
import argparse
import hashlib
import json
import os
import subprocess
import sys
import time
from pathlib import Path

from bsep_sim.server.render_tasks import HOW, KINDS, SCENE, find_blender


def settle(folder, asked):
    """Frames of two different films must not end up in one: the first run writes down what was asked, later runs must ask for the same."""
    note = folder / "film.json"
    if note.is_file():
        before = json.loads(note.read_text(encoding="utf-8"))
        if before != asked:
            raise SystemExit(f"{folder} holds another film ({', '.join(k for k in asked if before.get(k) != asked[k])} differ). Use a new folder.")
    note.write_text(json.dumps(asked), encoding="utf-8")


def run(args, missing=()):
    """Runs a program at low priority and says how far it is. `missing`: the numbers of the frames it has to make."""
    low = dict(creationflags=subprocess.BELOW_NORMAL_PRIORITY_CLASS) if os.name == "nt" else dict(preexec_fn=lambda: os.nice(15))
    last, start, before, made = [], time.time(), time.time(), 0
    with subprocess.Popen(args, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace", **low) as child:
        try:
            for line in child.stdout:
                last = [*last[-15:], line]
                if not line.startswith("append frame "):
                    continue
                k, now = int(line.split()[2]), time.time()
                if k not in missing:
                    start += now - before      # the time it takes to pass a finished frame
                    before = now
                    continue
                before = now
                made += 1
                print(f"\rframe {k}, {made} of {len(missing)} made, {(now - start) / made:.0f} s each, about {(now - start) / made * (len(missing) - made) / 3600:.1f} h left   ", end="", flush=True)
        except KeyboardInterrupt:
            child.terminate()
            raise
    print()
    if child.returncode:
        raise SystemExit("".join(last) + "\nStopped with an error. The same command carries on from the last whole frame.")


def main(argv=None):
    k = KINDS["build"]
    p = argparse.ArgumentParser(prog="python -m bsep_sim.cad.film", description=__doc__.split("\n")[0])
    p.add_argument("design", type=Path)
    p.add_argument("folder", type=Path)
    p.add_argument("--size", type=int, nargs=2, default=list(k["size"]))
    p.add_argument("--samples", type=int, default=k["samples"])
    p.add_argument("--frames", type=int, default=k["frames"])
    a = p.parse_args(argv)
    blender = find_blender()
    if not blender:
        raise SystemExit(HOW)
    a.folder.mkdir(parents=True, exist_ok=True)
    settle(a.folder, dict(design=hashlib.sha256(a.design.read_bytes()).hexdigest(), size=a.size, samples=a.samples, frames=a.frames))
    try:
        if not (a.folder / "ready").is_file():
            print("Building the engine, about a minute")
            run([sys.executable, "-m", "bsep_sim.cad.hero", str(a.design), str(a.folder)])
            (a.folder / "ready").touch()
        missing = {k for k in range(1, a.frames + 1) if not (a.folder / "film_frames" / f"{k:05d}.png").is_file()}
        run([blender, "-b", "--python-exit-code", "1", "-P", str(SCENE), "--", str(a.folder), str(a.folder / "film.mp4"), str(a.samples), k["view"], *map(str, a.size), str(a.frames)], missing)
    except KeyboardInterrupt:
        raise SystemExit("\nPaused. The same command carries on.") from None
    print("Finished:", a.folder / "film.mp4")


if __name__ == "__main__":
    main()
