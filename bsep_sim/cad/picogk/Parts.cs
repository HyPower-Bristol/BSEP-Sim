using System.Numerics;
using PicoGK;
using static Bsep.Sdf;

namespace Bsep;

/// <summary>Union of simple primitives listed in the params JSON: cyl (flat ends), cone (r0 to r1), clip (half-space n.(p - c) >= 0 kept).</summary>
public sealed class Prims
{
    readonly List<(string kind, Vector3 a, Vector3 b, float r0, float r1, Vector3 cn, Vector3 cp, bool clip, Vector3 cn2, Vector3 cp2, bool clip2, float chamfer)> L = new();
    public Prims(Model M, params string[] keys) { if (M.Has(keys)) Add(M.Get(keys)); }
    public Prims(System.Text.Json.JsonElement part, string key) { if (part.TryGetProperty(key, out var a)) Add(a); }
    void Add(System.Text.Json.JsonElement list)
    {
        foreach (var e in list.EnumerateArray())
        {
            Vector3 v(string k) { var q = e.GetProperty(k); return new Vector3(q[0].GetSingle(), q[1].GetSingle(), q[2].GetSingle()); }
            string kind = e.GetProperty("kind").GetString()!;
            float r0 = e.GetProperty("r").GetSingle(), r1 = e.TryGetProperty("r1", out var q1) ? q1.GetSingle() : r0;
            bool clip = e.TryGetProperty("clip_n", out _);
            bool clip2 = e.TryGetProperty("clip2_n", out _);
            L.Add((kind, v("a"), v("b"), r0, r1, clip ? v("clip_n") : default, clip ? v("clip_p") : default, clip, clip2 ? v("clip2_n") : default, clip2 ? v("clip2_p") : default, clip2, e.TryGetProperty("chamfer", out var q2) ? q2.GetSingle() : 0f));
        }
    }
    public float Eval(in Vector3 p)
    {
        float d = 1e3f;
        foreach (var q in L)
        {
            Vector3 ax = q.b - q.a; float len = ax.Length(); ax /= len;
            float s = q.kind == "ball" ? (p - q.a).Length() - q.r0 : ConeCyl(p, q.a, ax, len, q.r0, q.r1);
            if (q.clip) s = MathF.Max(s, -Vector3.Dot(p - q.cp, q.cn));
            if (q.chamfer > 0)      // the rim of the clipped end, over the axis only: under it the slope would not print, so there the edge is just broken
            {
                float c = q.chamfer * Math.Clamp(p.Z - (q.a + ax * Vector3.Dot(p - q.a, ax)).Z, 0f, 1f);
                c = MathF.Max(c, MathF.Min(q.chamfer, 0.2f));
                s = MathF.Max(s, (Vector3.Cross(p - q.a, ax).Length() - q.r0 - Vector3.Dot(p - q.cp, q.cn) + c) * 0.7071f);
            }
            if (q.clip2) s = MathF.Max(s, -Vector3.Dot(p - q.cp2, q.cn2));
            d = MathF.Min(d, s);
        }
        return d;
    }
}

