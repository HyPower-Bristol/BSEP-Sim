using System.Numerics;
using PicoGK;
using static Bsep.Sdf;

namespace Bsep;

/// <summary>
/// The jacket wall in the unrolled frame the coupons use (tools/print_split.py): m along the meridian, theta round the engine
/// less the helix Phi(m), d normal depth from the hot face. Channels are straight lines there; each world point is mapped to (m, d)
/// by projecting on the hot-wall contour. Mirrored in y for the left-handed helix. Heights here are x_c, measured from the injector face.
/// </summary>
public sealed class Wall
{
    readonly float dz, L, clo, rf, tanH, cell;
    readonly int n9;
    readonly float[] r, rp, rpp, m, t, h, w, t1, t2, fap, rl, phi, ro, tbl;
    readonly bool left, screw, lean; readonly float phase;
    /// <summary>One split station: shape constants, arc length m0 of the station and the end the branches lie on (+1 injector, -1 exit).</summary>
    sealed record Split(float Ls, float B0, float Rn, float Sn, float Cn, float M0, float Side);
    readonly Split? up, down;
    /// <summary>Channel ends and slots of rings outside the closeout (params.slots): heights x_c, ceilings as cones through (r, z) falling outward with slope Tan.</summary>
    sealed record Ends(float Past, float Tan, float Clear, float ExitR, float ExitZ, float ExitTop, float ExitFloor, float HeadFloor, float HeadR, float HeadZ);
    readonly Ends? ends;
    public bool Outer => ends is not null;
    public float Past => ends?.Past ?? 0f;
    public readonly float Zc0, Length, XThroat;
    public float Rh(float zc) => At(r, zc);
    public float Ro(float zc) => At(ro, zc);
    public float RlAt(float zc) => At(rl, zc);

    public Wall(Model M)
    {
        var w0 = M.Get("wall");
        dz = M.F("wall", "dz"); L = M.F("wall", "L"); clo = M.F("wall", "clo"); rf = M.F("wall", "fillet"); n9 = M.I("wall", "n9");
        tanH = MathF.Tan(M.F("wall", "helix_deg") * Deg); cell = 2f * MathF.PI / n9;
        r = M.Arr("wall", "r"); m = M.Arr("wall", "m"); t = M.Arr("wall", "t"); h = M.Arr("wall", "h"); w = M.Arr("wall", "w");
        t1 = M.Arr("wall", "t1"); t2 = M.Arr("wall", "t2"); fap = M.Arr("wall", "fap"); rl = M.Arr("wall", "rl"); phi = M.Arr("wall", "Phi"); tbl = M.Arr("wall", "tb"); ro = M.Arr("wall", "ro");
        rp = new float[r.Length]; rpp = new float[r.Length];
        for (int i = 0; i < r.Length; i++)
        {
            int a = Math.Max(i - 1, 0), b = Math.Min(i + 1, r.Length - 1);
            rp[i] = (r[b] - r[a]) / ((b - a) * dz);
        }
        for (int i = 0; i < r.Length; i++)
        {
            int a = Math.Max(i - 2, 0), b = Math.Min(i + 2, r.Length - 1);
            rpp[i] = (rp[b] - rp[a]) / ((b - a) * dz);
        }
        phase = M.Has("frame", "phase_deg") ? M.F("frame", "phase_deg") * Deg : 0f; left = M.LeftHand; screw = M.Screw; Zc0 = M.Zc0; Length = L; XThroat = M.F("wall", "x_throat_c");
        lean = M.Has("wall", "lean") && M.Get("wall", "lean").GetBoolean();
        if (M.Has("wall", "ends"))
        {
            float E(string k) => M.F("wall", "ends", k);
            ends = new Ends(E("past"), E("tan"), E("clear"), E("exit_r"), E("exit_z"), E("exit_top"), E("exit_floor"), E("head_floor"), E("head_r"), E("head_z"));
        }
        up = ReadSplit(M, "split", 1f); down = ReadSplit(M, "split_exit", -1f);
    }

