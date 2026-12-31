"""Run inside Blender: renders the engine written by hero.py (engine.npz) with its fittings.

    blender -b -P bsep_sim/cad/hero_scene.py -- out_dir picture.png [samples] [full|beauty|exit|fitting|lug|turn|build] [width height] [frames]

The view `turn` writes an MP4 of one turn of the camera and lights round the engine.
The view `build` writes an MP4 of the engine being put together (build_scene.py).
"""

import math
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector

args = sys.argv[sys.argv.index("--") + 1:]
src, picture = Path(args[0]), args[1]
samples = int(args[2]) if len(args) > 2 else 96
view = args[3] if len(args) > 3 else "full"
size = (int(args[4]), int(args[5])) if len(args) > 5 else None
frames = int(args[6]) if len(args) > 6 else 192
D = np.load(src / "engine.npz")
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
FINE = 230.0      # mm from the eye beyond which the grain and tool marks fade into roughness


class Metal:
    """A material and short ways to wire its nodes: a value or a socket goes in, a socket comes out."""

    def __init__(self, name):
        self.m = bpy.data.materials.new(name)
        self.m.use_nodes = True
        self.tree = self.m.node_tree
        self.shader = self.tree.nodes["Principled BSDF"]
        self.pos = self.tree.nodes.new("ShaderNodeTexCoord").outputs["Object"]      # so the grain moves with a piece that moves
        ray = self.node("LightPath").outputs
        self.eye = ray["Is Camera Ray"]
        self.seen = self.node("Clamp", {0: self.math("DIVIDE", FINE, self.math("ADD", ray["Ray Length"], 1.0))}).outputs[0]

    def wire(self, value, socket):
        if hasattr(value, "links") and hasattr(value, "node"):
            self.tree.links.new(value, socket)
        else:
            socket.default_value = value

    def node(self, kind, inputs=None, **settings):
        n = self.tree.nodes.new("ShaderNode" + kind)
        for k, v in settings.items():
            setattr(n, k, v)
        for k, v in (inputs or {}).items():
            self.wire(v, n.inputs[k])
        return n

    def math(self, how, a, b=0.0, c=0.0):
        return self.node("Math", {0: a, 1: b, 2: c}, operation=how).outputs[0]

    def noise(self, scale, detail=3.0, rough=0.5, at=None, warp=0.0):
        return self.node("TexNoise", {"Scale": scale, "Detail": detail, "Roughness": rough, "Vector": at or self.pos, "Distortion": warp}).outputs[0]

    def ramp(self, f, stops):
        r = self.node("ValToRGB", {"Fac": f})
        e = r.color_ramp.elements
        while len(e) < len(stops):
            e.new(0.5)
        for q, (p, c) in zip(e, stops):
            q.position, q.color = p, (*c, 1)
        return r.outputs["Color"]

    def mix(self, how, f, a, b):
        x = self.node("Mix", data_type="RGBA", blend_type=how)
        for i, v in ((0, f), (6, a), (7, b)):
            self.wire(v, x.inputs[i])
        return x.outputs[2]

    def bump(self, height, normal):
        self.wire(self.node("Bump", {"Strength": 1.0, "Distance": 1.0, "Height": height, "Normal": normal}).outputs[0], self.shader.inputs["Normal"])


def mirrored(k, low, high, strength):
    """Bright cards and dark gaps round the engine, seen in the metal and added to the lights: bare metal is only as good as what it mirrors."""
    way = k.node("SeparateXYZ", {0: k.node("TexCoord").outputs["Reflection"]}).outputs
    wave = k.math("MULTIPLY_ADD", k.math("SINE", k.math("MULTIPLY_ADD", way["X"], 4.6, k.math("MULTIPLY", way["Z"], 3.1))), 0.5, 0.5)
    k.wire(k.ramp(wave, [(0.55, (0.0, 0.0, 0.0)), (0.72, low), (0.95, high)]), k.shader.inputs["Emission Color"])
    k.shader.inputs["Emission Strength"].default_value = strength


