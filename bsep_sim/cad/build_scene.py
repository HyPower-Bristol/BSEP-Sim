"""The build-up film, run inside Blender by hero_scene.py (view `build`): the solid engine is put together from its own pieces, with close-ups that hold.

Every piece is a group of faces of the finished solid, so nothing is swapped for another shape. Only `build-outer`, the bare outer wall, gives way to the wall
with the port holes in it, once the ports stand on them. The coolant streaks show the way through the real channels: their speed and colour are illustrative.
"""
import math

import bpy
import numpy as np
from mathutils import Matrix, Vector

SIDE, UNDER, ENDON, EXIT = (0.72, -0.58, -0.36), (0.30, -0.95, -0.12), (0.40, -0.50, -0.80), (0.66, -0.36, 0.66)
STEPS = dict(inner=4.0, ribs=4.5, flow=5.0, outer=3.0, flange=3.5, body=3.5, ports=4.0, marks=3.5, done=5.0)      # seconds
LABELS = dict(inner="Inner wall", ribs="Cooling channels", flow="Coolant path", outer="Outer wall and manifolds", flange="Injector flange", body="Mounts and ribs", ports="Ports and fittings",
              marks="Engraving", done="Finished engine")
HOT = (1.0, 0.36, 0.08, 1)


def ease(x):
    x = min(max(x, 0.0), 1.0)
    return x * x * (3 - 2 * x)


