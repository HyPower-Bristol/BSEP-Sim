"""Presentation renders of an E5 PicoGK option from its STL bodies (pyvista, offscreen, orthographic, fixed framing).
Run with ~/.venvs/ahtr-cad/bin/python.

  render.py --option A [--out docs/e5/img/picogk] [--stl-dir ~/picogk-builds/e5/out_render] [--views LIST] [--size 1200x2000] [--ss 2]

Views (default = all that the available STLs allow):
  iso, section (half), hero (3/4 body, one quadrant cut away), throat (z-section), manifold (3 images), injector,
  overhang (angle-from-horizontal map + legend), fluid_closeout (translucent chamber + fluid body), fluid (colour fluid volumes),
  exploded (head stack), machined (as-printed beside as-machined, exit end)
Outputs E5_<OPT>_<name>.png. Fluid views need E5_<OPT>_fluid.stl (coolant + ports as a solid); LOx / IPA injector fluids are picked up from
E5_<OPT>_lox_fluid.stl / E5_<OPT>_ipa_fluid.stl when present (FLUIDS below). Missing inputs skip the view.
Framing: every view of one kind uses the same camera angles and a parallel scale fitted to the geometry plus margin, so options are
comparable and nothing is cropped (present.py compare shares one scale across options).
World frame: z up = print direction, exit plane z = 0, injector face z = L, 10 mm sacrificial base below z = 0.
"""
import argparse
import json
from pathlib import Path

import numpy as np
import pyvista as pv
from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
RENDER_DIR = Path.home() / "picogk-builds/e5/out_render"

# ----------------------------------------------------------------------------------------------------- look
IN718 = dict(color="#a2a8b2", pbr=True, metallic=0.92, roughness=0.42)                 # satin nickel alloy
SS316 = {"base_plate": dict(color="#c6cad1", pbr=True, metallic=0.90, roughness=0.34),
         "mid_plate": dict(color="#b9bec6", pbr=True, metallic=0.90, roughness=0.34),
         "top_plate": dict(color="#d3d6dc", pbr=True, metallic=0.90, roughness=0.34)}
BODIES = {"chamber": IN718, **SS316}
CAP = dict(color="#d98a52", smooth_shading=False, ambient=0.28, diffuse=0.85, specular=0.2, specular_power=20)
SACRIFICIAL = "#c98d6a"
FLUIDS = {"fluid": ("#2e7fe6", "coolant (IPA)"), "lox_fluid": ("#19d3e0", "LOx"), "ipa_fluid": ("#f08a24", "IPA injector")}
BG_TOP, BG_BOT = "#cfd3da", "#f4f4f2"
INK = (38, 42, 50)
OVERHANG_BINS = [(0, 10, "#d62728"), (10, 30, "#f28e2b"), (30, 45, "#edc948"), (45, 91, "#7fa6c9")]
NEUTRAL = "#b4b8bf"


def studio_env(w=1024, h=512):
    """Procedural equirectangular studio: soft gradient dome plus warm key, cool fill and white rim panels, for PBR reflections."""
    u = (np.arange(w) + .5) / w * 2 * np.pi
    v = (np.arange(h) + .5) / h * np.pi
    U, Vv = np.meshgrid(u, v)
    elev = np.cos(Vv)
    base = 0.34 + 0.16 * elev + 0.08 * (elev > 0)
    img = np.stack([base * .95, base * .98, base * 1.05], -1)

    def box(az, el, aw, ah, inten, tint):
        d = np.angle(np.exp(1j * (U - np.radians(az))))
        e = np.arcsin(np.clip(elev, -1, 1))
        return (np.exp(-((d / aw) ** 4 + ((e - np.radians(el)) / ah) ** 4)))[..., None] * inten * np.array(tint)

    img = img + box(40, 35, .5, .35, 2.2, (1.0, .96, .9)) + box(-110, 15, .6, .3, 1.0, (.85, .92, 1.0)) \
        + box(170, 40, .35, .25, 1.8, (1, 1, 1)) + box(0, 85, 1.5, .3, 1.0, (1, 1, 1))
    img = np.clip(img / (1 + img * .35), 0, 1)
    t = pv.Texture((img * 255).astype(np.uint8))
    t.mipmap = True
    t.interpolate = True
    return t


_ENV = []


def env():
    if not _ENV:
        _ENV.append(studio_env())
    return _ENV[0]


