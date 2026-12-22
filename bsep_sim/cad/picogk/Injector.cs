using System.Numerics;
using PicoGK;
using static Bsep.Sdf;

namespace Bsep;

/// <summary>
/// Initial design of a coaxial swirl injector, drawn from params "injector" (bsep_sim/cad/injector.py, which reads the structured injector output).
/// z is the height above the injector face. Each element is turned so that its first inlet lies on the radius through the element.
/// </summary>
public sealed class InjectorPlan
{
    public sealed record Stage(float Rn, float Rvc, float Rin, float rin, int N, float Tip, float N1, float C0, float C1, float WIn, float Floor, float Rb);
    public readonly float R, T, Top, Rm, PostR, Fit;
    public readonly Stage Fuel, Ox;
    public readonly (float r0, float r1, float depth)[] Grooves;
    public readonly (float x, float y, float r, float col)[] Ports;
    readonly (float x, float y, float c, float s)[] at;

    public InjectorPlan(Model M)
    {
        R = M.F("injector", "R"); T = M.F("injector", "T"); Top = M.F("injector", "top"); Rm = M.F("injector", "R_manifold"); Fit = M.F("injector", "post_fit");
        PostR = M.F("injector", "ox", "R_post");
        Stage S(string k) { float F(string n) => M.F("injector", k, n); return new(F("R_n"), F("R_vc"), F("R_in"), F("r_in"), M.I("injector", k, "n_in"), F("tip"), F("n1"), F("c0"), F("c1"), F("w_in"), F("floor"), F("R_b")); }
        Fuel = S("fuel"); Ox = S("ox");
        at = M.Poly("injector", "elements").Select(v => { float a = MathF.Atan2(v.Y, v.X); return (v.X, v.Y, MathF.Cos(a), MathF.Sin(a)); }).ToArray();
        Grooves = M.Get("injector", "grooves").EnumerateArray().Select(g => (g.GetProperty("r0").GetSingle(), g.GetProperty("r1").GetSingle(), g.GetProperty("depth").GetSingle())).ToArray();
        Ports = M.Get("injector", "ports").EnumerateArray().Select(g => (g.GetProperty("x").GetSingle(), g.GetProperty("y").GetSingle(), g.GetProperty("r").GetSingle(), g.GetProperty("r_col").GetSingle())).ToArray();
    }

    /// <summary>Distance from the axis of the nearest element, and the position in its own frame.</summary>
    public (float rho, float x, float y) Local(in Vector3 p)
    {
        float best = float.MaxValue, lx = 0f, ly = 0f;
        foreach (var e in at)
        {
            float dx = p.X - e.x, dy = p.Y - e.y, d = dx * dx + dy * dy;
            if (d < best) { best = d; lx = dx * e.c + dy * e.s; ly = -dx * e.s + dy * e.c; }
        }
        return (MathF.Sqrt(best), lx, ly);
    }

    /// <summary>Nozzle bore from z0, cone, swirl chamber and tangential inlets of one stage.</summary>
    public static float Swirler(Stage q, float rho, float x, float y, float z, float z0)
    {
        float v = MathF.Max(rho - q.Rn, MathF.Max(z0 - z, z - q.N1));
        if (q.C0 > q.N1) v = MathF.Min(v, MathF.Max(rho - (q.Rn + (q.Rvc - q.Rn) * (z - q.N1) / (q.C0 - q.N1)), MathF.Max(q.N1 - z, z - q.C0)));
        v = MathF.Min(v, MathF.Max(rho - q.Rvc, MathF.Max(q.C0 - z, z - q.C1)));
        float len = MathF.Sqrt(MathF.Max(q.Rb * q.Rb - (q.Rin - q.rin) * (q.Rin - q.rin), 0f)) + 0.5f;      // from the foot of the arm to clear of the body circle
        for (int k = 0; k < q.N; k++)
        {
            float a = 2f * MathF.PI * k / q.N, c = MathF.Cos(a), s = MathF.Sin(a);
            v = MathF.Min(v, Cyl(new Vector3(x, y, z), new Vector3(q.Rin * c, q.Rin * s, q.WIn), new Vector3(s, -c, 0f), len, q.rin));
        }
        return v;
    }

    /// <summary>Manifold open at the back, with the element bodies and the port columns left standing in it.</summary>
    public float Manifold(Stage q, in Vector3 p, float rho, float back)
    {
        float keep = rho - q.Rb;
        foreach (var o in Ports) keep = MathF.Min(keep, MathF.Sqrt((p.X - o.x) * (p.X - o.x) + (p.Y - o.y) * (p.Y - o.y)) - o.col);
        return MathF.Max(MathF.Max(MathF.Sqrt(p.X * p.X + p.Y * p.Y) - Rm, MathF.Max(q.Floor - p.Z, p.Z - back)), -keep);
    }

    public float PortBores(in Vector3 p, float z0, float z1)
    {
        float v = float.MaxValue;
        foreach (var o in Ports) v = MathF.Min(v, CylZ(p, o.x, o.y, o.r, z0, z1));
        return v;
    }
}

public sealed class FacePlate(InjectorPlan I) : IImplicit
{
    public BBox3 Bounds => new(new Vector3(-I.R - 1f, -I.R - 1f, -1f), new Vector3(I.R + 1f, I.R + 1f, I.T + 1f));

    public float fSignedDistance(in Vector3 p)
    {
        var (rho, x, y) = I.Local(p);
        float v = MathF.Min(I.Manifold(I.Fuel, p, rho, I.T + 1f), InjectorPlan.Swirler(I.Fuel, rho, x, y, p.Z, -1f));
        v = MathF.Min(v, MathF.Max(rho - (I.PostR + I.Fit), MathF.Max(I.Fuel.C1 - 0.01f - p.Z, p.Z - I.T - 1f)));      // the post passes through the roof of the swirl chamber
        foreach (var g in I.Grooves) v = MathF.Min(v, AnnulusZ(p, 0f, 0f, g.r0, g.r1, -1f, g.depth));
        v = MathF.Min(v, I.PortBores(p, -1f, I.T + 1f));
        return MathF.Max(CylZ(p, 0f, 0f, I.R, 0f, I.T), -v);
    }
}

public sealed class PostPlate(InjectorPlan I) : IImplicit
{
    public BBox3 Bounds => new(new Vector3(-I.R - 1f, -I.R - 1f, I.Ox.Tip - 1f), new Vector3(I.R + 1f, I.R + 1f, I.Top + 1f));

    public float fSignedDistance(in Vector3 p)
    {
        var (rho, x, y) = I.Local(p);
        float sol = MathF.Min(CylZ(p, 0f, 0f, I.R, I.T, I.Top), MathF.Max(rho - I.PostR, MathF.Max(I.Ox.Tip - p.Z, p.Z - I.T - 0.3f)));      // 0.3 mm into the plate, so that no voxel layer lands on the shared face
        float v = MathF.Min(I.Manifold(I.Ox, p, rho, I.Top + 1f), InjectorPlan.Swirler(I.Ox, rho, x, y, p.Z, I.Ox.Tip - 1f));
        v = MathF.Min(v, I.PortBores(p, I.T - 1f, I.Top + 1f));
        return MathF.Max(sol, -v);
    }
}