def printed(name, colour, rough=0.40, lines=0.35):
    """Metal as it leaves the printer: two sizes of real grain and faint layers, soft edges, dark corners, gentle changes of tone."""
    k = Metal(name)
    tones = ((0.66, 0.55, 0.52), (1.22, 1.32, 1.26)) if colour[0] > 2 * colour[1] else ((0.68, 0.68, 0.70), (1.25, 1.25, 1.24))
    dark, warm = ([min(1.0, f * c) for f, c in zip(by, colour)] for by in tones)
    c = k.ramp(k.noise(0.018, 2, 0.45), [(0.33, dark), (0.52, colour), (0.70, warm)])
    mid = k.noise(0.16, 3, 0.5)
    c = k.mix("MULTIPLY", 0.5, c, k.ramp(mid, [(0.25, (0.86, 0.83, 0.83)), (0.75, (1.08, 1.07, 1.06))]))
    stain = k.noise(0.05, 5, 0.62, warp=0.25)
    red = colour[0] > 2 * colour[1]      # copper tarnishes in patches, nickel hardly
    c = k.mix("MULTIPLY", 0.5 if red else 0.25, c, k.ramp(stain, [(0.34, (0.66, 0.54, 0.50) if red else (0.60, 0.59, 0.58)), (0.52, (1, 1, 1)), (0.68, (1.16, 1.16, 1.17))]))
    grain = k.math("MULTIPLY_ADD", k.noise(5.0, 2, 0.5), 0.45, k.math("MULTIPLY", k.noise(2.0, 3, 0.5), 0.75))
    c = k.mix("MULTIPLY", k.math("MULTIPLY", k.seen, 0.45), c, k.ramp(grain, [(0.42, (0.60, 0.55, 0.55)), (0.70, (1.12, 1.1, 1.09))]))
    soft = k.node("Bevel", {"Radius": 0.35}, samples=4).outputs[0]
    ao = k.node("AmbientOcclusion", {"Distance": 7.0}, samples=4).outputs["AO"]
    c = k.mix("MULTIPLY", 0.85, c, k.ramp(ao, [(0.3, (0.20, 0.13, 0.13)), (0.95, (1, 1, 1))]))
    dot = k.node("VectorMath", {0: soft, 1: k.node("NewGeometry").outputs["Normal"]}, operation="DOT_PRODUCT").outputs["Value"]
    worn = k.node("Clamp", {0: k.math("MULTIPLY", k.math("MULTIPLY", k.math("SUBTRACT", 1.0, dot), 4.0), ao)}).outputs[0]
    c = k.mix("MIX", k.math("MULTIPLY", worn, 0.30), c, (*[min(1.0, 1.35 * x) for x in warm], 1))
    k.wire(c, k.shader.inputs["Base Color"])
    k.shader.inputs["Metallic"].default_value = 0.92
    k.wire(k.math("ADD", k.math("ADD", k.math("MULTIPLY_ADD", mid, 0.10, rough), k.math("MULTIPLY", k.math("SUBTRACT", 0.5, stain), 0.28 if red else 0.15)), k.math("MULTIPLY", k.math("SUBTRACT", 1.0, k.seen), 0.05)), k.shader.inputs["Roughness"])
    z = k.node("SeparateXYZ", {0: k.pos}).outputs["Z"]
    layers = k.noise(1.0, 2, 0.5, at=k.node("CombineXYZ", {"Z": k.math("MULTIPLY", z, 3.0)}).outputs[0])
    k.bump(k.math("MULTIPLY", k.math("ADD", grain, k.math("MULTIPLY", layers, lines)), k.math("MULTIPLY", k.seen, 0.07)), soft)      # mm
    # reflections see a plain metal of the same tone: the picture is the same and renders several times faster
    plain = k.node("BsdfPrincipled", {"Base Color": (*colour, 1), "Metallic": 0.92, "Roughness": rough + 0.05})
    both = k.node("MixShader", {0: k.eye, 1: plain.outputs[0], 2: k.shader.outputs[0]})
    k.wire(both.outputs[0], k.tree.nodes["Material Output"].inputs[0])
    return k.m