# ----------------------------------------------------------------------------------------------------- IO
def first(*ms):
    return next((m for m in ms if m is not None), None)


def prep(m):
    return m.clean().triangulate().compute_normals(cell_normals=False, point_normals=True, split_vertices=True, feature_angle=35,
                                                   consistent_normals=False, auto_orient_normals=False)


class Ctx:
    def __init__(self, opt, stl_dir, out, par=None):
        self.opt, self.dir, self.out = opt, Path(stl_dir), Path(out)
        self.par = par or json.loads((HERE / "params" / f"{opt}.json").read_text())
        self.L = self.par["length"]
        prof = self.par["profile"]
        self.zt = float(np.argmin(prof["r_hot"]) * prof["dz"])
        self.cache = {}

    def path(self, body, suffix=""):
        for d in (self.dir, HERE / "out", RENDER_DIR):
            f = d / f"E5_{self.opt}_{body}{suffix}.stl"
            if f.exists():
                return f
        return None

    def mesh(self, body, suffix=""):
        k = (body, suffix)
        if k not in self.cache:
            f = first(self.path("chamber", "_hi") if body == "chamber" and suffix == "" else None, self.path(body, suffix))
            self.cache[k] = prep(pv.read(str(f))) if f else None
        return self.cache[k]

    def bodies(self, suffix=""):
        return {b: m for b in BODIES if (m := self.mesh(b, suffix)) is not None}

    def fluids(self, suffix=""):
        return {b: m for b in FLUIDS if (m := self.mesh(b, suffix)) is not None}


# ----------------------------------------------------------------------------------------------------- camera / framing
def basis(az, el):
    a, e = np.radians(az), np.radians(el)
    d = np.array([np.cos(e) * np.cos(a), np.cos(e) * np.sin(a), np.sin(e)])          # focus -> camera
    up0 = np.array([0, 0, 1.0]) if el < 89.9 else np.array([0, 1.0, 0])
    right = np.cross(up0, d); right /= np.linalg.norm(right)
    up = np.cross(d, right)
    return d, right, up


def fit_camera(points, az, el, size, margin=0.07, header=165, footer=70):
    """Orthographic camera fitted to points, leaving a title band (header px at 1200 px width) and a scale-bar band (footer).
    Returns dict(az, el, focus, scale, ppm, vmin, umid); scale = half-height in mm."""
    d, r, u = basis(az, el)
    uu, vv = points @ r, points @ u
    umin, umax, vmin, vmax = uu.min(), uu.max(), vv.min(), vv.max()
    w, h = size
    k = w / 1200.0
    hd, ft = header * k, footer * k
    avail = h - hd - ft
    ppm = min(avail / ((vmax - vmin) * (1 + margin)), w / ((umax - umin) * (1 + margin)))
    cu, cv = (umax + umin) / 2, (vmax + vmin) / 2
    off = (hd + avail / 2) - h / 2                           # content centre sits this many px below the image centre
    cv_focus = cv + off / ppm
    depth = float((points @ d).mean())
    return dict(az=az, el=el, focus=(r * cu + u * cv_focus + d * depth).tolist(), scale=float(h / (2 * ppm)), ppm=float(ppm),
                vmin=float(vmin), umid=float(cu), header=hd, footer=ft)


def fixed_camera(focus, az, el, scale, size):
    return dict(az=az, el=el, focus=list(map(float, focus)), scale=float(scale), ppm=size[1] / (2 * scale))


def with_scale(cam, scale, size, align_bottom=True):
    """Same camera angles, new (larger) scale; keeps the lowest screen point a fixed footer-height above the frame bottom so engines of
    different height share a baseline and the same mm-per-pixel."""
    c = dict(cam)
    d, r, u = basis(cam["az"], cam["el"])
    f = np.array(cam["focus"])
    h = size[1]
    ppm = h / (2 * scale)
    v_bottom = cam["vmin"] - cam["footer"] / ppm * 0.0
    cv = cam["vmin"] + (h / 2 - cam["footer"]) / ppm               # screen-bottom of part at footer px from the frame bottom
    f = f - u * (f @ u) + u * cv
    c.update(focus=f.tolist(), scale=float(scale), ppm=float(ppm))
    return c


# ----------------------------------------------------------------------------------------------------- composition
def nice_len(target):
    for v in (1, 2, 5, 10, 20, 25, 50, 100, 200):
        if v >= target:
            return v
    return 200


