"""The build-up video, run inside Blender by hero_scene.py (view `build`): the solid engine is put together from its own pieces, with close-ups that hold.

Every piece is a group of faces of the finished solid. Two stand-ins are swapped for the same surface: `build-blank`, the wall before its channels are cut, and
`build-outer`, the outer wall before anything stands on it. The engine is built in a blue-grey metal and turns to its own metal once it is complete. The coolant
streaks show the way through the real channels: their speed and colour are illustrative. The numbers in the labels come from the design.
"""
import json
import math

import bpy
import numpy as np
from mathutils import Matrix, Vector

SIDE, ENDON, EXIT = (0.72, -0.58, -0.36), (0.40, -0.50, -0.80), (0.66, -0.36, 0.66)
STEPS = dict(contour=2.0, inner=2.5, cut=4.5, ends=3.0, flow=4.0, outer=3.0, flange=2.5, body=3.0, ports=2.5, metal=3.0, face=3.0, thread=5.5, plate=3.0, rim=3.0, done=5.5)      # seconds
LABELS = dict(contour="Gas contour", inner="Inner wall", cut="Cooling channels", ends="Channel ends", flow="Coolant path", outer="Outer wall and manifolds", flange="Injector flange", body="Mounts and ribs",
              ports="Ports", metal="Finished metal", face="Injector face", thread="Inlet port and fitting", rim="Exit face", done="Finished engine")      # the engraving fills its picture and reads by itself
GLOW = (1.0, 0.36, 0.08, 1)
BUILD = (0.33, 0.42, 0.52, 1)      # the metal of the build


def ease(x):
    x = min(max(x, 0.0), 1.0)
    return x * x * (3 - 2 * x)


class Nodes:
    """Short ways to add nodes to a material."""

    def __init__(self, material):
        self.tree, self.new = material.node_tree, material.node_tree.nodes.new
        self.out = self.tree.nodes["Material Output"]

    def wire(self, value, socket):
        if hasattr(value, "links") and hasattr(value, "node"):
            self.tree.links.new(value, socket)
        else:
            socket.default_value = value

    def math(self, how, a, b=0.0):
        n = self.new("ShaderNodeMath")
        n.operation = how
        self.wire(a, n.inputs[0])
        self.wire(b, n.inputs[1])
        return n.outputs[0]

    def value(self, name, where="OBJECT"):
        """An attribute of the object, or of its points."""
        n = self.new("ShaderNodeAttribute")
        n.attribute_name, n.attribute_type = name, where
        return n.outputs["Fac"]

    def light(self, colour, strength):
        n = self.new("ShaderNodeEmission")
        self.wire(colour, n.inputs[0])
        self.wire(strength, n.inputs[1])
        return n.outputs[0]

    def mix(self, f, a, b):
        n = self.new("ShaderNodeMixShader")
        for k, v in enumerate((f, a, b)):
            self.tree.links.new(v, n.inputs[k])
        return n.outputs[0]

    def surface(self):
        return self.out.inputs[0].links[0].from_socket

    def finish(self, shader):
        self.tree.links.new(shader, self.out.inputs[0])