/// <summary>A part made of primitives only (params.parts.extra[i]): solids and voids. `wall_gap` keeps the solids that far outside the jacket's outer wall;
/// `wall_gap_top` is the height above which that side of the solids stands upright instead of following the jacket; a prism's `side` is a list of (z, least radius) points; `void_outside_wall` keeps the voids out of the jacket; `tear` are horizontal bores (a, b, r) with a pointed roof at tear_deg from horizontal.</summary>
public sealed class ExtraPart : IPart
{
    readonly Prims solids, voids; readonly Wall W; readonly float shift, gap; readonly bool clipV;
    readonly List<(Vector3 a, Vector3 dir, float len, float r, float deg)> tear = new();
    // extruded polygon in its own frame, with two optional trims: keep only what stands above a cone round the engine axis, and keep outside a radius above a height
    readonly List<(Vector3 o, Vector3 ex, Vector3 ey, Vector3 ez, Vector2[] poly, float w0, float w1, Vector3 cone, Vector2 above, Vector2[]? side)> prisms = new();
    // passage between two section planes: lower and upper edge linear along u, width linear between two stations, cross section a stadium (a circle where width = height)
    readonly List<(Vector3 o, Vector3 eu, Vector3 en, Vector3 et, Vector2 lo, Vector2 hi, float u0, float w0, float u1, float w1, float a, float b)> lofts = new();
    readonly float vgap, gapTop;
    public string Name { get; }
    public BBox3 Bounds { get; }
    public ExtraPart(Model M, Wall wall, System.Text.Json.JsonElement e, float shift)
    {
        W = wall; this.shift = shift;
        Name = e.GetProperty("name").GetString()!;
        solids = new Prims(e, "solids"); voids = new Prims(e, "voids");
        gap = e.TryGetProperty("wall_gap", out var g) ? g.GetSingle() : -1e3f;
        gapTop = e.TryGetProperty("wall_gap_top", out var gt) ? gt.GetSingle() : 1e9f;
        clipV = e.TryGetProperty("void_outside_wall", out var c) && c.GetBoolean();
        vgap = e.TryGetProperty("void_gap", out var vg) ? vg.GetSingle() : 0f;
        static float[] F(System.Text.Json.JsonElement q) => q.EnumerateArray().Select(v => v.GetSingle()).ToArray();
        static Vector3 V3(System.Text.Json.JsonElement q) { var v = F(q); return new Vector3(v[0], v[1], v[2]); }
        if (e.TryGetProperty("prisms", out var pl))
            foreach (var q in pl.EnumerateArray())
                prisms.Add((V3(q.GetProperty("o")), V3(q.GetProperty("ex")), V3(q.GetProperty("ey")), V3(q.GetProperty("ez")),
                    q.GetProperty("poly").EnumerateArray().Select(v => { var a = F(v); return new Vector2(a[0], a[1]); }).ToArray(), q.GetProperty("w0").GetSingle(), q.GetProperty("w1").GetSingle(),
                    q.TryGetProperty("cone", out var cn) ? V3(cn) : new Vector3(0, -1e4f, 0), q.TryGetProperty("above", out var ab) ? new Vector2(F(ab)[0], F(ab)[1]) : new Vector2(1e4f, 0),
                    q.TryGetProperty("side", out var sd) ? sd.EnumerateArray().Select(v => { var a = F(v); return new Vector2(a[0], a[1]); }).ToArray() : null));
        if (e.TryGetProperty("lofts", out var ll))
            foreach (var q in ll.EnumerateArray())
            {
                var lo = F(q.GetProperty("lo")); var hi = F(q.GetProperty("hi")); var w = F(q.GetProperty("width")); var u = F(q.GetProperty("u"));
                lofts.Add((V3(q.GetProperty("o")), V3(q.GetProperty("eu")), V3(q.GetProperty("en")), V3(q.GetProperty("et")), new Vector2(lo[0], lo[1]), new Vector2(hi[0], hi[1]), w[0], w[1], w[2], w[3], u[0], u[1]));
            }
        var bb = e.GetProperty("bbox").EnumerateArray().Select(v => v.GetSingle()).ToArray();
        Bounds = new BBox3(new Vector3(bb[0], bb[1], bb[2]), new Vector3(bb[3], bb[4], bb[5]));
        if (e.TryGetProperty("tear", out var tl))
            foreach (var t in tl.EnumerateArray())
            {
                Vector3 v(string k) { var q = t.GetProperty(k); return new Vector3(q[0].GetSingle(), q[1].GetSingle(), q[2].GetSingle()); }
                var d = v("b") - v("a");
                tear.Add((v("a"), Vector3.Normalize(d), d.Length(), t.GetProperty("r").GetSingle(), t.GetProperty("deg").GetSingle()));
            }
    }
    public float Solid(in Vector3 p)
    {
        float d = solids.Eval(p);
        float rr = MathF.Sqrt(p.X * p.X + p.Y * p.Y);
        foreach (var q in prisms)
        {
            var w = p - q.o;
            float ww = Vector3.Dot(w, q.ez), c = MathF.Max(q.w0 - ww, ww - q.w1);
            if (c < 2f) c = MathF.Max(c, Sdf.Polygon(q.poly, new Vector2(Vector3.Dot(w, q.ex), Vector3.Dot(w, q.ey))));
            c = MathF.Max(c, (q.cone.Y + q.cone.Z * (rr - q.cone.X) - p.Z) / MathF.Sqrt(1f + q.cone.Z * q.cone.Z));      // cone = (r0, z0, slope)
            c = MathF.Max(c, MathF.Min(q.above.Y - rr, p.Z - q.above.X));                                                  // above = (z, least radius)
            if (q.side is { } h && p.Z >= h[0].X) c = MathF.Max(c, Piecewise(h, p.Z) - rr);                     // side = points (z, least radius): a least radius that varies with height
            d = MathF.Min(d, c);
        }
        if (gap > -100f && d < 1f) d = MathF.Max(d, W.Ro(MathF.Min(p.Z - shift, gapTop)) + gap - MathF.Sqrt(p.X * p.X + p.Y * p.Y));
        return d;
    }
    static float Piecewise(Vector2[] h, float z)
    {
        for (int i = 1; i < h.Length; i++)
            if (z <= h[i].X) return h[i].X > h[i - 1].X ? h[i - 1].Y + (h[i].Y - h[i - 1].Y) * (z - h[i - 1].X) / (h[i].X - h[i - 1].X) : h[i].Y;
        return h[^1].Y;
    }
    public float Void(in Vector3 p)
    {
        float v = voids.Eval(p);
        foreach (var (a, dir, len, r, deg) in tear)
        {
            var w = p - a;
            float s = Vector3.Dot(w, dir);
            var side = Vector3.Normalize(Vector3.Cross(Vector3.UnitZ, dir));
            float x = Vector3.Dot(w, side), y = w.Z - s * dir.Z, al = deg * Deg;
            float c = MathF.Min(MathF.Sqrt(x * x + y * y) - r, Tri(x, y, new(r * MathF.Sin(al), r * MathF.Cos(al)), new(-r * MathF.Sin(al), r * MathF.Cos(al)), new(0f, r / MathF.Cos(al))));
            v = MathF.Min(v, MathF.Max(c, MathF.Max(-s, s - len)));
        }
        foreach (var q in lofts)
        {
            var w = p - q.o;
            float u = Vector3.Dot(w, q.eu), c = MathF.Max(q.a - u, u - q.b);
            if (c > 2f) { v = MathF.Min(v, c); continue; }
            float n = Vector3.Dot(w, q.en), y = MathF.Abs(Vector3.Dot(w, q.et));
            float lo = q.lo.X + q.lo.Y * u, hi = q.hi.X + q.hi.Y * u, k = Math.Clamp((u - q.u0) / (q.u1 - q.u0), 0f, 1f), wd = q.w0 + k * (q.w1 - q.w0);
            float hh = 0.5f * MathF.Max(hi - lo, 0.01f), hw = 0.5f * wd, m = n - 0.5f * (lo + hi);
            float s2 = hw >= hh ? MathF.Sqrt(MathF.Pow(MathF.Max(y - (hw - hh), 0f), 2) + m * m) - hh : MathF.Sqrt(MathF.Pow(MathF.Max(MathF.Abs(m) - (hh - hw), 0f), 2) + y * y) - hw;
            v = MathF.Min(v, MathF.Max(c, s2));
        }
        if (clipV && v < 1f) v = MathF.Max(v, W.Ro(p.Z - shift) + vgap - MathF.Sqrt(p.X * p.X + p.Y * p.Y));
        return v;
    }
}