def font(sz, bold=False):
    for f in ("/System/Library/Fonts/HelveticaNeue.ttc", "/System/Library/Fonts/Helvetica.ttc", "/System/Library/Fonts/SFNS.ttf",
              "/Library/Fonts/Arial.ttf"):
        if Path(f).exists():
            try:
                return ImageFont.truetype(f, sz, index=1 if (bold and f.endswith(".ttc")) else 0)
            except Exception:
                continue
    return ImageFont.load_default(sz)


def annotate(img, cam, label, sub=None, legend=None, scalebar=True, foot=None):
    W, H = img.size
    dr = ImageDraw.Draw(img, "RGBA")
    s = W / 1200.0
    x0, y0 = int(34 * s), int(28 * s)
    dr.text((x0, y0), label, fill=INK, font=font(int(40 * s), True))
    y = y0 + int(52 * s)
    for line in ([sub] if isinstance(sub, str) else (sub or [])):
        dr.text((x0, y), line, fill=(80, 86, 96), font=font(int(22 * s)))
        y += int(30 * s)
    if legend:
        f22 = font(int(22 * s))
        lw = int(42 * s) + max(dr.textlength(t, font=f22) for _, t in legend)
        lx = W - x0 - lw
        y = y0 + int(4 * s)
        for col, txt in legend:
            dr.rounded_rectangle([lx, y + 3, lx + int(30 * s), y + int(25 * s)], radius=int(4 * s), fill=col, outline=(60, 60, 60, 120))
            dr.text((lx + int(42 * s), y), txt, fill=INK, font=f22)
            y += int(33 * s)
    if scalebar:
        ppm = cam["ppm"] * (H / cam.get("_h", H)) if False else cam["ppm"]
        L = nice_len(0.18 * W / ppm)
        px = L * ppm
        bx, by = x0, H - int(46 * s)
        dr.rectangle([bx, by, bx + px, by + int(7 * s)], fill=INK)
        dr.rectangle([bx, by - int(8 * s), bx + int(3 * s), by + int(15 * s)], fill=INK)
        dr.rectangle([bx + px - int(3 * s), by - int(8 * s), bx + px, by + int(15 * s)], fill=INK)
        dr.text((bx + px + int(14 * s), by - int(9 * s)), f"{L:g} mm", fill=INK, font=font(int(24 * s)))
    if foot:
        f = font(int(18 * s))
        tw = dr.textlength(foot, font=f)
        dr.text((W - tw - x0, H - int(40 * s)), foot, fill=(110, 116, 126), font=f)
    return img


def three_point(p, cam):
    d, r, u = basis(cam["az"], cam["el"])
    f = np.array(cam["focus"])
    R = 1000.0

    def L(dirv, inten, color):
        l = pv.Light(position=tuple(f + R * dirv), focal_point=tuple(f), color=color, intensity=inten, light_type="scene light")
        p.add_light(l)
    p.remove_all_lights()
    sg = 1.0 if cam["el"] >= 0 else -1.0                  # below-the-part views are lit from below so the visible faces get light
    L(d * 1.0 + r * -0.9 + u * 0.9 * sg, 0.95, "#fff4e6")   # key: upper left, warm
    L(d * 0.8 + r * 1.0 + u * 0.15 * sg, 0.40, "#e3ecff")   # fill: right, cool, soft
    L(-d * 0.9 + r * 0.5 + u * 0.8 * sg, 0.85, "#ffffff")   # rim: behind
    L(d * 1.0, 0.18, "#ffffff")                            # headlight trim


def add_part(p, m, style, ssao_ok=True):
    st = dict(style)
    if st.get("pbr"):
        st.setdefault("smooth_shading", True)
    else:
        st.setdefault("smooth_shading", True)
    return p.add_mesh(m, **st)


def caps_split(m, planes, tol=0.2):
    """Split a clipped closed mesh into (body, caps) using the section planes [(axis, value), ...]."""
    mm = m.compute_normals(cell_normals=True, point_normals=False, split_vertices=False, auto_orient_normals=False)
    n = mm.cell_data["Normals"]
    c = mm.cell_centers().points
    flag = np.zeros(mm.n_cells, bool)
    for ax, val in planes:
        flag |= (np.abs(n[:, ax]) > 0.97) & (np.abs(c[:, ax] - val) < tol)
    body = mm.extract_cells(np.flatnonzero(~flag)).extract_surface(algorithm="dataset_surface") if (~flag).any() else None
    cap = mm.extract_cells(np.flatnonzero(flag)).extract_surface(algorithm="dataset_surface") if flag.any() else None
    return body, cap