def turned(name, colour, rough, groove=0.022):
    """Cut by a tool: fine grooves along the attribute `turn`, `groove` mm deep, so that highlights stretch across them."""
    k = Metal(name)
    for socket, v in (("Metallic", 1.0), ("Base Color", (*colour, 1)), ("Anisotropic", 0.75)):
        k.shader.inputs[socket].default_value = v
    k.wire(k.node("Attribute", attribute_name="turn").outputs["Vector"], k.shader.inputs["Tangent"])
    radius = k.node("Attribute", attribute_name="radius").outputs["Fac"]
    grooves = k.noise(1.0, 3, 0.75, at=k.node("CombineXYZ", {"X": k.math("MULTIPLY", radius, 3.2)}).outputs[0])
    k.bump(k.math("MULTIPLY", grooves, k.math("MULTIPLY", k.seen, groove)), k.node("Bevel", {"Radius": 0.2}, samples=4).outputs[0])
    k.wire(k.math("MULTIPLY_ADD", grooves, 0.16, rough - 0.08), k.shader.inputs["Roughness"])
    if groove < 0.01:
        mirrored(k, (0.20, 0.22, 0.25), (0.55, 0.59, 0.65), 0.40)
    return k.m


COLOUR = [float(c) for c in D["colour"]]
if COLOUR[0] > 2 * COLOUR[1]:      # the view transform pulls bright copper towards pink
    COLOUR = [1.10 * COLOUR[0], 0.98 * COLOUR[1], 0.62 * COLOUR[2]]
RED = COLOUR[0] > 2 * COLOUR[1]      # copper, or a grey nickel alloy, which is smoother and shows its layers
METALS = dict(printed=printed("printed metal", COLOUR, 0.27) if RED else printed("printed metal", [1.08 * c for c in COLOUR], 0.27, 1.1), faced=turned("machined metal", [min(0.92, f * c) for f, c in zip((1.80, 2.70, 2.85), COLOUR)] if RED else [min(0.9, 1.6 * c) for c in COLOUR], 0.30),
              steel=turned("machined steel", (0.42, 0.43, 0.46), 0.17, 0.004), tube=turned("tube", (0.40, 0.41, 0.44), 0.18, 0.004), washer=turned("washer", (0.87, 0.52, 0.30), 0.24))
METALS["cut"] = METALS["printed"]


def draw(name):
    """One mesh of the file as an object, with the normals of the true surface."""
    V, N, F = (D[f"{name}_{c}"] for c in "VNF")
    mesh = bpy.data.meshes.new(name)
    mesh.vertices.add(len(V))
    mesh.vertices.foreach_set("co", V.ravel())
    mesh.loops.add(3 * len(F))
    mesh.loops.foreach_set("vertex_index", F.ravel())
    mesh.polygons.add(len(F))
    mesh.polygons.foreach_set("loop_start", np.arange(0, 3 * len(F), 3, dtype=np.int32))
    mesh.update(calc_edges=True)
    mesh.polygons.foreach_set("use_smooth", np.ones(len(F), bool))
    mesh.normals_split_custom_set_from_vertices(N)
    if f"{name}_turn" in D:
        mesh.attributes.new("turn", "FLOAT_VECTOR", "POINT").data.foreach_set("vector", D[f"{name}_turn"].ravel())
        mesh.attributes.new("radius", "FLOAT", "POINT").data.foreach_set("value", D[f"{name}_radius"])
    o = bpy.data.objects.new(name, mesh)
    scene.collection.objects.link(o)
    mesh.materials.append(METALS[str(D[f"{name}_kind"])])
    return o


names = [str(n) for n in D["names"] if view == "build" or not str(n).startswith("build-")]
if view == "build":      # the body is in pieces here, so nothing can be cut from it
    names = [n for n in names if str(D[f"{n}_kind"]) != "cut"]
parts = {n: draw(n) for n in names}
cutters = [parts[n] for n in names if str(D[f"{n}_kind"]) == "cut"]
if cutters:      # cut engraving: taken out of the printed body, which has to be one closed mesh for that
    bpy.ops.object.select_all(action="DESELECT")
    pieces = [o for n, o in parts.items() if n == "body" or n.startswith("body-")]
    for o in pieces:
        o.select_set(True)
    bpy.context.view_layer.objects.active = body = pieces[0]
    if len(pieces) > 1:
        bpy.ops.object.join()
    weld = body.modifiers.new("weld", "WELD")
    weld.merge_threshold = 1e-3
    for tool in cutters:
        tool.hide_render = tool.hide_viewport = True
        cut = body.modifiers.new("engraving", "BOOLEAN")
        cut.operation, cut.object = "DIFFERENCE", tool
        solvers = [s.identifier for s in cut.bl_rna.properties["solver"].enum_items]
        cut.solver = "MANIFOLD" if "MANIFOLD" in solvers else "EXACT"