/// <summary>Jacket segment of the wall between x_c = a and b: solid between the hot wall and the closeout envelope, channels and the gas bore as voids.</summary>
public sealed class Jacket : IPart
{
    readonly Wall W; readonly float a, b, shift, ca, cb, ovLo, ovHi; readonly bool channels, slots;
    public string Name { get; }
    public BBox3 Bounds { get; }
    public readonly float FinishLo, FinishHi, Skin;
    public Jacket(string name, Model M, Wall wall, float a, float b, float shift, float chLo, float chHi, bool channels = true, float ovLo = 0f, float ovHi = 0f, bool slots = false)
    {
        this.slots = slots;
        this.ovLo = ovLo; this.ovHi = ovHi;
        Name = name; W = wall; this.a = a; this.b = b; this.shift = shift; ca = chLo; cb = chHi; this.channels = channels;
        float rmax = 0f;
        for (float z = a; z <= b; z += 1f) rmax = MathF.Max(rmax, W.Ro(z));
        rmax += 2f;
        Bounds = new BBox3(new Vector3(-rmax, -rmax, a + shift - 0.5f), new Vector3(rmax, rmax, b + shift + (W.Pass is not null && b >= W.Length ? W.Pass.Top + 0.5f : 0.5f)));
        FinishLo = FinishHi = 0f; Skin = 0f;
        if (M.Has("finish", "z_c")) { var f = M.Arr("finish", "z_c"); FinishLo = f[0]; FinishHi = f[1]; Skin = M.F("finish", "skin"); }
    }
    float Zc(in Vector3 p) => p.Z - shift;
    public float Solid(in Vector3 p)
    {
        float zc = Zc(p), r = MathF.Sqrt(p.X * p.X + p.Y * p.Y);
        bool capped = W.Pass is not null && b >= W.Length;           // the exit end is closed by the cap over the channels
        float top = capped ? (zc > b - 15f ? W.CapTop(r, zc) : -1e3f) : zc - b - ovHi;
        return MathF.Max(MathF.Max(W.Rh(zc) - r, r - W.Ro(zc)), MathF.Max(a - ovLo - zc, top));
    }
    public float Void(in Vector3 p)
    {
        float zc = Zc(p), r = MathF.Sqrt(p.X * p.X + p.Y * p.Y);
        float v = (r - W.Bore(zc)) * 0.97f;                                   // gas bore (slope factor is small: the contour half angle is at most 30 deg)
        if (channels && zc >= ca && zc <= cb) v = MathF.Min(v, MathF.Max(W.Channels(p.X, p.Y, zc, slots), MathF.Max(ca - zc, zc - cb)));
        return v;
    }
    /// <summary>The finished hot-wall skin (Skin mm deep) over the finished zone: a tag body.</summary>
    public float FinishBody(in Vector3 p)
    {
        float zc = Zc(p), r = MathF.Sqrt(p.X * p.X + p.Y * p.Y);
        float rh = W.Rh(zc);
        return MathF.Max(MathF.Max(rh - r, r - rh - Skin), MathF.Max(MathF.Max(a, FinishLo) - zc, zc - MathF.Min(b, FinishHi)));
    }
}