def compose(path, items, cam, size, label, sub=None, legend=None, ss=2, ssao=True, ao_radius=None, ghost=False, foot=None, scalebar=True,
            up=None, extra=None):
    """items: list of (mesh, style). Renders at ss x size, downsamples, annotates, writes PNG."""
    W, H = size
    p = pv.Plotter(off_screen=True, window_size=(W * ss, H * ss))
    p.set_background(BG_BOT, top=BG_TOP)
    p.set_environment_texture(env(), is_srgb=True)
    for m, st in items:
        add_part(p, m, st)
    if extra:
        extra(p)
    d, r, u = basis(cam["az"], cam["el"])
    f = np.array(cam["focus"])
    R = 700.0
    p.camera.parallel_projection = True
    p.camera.focal_point = f
    p.camera.position = f + R * d
    p.camera.up = tuple(u)
    p.camera.parallel_scale = cam["scale"]
    p.camera.clipping_range = (R - 500.0, R + 500.0)
    three_point(p, cam)
    if ghost:
        p.enable_depth_peeling(number_of_peels=12, occlusion_ratio=0.0)
    if ssao:
        rad = ao_radius or float(np.clip(0.012 * 2 * cam["scale"], 1.2, 6.0))
        p.enable_ssao(radius=rad, bias=rad * 0.05, kernel_size=128, blur=True)
    p.enable_anti_aliasing("fxaa")
    img = p.screenshot(return_img=True)
    p.close()
    im = Image.fromarray(img).convert("RGB").resize((W, H), Image.LANCZOS)
    annotate(im, cam, label, sub, legend, scalebar, foot)
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    im.save(str(path))
    print("wrote", path, flush=True)
    return im


# ----------------------------------------------------------------------------------------------------- geometry helpers
def clip_keep(m, normal=None, origin=None, planes=None):
    """Keep the part of m on the +normal side of the plane(s), with capped faces (vtkClipClosedSurface; tolerates the stray
    non-manifold edges that pyvista's clip_closed_surface rejects). planes = [(normal, origin), ...] keeps the intersection."""
    import vtk
    planes = planes or [(normal, origin)]
    pc = vtk.vtkPlaneCollection()
    for n, o in planes:
        pl = vtk.vtkPlane(); pl.SetOrigin(*map(float, o)); pl.SetNormal(*map(float, n))
        pc.AddItem(pl)
    cl = vtk.vtkClipClosedSurface()
    cl.SetInputData(m); cl.SetClippingPlanes(pc); cl.SetGenerateFaces(1); cl.SetGenerateOutline(0); cl.Update()
    out = pv.wrap(cl.GetOutput())
    return out.triangulate().compute_normals(cell_normals=False, point_normals=True, split_vertices=True, feature_angle=35,
                                             consistent_normals=False, auto_orient_normals=False)


def title(ctx, view):
    return f"E5  option {ctx.opt}", [view, ctx.par["label"]]


def overhang_classes(m, plate_tol=0.05):
    mm = m.compute_normals(cell_normals=True, point_normals=False, split_vertices=False, auto_orient_normals=False)
    nz = mm.cell_data["Normals"][:, 2]
    ang = np.degrees(np.arccos(np.clip(np.abs(nz), 0, 1)))
    down = nz < 0
    zc = mm.cell_centers().points[:, 2]
    plate = down & (ang < 1.0) & (zc < m.bounds[4] + plate_tol)
    cls = np.zeros(mm.n_cells)
    for i, (lo, hi, _) in enumerate(OVERHANG_BINS):
        cls[down & ~plate & (ang >= lo) & (ang < hi)] = i + 1
    area = mm.compute_cell_sizes(length=False, volume=False)["Area"]
    areas = [float(area[cls == i + 1].sum()) for i in range(len(OVERHANG_BINS))]
    mm.cell_data["cls"] = cls
    return mm, areas, float(area.sum())