# a soft pool of dark blue behind the engine, black towards the corners. Reflections see a soft sky instead
world = scene.world = bpy.data.worlds.new("dark")
world.use_nodes = True
nodes, link = world.node_tree.nodes, world.node_tree.links.new


def shades(value, low, high, ease="LINEAR"):
    r = nodes.new("ShaderNodeValToRGB")
    r.color_ramp.interpolation = ease
    for q, (p, c) in zip(r.color_ramp.elements, (low, high)):
        q.position, q.color = p, (*c, 1)
    link(value, r.inputs[0])
    return r.outputs[0]


where = nodes.new("ShaderNodeTexCoord").outputs
away = nodes.new("ShaderNodeVectorMath")
away.operation, away.inputs[1].default_value = "DISTANCE", (0.5, 0.55, 0.0)
link(where["Window"], away.inputs[0])
up = nodes.new("ShaderNodeSeparateXYZ")
link(where["Generated"], up.inputs[0])
pick = nodes.new("ShaderNodeMix")
pick.data_type = "RGBA"
link(nodes.new("ShaderNodeLightPath").outputs["Is Camera Ray"], pick.inputs[0])
link(shades(up.outputs["Z"], (0.3, (0.004, 0.005, 0.007)), (1.0, (0.075, 0.084, 0.10))), pick.inputs[6])
link(shades(away.outputs["Value"], (0.05, (0.0075, 0.0125, 0.022)), (0.75, (0.0008, 0.0011, 0.0018)), "EASE"), pick.inputs[7])
link(pick.outputs[2], nodes["Background"].inputs["Color"])

points = np.concatenate([D[f"{n}_V"] for n in names])
low, high = points.min(axis=0), points.max(axis=0)
mid = Vector([0.0, 0.0, float(low[2] + high[2]) / 2])


def frame(direction, right, above, lens, aspect, margin=1.07):
    """(target, distance) that keeps every part of the engine and its fittings in the picture."""
    r, v, w = (points @ np.array(q) for q in (right, above, direction))
    a, b = (r.min() + r.max()) / 2, (v.min() + v.max()) / 2
    wide, tall = (18.0 / lens * k for k in ((1.0, 1.0 / aspect) if aspect > 1 else (aspect, 1.0)))      # half the 36 mm sensor on the long side
    need = margin * np.maximum(np.abs(v - b) / tall, np.abs(r - a) / wide) - w
    return right * float(a) + above * float(b), float(need.max())


# view: way the camera looks, roll in degrees, picture size. Close-ups: what they look at, how far away, aperture
POSES = dict(full=((-0.42, 0.95, -0.30), 0, (900, 1300)), beauty=((0.72, -0.58, -0.36), -90, (1600, 900)), exit=((0.66, -0.36, 0.66), -90, (1600, 900)), turn=((0.10, 0.95, -0.24), 0, (1920, 1080)), build=((0.72, -0.58, -0.36), -90, (1920, 1080)),
             fitting=((-0.60, 0.75, -0.42), 0, (1100, 800)), lug=((-0.45, 0.85, -0.30), 0, (1100, 800)))
way, roll, shape = POSES[view]
scene.render.resolution_x, scene.render.resolution_y = size or shape
aspect = scene.render.resolution_x / scene.render.resolution_y
way = Vector(way).normalized()
right = way.cross(Vector((0, 0, 1))).normalized()
above = right.cross(way)
q = math.radians(roll)
right, above = right * math.cos(q) + above * math.sin(q), above * math.cos(q) - right * math.sin(q)
cam = bpy.data.cameras.new("cam")
camera = bpy.data.objects.new("cam", cam)
scene.collection.objects.link(camera)
scene.camera = camera
cam.lens, cam.clip_start, cam.clip_end = 85, 0.5, 1e5
if view in ("fitting", "lug"):
    near = [n for n in names if n.startswith("fit-outlet" if view == "fitting" else "body-lugs")] or [n for n in names if n.startswith(("fit-", "steel"))] or names
    P = np.concatenate([D[f"{n}_V"] for n in near])
    P = P[P[:, 1] <= np.median(P[:, 1])] if view == "lug" else P
    target, dist = Vector(P.mean(axis=0).tolist()), 6.5 * float(np.linalg.norm(np.ptp(P, axis=0))) / 2
    cam.dof.use_dof, cam.dof.focus_distance, cam.dof.aperture_fstop = True, dist, 4.0