    static Split? ReadSplit(Model M, string key, float side)
    {
        if (!M.Has("wall", key)) return null;
        float F(string k) => M.F("wall", key, k);
        var q = new Split(F("L"), F("b0"), F("rn"), F("sn"), 0f, F("m0"), side);
        var (bot, top) = Div(q, F("sn"), F("W"), F("P"));
        return q with { Cn = 0.5f * (bot + top) };
    }

    public float At(float[] a, float zc)
    {
        float f = zc / dz;
        if (f <= 0f) return a[0];
        int n = a.Length - 1;
        if (f >= n) return a[n];
        int i = (int)f; float u = f - i;
        return a[i] + (a[i + 1] - a[i]) * u;
    }

    static float Low(Split? q, float s, float W, float P) => q is null ? -W / 2 : -W / 2 - P * Math.Clamp(s / q.Ls, 0f, 1f);
    static (float bot, float top) Div(Split q, float s, float W, float P)
    {
        float f = Math.Clamp((s - q.Sn) / (q.Ls - q.Sn), 0f, 1f);
        return (Low(q, s, W, P) + q.B0 + f * (W - q.B0), W / 2 - q.B0 - f * (W - q.B0));
    }
    static float RoundedAnd(float a, float b, float rad)
    {
        if (rad <= 0f) return MathF.Min(a, b);
        float da = MathF.Max(rad - a, 0f), db = MathF.Max(rad - b, 0f);
        return MathF.Min(MathF.Min(a, b), rad - MathF.Sqrt(da * da + db * db));
    }
    /// <summary>Offset of the roof wall at height y. Gable: a tent of the two facets less its mean. Parallelogram: one facet over the full height less its mean.</summary>
    static float LiftAt(float y, float hh, float tg1, float tg2, bool lean)
    {
        if (lean) return (y - hh / 2) * (tg1 - tg2);
        if (tg1 + tg2 <= 0f) return 0f;
        float dd = hh * tg1 * tg2 / (tg1 + tg2);
        float ya = tg1 > 0f ? dd / tg1 : hh / 2;
        return dd * (y < ya ? y / MathF.Max(ya, 1e-9f) : (hh - y) / MathF.Max(hh - ya, 1e-9f)) - dd / 2;
    }
    /// <summary>Margin inside one channel in its own frame (s along the channel from the split station toward the branches, n across, depth = margin across the wall),
    /// positive inside the coolant. W is the local width normal to the channel; q is null for a channel that does not split there.</summary>
    float Void1(Split? q, float s, float n, float depth, float W, float lift, float P, float rf)
    {
        float floor = lean ? lift : 0f;                               // the down-side wall leans with the roof in a parallelogram, stays put under a gable
        float side = MathF.Min(n - Low(q, s, W, P) - floor, W / 2 + lift - n);
        float inside = RoundedAnd(side, depth, rf);
        if (q is null) return inside;
        var (bot, top) = Div(q, s, W, P);
        float wall = MathF.Min(MathF.Min(n - (bot + lift), top + floor - n), s - (q.Sn + q.Rn));
        float dx = s - q.Sn - q.Rn, dn = n - q.Cn;
        float nose = q.Rn - MathF.Sqrt(dx * dx + dn * dn);
        return MathF.Min(inside, -MathF.Max(wall, nose));
    }

    /// <summary>Foot point on the contour: height s (x_c), depth d from the hot face along the normal.</summary>
    void Project(float zq, float rq, out float s, out float d)
    {
        s = Math.Clamp(zq, 0f, L);
        for (int it = 0; it < 8; it++)
        {
            float rs = At(r, s), ps = At(rp, s), pp = At(rpp, s);
            float f = (zq - s) + (rq - rs) * ps;
            float df = -1f - ps * ps + (rq - rs) * pp;
            if (MathF.Abs(df) < 0.05f) df = df < 0 ? -0.05f : 0.05f;
            float step = Math.Clamp(f / df, -1f, 1f);
            s = Math.Clamp(s - step, 0f, L);
            if (MathF.Abs(step) < 1e-4f) break;
        }
        float rs2 = At(r, s), ps2 = At(rp, s);
        d = ((rq - rs2) - ps2 * (zq - s)) / MathF.Sqrt(1f + ps2 * ps2);
    }

