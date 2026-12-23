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
    readonly float dz, L, clo, rf, rfl, tanH, cell;
    readonly int n9;
    readonly float[] r, rp, rpp, kap, m, t, h, w, t1, t2, fap, rl, phi, ro, tbl;
    readonly bool left, screw, lean; readonly float phase;
    /// <summary>One split station: shape constants, arc length m0 of the station and the end the branches lie on (+1 injector, -1 exit).</summary>
    sealed record Split(float Ls, float B0, float Rn, float Sn, float Cn, float M0, float Side);
    readonly Split? up, down;
    /// <summary>Channel ends and slots of rings outside the closeout (params.slots): heights x_c, ceilings as cones through (r, z) falling outward with slope Tan.</summary>
    sealed record Ends(float Past, float Tan, float Clear, float ExitR, float ExitZ, float ExitTop, float ExitFloor, float HeadFloor, float HeadR, float HeadZ);
    readonly Ends? ends;
    /// <summary>Rings outside the closeout reached by a passage with two parallel faces (params.wall.passage). Channel head ends level at HeadEnd; the head slot's upper end
    /// is cut square to the channel where its centreline passes HeadTop. At the exit the channels end under a pointed roof rising at atan(T) from the liner face and the
    /// outer wall, the slot's ends fall outward at the same angle, and a cap (Cap on the liner side, CapOut on the outer side, at most Top above the exit plane) closes them.</summary>
    public sealed record Passage(float HeadEnd, float HeadTop, float ChamHead, float ChamExit, float ExitSlot, float T, float Into, float Cap, float CapOut, float Top, float BackCut, float TipCut, float ExitFlat, bool TipSlot);
    public readonly Passage? Pass;
    readonly float z0, z1, mTop, mEnd;
    public readonly float BoreStock;
    public bool Outer => ends is not null || Pass is not null;
    public float Past => Pass is not null ? -Pass.HeadEnd : ends?.Past ?? 0f;
    public readonly float Zc0, Length, XThroat;
    public float Rh(float zc) => At(r, zc);
    public float Ro(float zc) => At(ro, zc);
    public float RlAt(float zc) => At(rl, zc);
    /// <summary>Gas bore radius as printed: undersize by BoreStock below the injector face (reamed after printing).</summary>
    public float Bore(float zc) => At(r, zc) - (zc < 0f ? BoreStock : 0f);

    public Wall(Model M)
    {
        var w0 = M.Get("wall");
        dz = M.F("wall", "dz"); L = M.F("wall", "L"); clo = M.F("wall", "clo"); rf = M.F("wall", "fillet"); n9 = M.I("wall", "n9");
        rfl = M.Has("wall", "fillet_liner") ? M.F("wall", "fillet_liner") : rf;      // the two corners on the liner side, where it differs from the other two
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
        z0 = M.Has("wall", "z0") ? M.F("wall", "z0") : 0f; z1 = z0 + (r.Length - 1) * dz;
        kap = new float[r.Length];
        // "at_depth": a channel's width holds square to the channel at every depth. "gas_wall": the angle comes from the length along the gas wall alone, so a channel over a
        // curved wall is narrower than its width, for a channel table whose widths already allow for that.
        string rule = M.Has("wall", "angle_rule") ? M.Get("wall", "angle_rule").GetString()! : "at_depth";
        if (rule is not ("at_depth" or "gas_wall")) throw new InvalidOperationException($"wall: angle_rule '{rule}': at_depth or gas_wall");
        int half = (int)MathF.Round(1f / dz);                      // smoothed over 1 mm each way, so that a channel wall takes no step where two arcs of the contour meet
        for (int i = 0; rule == "at_depth" && i < r.Length; i++)
        {
            int a = Math.Max(i - half, 0), b = Math.Min(i + half, r.Length - 1);
            float sum = 0f;
            for (int j = a; j <= b; j++) sum += rpp[j] / MathF.Pow(1f + rp[j] * rp[j], 1.5f);
            kap[i] = sum / (b - a + 1);
            if (kap[i] * (t[i] + h[i] + clo) > 0.9f) throw new InvalidOperationException($"wall: the meridian curves tighter than the jacket is thick near x_c {z0 + i * dz}");
        }
        BoreStock = M.Has("wall", "bore_stock") ? M.F("wall", "bore_stock") : 0f;
        if (M.Has("wall", "passage"))
        {
            float E(string k) => M.F("wall", "passage", k);
            Pass = new Passage(E("head_end"), E("head_top"), E("cham_head"), E("cham_exit"), E("exit_slot"), E("tan"), E("into"), E("cap"), E("cap_out"), E("top"), M.Has("wall", "passage", "back_cut") ? E("back_cut") : 0f, M.Has("wall", "passage", "tip_cut") ? E("tip_cut") : 0f,
                M.Has("wall", "passage", "exit_flat") ? E("exit_flat") : 0f, M.Has("wall", "passage", "tip_slot") && E("tip_slot") > 0f);
            mTop = At(m, Pass.HeadTop); mEnd = At(m, Pass.HeadEnd);
        }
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
        float f = (zc - z0) / dz;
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
    float Void1(Split? q, float s, float n, float depth, float W, float lift, float P, float rf, float drop = 0f)
    {
        float floor = (lean ? lift : 0f) - drop;                      // the down-side wall leans with the roof in a parallelogram, stays put under a gable; a slot's floor is dropped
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
        s = Math.Clamp(zq, z0, z1);
        for (int it = 0; it < 8; it++)
        {
            float rs = At(r, s), ps = At(rp, s), pp = At(rpp, s);
            float f = (zq - s) + (rq - rs) * ps;
            float df = -1f - ps * ps + (rq - rs) * pp;
            if (MathF.Abs(df) < 0.05f) df = df < 0 ? -0.05f : 0.05f;
            float step = Math.Clamp(f / df, -1f, 1f);
            s = Math.Clamp(s - step, z0, z1);
            if (MathF.Abs(step) < 1e-4f) break;
        }
        float rs2 = At(r, s), ps2 = At(rp, s);
        d = ((rq - rs2) - ps2 * (zq - s)) / MathF.Sqrt(1f + ps2 * ps2);
    }

    /// <summary>Tangent of the channel's angle to the meridian at depth d. The centreline is set in (meridian length on the hot face, angle round the engine), and where
    /// the meridian is curved a length of it at depth d is (1 - d curvature) as long, so the channel lies flatter or steeper there than on the face.</summary>
    float Lead(float s, float d, float rq)
    {
        float tH = At(tbl, s);
        return (screw ? rq * tH / At(rl, s) : tH) / (1f - d * At(kap, s));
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
        if (slots && Pass is not null) return Passages(x, y, rq, zc, rh, rout);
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
        float tb = Lead(s, d, rq);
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
            v = MathF.Max(v, Void1(q, sA, n, ch, ww, lift, pitch, yy < 0.5f * hh ? rfl : rf));
            if (sl > -0.5f) v = MathF.Max(v, Void1(q, sA, n, sl, ww, liftS, pitch, 0f));
        }
        return -MathF.Min(v, end);
    }

    /// <summary>Channels and passage slots (void SDF, negative inside) for the passage layout.</summary>
    float Passages(float x, float y, float rq, float zc, float rh, float rout)
    {
        var p = Pass!;
        if (rq < rh - 0.5f || rq > rout + 0.5f + p.Into) return 1e3f;
        Project(zc, rq, out float s, out float d);
        float tt = At(t, s), hh = At(h, s), yy = d - tt;
        float cosT = 1f / MathF.Sqrt(1f + p.T * p.T);
        bool atExit = zc > L - 15f, atHead = zc < 15f;
        float cham = atHead ? p.ChamHead : p.ChamExit;
        // margins across the wall
        float ch = MathF.Min(yy, hh - yy);
        float sd0 = hh - MathF.Max(cham, 0.3f);                        // the slot starts inside the channel so the two voids overlap
        float sl = (atHead || atExit) ? MathF.Min(yy - sd0, hh + clo + p.Into - yy) : -1e3f;
        // channel ends: level at the head, a pointed roof across the depth at the exit
        float endC = zc - p.HeadEnd;
        float ceil = 1e3f, u = 0f;
        if (atExit)
        {
            u = rq - At(rl, zc);
            float hr = At(h, L) * (At(rl, L) - At(r, L)) / At(t, L);
            ceil = (L + MathF.Min(u, hr - u) * p.T - zc) * cosT;
            endC = MathF.Min(endC, ceil);
        }
        if (MathF.Max(ch, sl) < -0.6f) return 1e3f;
        float g1 = At(t1, s), g2 = At(t2, s);
        float lift = LiftAt(Math.Clamp(yy, 0f, hh), hh, g1, g2, lean);
        float liftS = lift - MathF.Max(yy - hh, 0f) * g2;              // the roof face carries on through the outer wall
        if (p.BackCut > 0f) liftS += MathF.Max(yy - (hh + clo - p.BackCut), 0f) * (g1 + g2);      // and over its outer BackCut turns to rise outward, at the angle of the roof's other face
        float drop = MathF.Max(yy - (hh - cham), 0f) * g2;             // the floor face runs parallel to it
        float th = MathF.Atan2(y, x) - At(phi, s) - phase;
        float tb = Lead(s, d, rq);
        float cb = 1f / MathF.Sqrt(1f + tb * tb), sb = tb * cb;
        float mm = At(m, s), ww = At(w, s);
        Split? q = up is null ? down : down is null ? up : mm < 0.5f * (up.M0 + down.M0) ? up : down;
        int j = (int)MathF.Floor(th / cell + 0.5f);
        float v = -1e9f;
        for (int jj = j - 1; jj <= j + 1; jj++)
        {
            float dc = (th - jj * cell) * rq;
            float n = -dc * cb;
            float sA = q is null ? 0f : -q.Side * ((mm - q.M0) / cb + dc * sb);
            float pitch = 0.5f * cell * rq * cb;
            float nc = 0f, tip = 1e3f;                        // nc: middle of the branch this point is in, about whose centre line the square cuts are taken
            if (atHead)
            {
                if (q is not null)
                {
                    var (bot, top) = Div(q, sA, ww, pitch);
                    float shift = liftS - MathF.Max(yy - (hh - cham), 0f) * g2;
                    if (n < 0.5f * (bot + top + shift)) nc = Low(q, sA, ww, pitch) + ww / 2;
                }
                if (p.TipCut > 0f) tip = (mm - mEnd) / cb + dc * sb + nc * tb + 0.5f * ww * tb - p.TipCut;      // the sharp end over the level floor, cut off square to the channel
            }
            v = MathF.Max(v, MathF.Min(Void1(q, sA, n, ch, ww, lift, pitch, yy < 0.5f * hh ? rfl : rf), MathF.Min(endC, tip)));
            if (sl > -0.6f)
            {
                float endS = 1e3f;
                if (atHead) endS = MathF.Min(MathF.Min(zc - p.HeadEnd, -((mm - mTop) / cb + dc * sb + nc * tb)), tip + (p.TipSlot ? liftS * tb : 0f));      // TipSlot: cut off from the slot's own tip, under its own roof
                else if (atExit) endS = MathF.Min((zc - (L - p.ExitSlot - MathF.Max(yy - hh, p.ExitFlat) * (At(rl, L) - At(r, L)) / At(t, L) * p.T)) * cosT, ceil);      // floor level over the first ExitFlat of the outer wall
                v = MathF.Max(v, MathF.Min(Void1(q, sA, n, sl, ww, liftS, pitch, 0f, drop), endS));
            }
        }
        return -v;
    }
    /// <summary>Signed distance (negative below) of the cap over the channel ends at the exit: the part ends on it.</summary>
    public float CapTop(float rq, float zc)
    {
        var p = Pass!;
        float u = rq - At(rl, zc), k = (At(rl, L) - At(r, L)) / At(t, L), hr = At(h, L) * k;
        float slant = MathF.Sqrt(1f + p.T * p.T);
        float roof = u <= 0.5f * hr ? L + u * p.T + p.Cap * slant : L + (hr - u) * p.T + p.CapOut * slant;
        return zc - MathF.Min(L + p.Top, roof);
    }
}