else:
    target, dist = frame(way, right, above, cam.lens, aspect, 1.2 if view == "turn" else 1.07)
    if view == "turn":
        target = Vector((0, 0, target.z))      # the camera goes round the axis
camera.location = target - way * dist
camera.rotation_euler = (target - camera.location).to_track_quat("-Z", "Y").to_euler()
camera.rotation_euler.rotate_axis("Z", q)
reach = max(0.9 * dist, 60.0)

# (right, up, towards the camera, strength, width and height, colour), in units of `reach`
lamps = []
for x, y, z, energy, (w, h), colour in ((-0.9, 1.0, 0.5, 14, (0.9, 0.5), (1.0, 0.95, 0.9)), (1.2, 0.5, -0.6, 16, (0.25, 1.4), (0.75, 0.86, 1.0)), (-1.3, -0.2, -0.5, 8, (0.25, 1.2), (1.0, 0.8, 0.72)),
                                        (0.2, -1.0, 0.6, 6, (1.6, 0.5), (0.85, 0.9, 1.0)), (0.5, 0.25, 1.1, 1.8, (1.5, 0.30), (0.95, 0.97, 1.0))):
    lamp = bpy.data.lights.new("area", "AREA")
    lamp.shape, lamp.size, lamp.size_y, lamp.energy, lamp.color = "RECTANGLE", w * reach, h * reach, energy * reach ** 2, colour
    o = bpy.data.objects.new("area", lamp)
    scene.collection.objects.link(o)
    lamps.append((o, x, y, z, w, h, energy))
    o.location = target + (right * x + above * y - way * z) * reach
    o.rotation_euler = (target - o.location).to_track_quat("-Z", "Y").to_euler()

scene.render.engine = "CYCLES"
prefs = bpy.context.preferences.addons["cycles"].preferences
device = "CPU"
for kind in ("METAL", "OPTIX", "CUDA", "HIP", "ONEAPI"):      # the first graphics card Blender knows, else the processor
    try:
        prefs.compute_device_type = kind
    except TypeError:
        continue
    prefs.get_devices()
    if any(d.type == kind for d in prefs.devices):
        for d in prefs.devices:
            d.use = True
        device = "GPU"
        break
scene.cycles.device = device
scene.cycles.samples, scene.cycles.max_bounces = samples, 6
try:
    scene.cycles.denoiser = "OPENIMAGEDENOISE"
    scene.cycles.use_denoising = True
except TypeError:      # a build without the denoiser: more grain, same picture
    scene.cycles.use_denoising = False
scene.view_settings.view_transform = "AgX" if "AgX" in [i.identifier for i in scene.view_settings.bl_rna.properties["view_transform"].enum_items] else "Filmic"
try:
    scene.view_settings.look = "AgX - Medium High Contrast"
except TypeError:
    scene.view_settings.look = "Medium High Contrast"
scene.render.filepath = picture