/// <summary>Plain plate: disc with a centre bore and a bolt circle (through holes), 0.5 mm chamfer on the rim.</summary>
public sealed class Plate : IPart
{
    readonly float R, t, rb, pcd, hr, ph, over; readonly int n;
    public string Name { get; }
    public BBox3 Bounds { get; }
    public Plate(string name, float R, float t, float rb, float pcd, float holeD, int n, float phase, float over = 1f)
    { this.over = over; Name = name; this.R = R; this.t = t; this.rb = rb; this.pcd = pcd; hr = holeD / 2; this.n = n; ph = phase; Bounds = new BBox3(new Vector3(-R - 1, -R - 1, -0.5f), new Vector3(R + 1, R + 1, t + 0.5f)); }
    public float Solid(in Vector3 p)
    {
        float r = MathF.Sqrt(p.X * p.X + p.Y * p.Y);
        float d = MathF.Max(r - R, MathF.Max(-p.Z, p.Z - t));
        return MathF.Max(d, ((r - R) + (p.Z - t) + 0.5f) * 0.70710678f);
    }
    public float Void(in Vector3 p)
    {
        float r = MathF.Sqrt(p.X * p.X + p.Y * p.Y);
        float v = MathF.Max(r - rb, MathF.Max(-1f - p.Z, p.Z - t - over));
        float th = MathF.Atan2(p.Y, p.X) / Deg;
        float dth = Wrap(th - ph, 360f / n) * Deg;
        float lx = r * MathF.Cos(dth) - pcd, ly = r * MathF.Sin(dth);
        return MathF.Min(v, MathF.Max(MathF.Sqrt(lx * lx + ly * ly) - hr, MathF.Max(-1f - p.Z, p.Z - t - 1f)));
    }
}