def run(g):
    """g: the names of hero_scene.py, with the engine, the lights and the camera already made."""
    D, parts, scene, camera, cam, lamps, frame, names = (g[k] for k in ("D", "parts", "scene", "camera", "cam", "lamps", "frame", "names"))
    if "build-inner" not in parts:
        raise SystemExit("The build-up video needs the solid engine, which could not be made for this design.")
    V = {n: D[f"{n}_V"] for n in names}
    top, bottom = float(g["high"][2]), float(g["low"][2])
    size = float(np.hypot(V["body-wall"][:, 0], V["body-wall"][:, 1]).max())      # the largest radius
    channels = D["channels"]
    pick = lambda *starts: [n for n in names if n.startswith(starts)]
    along = lambda q: (top - q[:, 2]) / (top - bottom)
    angle = lambda q: (np.arctan2(q[:, 1], q[:, 0]) / (2 * math.pi) + 0.25) % 1.0

    def spread(q, value):
        """0 to 1 over the piece."""
        return (value - value.min()) / max(float(np.ptp(value)), 1e-6)

    # ---- the two metals: `tone` runs along the engine and turns the build metal into the engine's own
    for name in ("printed", "faced"):
        k = Nodes(g["METALS"][name])
        plain = k.new("ShaderNodeBsdfPrincipled")
        plain.inputs["Base Color"].default_value, plain.inputs["Metallic"].default_value, plain.inputs["Roughness"].default_value = BUILD, 0.85, 0.34 if name == "printed" else 0.26
        z = k.new("ShaderNodeSeparateXYZ")
        k.wire(k.new("ShaderNodeTexCoord").outputs["Object"], z.inputs[0])
        ahead = k.math("SUBTRACT", k.math("MULTIPLY", k.value("tone"), 1.1), k.math("DIVIDE", k.math("SUBTRACT", top, z.outputs["Z"]), top - bottom))
        old = k.surface()
        ramp = k.math("MINIMUM", k.math("MAXIMUM", k.math("DIVIDE", ahead, 0.06), 0.0), 1.0)
        k.finish(k.mix(ramp, plain.outputs[0], old))
    toned = [n for n in names if str(D[f"{n}_kind"]) in ("printed", "faced")]
    for n in toned:
        parts[n]["tone"] = 0.0

    # ---- pieces that grow: `when` is the turn of each point, 0 to 1, and the object's `front` runs over it with a glowing edge
    growing = {}

    def grows(name, when, step, start, end, edge=0.010):
        o = parts[name]
        o.data.attributes.new("when", "FLOAT", "POINT").data.foreach_set("value", np.clip(when, 0, 1).astype(np.float32))
        o.data.materials[0] = o.data.materials[0].copy()
        m = o.data.materials[0]
        for q in m.node_tree.nodes:      # what is not there yet must not darken the corners of its neighbours
            if q.type == "AMBIENT_OCCLUSION" and name.startswith("build-"):
                q.inputs["Distance"].default_value = 0.01
        k = Nodes(m)
        behind = k.math("SUBTRACT", k.value("front"), k.value("when", "GEOMETRY"))
        shader = k.mix(k.math("GREATER_THAN", behind, edge), k.light(GLOW, 2.2), k.surface())
        k.finish(k.mix(k.math("GREATER_THAN", behind, 0.0), k.new("ShaderNodeBsdfTransparent").outputs[0], shader))
        o["front"] = 0.0
        growing[name] = (step, start, end)

    far = lambda q: np.hypot(q[:, 0], q[:, 1])
    grows("build-inner", angle(V["build-inner"]), "inner", 0.0, 0.8, 0.006)
    grows("build-blank", 1 - along(V["build-blank"]), "cut", 0.06, 0.85, 0.008)      # taken away from the head to the exit
    grows("build-outer", 1 - along(V["build-outer"]), "outer", 0.0, 0.8, 0.008)
    disc = max(float(far(V[n]).max()) for n in pick("body-flange", "build-flange"))
    hole = float(far(V["build-flange"]).min())
    for n in pick("body-flange", "build-flange"):      # from the bore outwards
        grows(n, (far(V[n]) - hole) / (disc - hole), "flange", 0.0, 0.75, 0.02)
    loose = sorted({n.removesuffix("-faced") for n in pick("body-lugs", "body-fins", "mount")})
    for k, n in enumerate(loose):      # out of the wall, one after the other
        low, high = far(V[n]).min(), far(V[n]).max()
        for m in (n, n + "-faced"):
            if m in parts:
                grows(m, (far(V[m]) - low) / max(high - low, 1e-6), "body", 0.45 * k / len(loose), 0.45 * k / len(loose) + 0.4, 0.03)
    for n in pick("ring-ribs", "isogrid"):
        grows(n, angle(V[n]), "body", 0.35, 0.9)
    axes = {}
    for port in ("outlet", "inlet"):
        if f"fit-{port}-washer" not in parts:
            continue
        a, c = (Vector(V[f"fit-{port}-{k}"].mean(axis=0).tolist()) for k in ("washer", "tube"))
        axes[port] = a, (c - a).normalized()
        boss = pick(f"body-ports-{port}", f"thread-{port}")
        up = {n: V[n] @ np.array(axes[port][1]) for n in boss}
        low, high = min(v.min() for v in up.values()), max(v.max() for v in up.values())
        for n in boss:
            grows(n, (up[n] - low) / (high - low), "ports", 0.0, 0.7, 0.02)
    for n in pick("mark"):
        grows(n, spread(V[n], along(V[n])) if np.ptp(along(V[n])) > 0.02 else angle(V[n]), "metal", 0.35, 0.95, 0.0)

    # ---- fittings are screwed in along their axis, the washer first
    screwed = {n: (axes[p][0], axes[p][1], 0.22 if n.endswith("-washer") else 0.42) for p in axes for n in pick(f"fit-{p}")}
    line = contour(scene, D["contour"], Vector(SIDE))
    streaks = paths(scene, channels) if channels.size else []
    steps = {k: v for k, v in STEPS.items() if (k != "flow" or streaks) and (k != "thread" or "inlet" in axes)}

    # ---- the camera: the first and the last view of each step. Every step is one shot
    def wide(way, more=1.0):
        w = Vector(way).normalized()
        r = w.cross(Vector((0, 0, 1))).normalized()
        target, dist = frame(w, *turned(r, r.cross(w)), cam.lens, g["aspect"], 1.30)
        dist *= more
        return w, target - turned(r, r.cross(w))[1] * 0.07 * dist * 36 / cam.lens / g["aspect"], dist, more      # higher than the middle, clear of the label

    def close(way, at, half):
        """`half`: half the width of the picture in mm at the target."""
        return Vector(way).normalized(), Vector(at), half * cam.lens / 18.0, None

    def skin(way, z, r):
        """The point of the wall that faces the camera."""
        side = -Vector((way[0], way[1], 0)).normalized() * r
        return side.x, side.y, z

    first = channels[0]
    narrow = far(first).argmin()
    rt, throat, rc = float(far(first)[narrow]), float(first[narrow, 2]), float(far(first)[-1])
    rim = Vector((-0.25, 0.97, 0.0)).normalized()
    shots = dict(contour=(wide(SIDE), wide(SIDE)), inner=(wide(SIDE), wide((0.66, -0.66, -0.28))), cut=(wide((0.66, -0.66, -0.28)), wide((0.66, -0.66, 0.10))),
                 ends=(close((0.45, -0.62, -0.62), skin((0.45, -0.62), -2.0, rc), 0.62 * rc), close((0.62, -0.50, -0.55), skin((0.62, -0.50), -4.0, rc), 0.52 * rc)),
                 flow=(close((0.45, -0.88, 0.10), skin((0.45, -0.88), throat, rt), 2.1 * rt), close((0.60, -0.76, 0.20), skin((0.60, -0.76), throat - 0.4 * rt, rt), 2.4 * rt)),
                 outer=(wide((0.66, -0.66, 0.05)), wide((0.72, -0.62, -0.20))), flange=(wide((0.72, -0.62, -0.20)), wide((0.56, -0.58, -0.60))),
                 body=(wide((0.70, -0.62, -0.30)), wide((0.55, -0.78, -0.10))), ports=(wide((0.55, -0.78, -0.10)), wide((0.42, -0.84, -0.24))),      # from the head side: edge on, the flat exit face looks like a cut
                 metal=(wide(SIDE), wide((0.64, -0.68, -0.22))),
                 face=(close((0.45, -0.35, -0.82), rim * 0.0 + Vector(skin((0.45, -0.35), 0.0, 0.72 * disc)) + Vector((0, 0, 8.0)), 0.62 * size), close((0.20, -0.55, -0.82), Vector(skin((0.20, -0.55), 0.0, 0.72 * disc)) + Vector((0, 0, 8.0)), 0.55 * size)),
                 done=(wide((-0.60, -0.62, -0.34)), wide(EXIT)))      # past the outlet, then round to the exit
    if "inlet" in axes:      # look into the thread, then along the fitting as it lands
        seat, d = axes["inlet"]
        side = d.cross(Vector((0, 0, 1))).normalized()
        shots["thread"] = (close(-d * 0.75 - side * 0.55, seat, 0.42 * size), close(-d * 0.30 - side * 0.90, seat + d * 0.15 * size, 0.62 * size))
    spin = lambda q: np.unwrap(np.sort(np.arctan2(q[:, 1], q[:, 0])))
    wall, end = [], []
    for n in pick("mark"):
        q = V[n]
        fine = len(q) / max(float(np.ptp(q[:, 2])), 1.0)
        if q[:, 2].max() < bottom + 2.0:
            end.append((len(q), n))
        elif np.ptp(along(q)) < 0.5 and np.ptp(spin(q)) < 2.2 and along(q).min() > 0.2 and along(q).max() < 0.75 and np.ptp(far(q)) < 0.4 * size:
            wall.append((fine, n))
    if wall:
        q = V[max(wall)[1]]
        mid = Vector(((q.max(axis=0) + q.min(axis=0)) / 2).tolist())
        out, half = Vector((mid.x, mid.y, 0)).normalized(), 0.60 * float(np.ptp(q[:, 2]))
        mid = out * float(far(q).max()) + Vector((0, 0, mid.z))
        slide = Vector((0, 0, 0.12 * half))
        shots["plate"] = (close(-out + Vector((0.10, 0.05, 0.30)), mid + slide, half), close(-out + Vector((-0.10, -0.05, 0.20)), mid - slide, 0.88 * half))
    if end:
        q = V[max(end)[1]]
        a, r = np.arctan2(q[:, 1], q[:, 0]), float(far(q).mean())
        a = float(np.arctan2(np.sin(a).mean(), np.cos(a).mean()))
        point = lambda b: Vector((r * math.cos(b), r * math.sin(b), bottom))
        look = lambda b: Vector((-0.45 * math.cos(b), -0.45 * math.sin(b), 1.0))
        shots["rim"] = (close(look(a - 0.25), point(a - 0.25), 0.48 * size), close(look(a + 0.25), point(a + 0.25), 0.45 * size))
    steps = {k: v for k, v in steps.items() if k in shots}
    begin, total = {}, 0.0
    for k, v in steps.items():
        begin[k], total = total, total + v

    def draw(k):
        now = (k - 1) / max(g["frames"] - 1, 1) * total * 0.9999
        step = [s for s in steps if begin[s] <= now][-1]
        place(step, (now - begin[step]) / steps[step])
        since = lambda s: (now - begin[s]) / steps[s]

        def show(n, on):
            parts[n].hide_render = not on

        whole = since("metal") >= 0
        for n, (s, start, end) in growing.items():
            f = min(max((since(s) - start) / (end - start), 0.0), 1.0)
            f = 1 - f if n == "build-blank" else f
            parts[n]["front"] = f * 1.04
            show(n, f > 0 and not (whole and n.startswith("build-")))
        show("build-blank", since("inner") > 0.75 and parts["build-blank"]["front"] > 0)
        show("channel-ribs", since("cut") >= 0 and not whole)
        for n in pick("body-wall"):
            show(n, whole)
        for n in toned:
            parts[n]["tone"] = ease(since("metal") / 0.6)
            parts[n].update_tag()
        for n, (a, d, start) in screwed.items():
            u = ease((since("thread") - start) / 0.30) if "thread" in steps else 1.0
            show(n, u > 0)
            parts[n].matrix_world = Matrix.Translation(d * 1.3 * size * (1 - u)) @ Matrix.Translation(a) @ Matrix.Rotation(-5 * math.pi * (1 - u), 4, d) @ Matrix.Translation(-a)
        drawn, gone = ease(since("contour") / 0.75), since("inner") >= 0.9
        line.hide_render = gone
        line["go"] = drawn
        line.update_tag()
        for o, lag in streaks:
            q = since("flow")
            o.hide_render = not 0 < q < 1
            o["go"], o["on"] = 1.6 * q + lag, min(ease(q / 0.12), ease((1 - q) / 0.10))
            o.update_tag()

    def place(step, p):
        a, c = shots[step]
        e = ease(p)
        way = (a[0] * (1 - e) + c[0] * e).normalized()
        target, dist = a[1] * (1 - e) + c[1] * e, math.exp(math.log(a[2]) * (1 - e) + math.log(c[2]) * e)
        near = a[3] is None
        if not near:      # the whole engine stays in the picture all the way
            _, target, dist, _ = wide(way, a[3] * (1 - e) + c[3] * e)
        r = way.cross(Vector((0, 0, 1))).normalized()
        right, above = turned(r, r.cross(way))
        camera.matrix_world = Matrix(((*right, 0), (*above, 0), (*(-way), 0), (0, 0, 0, 1))).transposed()
        camera.location = target - way * dist
        cam.dof.use_dof, cam.dof.focus_distance, cam.dof.aperture_fstop = near, dist, 8.0
        reach = max(0.9 * wide(way)[2], 60.0) * (0.75 if near else 1.0)
        for o, x, y, z, w, h, energy in lamps:
            o.data.size, o.data.size_y, o.data.energy = w * reach, h * reach, energy * reach ** 2
            o.location = target + (right * x + above * y - way * z) * reach
            o.rotation_euler = (target - o.location).to_track_quat("-Z", "Y").to_euler()

    lines = json.loads(str(D["facts"]))
    count, rate = g["frames"], max(1, round(g["frames"] / total))
    at = lambda s: 1 + math.ceil(begin[s] / total * count)
    order = list(steps)
    words = [(at(s), (at(order[k + 1]) - 1) if k + 1 < len(order) else count, LABELS[s], lines.get(s, ""), shots[s][0][3] is None) for k, s in enumerate(order) if s in LABELS]
    g["film"](1, count, rate, draw, words)


