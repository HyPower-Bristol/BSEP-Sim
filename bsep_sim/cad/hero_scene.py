"""Run inside Blender: renders the body written by hero.py with its two fittings.

    blender -b -P bsep_sim/cad/hero_scene.py -- out_dir picture.png [samples] [full|fitting|lug|turn] [width height] [frames]

The view `turn` writes an MP4 of one turn of the camera and lights round the engine.
"""

import json
import math
import sys
from pathlib import Path

import bpy
from mathutils import Vector

args = sys.argv[sys.argv.index("--") + 1:]
src, picture = Path(args[0]), args[1]
samples = int(args[2]) if len(args) > 2 else 96
view = args[3] if len(args) > 3 else "full"
size = (int(args[4]), int(args[5])) if len(args) > 5 else None
frames = int(args[6]) if len(args) > 6 else 192
G = json.loads((src / "layout.json").read_text())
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
        t.links.new(mix.outputs["Result"], bsdf.inputs["Base Color"])
    if grain:
        height = noise(2.2, 3.0)
        if layers:
            wave = t.nodes.new("ShaderNodeTexWave")
            wave.bands_direction = "Z"
            wave.inputs["Scale"].default_value = layers
            wave.inputs["Distortion"].default_value = 0.6
            t.links.new(pos, wave.inputs["Vector"])
            add = t.nodes.new("ShaderNodeMath")
            add.operation = "MULTIPLY_ADD"
            add.inputs[1].default_value = 0.3
            t.links.new(wave.outputs["Fac"], add.inputs[0])
            t.links.new(height, add.inputs[2])
            height = add.outputs[0]
        bump = t.nodes.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value = grain
        bump.inputs["Distance"].default_value = 0.35
        t.links.new(height, bump.inputs["Height"])
        t.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    return m


copper = metal("printed metal", tuple(G["colour"]), 0.42, grain=0.55, mottle=tuple(G["mottle"]), layers=0.9)
steel = metal("machined steel", (0.60, 0.61, 0.63), 0.24, grain=0.06)
washer = metal("washer", (0.85, 0.42, 0.22), 0.22)

bpy.ops.wm.stl_import(filepath=str(src / "body.stl"))
body = bpy.context.selected_objects[0]
body.data.materials.clear()
body.data.materials.append(copper)
smooth = body.modifiers.new("smooth", "SMOOTH")      # takes the grid steps out of the surface
smooth.factor, smooth.iterations = 0.6, 8
for p in body.data.polygons:
    p.use_smooth = True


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


for sides, radius, y0, y1, z, finish, bore in G["fittings"]:
    solid(sides, radius, y0, y1, 0, z, washer if finish == "washer" else steel, 0.9 if sides == 6 else 0.4, bore)

b = G["boss"]

world = bpy.data.worlds.new("dark")
scene.world = world
world.use_nodes = True
world.node_tree.nodes["Background"].inputs["Color"].default_value = (0.004, 0.0055, 0.009, 1)

L = G["L"]
mid = Vector((0, 0, -L / 2))


def light(pos, energy, size, colour):
    lamp = bpy.data.lights.new("area", "AREA")
    lamp.energy, lamp.size, lamp.color = energy, size, colour
    o = bpy.data.objects.new("area", lamp)
    scene.collection.objects.link(o)
    o.location = mid + Vector(pos)
    o.rotation_euler = (mid - o.location).to_track_quat("-Z", "Y").to_euler()


light((-340, -300, 170), 2.6e6, 130, (1.0, 0.93, 0.86))      # key
light((330, 90, 60), 3.2e6, 80, (0.72, 0.83, 1.0))           # rim, right
light((-260, 250, -40), 1.4e6, 80, (1.0, 0.78, 0.62))        # rim, left
light((140, -420, -120), 0.35e6, 300, (0.85, 0.9, 1.0))      # fill

cam = bpy.data.cameras.new("cam")
camera = bpy.data.objects.new("cam", cam)
scene.collection.objects.link(camera)
scene.camera = camera
if view == "full":
    target, direction, dist, cam.lens = mid, Vector((0.12, -1, 0.10)), 2.62 * L, 85
    scene.render.resolution_x, scene.render.resolution_y = 900, 1300
elif view == "turn":
    target, direction, dist, cam.lens = mid, Vector((0.12, -1, 0.10)), 5.3 * L, 85
    scene.render.resolution_x, scene.render.resolution_y = 1920, 1080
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
scene.cycles.device = "CPU"
for kind in ("METAL", "OPTIX", "CUDA", "HIP", "ONEAPI"):
    try:
        prefs.compute_device_type = kind
    except TypeError:
        continue
    prefs.get_devices()
    if any(d.type == kind for d in prefs.devices):
        for d in prefs.devices:
            d.use = True
        scene.cycles.device = "GPU"
        break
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