def film(first, last, rate, draw_frame, words=()):
    """Renders the frames, calling draw_frame(number) before each, and joins them into one MP4 file. Every finished frame is kept on disk next to it,
    so a render that was stopped goes on where it was when it is started again. `words`: (first frame, last frame, title, line under it, whether metal can lie behind it), put on in the joining."""
    folder = Path(picture).with_suffix("")
    folder = folder.with_name(folder.name + "_frames")
    folder.mkdir(parents=True, exist_ok=True)
    scene.render.use_persistent_data = True
    image = scene.render.image_settings
    if hasattr(image, "media_type"):      # Blender 5
        image.media_type = "IMAGE"
    image.file_format = "PNG"
    for k in range(first, last + 1):
        done = folder / f"{k:05d}.png"
        if not done.is_file():
            draw_frame(k)
            part = folder / "part.png"
            scene.render.filepath = str(part)
            bpy.ops.render.render(write_still=True)
            part.replace(done)      # only whole frames get a number
        print(f"append frame {k}", flush=True)
    reel = bpy.data.scenes.new("reel")
    reel.render.resolution_x, reel.render.resolution_y, reel.render.fps = scene.render.resolution_x, scene.render.resolution_y, rate
    reel.view_settings.view_transform = "Standard"      # the frames have their look already
    reel.frame_start, reel.frame_end = first, last
    tracks = reel.sequence_editor_create()
    strip = (tracks.strips if hasattr(tracks, "strips") else tracks.sequences).new_image("frames", str(folder / f"{first:05d}.png"), 1, first)
    for k in range(first + 1, last + 1):
        strip.elements.append(f"{k:05d}.png")
    fonts = Path(bpy.utils.system_resource("DATAFILES", path="fonts") or ".")
    kinds = [next((bpy.data.fonts.load(str(f)) for f in fonts.glob(name)), None) for name in ("Inter*", "DejaVuSansMono*")]
    add = (tracks.strips if hasattr(tracks, "strips") else tracks.sequences).new_effect
    x, y = (np.clip((full - np.linspace(0, 1, n)) / (full - level), 0, 1) for n, level, full in ((320, 0.28, 0.56), (180, 0.12, 0.34)))
    dark = np.zeros((180, 320, 4), np.float32)      # a soft shadow in the corner, for the shots that are all metal
    dark[..., 3] = 0.80 * np.outer(y * y * (3 - 2 * y), x * x * (3 - 2 * x))
    shadow = bpy.data.images.new("shadow", 320, 180, alpha=True)
    shadow.pixels.foreach_set(dark.ravel())
    shadow.filepath_raw, shadow.file_format = str(folder / "shadow.png"), "PNG"
    shadow.save()
    for a, b, title, line, metal in words:
        if metal:
            t = (tracks.strips if hasattr(tracks, "strips") else tracks.sequences).new_image(f"{title} shadow", shadow.filepath_raw, 2, a, fit_method="STRETCH")
            t.frame_final_duration, t.blend_type = b + 1 - a, "ALPHA_OVER"
        for row, (text, font, big, shade) in enumerate(((title, kinds[0], 0.034, 0.95), (line, kinds[0], 0.027, 0.90))):
            if not text:
                continue
            span = dict(frame_end=b + 1) if bpy.app.version < (5, 0) else dict(length=b + 1 - a)
            t = add(f"{title} {row}", "TEXT", 3 + row, a, **span)
            t.text, t.font_size, t.color, t.location = text, big * reel.render.resolution_y, (shade, shade, shade, 1), (0.04, 0.115 - 0.048 * row)
            t.use_shadow, t.shadow_color = True, (0, 0, 0, 0.8)      # readable on bright metal too
            if hasattr(t, "anchor_x"):
                t.anchor_x, t.anchor_y, t.alignment_x = "LEFT", "TOP", "LEFT"
            else:
                t.align_x, t.align_y = "LEFT", "TOP"
            if font:
                t.font = font
    image = reel.render.image_settings
    if hasattr(image, "media_type"):
        image.media_type = "VIDEO"
    image.file_format = "FFMPEG"
    reel.render.ffmpeg.format, reel.render.ffmpeg.codec = "MPEG4", "H264"
    reel.render.ffmpeg.constant_rate_factor = "HIGH"
    reel.render.filepath = picture
    bpy.ops.render.render(animation=True, scene="reel")


if view == "turn":
    # the camera and the lights go round, so the grain stays on the engine
    pivot = bpy.data.objects.new("pivot", None)
    scene.collection.objects.link(pivot)
    pivot.location = mid
    bpy.context.view_layer.update()
    for o in list(scene.collection.objects):
        if o.type in ("LIGHT", "CAMERA"):
            o.parent = pivot
            o.matrix_parent_inverse = pivot.matrix_world.inverted()

    def turn(k):
        pivot.rotation_euler = (0, 0, 2 * math.pi * (k - 1) / frames)

    film(1, frames, 24, turn)
elif view == "build":
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import build_scene
    build_scene.run(globals())
else:
    bpy.ops.render.render(write_still=True)