def turned(right, up):
    """The engine lies in the picture with its injector to the left."""
    return -up, right


def contour(scene, table, way):
    """The gas contour as a bright line on both sides of the axis, across the first view. `go` draws it from the injector to the exit."""
    side = Vector((0, 0, 1)).cross(way).normalized()
    curve = bpy.data.curves.new("contour", "CURVE")
    curve.dimensions, curve.bevel_depth = "3D", 0.45
    for sign in (1, -1):
        s = curve.splines.new("POLY")
        s.points.add(len(table) - 1)
        s.points.foreach_set("co", np.array([[sign * r * side.x, sign * r * side.y, -u, 1] for u, r in table], np.float32).ravel())
    m = bpy.data.materials.new("contour")
    m.use_nodes = True
    k = Nodes(m)
    z = k.new("ShaderNodeSeparateXYZ")
    k.wire(k.new("ShaderNodeTexCoord").outputs["Object"], z.inputs[0])
    on = k.math("GREATER_THAN", k.math("MULTIPLY", k.value("go"), 1.001 * float(table[-1, 0])), k.math("MULTIPLY", z.outputs["Z"], -1.0))
    k.finish(k.mix(on, k.new("ShaderNodeBsdfTransparent").outputs[0], k.light((1.0, 0.55, 0.22, 1), 3.0)))
    o = bpy.data.objects.new("contour", curve)
    scene.collection.objects.link(o)
    curve.materials.append(m)
    return o