# ----------------------------------------------------------------------------------------------------- views
def full_cam(ctx, items_meshes, az, el, size, margin=0.09):
    return fit_camera(np.vstack([np.asarray(m.points)[::max(1, len(m.points) // 150_000)] for m in items_meshes]), az, el, size, margin)


ANGLES = {"iso": (35, 20), "section": (90, 4), "hero": (40, 16), "overhang": (35, -28), "fluid": (35, 20), "fluid_closeout": (35, 20)}


def view_cam(ctx, view, size, scale=None):
    """Fitted orthographic camera of a full-length view; scale (mm, half-height) overrides the fit for cross-option comparison."""
    ms = list(ctx.bodies().values()) or list(ctx.fluids().values())
    cam = full_cam(ctx, ms, *ANGLES[view], size)
    return with_scale(cam, scale, size) if scale else cam


def v_iso(ctx, size, ss, cam=None, out=None):
    ms = ctx.bodies()
    if not ms:
        return
    cam = cam or view_cam(ctx, "iso", size)
    lab, sub = title(ctx, "isometric, as printed")
    compose(out or ctx.out / f"E5_{ctx.opt}_iso.png", [(m, BODIES[k]) for k, m in ms.items()], cam, size, lab, sub, ss=ss)


def v_section(ctx, size, ss, cam=None, out=None):
    ms = ctx.bodies("_cut")
    if not ms:
        return
    cam = cam or view_cam(ctx, "section", size)
    items = []
    for k, m in ms.items():
        body, cap = caps_split(m, [(1, 0.031)])
        items.append((body, BODIES[k]))
        if cap is not None:
            items.append((cap, CAP))
    lab, sub = title(ctx, "half section, y = 0 plane")
    compose(out or ctx.out / f"E5_{ctx.opt}_section.png", items, cam, size, lab, sub, ss=ss)


def v_hero(ctx, size, ss, cam=None, out=None):
    ms = ctx.bodies()
    if not ms:
        return
    items = []
    cam = cam or view_cam(ctx, "hero", size)
    for k, m in ms.items():
        parts = [clip_keep(m, (-1, 0, 0), (0, 0, 0)), clip_keep(m, planes=[((1, 0, 0), (0, 0, 0)), ((0, -1, 0), (0, 0, 0))])]  # remove x>0,y>0
        for q in parts:
            body, cap = caps_split(q, [(0, 0.0), (1, 0.0)], tol=0.05)
            if body is not None:
                items.append((body, BODIES[k]))
            if cap is not None:
                items.append((cap, CAP))
    lab, sub = title(ctx, "quarter section, one quadrant removed")
    compose(out or ctx.out / f"E5_{ctx.opt}_hero.png", items, cam, size, lab, sub, ss=ss)


def v_throat(ctx, size, ss, cam=None):
    m = first(ctx.mesh("chamber", "_cutz_zthroat"), ctx.mesh("chamber", "_cutz"))
    if m is None:
        return
    zc = ctx.zt + 0.5
    body, cap = caps_split(m, [(2, zc)])
    cam = fixed_camera((0, 0, zc), 0, 90, 0.5 * max(m.bounds[1] - m.bounds[0], m.bounds[3] - m.bounds[2]) * 1.12, (1400, 1400))
    lab, sub = title(ctx, f"throat section, z = {zc:.1f} mm")
    items = [(body, IN718)] + ([(cap, CAP)] if cap is not None else [])
    compose(ctx.out / f"E5_{ctx.opt}_throat_section.png", items, cam, (1400, 1400), lab, sub, ss=ss)


def v_manifold(ctx, size, ss, cam=None):
    ch, cc = ctx.mesh("chamber"), ctx.mesh("chamber", "_cut")
    cx, chd = first(ctx.mesh("chamber", "_cut_exit"), cc), first(ctx.mesh("chamber", "_cut_head"), cc)
    if ch is None:
        return
    sz = (1600, 1200)
    ang = np.radians(ctx.par["ring"]["inlet_angle"])
    f = (30 * np.cos(ang), 30 * np.sin(ang), 14)
    lab, sub = title(ctx, "inlet manifold, exit end")
    compose(ctx.out / f"E5_{ctx.opt}_manifold_inlet.png", [(ch, IN718)], fixed_camera(f, 80, 18, 36, sz), sz, lab, sub, ss=ss)
    if cc is None:
        return
    body, cap = caps_split(cx, [(1, 0.031)])
    items = [(body, IN718)] + ([(cap, CAP)] if cap is not None else [])
    lab, sub = title(ctx, "manifold section, nozzle exit end")
    compose(ctx.out / f"E5_{ctx.opt}_manifold_section_exit.png", items, fixed_camera((0, 0, 12), 90, 6, 34, sz), sz, lab, sub, ss=ss)
    body, cap = caps_split(chd, [(1, 0.031)])
    items = [(body, IN718)] + ([(cap, CAP)] if cap is not None else [])
    lab, sub = title(ctx, "manifold section, head end")
    compose(ctx.out / f"E5_{ctx.opt}_manifold_section_head.png", items, fixed_camera((0, 0, ctx.L - 4), 90, 6, 34, sz), sz, lab, sub, ss=ss)


def v_injector(ctx, size, ss, cam=None):
    cuts = ctx.bodies("_cut")
    if not cuts:
        return
    sz = (1600, 1200)
    items = []
    for k, m in cuts.items():
        if k == "chamber":
            m = first(ctx.mesh("chamber", "_cut_head"), m)
            m = m.clip(normal=(0, 0, 1), origin=(0, 0, ctx.L - 25), invert=False)
        body, cap = caps_split(m, [(1, 0.031)])
        if body is not None:
            items.append((body, BODIES[k]))
        if cap is not None:
            items.append((cap, CAP))
    lab, sub = title(ctx, "injector head section, y = 0 plane")
    compose(ctx.out / f"E5_{ctx.opt}_injector_cut.png", items, fixed_camera((0, 0, ctx.L + 8), 90, 8, 40, sz), sz, lab, sub, ss=ss)


def v_overhang(ctx, size, ss, cam=None, out=None):
    m = ctx.mesh("chamber")
    if m is None:
        return
    mm, areas, tot = overhang_classes(m)
    cols = [NEUTRAL, "#d62728", "#f28e2b", "#edc948", NEUTRAL]
    cam = cam or view_cam(ctx, "overhang", size)
    legend = [(c, f"{lo:g}-{min(hi, 90):g} deg from horizontal:  {a:,.0f} mm2 ({100 * a / tot:.1f} %)")
              for (lo, hi, c), a in zip(OVERHANG_BINS, areas)]
    legend[-1] = (NEUTRAL, f">45 deg, self-supporting:  {areas[-1]:,.0f} mm2 ({100 * areas[-1] / tot:.1f} %)")
    legend.append((NEUTRAL, "up- / side-facing, plate contact"))
    lab, sub = title(ctx, "overhang map, seen from below")
    st = dict(scalars="cls", cmap=cols, clim=[-0.5, 4.5], n_colors=5, show_scalar_bar=False, smooth_shading=False, ambient=0.3,
              diffuse=0.8, specular=0.15)
    compose(out or ctx.out / f"E5_{ctx.opt}_overhang.png", [(mm, st)], cam, size, lab, sub, legend=legend, ss=ss)
    print(f"overhang area fraction (down-facing within 45 deg of horizontal): {sum(areas[:3]) / tot:.3f}")


GHOST = dict(color="#a8b0bd", opacity=0.16, smooth_shading=True, specular=0.4, specular_power=30, ambient=0.3, diffuse=0.7)


def fluid_style(color):
    return dict(color=color, smooth_shading=True, ambient=0.28, diffuse=0.85, specular=0.55, specular_power=40)


def v_fluid_closeout(ctx, size, ss, cam=None, out=None):
    fl = ctx.fluids()
    ch = ctx.mesh("chamber")
    if not fl or ch is None:
        print("skip fluid_closeout: no fluid STL")
        return
    cam = cam or view_cam(ctx, "fluid_closeout", size)
    items = [(ch, GHOST)] + [(m, fluid_style(FLUIDS[k][0])) for k, m in fl.items()]
    legend = [(FLUIDS[k][0], FLUIDS[k][1]) for k in fl]
    lab, sub = title(ctx, "closeout, internal circuits")
    compose(out or ctx.out / f"E5_{ctx.opt}_fluid_closeout.png", items, cam, size, lab, sub, legend=legend, ss=ss, ssao=False, ghost=True)


def v_fluid(ctx, size, ss, cam=None, out=None):
    fl = ctx.fluids()
    if not fl:
        print("skip fluid: no fluid STL")
        return
    cam = cam or view_cam(ctx, "fluid", size)
    legend = [(FLUIDS[k][0], FLUIDS[k][1]) for k in fl]
    lab, sub = title(ctx, "fluid volumes")
    compose(out or ctx.out / f"E5_{ctx.opt}_fluid.png", [(m, fluid_style(FLUIDS[k][0])) for k, m in fl.items()], cam, size, lab, sub, legend=legend, ss=ss)


def stack_offsets(ms, gap=14.0):
    """z offsets that separate chamber head / base / mid / top along z with a gap between them."""
    off = {"chamber": 0.0}
    cursor = ms["chamber"].bounds[5] + gap if "chamber" in ms else ms["base_plate"].bounds[4]
    for k in ("base_plate", "mid_plate", "top_plate"):
        if k in ms:
            off[k] = cursor - ms[k].bounds[4]
            cursor = ms[k].bounds[5] + off[k] + gap
    return off


def v_exploded(ctx, size, ss, cam=None):
    ms = ctx.bodies()
    if "chamber" not in ms:
        return
    head = clip_keep(ms["chamber"], (0, 0, 1), (0, 0, ctx.L - 30))
    ms = dict(ms, chamber=head)
    off = stack_offsets(ms)
    items, pts = [], []
    for k, m in ms.items():
        mt = m.translate((0, 0, off[k]), inplace=False)
        items.append((mt, BODIES[k])); pts.append(mt)
    axis = pv.Line((0, 0, ctx.L - 30), (0, 0, max(off[k] + ms[k].bounds[5] for k in ms) + 6))
    ax = lambda p: p.add_mesh(axis, color="#6b7280", line_width=2, opacity=0.8)
    sz = (1400, 1500)
    cam = fit_camera(np.vstack([np.asarray(m.points)[::max(1, len(m.points) // 100_000)] for m in pts]), 35, 14, sz, 0.10)
    lab, sub = title(ctx, "exploded head stack: chamber head, base, mid, top plate")
    compose(ctx.out / f"E5_{ctx.opt}_exploded.png", items, cam, sz, lab, sub, ss=ss, extra=ax)


def v_machined(ctx, size, ss, cam=None):
    ch = ctx.mesh("chamber")
    if ch is None:
        return
    zmax, zc = 62.0, 0.01                                                    # exit end only; cut 10 um above the exit plane (coplanar sheets at z = 0)
    top = ((0, 0, -1), (0, 0, zmax))
    machined = clip_keep(ch, planes=[((0, 0, 1), (0, 0, zc)), top])
    sac = clip_keep(ch, planes=[((0, 0, -1), (0, 0, zc))])
    gap = 2 * ch.bounds[1] * 1.12
    printed = machined.translate((gap, 0, 0), inplace=False)                 # +x is screen-left at az = 90
    sac_t = sac.translate((gap, 0, 0), inplace=False)
    sz = (1500, 1100)
    pts = np.vstack([np.asarray(machined.points)[::4], np.asarray(printed.points)[::4], np.asarray(sac_t.points)[::4]])
    cam = fit_camera(pts, 90, 14, sz)
    sacst = dict(color=SACRIFICIAL, pbr=True, metallic=0.85, roughness=0.5)
    items = [(machined, IN718), (printed, IN718), (sac_t, sacst)]
    lab, sub = title(ctx, "as printed with sacrificial base (left) | as machined, z < 0 removed (right)")
    compose(ctx.out / f"E5_{ctx.opt}_machined.png", items, cam, sz, lab, sub, ss=ss)


VIEWS = {"iso": v_iso, "section": v_section, "hero": v_hero, "throat": v_throat, "manifold": v_manifold, "injector": v_injector,
         "overhang": v_overhang, "fluid_closeout": v_fluid_closeout, "fluid": v_fluid, "exploded": v_exploded, "machined": v_machined}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--option", default="A")
    ap.add_argument("--out", default=str(ROOT / "docs/e5/img/picogk"))
    ap.add_argument("--stl-dir", default=str(RENDER_DIR))
    ap.add_argument("--views", default=",".join(VIEWS), help="comma list of: " + ",".join(VIEWS))
    ap.add_argument("--size", default="1200x2000", help="canvas of the full-length views (WxH); close-ups use their own fixed size")
    ap.add_argument("--ss", type=int, default=2, help="supersampling factor")
    a = ap.parse_args()
    size = tuple(int(v) for v in a.size.split("x"))
    ctx = Ctx(a.option, a.stl_dir, a.out)
    ctx.out.mkdir(parents=True, exist_ok=True)
    for v in a.views.split(","):
        if v not in VIEWS:
            raise SystemExit(f"unknown view {v}; choose from {list(VIEWS)}")
        VIEWS[v](ctx, size, a.ss)


if __name__ == "__main__":
    main()
