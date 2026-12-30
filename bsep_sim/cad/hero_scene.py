"""Run inside Blender: renders the body written by hero.py with its two fittings.

    blender -b -P bsep_sim/cad/hero_scene.py -- out_dir picture.png [samples] [full|fitting|lug|turn] [width height] [frames]

The view `turn` writes an MP4 of one turn of the camera and lights round the engine.
"""

import json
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
G = json.loads((src / "layout.json").read_text(encoding="utf-8"))
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene


def metal(name, colour, rough, grain=0.0, mottle=None, layers=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    t = m.node_tree
    bsdf = t.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = (*colour, 1)
    bsdf.inputs["Metallic"].default_value = 1.0
    bsdf.inputs["Roughness"].default_value = rough
    pos = t.nodes.new("ShaderNodeNewGeometry").outputs["Position"]

    def noise(scale, detail):
        n = t.nodes.new("ShaderNodeTexNoise")
        n.inputs["Scale"].default_value = scale
        n.inputs["Detail"].default_value = detail
        t.links.new(pos, n.inputs["Vector"])
        return n.outputs["Fac"]

    if mottle:      # blotches of a darker tone, and dark crevices where blends meet
        ramp = t.nodes.new("ShaderNodeValToRGB")
        ramp.color_ramp.elements[0].position, ramp.color_ramp.elements[0].color = 0.34, (*mottle, 1)
        ramp.color_ramp.elements[1].position, ramp.color_ramp.elements[1].color = 0.68, (*colour, 1)
        t.links.new(noise(0.05, 8.0), ramp.inputs["Fac"])
        ao = t.nodes.new("ShaderNodeAmbientOcclusion")
        ao.inputs["Distance"].default_value = 9.0
        mix = t.nodes.new("ShaderNodeMix")
        mix.data_type, mix.blend_type = "RGBA", "MULTIPLY"
        mix.inputs["Factor"].default_value = 0.75
        t.links.new(ramp.outputs["Color"], mix.inputs["A"])
        t.links.new(ao.outputs["Color"], mix.inputs["B"])
        rim = t.nodes.new("ShaderNodeAttribute")      # -1 in a joint, 0 on a flat, 1 on a sharp edge (see edges())
        rim.attribute_name = "edge"
        tone = t.nodes.new("ShaderNodeValToRGB")
        stops = tone.color_ramp.elements
        stops[0].position, stops[0].color = 0.25, (0.45, 0.40, 0.42, 1)
        stops[1].position, stops[1].color = 0.85, (2.0, 1.9, 1.7, 1)
        stops.new(0.5).color = (1.0, 1.0, 1.0, 1)
        half = t.nodes.new("ShaderNodeMapRange")
        half.inputs["From Min"].default_value, half.inputs["From Max"].default_value = -1.0, 1.0
        t.links.new(rim.outputs["Fac"], half.inputs["Value"])
        t.links.new(half.outputs["Result"], tone.inputs["Fac"])
        edged = t.nodes.new("ShaderNodeMix")
        edged.data_type, edged.blend_type = "RGBA", "MULTIPLY"
        edged.inputs["Factor"].default_value = 1.0
        t.links.new(mix.outputs["Result"], edged.inputs["A"])
        t.links.new(tone.outputs["Color"], edged.inputs["B"])
        t.links.new(edged.outputs["Result"], bsdf.inputs["Base Color"])
    if grain:
        height = noise(2.2, 3.0)
        if layers:
            wave = t.nodes.new("ShaderNodeTexWave")
            wave.bands_direction = "Z"
            wave.inputs["Scale"].default_value = layers
            wave.inputs["Distortion"].default_value = 3.0       # uneven layers, as a real print
            wave.inputs["Detail"].default_value = 3.0
            wave.inputs["Detail Scale"].default_value = 0.3
            t.links.new(pos, wave.inputs["Vector"])
            add = t.nodes.new("ShaderNodeMath")
            add.operation = "MULTIPLY_ADD"
            add.inputs[1].default_value = 0.18
            t.links.new(wave.outputs["Fac"], add.inputs[0])
            t.links.new(height, add.inputs[2])
            height = add.outputs[0]
        bump = t.nodes.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value = grain
        bump.inputs["Distance"].default_value = 0.35
        t.links.new(height, bump.inputs["Height"])
        t.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    return m


copper = metal("printed metal", tuple(G["colour"]), 0.47, grain=0.5, mottle=tuple(G["mottle"]), layers=0.9)
faced = metal("machined metal", tuple(min(1.6 * c, 0.9) for c in G["colour"]), 0.34, grain=0.03)
steel = metal("machined steel", (0.60, 0.61, 0.63), 0.24, grain=0.06)
washer = metal("washer", (0.85, 0.42, 0.22), 0.22)

bpy.ops.wm.stl_import(filepath=str(src / "body.stl"))
body = bpy.context.selected_objects[0]
body.data.materials.clear()
body.data.materials.append(copper)
smooth = body.modifiers.new("smooth", "SMOOTH")      # takes the grid steps out of the surface
smooth.factor, smooth.iterations = 0.55, 7
for p in body.data.polygons:
    p.use_smooth = True

# engraving: raised marks are united with the body and cut ones taken out of it, after the smoothing so that their edges stay sharp
for name, operation in (("engraving_raised.stl", "UNION"), ("engraving_cut.stl", "DIFFERENCE")):
    if not (src / name).exists():
        continue
    bpy.ops.wm.stl_import(filepath=str(src / name))
    tool = bpy.context.selected_objects[0]
    tool.data.materials.clear()
    tool.data.materials.append(copper)
    tool.hide_render = True
    boolean = body.modifiers.new(name, "BOOLEAN")
    boolean.operation, boolean.object = operation, tool
    solvers = [s.identifier for s in boolean.bl_rna.properties["solver"].enum_items]
    boolean.solver = "MANIFOLD" if "MANIFOLD" in solvers else "EXACT"


def machined(mesh):
    """Gives the flat faces that a shop would machine the bright material: flange faces and spot faces."""
    n = len(mesh.polygons)
    c, nr = np.empty(3 * n), np.empty(3 * n)
    mesh.polygons.foreach_get("center", c)
    mesh.polygons.foreach_get("normal", nr)
    x, y, z = c.reshape(-1, 3).T
    _, _, nz = nr.reshape(-1, 3).T
    flange = (-z < G["tf"] + 0.3) & (np.abs(nz) > 0.985) & (np.hypot(x, y) > G["Rc"] + 2.0)
    eye = np.zeros(n, bool)
    for centre, axis, radius in G["eyes"]:      # the machined faces of the mount
        rel = np.c_[x, y, z] - centre
        along = rel @ axis
        eye |= (np.abs(along) < 12.0) & (np.linalg.norm(rel - np.outer(along, axis), axis=1) < radius) & (np.abs(nr.reshape(-1, 3) @ axis) > 0.985)
    mesh.materials.append(faced)
    mesh.polygons.foreach_set("material_index", flange.astype(np.int32))




def edges(mesh, passes=30, full=0.22):
    """How far each point stands out of (or sits below) its neighbourhood, as the attribute "edge"."""
    n = len(mesh.vertices)
    p, nr, e = np.empty(3 * n), np.empty(3 * n), np.empty(2 * len(mesh.edges), dtype=np.int32)
    mesh.vertices.foreach_get("co", p)
    mesh.vertices.foreach_get("normal", nr)
    mesh.edges.foreach_get("vertices", e)
    p, nr, (i, j) = p.reshape(-1, 3), nr.reshape(-1, 3), e.reshape(-1, 2).T
    count = np.bincount(i, minlength=n) + np.bincount(j, minlength=n)
    q = p
    for _ in range(passes):
        q = np.stack([np.bincount(i, q[j, k], n) + np.bincount(j, q[i, k], n) for k in range(3)], axis=1) / np.maximum(count, 1)[:, None]
    value = np.clip(np.einsum("ij,ij->i", p - q, nr) / full, -1.0, 1.0)
    mesh.attributes.new("edge", "FLOAT", "POINT").data.foreach_set("value", value.astype(np.float32))


machined(body.data)
if (src / "steel.stl").exists():
    bpy.ops.wm.stl_import(filepath=str(src / "steel.stl"))
    part = bpy.context.selected_objects[0]
    part.data.materials.clear()
    part.data.materials.append(metal("bead blasted steel", (0.52, 0.53, 0.55), 0.46, grain=0.15))
    for p in part.data.polygons:
        p.use_smooth = True
    if hasattr(part.data, "set_sharp_from_angle"):
        part.data.set_sharp_from_angle(angle=math.radians(35))
    else:      # Blender 4.0
        part.data.use_auto_smooth, part.data.auto_smooth_angle = True, math.radians(35)
edges(body.data)


def solid(sides, radius, y0, y1, x, z, mat, bevel=0.6, bore=0.0):
    """A prism along -y from y0 to y1 (distances out from the axis)."""
    bpy.ops.mesh.primitive_cylinder_add(vertices=sides, radius=radius, depth=y1 - y0, location=(x, -(y0 + y1) / 2, z), rotation=(math.pi / 2, 0, 0))
    o = bpy.context.object
    o.data.materials.append(mat)
    if bore:
        bpy.ops.mesh.primitive_cylinder_add(vertices=64, radius=bore, depth=(y1 - y0) + 4, location=o.location, rotation=o.rotation_euler)
        cutter = bpy.context.object
        cutter.hide_render = True
        cut = o.modifiers.new("bore", "BOOLEAN")
        cut.operation, cut.object = "DIFFERENCE", cutter
    b = o.modifiers.new("chamfer", "BEVEL")
    b.width, b.segments, b.limit_method, b.angle_limit = min(bevel, (y1 - y0) / 3), 3, "ANGLE", math.radians(35)
    for p in o.data.polygons:
        p.use_smooth = True
    if hasattr(o.data, "set_sharp_from_angle"):
        o.data.set_sharp_from_angle(angle=math.radians(35))
    else:      # Blender 4.0
        o.data.use_auto_smooth, o.data.auto_smooth_angle = True, math.radians(35)
    return o


for sides, radius, y0, y1, z, finish, bore in G["fittings"]:
    solid(sides, radius, y0, y1, 0, z, washer if finish == "washer" else steel, 0.9 if sides == 6 else 0.4, bore)

b = G["boss"]

world = bpy.data.worlds.new("dark")
scene.world = world
world.use_nodes = True
wt = world.node_tree
back = wt.nodes["Background"]
# a soft pool of dark blue behind the engine, black towards the corners
window = wt.nodes.new("ShaderNodeTexCoord").outputs["Window"]
away = wt.nodes.new("ShaderNodeVectorMath")
away.operation = "DISTANCE"
away.inputs[1].default_value = (0.5, 0.58, 0.0)
wt.links.new(window, away.inputs[0])
ramp = wt.nodes.new("ShaderNodeValToRGB")
ramp.color_ramp.interpolation = "EASE"
ramp.color_ramp.elements[0].position, ramp.color_ramp.elements[0].color = 0.05, (0.0095, 0.015, 0.026, 1)
ramp.color_ramp.elements[1].position, ramp.color_ramp.elements[1].color = 0.75, (0.0009, 0.0012, 0.002, 1)
wt.links.new(away.outputs["Value"], ramp.inputs["Fac"])
# the camera sees that backdrop. Reflections see it too, plus a soft ceiling, so that a flat face turned upwards has something to mirror
up = wt.nodes.new("ShaderNodeSeparateXYZ")
wt.links.new(wt.nodes.new("ShaderNodeTexCoord").outputs["Generated"], up.inputs[0])
ceiling = wt.nodes.new("ShaderNodeValToRGB")
ceiling.color_ramp.elements[0].position, ceiling.color_ramp.elements[0].color = 0.35, (0.0, 0.0, 0.0, 1)
ceiling.color_ramp.elements[1].position, ceiling.color_ramp.elements[1].color = 1.0, (0.22, 0.24, 0.28, 1)
wt.links.new(up.outputs["Z"], ceiling.inputs["Fac"])
seen = wt.nodes.new("ShaderNodeLightPath").outputs["Is Camera Ray"]
hide = wt.nodes.new("ShaderNodeMix")
hide.data_type = "RGBA"
wt.links.new(seen, hide.inputs["Factor"])
wt.links.new(ceiling.outputs["Color"], hide.inputs["A"])
total = wt.nodes.new("ShaderNodeMix")
total.data_type, total.blend_type = "RGBA", "ADD"
total.inputs["Factor"].default_value = 1.0
wt.links.new(ramp.outputs["Color"], total.inputs["A"])
hide.inputs["B"].default_value = (0.0, 0.0, 0.0, 1)
wt.links.new(hide.outputs["Result"], total.inputs["B"])
wt.links.new(total.outputs["Result"], back.inputs["Color"])

L = G["L"]
mid = Vector((0, 0, -L / 2))


def light(pos, energy, size, colour):
    lamp = bpy.data.lights.new("area", "AREA")
    lamp.energy, lamp.size, lamp.color = energy, size, colour
    o = bpy.data.objects.new("area", lamp)
    scene.collection.objects.link(o)
    o.location = mid + Vector(pos)
    o.rotation_euler = (mid - o.location).to_track_quat("-Z", "Y").to_euler()


light((-300, -340, 190), 3.0e6, 220, (1.0, 0.92, 0.90))     # key
light((330, 110, 60), 2.0e6, 110, (0.70, 0.80, 1.0))         # rim, right
light((-290, 230, -30), 0.9e6, 110, (0.95, 0.74, 0.70))      # rim, left
light((180, -420, -100), 0.7e6, 340, (0.78, 0.84, 1.0))     # fill
light((-60, -330, -330), 0.6e6, 90, (1.0, 0.86, 0.80))       # low, catches the faced underside of the flange
light((40, -120, 420), 0.9e6, 260, (0.90, 0.93, 1.0))        # overhead, or the back of a thrust plate renders black

def frame(direction, lens, aspect, margin=1.07):
    """(target, distance) that keeps every part of the engine and its fittings in a tall picture."""
    bpy.context.view_layer.update()
    pts = np.array([o.matrix_world @ Vector(c) for o in scene.objects if o.type == "MESH" and not o.hide_render for c in o.bound_box])
    side = np.array(direction.cross(Vector((0, 0, 1))).normalized())
    up = np.cross(side, np.array(direction))
    up = up if up[2] > 0 else -up
    r, v, w = pts @ side, pts @ up, pts @ np.array(direction)
    centre = (r.min() + r.max()) / 2 * side + (v.min() + v.max()) / 2 * up
    tv = 18.0 / lens      # half the 36 mm sensor on the long side
    need = w + margin * np.maximum(np.abs(v - (v.min() + v.max()) / 2) / tv, np.abs(r - (r.min() + r.max()) / 2) / (tv * aspect))
    return Vector(centre), float(need.max())


cam = bpy.data.cameras.new("cam")
camera = bpy.data.objects.new("cam", cam)
scene.collection.objects.link(camera)
scene.camera = camera
if view == "full":
    direction, cam.lens = Vector((0.10, -1, -0.16)), 85
    scene.render.resolution_x, scene.render.resolution_y = 900, 1300
    target, dist = frame(direction.normalized(), cam.lens, 900 / 1300)
elif view == "turn":
    direction, cam.lens = Vector((0.10, -1, -0.16)), 85
    scene.render.resolution_x, scene.render.resolution_y = 1920, 1080
    target, dist = frame(direction.normalized(), cam.lens, 1920 / 1080, margin=1.2)
    target = Vector((0, 0, target.z))      # the camera goes round the axis
else:
    if view == "fitting":
        target, direction, dist = Vector((0, -b["head_out"], -G["head"]["u"])), Vector((0.75, -1, 0.55)), 190.0
    else:
        target, direction, dist = Vector((G["Rc"], 0, -(G["ut"] - 2.6 * G["Rc"]))), Vector((0.55, -1, 0.3)), 300.0
    cam.lens = 85
    cam.dof.use_dof, cam.dof.focus_distance, cam.dof.aperture_fstop = True, dist, 0.12
    scene.render.resolution_x, scene.render.resolution_y = 1100, 800
if size:
    scene.render.resolution_x, scene.render.resolution_y = size
camera.location = target + direction.normalized() * dist
camera.rotation_euler = (target - camera.location).to_track_quat("-Z", "Y").to_euler()
cam.clip_end = 5000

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
scene.cycles.samples = samples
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
    scene.frame_start, scene.frame_end, scene.render.fps = 1, frames, 24

    def turn(s, *_):
        pivot.rotation_euler = (0, 0, 2 * math.pi * (s.frame_current - 1) / frames)

    bpy.app.handlers.frame_change_pre.append(turn)
    image = scene.render.image_settings
    if hasattr(image, "media_type"):      # Blender 5
        image.media_type = "VIDEO"
    image.file_format = "FFMPEG"
    scene.render.ffmpeg.format, scene.render.ffmpeg.codec = "MPEG4", "H264"
    scene.render.ffmpeg.constant_rate_factor = "HIGH"
    bpy.ops.render.render(animation=True)
else:
    bpy.ops.render.render(write_still=True)