/// <summary>Ring manifold: revolved shell and cavity polygons in (r, z_c), plus port solids and voids (world mm).</summary>
public sealed class RingPart : IPart
{
    readonly Vector2[] shell, cav; readonly float shift, r0, r1, z0, z1; readonly Prims solids, voids; readonly Wall W;
    public string Name { get; }
    public BBox3 Bounds { get; }
    readonly (Vector3 a, Vector3 b, float top)? axis;
    readonly float foot = -1e3f;                                      // up to here (z) the blend is whole under the axis too, and beyond the axis' end everywhere
    readonly bool slots;                                              // cut the channel slots too: a ring built on its own, whose jacket is not there to cut them
    public RingPart(string name, Model M, Wall wall, string key, float shift, bool slots = false)
    {
        this.slots = slots;
        Name = name; W = wall; this.shift = shift;
        shell = M.Poly("parts", key, "shell"); cav = M.Poly("parts", key, "cavity");
        solids = new Prims(M, "parts", key, "solids"); voids = new Prims(M, "parts", key, "voids");
        r0 = shell.Min(v => v.X); r1 = shell.Max(v => v.X); z0 = shell.Min(v => v.Y); z1 = shell.Max(v => v.Y);
        if (M.Has("parts", key, "soft_axis")) { var q = M.Arr("parts", key, "soft_axis"); axis = (new(q[0], q[1], q[2]), new(q[3], q[4], q[5]), q[6]); if (q.Length > 7) foot = q[7]; }
        float rm = r1;
        float x0 = -rm, x1 = rm, y0 = -rm, y1 = rm, zl = z0 + shift - 1f, zh = z1 + shift + 1f;
        if (M.Has("parts", key, "bbox")) { var bb = M.Arr("parts", key, "bbox"); x0 = bb[0]; y0 = bb[1]; zl = bb[2]; x1 = bb[3]; y1 = bb[4]; zh = bb[5]; }
        Bounds = new BBox3(new Vector3(x0, y0, zl), new Vector3(x1, y1, zh));
    }
    /// <summary>Distance to the box round the shell section (the cavity lies inside it): positive outside, a lower bound on the distance to either polygon.</summary>
    float Box(float r, float zc) => MathF.Max(MathF.Max(r0 - r, r - r1), MathF.Max(z0 - zc, zc - z1));
    const float BoxFar = 6f;                                          // mm: beyond this the polygon is not evaluated
    public float Solid(in Vector3 p)
    {
        float r = MathF.Sqrt(p.X * p.X + p.Y * p.Y), bx = Box(r, p.Z - shift);
        float d = bx > BoxFar ? bx : Polygon(shell, new Vector2(r, p.Z - shift));
        return d;
    }
    public float Port(in Vector3 p) => solids.Eval(p);
    public bool Ring => true;
    public float Soft(in Vector3 p)
    {
        if (axis is not var (a, b, top)) return 1f;
        var d = b - a;
        if (foot > -1e3f && (p.X - b.X) * d.X + (p.Y - b.Y) * d.Y > 0f) return 1f;
        float low = Math.Clamp((foot + 2f - p.Z) / 2f, 0f, 1f);
        var on = a + d * Math.Clamp(Vector3.Dot(p - a, d) / d.LengthSquared(), 0f, 1f);
        return MathF.Max(low, Math.Clamp((p.Z - on.Z - 3f) / 4f, 0f, 1f) * Math.Clamp((top - p.Z - 3f) / 2f, 0f, 1f));      // over the boss, and not under it
    }
    public float Void(in Vector3 p)
    {
        float zc = p.Z - shift, r = MathF.Sqrt(p.X * p.X + p.Y * p.Y);
        float bx = Box(r, zc);
        float v = bx > BoxFar ? bx : Polygon(cav, new Vector2(r, zc));
        v = MathF.Min(v, voids.Eval(p));
        if (slots) v = MathF.Min(v, W.Channels(p.X, p.Y, zc, true));
        return MathF.Min(v, (r - W.Bore(zc)) * 0.97f);                // the gas bore cuts every body it touches
    }
}

/// <summary>Chamber flange: disc, piston bore and the bolt circle; solid from the plate to the injector face.</summary>
public sealed class Flange : IPart
{
    readonly Plate P; readonly Prims voids, solids; readonly Wall W; readonly float t;
    public string Name => "flange";
    public BBox3 Bounds { get; }
    public Flange(Model M, Wall W)
    {
        this.W = W;
        float R = M.F("flange", "R"); t = M.F("flange", "t");
        P = new Plate("flange", R, t, W.Rh(0f) + M.F("flange", "bore_clear"), M.F("flange", "pcd"), M.F("flange", "bolt_d"), M.I("flange", "n"), M.F("flange", "phase"), 0f);      // the bore stops at the injector face: it is wider than the chamber and would thin the liner above it
        voids = new Prims(M, "flange", "voids"); solids = new Prims(M, "flange", "solids");
        Bounds = P.Bounds;
        if (M.Has("flange", "bbox")) { var b = M.Arr("flange", "bbox"); Bounds = new BBox3(new Vector3(b[0], b[1], b[2]), new Vector3(b[3], b[4], b[5])); }      // a lobe stands past the rim
    }
    public float Solid(in Vector3 p) => MathF.Min(P.Solid(p), solids.Eval(p));
    public float Void(in Vector3 p)
    {
        float v = MathF.Min(P.Void(p), voids.Eval(p));
        return W.Outer && p.Z > t - W.Past - 1f ? MathF.Min(v, W.Channels(p.X, p.Y, p.Z - t, true)) : v;      // the channels start below the face, inside the flange
    }
}
