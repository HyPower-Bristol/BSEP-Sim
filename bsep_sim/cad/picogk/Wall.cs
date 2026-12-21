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
    readonly float dz, L, clo, rf, tanH, cell, m0;
    readonly int n9;
    readonly float[] r, rp, rpp, m, t, h, w, t1, t2, fap, rl, phi, ro, tbl;
    readonly bool left, screw; readonly float phase;
    // split shape
    readonly float W, Pp, Ls, b0, rn, sn, cn;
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
        W = M.F("wall", "split", "W"); Pp = M.F("wall", "split", "P"); Ls = M.F("wall", "split", "L"); b0 = M.F("wall", "split", "b0");
        rn = M.F("wall", "split", "rn"); sn = M.F("wall", "split", "sn"); m0 = M.F("wall", "split", "m0");
        cn = 0.5f * (Div(sn, Pp).bot + Div(sn, Pp).top);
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

    float Low(float s, float P) => -W / 2 - P * Math.Clamp(s / Ls, 0f, 1f);
    (float bot, float top) Div(float s, float P)
    {
        float f = Math.Clamp((s - sn) / (Ls - sn), 0f, 1f);
        return (Low(s, P) + b0 + f * (W - b0), W / 2 - b0 - f * (W - b0));
    }
    static float RoundedAnd(float a, float b, float rad)
    {
        if (rad <= 0f) return MathF.Min(a, b);
        float da = MathF.Max(rad - a, 0f), db = MathF.Max(rad - b, 0f);
        return MathF.Min(MathF.Min(a, b), rad - MathF.Sqrt(da * da + db * db));
    }
    static float LiftAt(float y, float hh, float tg1, float tg2)
    {
        if (tg1 + tg2 <= 0f) return 0f;
        float dd = hh * tg1 * tg2 / (tg1 + tg2);
        float ya = tg1 > 0f ? dd / tg1 : hh / 2;
        return dd * (y < ya ? y / MathF.Max(ya, 1e-9f) : (hh - y) / MathF.Max(hh - ya, 1e-9f)) - dd / 2;
    }
    /// <summary>Margin inside one channel in its own frame (s along the channel toward the injector, n across, y off the liner face), positive inside the coolant.</summary>
    float Void1(float s, float n, float y, float hh, float lift, float P)
    {
        float side = MathF.Min(n - Low(s, P), W / 2 + lift - n);
        float depth = MathF.Min(y, hh - y);
        float inside = RoundedAnd(side, depth, rf);
        var (bot, top) = Div(s, P);
        float wall = MathF.Min(MathF.Min(n - (bot + lift), top - n), s - (sn + rn));
        float dx = s - sn - rn, dn = n - cn;
        float nose = rn - MathF.Sqrt(dx * dx + dn * dn);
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

    /// <summary>Coolant void SDF (negative inside) of the channels at world point (x, y) and height zc = x_c.</summary>
    public float Channels(float x, float y, float zc)
    {
        if (left) y = -y;
        float rq = MathF.Sqrt(x * x + y * y);
        float rh = At(r, zc), rout = At(ro, zc);
        if (rq < rh - 0.5f || rq > rout + 0.5f) return 1e3f;
        Project(zc, rq, out float s, out float d);
        float tt = At(t, s), hh = At(h, s);
        float yy = d - tt;
        if (yy < -0.5f || yy > hh + 0.5f) return 1e3f;
        float lift = LiftAt(Math.Clamp(yy, 0f, hh), hh, At(t1, s), At(t2, s));
        float th = MathF.Atan2(y, x) - At(phi, s) - phase;
        float rlq = At(rl, s);
        float tH = At(tbl, s), tb = screw ? rq * tH / rlq : tH;
        float cb = 1f / MathF.Sqrt(1f + tb * tb), sb = tb * cb;
        float mm = At(m, s);
        int j = (int)MathF.Floor(th / cell + 0.5f);
        float v = -1e9f;
        for (int jj = j - 1; jj <= j + 1; jj++)
        {
            float dc = (th - jj * cell) * rq;
            float n = -dc * cb;                                   // SIGN = -1 of print_split: roof on the down-facing side
            float sA = -((mm - m0) / cb + dc * sb);
            v = MathF.Max(v, Void1(sA, n, yy, hh, lift, 0.5f * cell * rq * cb));   // branch pitch: 2 pi / (2 n9) round the engine at this radius
        }
        return -v;
    }
}