def run(g):
    """g: the names of hero_scene.py, with the engine, the lights and the camera already made."""
    D, parts, scene, camera, cam, lamps, frame = (g[k] for k in ("D", "parts", "scene", "camera", "cam", "lamps", "frame"))
    aspect, names = g["aspect"], g["names"]
    if "build-inner" not in parts:
        raise SystemExit("The build-up video needs the solid engine, which could not be made for this design.")
    V = {n: D[f"{n}_V"] for n in names}
    top, bottom = float(g["high"][2]), float(g["low"][2])
    size = float(np.hypot(V["body-wall"][:, 0], V["body-wall"][:, 1]).max())      # the largest radius

    def pick(*starts):
        return [n for n in names if n.startswith(starts)]

    steps = dict(STEPS)
    for key, starts in (("marks", ("mark",)), ("flow", () if D["channels"].size else None)):
        if starts is None or (starts and not pick(*starts)):
            steps.pop(key)
    begin, t = {}, 0.0
    for key, long in steps.items():
        begin[key], t = t, t + long
    total = t

    # ---- how a piece that grows does so: `when` is its turn at each point, 0 to 1, and the object's `front` runs over it with a glowing edge
    def grows(name, when):
        o = parts[name]
        o.data.attributes.new("when", "FLOAT", "POINT").data.foreach_set("value", np.clip(when, 0, 1).astype(np.float32))
        m = o.data.materials[0].copy()
        for q in m.node_tree.nodes:      # the part not there yet must not darken the corners of its neighbours
            if q.type == "AMBIENT_OCCLUSION" and name in ("build-inner", "channel-ribs"):
                q.inputs["Distance"].default_value = 0.01
        o.data.materials[0] = m
        tree, out = m.node_tree, m.node_tree.nodes["Material Output"]
        new = tree.nodes.new
        at, front = new("ShaderNodeAttribute"), new("ShaderNodeAttribute")
        at.attribute_name, front.attribute_name, front.attribute_type = "when", "front", "OBJECT"
        behind = new("ShaderNodeMath")
        behind.operation = "SUBTRACT"
        tree.links.new(front.outputs["Fac"], behind.inputs[0])
        tree.links.new(at.outputs["Fac"], behind.inputs[1])
        old = out.inputs[0].links[0].from_socket
        for limit, shader in ((0.012, "ShaderNodeEmission"), (0.0, "ShaderNodeBsdfTransparent")):
            is_on, mix, s = new("ShaderNodeMath"), new("ShaderNodeMixShader"), new(shader)
            is_on.operation, is_on.inputs[1].default_value = "GREATER_THAN", limit
            tree.links.new(behind.outputs[0], is_on.inputs[0])
            tree.links.new(is_on.outputs[0], mix.inputs[0])
            tree.links.new(s.outputs[0], mix.inputs[1])
            tree.links.new(old, mix.inputs[2])
            if limit:
                s.inputs[0].default_value, s.inputs[1].default_value = HOT, 2.2
            old = mix.outputs[0]
        tree.links.new(old, out.inputs[0])
        o["front"] = 0.0

    along = lambda q: (top - q[:, 2]) / (top - bottom)
    round_ = lambda q: (np.arctan2(q[:, 1], q[:, 0]) / (2 * math.pi) + 0.25) % 1.0
    grows("build-inner", along(V["build-inner"]))
    rib = V["channel-ribs"]
    count = len(D["channels"]) or 1
    order = np.repeat(np.arange(count), len(rib) // count) / count      # one rib after the other, each from the head to the exit
    grows("channel-ribs", 0.55 * order + 0.45 * along(rib))
    grows("build-outer", 1 - along(V["build-outer"]))
    for n in pick("ring-ribs", "isogrid"):
        grows(n, round_(V[n]))
    for n in pick("mark"):
        grows(n, along(V[n]) if np.ptp(along(V[n])) > 0.02 else round_(V[n]))

    # ---- pieces that are brought in: the way they come from, and the axis a fitting is screwed along
    flights = {}
    for n in pick("body-flange", "build-flange"):
        flights[n] = ("flange", Vector((0, 0, 0.9 * size)), None, 0.0)
    loose = sorted({n.removesuffix("-faced") for n in pick("body-lugs", "body-fins", "mount")})
    for k, n in enumerate(loose):
        mid = V[n].mean(axis=0) * (1, 1, 0)
        for m in (n, n + "-faced"):
            if m in parts:
                flights[m] = ("body", Vector((mid / max(np.linalg.norm(mid), 1e-6) * 1.5 * size).tolist()), None, 0.5 * k / len(loose))
    for port in ("outlet", "inlet"):
        if f"fit-{port}-washer" not in parts:
            continue
        a, c = (Vector(V[f"fit-{port}-{k}"].mean(axis=0).tolist()) for k in ("washer", "tube"))
        d = (c - a).normalized()
        for n in pick(f"body-ports-{port}", f"thread-{port}"):
            flights[n] = ("ports", d * 1.2 * size, None, 0.0)
        for n in pick(f"fit-{port}"):
            flights[n] = ("ports", d * 1.5 * size, (a, d), 0.35)
    streaks = []
    if "flow" in steps:
        streaks = paths(scene, D["channels"])

    # ---- the camera: (step, where in it, way it looks, target, distance). Wide shots hold the whole engine, a jump between steps is a cut
    def wide(way, far=1.0):
        w = Vector(way).normalized()
        r = w.cross(Vector((0, 0, 1))).normalized()
        u = r.cross(w)
        target, dist = frame(w, *turned(r, u), cam.lens, aspect, 1.10)
        return w, target, dist * far, far

    def close(way, at, reach):
        """`reach`: half the width of the picture in mm at the target."""
        return Vector(way).normalized(), Vector(at), reach * cam.lens / 18.0, None

    ch = D["channels"]
    throat = float(ch[0][np.hypot(ch[0][:, 0], ch[0][:, 1]).argmin(), 2]) if ch.size else 0.6 * bottom
    skin = lambda way, z, r: tuple((-Vector((way[0], way[1], 0)).normalized() * r).to_tuple()[:2]) + (z,)      # the point of the wall that faces the camera
    rt = float(np.hypot(ch[0][:, 0], ch[0][:, 1]).min()) if ch.size else 0.4 * size
    fitting = Vector(V["fit-inlet-body"].mean(axis=0).tolist()) if "fit-inlet-body" in V else Vector((0, 0, bottom))
    art = max((n for n in pick("mark") if np.ptp(along(V[n])) < 0.9), key=lambda n: np.ptp(along(V[n])) * len(V[n]) ** 0.5, default=None)
    shots = {"inner": (wide(SIDE), wide((0.60, -0.72, -0.28))), "ribs": (wide((0.50, -0.80, 0.25)), wide((0.66, -0.66, 0.05))),
             "flow": (close((0.45, -0.88, 0.10), skin((0.45, -0.88), throat, rt), 2.1 * rt), close((0.60, -0.76, 0.20), skin((0.60, -0.76), throat - 0.4 * rt, rt), 2.4 * rt)),
             "outer": (wide((0.66, -0.66, 0.05)), wide((0.72, -0.62, -0.20))),
             "flange": (wide(ENDON, 1.45), close(ENDON, (0, 0, -0.2 * size), 2.3 * size)),
             "body": (wide((0.70, -0.62, -0.30)), wide((0.45, -0.85, -0.25))),
             "ports": (wide((0.45, -0.80, 0.35), 1.15), close((0.55, -0.70, 0.30), fitting, 1.1 * size)),
             "done": (wide(SIDE), wide(EXIT))}
    if art:
        mid = V[art].mean(axis=0)
        face = -Vector((mid[0], mid[1], 0)).normalized()
        shots["marks"] = (wide(face + Vector((0, 0, -0.3))), close(face + Vector((0, 0, -0.15)), mid, 0.36 * (top - bottom)))

    label = caption(scene, camera)

    def draw(k):
        now = (k - 1) / max(g["frames"] - 1, 1) * total * 0.9999
        step = [s for s in steps if begin[s] <= now][-1]
        p = (now - begin[step]) / steps[step]
        place(step, p)
        since = lambda s: (now - begin[s]) / steps[s] if s in begin else 1.0
        show = lambda n, on: setattr(parts[n], "hide_render", not on)

        def front(n, value):
            show(n, value > 0)
            parts[n]["front"] = value * 1.03
            parts[n].update_tag()

        whole = since("ports") >= 1
        front("build-inner", ease(since("inner") / 0.72))
        front("channel-ribs", min(max(since("ribs") / 0.8, 0), 1))
        front("build-outer", 0 if whole else min(max(since("outer") / 0.75, 0), 1))
        for n in pick("body-wall"):
            show(n, whole)
        for n in pick("ring-ribs", "isogrid"):
            front(n, ease((since("body") - 0.35) / 0.5))
        for n in pick("mark"):
            front(n, ease(since("marks") / 0.6))
        for n, (s, off, screw, late) in flights.items():
            u = ease((since(s) - late) / (0.42 if s != "flange" else 0.5))
            show(n, u > 0 and not (whole and n.startswith("build-")))
            m = Matrix.Translation(off * (1 - u))
            if screw:
                a, d = screw
                m = m @ Matrix.Translation(a) @ Matrix.Rotation(-5 * math.pi * (1 - u), 4, d) @ Matrix.Translation(-a)
            parts[n].matrix_world = m
        for o, lag in streaks:
            q = since("flow")
            o.hide_render = not 0 < q < 1
            o["go"], o["on"] = 1.6 * q + lag, min(ease(q / 0.12), ease((1 - q) / 0.10))
            o.update_tag()
        label.data.body = LABELS[step]

    def place(step, p):
        a, c = shots[step]
        to_close = a[3] and not c[3]
        e = ease((p - 0.35) / 0.35) if to_close else ease(p)      # stay wide while the pieces arrive, then move in and hold
        way = (a[0] * (1 - e) + c[0] * e).normalized()
        target, dist = a[1] * (1 - e) + c[1] * e, math.exp(math.log(a[2]) * (1 - e) + math.log(c[2]) * e)
        if a[3] and c[3]:      # the whole engine stays in the picture all the way
            _, target, dist, _ = wide(way, a[3] * (1 - e) + c[3] * e)
        elif to_close and e == 1:
            dist *= 1 - 0.06 * (p - 0.7) / 0.3
        r = way.cross(Vector((0, 0, 1))).normalized()
        right, above = turned(r, r.cross(way))
        camera.matrix_world = Matrix((( *right, 0), (*above, 0), (*(-way), 0), (0, 0, 0, 1))).transposed()
        camera.location = target - way * dist
        near = dist < 0.75 * wide(way)[2]
        cam.dof.use_dof, cam.dof.focus_distance, cam.dof.aperture_fstop = near, dist, 5.6
        label.hide_render = near      # it would be out of focus
        reach = max(0.9 * wide(way)[2], 60.0) * (0.75 if near else 1.0)
        for o, x, y, z, w, h, energy in lamps:
            o.data.size, o.data.size_y, o.data.energy = w * reach, h * reach, energy * reach ** 2
            o.location = target + (right * x + above * y - way * z) * reach
            o.rotation_euler = (target - o.location).to_track_quat("-Z", "Y").to_euler()

    g["film"](1, g["frames"], max(1, round(g["frames"] / total)), draw)


def turned(right, up):
    """The engine lies in the picture with its injector to the left."""
    return -up, right


def paths(scene, channels):
    """The coolant in every channel as a tube with bright dashes that run along it, cold blue at the inlet to orange at the injector."""
    out = []
    for k, line in enumerate(channels):
        curve = bpy.data.curves.new("coolant", "CURVE")
        curve.dimensions, curve.bevel_depth, curve.bevel_resolution = "3D", 0.32, 1
        s = curve.splines.new("POLY")
        s.points.add(len(line) - 1)
        s.points.foreach_set("co", np.c_[line, np.ones(len(line))].ravel())
        o = bpy.data.objects.new("coolant", curve)
        scene.collection.objects.link(o)
        out.append((o, (k * 0.618) % 1.0))
    m = bpy.data.materials.new("coolant")
    m.use_nodes = True
    tree, new = m.node_tree, m.node_tree.nodes.new

    def calc(how, a, b=0.0):
        n = new("ShaderNodeMath")
        n.operation = how
        for i, v in enumerate((a, b)):
            if hasattr(v, "links"):
                tree.links.new(v, n.inputs[i])
            else:
                n.inputs[i].default_value = v
        return n.outputs[0]

    def value(name):
        n = new("ShaderNodeAttribute")
        n.attribute_name, n.attribute_type = name, "OBJECT"
        return n.outputs["Fac"]

    low, high = float(channels[..., 2].min()), float(channels[..., 2].max())
    z = new("ShaderNodeSeparateXYZ")
    tree.links.new(new("ShaderNodeTexCoord").outputs["Object"], z.inputs[0])
    s = calc("DIVIDE", calc("SUBTRACT", z.outputs["Z"], low), high - low)
    dash = calc("GREATER_THAN", calc("FRACT", calc("SUBTRACT", calc("MULTIPLY", s, 5.0), calc("MULTIPLY", value("go"), 5.0))), 0.62)
    ramp = new("ShaderNodeValToRGB")
    e = ramp.color_ramp.elements
    e[0].color, e[1].color = (0.03, 0.22, 1.0, 1), (1.0, 0.25, 0.03, 1)
    e.new(0.5).color = (0.15, 0.75, 0.85, 1)
    tree.links.new(s, ramp.inputs[0])
    light, clear, mix = new("ShaderNodeEmission"), new("ShaderNodeBsdfTransparent"), new("ShaderNodeMixShader")
    tree.links.new(ramp.outputs[0], light.inputs[0])
    light.inputs[1].default_value = 2.6
    tree.links.new(calc("MULTIPLY", dash, value("on")), mix.inputs[0])
    tree.links.new(clear.outputs[0], mix.inputs[1])
    tree.links.new(light.outputs[0], mix.inputs[2])
    tree.links.new(mix.outputs[0], tree.nodes["Material Output"].inputs[0])
    for o, _ in out:
        o.data.materials.append(m)
    return out


def caption(scene, camera):
    """One line of text at the bottom left of the picture, fixed to the camera."""
    text = bpy.data.curves.new("caption", "FONT")
    m = bpy.data.materials.new("caption")
    m.use_nodes = True
    tree = m.node_tree
    light = tree.nodes.new("ShaderNodeEmission")
    light.inputs[0].default_value = (0.82, 0.86, 0.92, 1)
    tree.links.new(light.outputs[0], tree.nodes["Material Output"].inputs[0])
    o = bpy.data.objects.new("caption", text)
    scene.collection.objects.link(o)
    text.materials.append(m)
    o.parent = camera
    far = 2.0      # mm in front of the camera, where nothing else is
    half = far * 18.0 / camera.data.lens
    text.size = 0.075 * half
    o.location = (-0.92 * half, -0.92 * half * scene.render.resolution_y / scene.render.resolution_x, -far)
    o.visible_shadow = o.visible_glossy = o.visible_diffuse = False
    return o
