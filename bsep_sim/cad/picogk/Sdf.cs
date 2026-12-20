using System.Numerics;

namespace Bsep;

/// <summary>Signed-distance helpers (mm, negative inside). Pattern follows Bedrock picogk/src/Sdf.cs.</summary>
public static class Sdf
{
    public const float Deg = MathF.PI / 180f;

    public static float SMin(float a, float b, float k)
    {
        if (k <= 0f) return MathF.Min(a, b);
        float h = MathF.Max(k - MathF.Abs(a - b), 0f) / k;
        return MathF.Min(a, b) - h * h * k * 0.25f;
    }

    /// <summary>Cylinder with a c-mm 45 degree chamfer on the far end edge.</summary>
    public static float CylChamfer(Vector3 p, Vector3 a, Vector3 dir, float L, float R, float c)
    {
        Vector3 w = p - a;
        float s = Vector3.Dot(w, dir);
        float q = (w - dir * s).Length();
        float d = MathF.Max(q - R, MathF.Max(-s, s - L));
        return MathF.Max(d, ((q - R) + (s - L) + c) * 0.70710678f);
    }

    public static float SMax(float a, float b, float k) => -SMin(-a, -b, k);

    /// <summary>Round capsule from a to b, radius R.</summary>
    public static float Capsule(Vector3 p, Vector3 a, Vector3 b, float R)
    {
        Vector3 pa = p - a, ba = b - a;
        float h = Math.Clamp(Vector3.Dot(pa, ba) / Vector3.Dot(ba, ba), 0f, 1f);
        return (pa - ba * h).Length() - R;
    }

    /// <summary>Straight tapered cylinder along unit dir from a, length L, radius r0 at the start and r1 at the end, flat ends.</summary>
    public static float ConeCyl(Vector3 p, Vector3 a, Vector3 dir, float L, float r0, float r1)
    {
        Vector3 w = p - a;
        float s = Vector3.Dot(w, dir);
        float q = (w - dir * s).Length();
        float R = r0 + (r1 - r0) * Math.Clamp(s / L, 0f, 1f);
        return MathF.Max(q - R, MathF.Max(-s, s - L));
    }

    /// <summary>Annulus (inner ri, outer ro) about a vertical axis through (cx, cy), between z0 and z1.</summary>
    public static float AnnulusZ(Vector3 p, float cx, float cy, float ri, float ro, float z0, float z1)
    {
        float d = MathF.Sqrt((p.X - cx) * (p.X - cx) + (p.Y - cy) * (p.Y - cy));
        return MathF.Max(MathF.Max(ri - d, d - ro), MathF.Max(z0 - p.Z, p.Z - z1));
    }

    /// <summary>Round disc, radius R, between z0 and z1, with c-mm 45 degree chamfers on both outer edges.</summary>
    public static float Disc(float r, float z, float R, float z0, float z1, float c)
    {
        float d = MathF.Max(r - R, MathF.Max(z0 - z, z - z1));
        d = MathF.Max(d, ((r - R) + (z - z1) + c) * 0.70710678f);
        return MathF.Max(d, ((r - R) + (z0 - z) + c) * 0.70710678f);
    }

    public static float Wrap(float angDeg, float pitchDeg)
    {
        float k = MathF.Round(angDeg / pitchDeg);
        return angDeg - k * pitchDeg;
    }

    public static float RoundedRect(float x, float y, float hx, float hy, float rc)
    {
        float qx = MathF.Abs(x) - hx + rc, qy = MathF.Abs(y) - hy + rc;
        float ox = MathF.Max(qx, 0f), oy = MathF.Max(qy, 0f);
        return MathF.Sqrt(ox * ox + oy * oy) + MathF.Min(MathF.Max(qx, qy), 0f) - rc;
    }

    /// <summary>Vertical (z) cylinder radius R centred (cx, cy), between z0 and z1.</summary>
    public static float CylZ(Vector3 p, float cx, float cy, float R, float z0, float z1)
    {
        float d = MathF.Sqrt((p.X - cx) * (p.X - cx) + (p.Y - cy) * (p.Y - cy)) - R;
        return MathF.Max(d, MathF.Max(z0 - p.Z, p.Z - z1));
    }

    /// <summary>Capsule-free straight cylinder along unit dir from a, length L, radius R, flat ends.</summary>
    public static float Cyl(Vector3 p, Vector3 a, Vector3 dir, float L, float R)
    {
        Vector3 w = p - a;
        float s = Vector3.Dot(w, dir);
        Vector3 q = w - dir * s;
        return MathF.Max(q.Length() - R, MathF.Max(-s, s - L));
    }

    /// <summary>Cylinder along dir whose underside carries a printable keel (point at the overhang angle).</summary>
    public static float CylKeel(Vector3 p, Vector3 a, Vector3 dir, float L, float R, float overhangDeg)
    {
        Vector3 w = p - a;
        float s = Vector3.Dot(w, dir);
        Vector3 x = Vector3.Cross(Vector3.UnitZ, dir);
        x = x.LengthSquared() < 1e-12f ? Vector3.UnitX : Vector3.Normalize(x);
        Vector3 y = Vector3.Cross(dir, x);
        if (y.Z < 0f) { x = -x; y = -y; }
        float u = Vector3.Dot(w, x), v = Vector3.Dot(w, y);
        float d = MathF.Sqrt(u * u + v * v) - R;
        float al = overhangDeg * Deg;
        float sn = MathF.Sin(al), cs = MathF.Cos(al);
        // keel triangle below the axis: tangent points at (+-R sin, -R cos), apex (0, -R / cos)
        d = MathF.Min(d, Tri(u, v, new(R * sn, -R * cs), new(-R * sn, -R * cs), new(0f, -R / cs)));
        return MathF.Max(d, MathF.Max(-s, s - L));
    }

    [ThreadStatic] static Vector2[]? t_tri;
    public static float Tri(float u, float v, Vector2 a, Vector2 b, Vector2 c)
    {
        Vector2[] t = t_tri ??= new Vector2[3];
        t[0] = a; t[1] = b; t[2] = c;
        return Polygon(t, new Vector2(u, v));
    }

    public static float Polygon(IReadOnlyList<Vector2> v, Vector2 p)
    {
        float d = Vector2.DistanceSquared(p, v[0]);
        float s = 1f;
        for (int i = 0, j = v.Count - 1; i < v.Count; j = i, i++)
        {
            Vector2 e = v[j] - v[i];
            Vector2 w = p - v[i];
            float ee = Vector2.Dot(e, e);
            float t = ee > 1e-12f ? Math.Clamp(Vector2.Dot(w, e) / ee, 0f, 1f) : 0f;
            Vector2 b = w - e * t;
            d = MathF.Min(d, Vector2.Dot(b, b));
            bool c1 = p.Y >= v[i].Y, c2 = p.Y < v[j].Y, c3 = e.X * w.Y > e.Y * w.X;
            if ((c1 && c2 && c3) || (!c1 && !c2 && !c3)) s = -s;
        }
        return s * MathF.Sqrt(d);
    }

    /// <summary>Hexagon (flats along x) of across-flats 2*a, between z0 and z1, centred (cx, cy).</summary>
    public static float HexZ(Vector3 p, float cx, float cy, float a, float z0, float z1)
    {
        float x = MathF.Abs(p.X - cx), y = MathF.Abs(p.Y - cy);
        float d = MathF.Max(x * 0.8660254f + y * 0.5f, y) - a;
        return MathF.Max(d, MathF.Max(z0 - p.Z, p.Z - z1));
    }
}
