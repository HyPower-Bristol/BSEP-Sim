"""Extract stroked vector paths from a pdftocairo SVG as page-coordinate polylines (used to digitise vector figures exactly)."""
import re
import xml.etree.ElementTree as ET

NS = "{http://www.w3.org/2000/svg}"


def _mat(s):
    if not s:
        return (1, 0, 0, 1, 0, 0)
    v = [float(x) for x in re.findall(r"[-+0-9.eE]+", s)]
    return tuple(v)


def _compose(p, c):
    a, b, cc, d, e, f = p
    A, B, C, D, E, F = c
    return (a * A + cc * B, b * A + d * B, a * C + cc * D, b * C + d * D, a * E + cc * F + e, b * E + d * F + f)


def paths(svg):
    root = ET.parse(svg).getroot()
    out = []

    def walk(e, m):
        for c in e:
            if c.tag == NS + "defs":
                continue
            mm = _compose(m, _mat(c.attrib.get("transform"))) if "transform" in c.attrib else m
            if c.tag == NS + "path":
                d = c.attrib.get("d", "")
                toks = re.findall(r"([MLCZ])|(-?[0-9.]+(?:e-?[0-9]+)?)", d)
                pts, cmd, nums = [], None, []
                for t, n in toks:
                    if t:
                        cmd = t
                    else:
                        nums.append(float(n))
                    if cmd in "ML" and len(nums) == 2:
                        pts.append((nums[0], nums[1])); nums = []
                    elif cmd == "C" and len(nums) == 6:
                        pts.append((nums[4], nums[5])); nums = []
                a, b, cc, dd, e_, f = mm
                P = [(a * x + cc * y + e_, b * x + dd * y + f) for x, y in pts]
                out.append(dict(pts=P, stroke=c.attrib.get("stroke"), fill=c.attrib.get("fill"),
                                lw=float(c.attrib.get("stroke-width", 0)) * (abs(a) if a else 1), closed="Z" in d,
                                cmds=len(pts)))
            else:
                walk(c, mm)
    walk(root, (1, 0, 0, 1, 0, 0))
    return out