    /// <summary>Coolant void SDF (negative inside) of the channels at world point (x, y) and height zc = x_c. With `slots` the channels end inside the wall and open
    /// through the closeout into the rings (only for rings outside the closeout); without, they run on through both ends.</summary>
    public float Channels(float x, float y, float zc, bool slots = false)
    {
        var e = slots ? ends : null;
        if (left) y = -y;
        float rq = MathF.Sqrt(x * x + y * y);
        float rh = At(r, zc), rout = At(ro, zc);
        const float Into = 0.6f;                                      // mm the slots reach into the ring cavity
        if (rq < rh - 0.5f || rq > rout + 0.5f + (e is null ? 0f : Into)) return 1e3f;
        Project(zc, rq, out float s, out float d);
        float tt = At(t, s), hh = At(h, s);
        if (e is not null) tt += e.Clear * Math.Clamp(2f * (1f - zc), 0f, 1f);      // below the face the wall is the flange, whose bore is wider than the chamber by the plug clearance: the floor comes back over 0.5 to 1 mm above it, clear of that corner
        float yy = d - tt;
        // margins across the wall and at the ends: the channel itself, and the slot from its outer half through the closeout
        float ch = MathF.Min(yy, hh - yy), sl = -1e3f, end = 1e3f;
        if (e is not null)
        {
            float cs = 1f / MathF.Sqrt(1f + e.Tan * e.Tan);
            float top = MathF.Min((e.ExitZ - (rq - e.ExitR) * e.Tan - zc) * cs, e.ExitTop - zc);
            end = MathF.Min(zc + e.Past, top);
            float head = MathF.Min(zc - e.HeadFloor, (e.HeadZ - (rq - e.HeadR) * e.Tan - zc) * cs), exit = MathF.Min(zc - e.ExitFloor, top);
            sl = MathF.Min(MathF.Min(yy - 0.5f * hh, hh + clo + Into - yy), MathF.Max(head, exit));
        }
        if (MathF.Max(ch, sl) < -0.5f || end < -0.5f) return 1e3f;
        float g1 = At(t1, s), g2 = At(t2, s);
        float lift = LiftAt(Math.Clamp(yy, 0f, hh), hh, g1, g2, lean);
        float liftS = yy <= hh ? lift : LiftAt(Math.Clamp(yy - hh, 0f, clo), clo, g1, g2, lean);      // the slot repeats the channel's roof shape over the closeout
        float th = MathF.Atan2(y, x) - At(phi, s) - phase;
        float rlq = At(rl, s);
        float tH = At(tbl, s), tb = screw ? rq * tH / rlq : tH;
        float cb = 1f / MathF.Sqrt(1f + tb * tb), sb = tb * cb;
        float mm = At(m, s), ww = At(w, s);
        // the split whose branches this height belongs to: the injector-side one below the midpoint of the two stations
        Split? q = up is null ? down : down is null ? up : mm < 0.5f * (up.M0 + down.M0) ? up : down;
        int j = (int)MathF.Floor(th / cell + 0.5f);
        float v = -1e9f;
        for (int jj = j - 1; jj <= j + 1; jj++)
        {
            float dc = (th - jj * cell) * rq;
            float n = -dc * cb;                                   // SIGN = -1 of print_split: roof on the down-facing side
            float sA = q is null ? 0f : -q.Side * ((mm - q.M0) / cb + dc * sb);
            float pitch = 0.5f * cell * rq * cb;                  // branch pitch: 2 pi / (2 n9) round the engine at this radius
            v = MathF.Max(v, Void1(q, sA, n, ch, ww, lift, pitch, rf));
            if (sl > -0.5f) v = MathF.Max(v, Void1(q, sA, n, sl, ww, liftS, pitch, 0f));
        }
        return -MathF.Min(v, end);
    }
}