def paths(scene, channels):
    """The coolant in every channel as a tube with bright dashes that run along it, cold blue at the inlet to orange at the injector."""
    out = []
    m = bpy.data.materials.new("coolant")
    m.use_nodes = True
    k = Nodes(m)
    low, high = float(channels[..., 2].min()), float(channels[..., 2].max())
    z = k.new("ShaderNodeSeparateXYZ")
    k.wire(k.new("ShaderNodeTexCoord").outputs["Object"], z.inputs[0])
    s = k.math("DIVIDE", k.math("SUBTRACT", z.outputs["Z"], low), high - low)
    dash = k.math("GREATER_THAN", k.math("FRACT", k.math("SUBTRACT", k.math("MULTIPLY", s, 5.0), k.math("MULTIPLY", k.value("go"), 5.0))), 0.62)
    ramp = k.new("ShaderNodeValToRGB")
    e = ramp.color_ramp.elements
    e[0].color, e[1].color = (0.03, 0.22, 1.0, 1), (1.0, 0.25, 0.03, 1)
    e.new(0.5).color = (0.15, 0.75, 0.85, 1)
    k.wire(s, ramp.inputs[0])
    k.finish(k.mix(k.math("MULTIPLY", dash, k.value("on")), k.new("ShaderNodeBsdfTransparent").outputs[0], k.light(ramp.outputs[0], 2.6)))
    for n, line in enumerate(channels):
        curve = bpy.data.curves.new("coolant", "CURVE")
        curve.dimensions, curve.bevel_depth, curve.bevel_resolution = "3D", 0.32, 1
        spline = curve.splines.new("POLY")
        spline.points.add(len(line) - 1)
        spline.points.foreach_set("co", np.c_[line, np.ones(len(line))].astype(np.float32).ravel())
        o = bpy.data.objects.new("coolant", curve)
        scene.collection.objects.link(o)
        curve.materials.append(m)
        out.append((o, (n * 0.618) % 1.0))
    return out
