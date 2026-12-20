"""Presentation driver for the E5 PicoGK options: per-option render sets and same-scale side-by-side comparisons.

  present.py compare A B C D [--views iso,section,hero,overhang] [--stl-dir ~/picogk-builds/e5/out_render] [--out docs/e5/img/picogk]
  present.py all A B C D        # every render.py view per option, then the comparisons
  present.py render A [--views ...]   # same as render.py

compare renders each option with the identical camera angles and ONE shared scale (the largest fitted scale of the set, parts bottom
aligned on the exit plane), then tiles the panels into E5_compare_<ABCD>_<view>.png.
"""
import argparse
import sys
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw

import render as R

PANEL = (1000, 2000)
COMPARE_VIEWS = {"iso": R.v_iso, "section": R.v_section, "hero": R.v_hero, "overhang": R.v_overhang}


def compare(opts, views, stl_dir, out, ss=2, size=PANEL):
    ctxs = {o: R.Ctx(o, stl_dir, out) for o in opts}
    out = Path(out); out.mkdir(parents=True, exist_ok=True)
    for v in views:
        fn = COMPARE_VIEWS[v]
        cams = {o: R.view_cam(c, v, size) for o, c in ctxs.items()}
        scale = max(c["scale"] for c in cams.values())
        panels = []
        with tempfile.TemporaryDirectory() as td:
            for o, c in ctxs.items():
                p = Path(td) / f"{o}.png"
                fn(c, size, ss, cam=R.with_scale(cams[o], scale, size), out=p)
                panels.append(Image.open(p).convert("RGB"))
        gap = 6
        W = sum(p.width for p in panels) + gap * (len(panels) - 1)
        sheet = Image.new("RGB", (W, size[1] + 48), (255, 255, 255))
        x = 0
        for p in panels:
            sheet.paste(p, (x, 0)); x += p.width + gap
        dr = ImageDraw.Draw(sheet)
        f = R.font(22)
        txt = f"options {' '.join(opts)}: identical camera and scale ({R.ANGLES[v][0]} deg az, {R.ANGLES[v][1]} deg el), parts aligned on the exit plane"
        dr.text((W - dr.textlength(txt, font=f) - 30, size[1] + 10), txt, fill=(110, 116, 126), font=f)
        path = out / f"E5_compare_{''.join(opts)}_{v}.png"
        sheet.save(str(path))
        print("wrote", path, flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["compare", "all", "render"])
    ap.add_argument("options", nargs="+")
    ap.add_argument("--views", default=None)
    ap.add_argument("--stl-dir", default=str(R.RENDER_DIR))
    ap.add_argument("--out", default=str(R.ROOT / "docs/e5/img/picogk"))
    ap.add_argument("--ss", type=int, default=2)
    a = ap.parse_args()
    if a.cmd in ("render", "all"):
        for o in a.options:
            ctx = R.Ctx(o, a.stl_dir, a.out)
            ctx.out.mkdir(parents=True, exist_ok=True)
            for v in (a.views.split(",") if a.views else R.VIEWS):
                R.VIEWS[v](ctx, (1200, 2000), a.ss)
    if a.cmd in ("compare", "all"):
        if a.cmd == "compare" and a.views is None:
            views = list(COMPARE_VIEWS)
        else:
            views = [v for v in (a.views.split(",") if a.views and a.cmd == "compare" else COMPARE_VIEWS) if v in COMPARE_VIEWS]
        compare(a.options, views, a.stl_dir, a.out, a.ss)


if __name__ == "__main__":
    sys.exit(main())
