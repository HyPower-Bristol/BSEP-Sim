using System.Numerics;
using System.Text.Json;
using PicoGK;
using static E5.Sdf;

namespace E5;

/// <summary>
/// The printed IN718 chamber as one signed-distance field: liner, helical channels, closeout, manifold rings, inlet boss and
/// transfer port, injector flange, depowdering base, TC bosses. World frame = print orientation: z up, exit plane z = 0,
/// injector face z = L, nozzle down, 10 mm sacrificial base below z = 0 (E4: CH s1-s3).
/// Single-pass layouts use the swept manifold (params "swept"): self-supporting ring cavities (50 degree flanks), channels
/// blended into the rings, inclined tangential ports. Multi-pass layouts keep the outer-ring-with-pickups scheme.
/// </summary>
public sealed class Chamber : IImplicit
{
    readonly Params P;
    public readonly float L, Hr, Land, Closeout, Fillet, Wn, HelixCos, Rb, REnv;
    readonly int N;
    readonly float pitch;
    // legacy single-pass rings (only used when not swept)
    readonly float zaI, zbI, zaO, zbO, zc0, zc1;
    // flange
    readonly float flT, boltR, waistR, pcdR, boltPh, Rfl, flLand, tapBoltR, tapBoltDepth;
    readonly int boltN;
    // base ring
    readonly float baseT, baseIn, baseOut, baseHoleR, baseHoleRad;
    readonly int baseHoles;
    // legacy inlet (multi-pass)
    readonly float inAng, inX, inY, inZ, inBossR, inLen, inBoreR, inTapR, inTapDepth, standR, portR;
    readonly float outAng, outRp, slotHalf;
    readonly bool multi;
    readonly int Pg;
    readonly float pickR;
    readonly float[] zlo = Array.Empty<float>(), zhi = Array.Empty<float>();
    readonly record struct Ring(string Role, bool Hi, int Mask, float Z0, float Zp, float Side, float H1, float Rc);
    readonly List<Ring> rings = new();
    readonly record struct Boss(float X, float Y, float Z, float ZRing, Vector3 A, Vector3 T, int RingIdx);
    readonly List<Boss> bosses = new();
    readonly bool returnBoss;
    readonly float outPortZ0, retR, retLen, retZ, retPassR, retTapR, retTapDepth, waistOut;
    // swept manifold
    readonly bool sw;
    readonly record struct R2(float Z0, float H, float U, float U1, float Uin, float Rf0, float PcR, float PcZ);
    readonly R2 head, inlet;
    readonly float Tn, nT, kR, wall, chMargin;
    readonly Vector3 inP, inD, oP0, oP1, oP2;
    readonly float zOutLo, zHeadLo, zFlLo, fitR, fitEndZ, zEnvLo, zEnvHi;
    readonly float sTap, sLs, sB0, sNeck, rTube, rBoss, rTap, rBore, tapDepth, outBeta;
    public const float CfdDilate = 0.007f;   // CFD export only: restores the ~0.011 mm per side that voxel iso-surfacing takes off the channel section
    public const float Stock = 0.3f;          // machining stock: printed bore undersize, flange face proud
    public const float Liner = 0.8f;          // wall thickness limit, normal to the hot wall
    public readonly float LinerMargin = 0.1f;   // extra liner over the ring zones (JSON margins.liner)
    public readonly float ShellMargin = 0.1f;   // ring shell design = 1.0 mm limit + this (JSON margins.shell)
    static readonly float RingTan = MathF.Tan(50f * MathF.PI / 180f), RingN = MathF.Cos(50f * MathF.PI / 180f);    // extra liner over the ring zones: measured liner must stay >= 0.8 mm
    readonly bool teardrop;
    readonly float tearTan, tearVpk;
    readonly float pasR, pasIgR, pasPtR, pasSealW, pasSealD, pasRin, pasZin, igAng; readonly float[] ptAng = Array.Empty<float>();
    // tc bosses
    readonly record struct Tc(string Name, float Ang, float Z, bool Wet, float PilotR, float BossR, float BossH, float TapR, float Depth);
    readonly List<Tc> tcs = new();
    public BBox3 Bounds { get; }

    public Chamber(Params p)
    {
        P = p;
        if (p.Has("margins")) { LinerMargin = p.F("margins", "liner"); ShellMargin = p.F("margins", "shell"); }
        L = p.F("length"); N = p.I("n_channels"); pitch = 360f / N;
        Wn = p.F("channel", "width_normal"); Fillet = p.F("channel", "fillet"); Closeout = p.F("channel", "closeout");
        HelixCos = MathF.Cos(p.F("helix_deg") * Deg);
        Hr = p.F("ring", "side"); Land = p.F("ring", "land");
        zaI = Land; zbI = Land + Hr; zbO = L; zaO = L - Hr;
        zc0 = zbI - 0.3f; zc1 = zaO + 0.3f;
        Rb = p.At(p.Rh, L) + 0.1f;
        flT = p.F("flange", "t"); boltR = p.F("flange", "bolt_d") / 2f;
        waistR = p.F("flange", "waist_R"); pcdR = p.F("flange", "pcd_r"); boltN = p.I("flange", "n"); boltPh = p.F("flange", "phase");
        Rfl = p.F("flange", "R_f"); flLand = p.F("flange", "land");
        tapBoltR = 2.5f; tapBoltDepth = flT + 2.5f;
        baseT = p.F("base", "t"); baseHoles = p.I("base", "holes"); baseHoleR = p.F("base", "hole_d") / 2f;
        float rfMid = p.At(p.Rf, 0.5f * (zaI + zbI));
        multi = p.Has("multi");
        sw = p.Has("swept");
        if (multi)
        {
            Pg = p.I("multi", "legs"); pickR = p.F("multi", "pickup_r");
            zlo = p.Obj("multi", "zlo").EnumerateArray().Select(v => (float)v.GetDouble()).ToArray();
            zhi = p.Obj("multi", "zhi").EnumerateArray().Select(v => (float)v.GetDouble()).ToArray();
            foreach (var e in p.Obj("multi", "rings").EnumerateArray())
            {
                int mask = 0;
                foreach (var j in e.GetProperty("legs").EnumerateArray()) mask |= 1 << j.GetInt32();
                rings.Add(new Ring(e.GetProperty("role").GetString()!, e.GetProperty("hi").GetBoolean(), mask,
                    (float)e.GetProperty("z0").GetDouble(), (float)e.GetProperty("zp").GetDouble(), (float)e.GetProperty("side").GetDouble(),
                    (float)e.GetProperty("h1").GetDouble(), (float)e.GetProperty("rc").GetDouble()));
            }
        }
        baseIn = p.At(p.Rh, 0f) + p.F("base", "inner_gap");
        baseOut = (multi || sw) ? p.F("base", "out_r") : rfMid + Hr + Closeout + p.F("base", "margin");
        baseHoleRad = 0.5f * (baseIn + baseOut);
        inAng = p.F("ring", "inlet_angle");
        inBossR = p.F("inlet", "boss_R"); inLen = p.F("inlet", "length"); inBoreR = p.F("inlet", "bore_d") / 2f;
        inTapR = p.F("inlet", "tap_d") / 2f; inTapDepth = p.F("inlet", "tap_depth"); standR = p.F("ring", "standpipe_r");
        portR = p.F("ring", "port_d") / 2f;
        inZ = inBossR / MathF.Cos(45f * Deg);
        outAng = p.F("ring", "outlet_angle");
        outRp = p.F("ring", "outlet_r");
        slotHalf = 5f;
        float envBoss = 0f;

        if (sw)
        {
            Tn = MathF.Tan(p.F("swept", "T_deg") * Deg); nT = 1f / MathF.Sqrt(1f + Tn * Tn);
            kR = p.F("swept", "k_round"); wall = p.F("swept", "wall"); chMargin = 3.0f;
            R2 Rd(string k) => new(p.F("swept", k, "z0"), p.F("swept", k, "H"), p.F("swept", k, "U"), p.F("swept", k, "u1"),
                p.F("swept", k, "u_in"), p.F("swept", k, "rf0"), p.F("swept", k, "pc_r"), p.F("swept", k, "pc_z"));
            head = Rd("head"); inlet = Rd("inlet");
            teardrop = p.S("swept", "roof") == "teardrop";
            tearTan = MathF.Tan(p.F("swept", "tear_deg") * Deg);
            rTube = p.F("swept", "port_r"); rBoss = p.F("swept", "boss_R"); rTap = inTapR; rBore = inBoreR; tapDepth = inTapDepth;
            // area-preserving teardrop: apex height so that the pentagon has the area of the w x h rectangle at the tallest channel
            tearVpk = 0.5f * Wn + 0.25f * p.F("channel", "h_max") * tearTan;
            // inlet: straight inclined tangential bore from the ring, backwards (against the swirl) and up, boss at its far end
            float th = p.F("swept", "in_ang") * Deg, beta = p.F("swept", "beta_in_deg") * Deg;
            Vector3 tHat = new(-MathF.Sin(th), MathF.Cos(th), 0f);
            inP = new Vector3(inlet.PcR * MathF.Cos(th), inlet.PcR * MathF.Sin(th), inlet.PcZ);
            inD = -tHat * MathF.Cos(beta) + Vector3.UnitZ * MathF.Sin(beta);
            float clear = p.F("swept", "tap_clear");
            sTap = 0f;
            for (float s = 10f; s < 120f; s += 0.5f)
            {
                bool ok = true;
                for (float s2 = s; s2 <= s + tapDepth + 0.1f; s2 += 0.5f)
                {
                    Vector3 q = inP + inD * s2;
                    float rho = MathF.Sqrt(q.X * q.X + q.Y * q.Y);
                    if (rho - rTap < p.At(p.Rt, MathF.Min(q.Z, L)) + Closeout + clear) { ok = false; break; }
                }
                if (ok) { sTap = s; break; }
            }
            if (sTap == 0f) throw new InvalidOperationException("inlet tap cannot clear the nozzle wall");
            sTap = MathF.Max(sTap, 20f);
            sLs = sTap + tapDepth; sB0 = sTap - 6f; sNeck = sB0;
            Vector3 qe = inP + inD * sLs;
            envBoss = MathF.Sqrt(qe.X * qe.X + qe.Y * qe.Y) + rBoss;
            // outlet: tangential inclined bore from the head ring to a short vertical run into the flange face
            float exitAng = p.F("swept", "exit_ang") * Deg, rExit = p.F("swept", "r_exit"), zTop = L + p.F("swept", "exit_top");
            float run = MathF.Sqrt(rExit * rExit - head.PcR * head.PcR);
            outBeta = MathF.Atan2(zTop - head.PcZ, run);
            float ths = exitAng - MathF.Atan2(run, head.PcR);
            oP0 = new Vector3(head.PcR * MathF.Cos(ths), head.PcR * MathF.Sin(ths), head.PcZ);
            oP1 = new Vector3(rExit * MathF.Cos(exitAng), rExit * MathF.Sin(exitAng), zTop);
            oP2 = new Vector3(oP1.X, oP1.Y, L + flT + 1f);
            zOutLo = MathF.Min(L - 14f, oP0.Z - p.F("swept", "port_r") - 5.5f);      // outlet tube band: reaches below L - 14 when the head ring sits low (B), else the tube is cut flat there
            var ps = p.Obj("swept", "passages");
            pasR = ps.GetProperty("r").GetSingle(); igAng = ps.GetProperty("ig_ang").GetSingle();
            ptAng = ps.GetProperty("pt_ang").EnumerateArray().Select(v => v.GetSingle()).ToArray();
            pasIgR = ps.GetProperty("ig_d").GetSingle() / 2f; pasPtR = ps.GetProperty("pt_d").GetSingle() / 2f;
            pasSealW = 2.4f; pasSealD = ps.GetProperty("seal_d").GetSingle();
            pasRin = ps.GetProperty("r_in").GetSingle(); pasZin = ps.GetProperty("z_in").GetSingle();
            // feature gates follow the feature's own extent (a fixed band such as L - 14 cut the outlet tube flat on B)
            zHeadLo = head.Z0 - wall - 5f;
            zFlLo = MathF.Min(L + flT - tapBoltDepth, MathF.Min(L + pasZin, L + flT - pasSealD)) - 1f;
            fitR = sLs + MathF.Max(MathF.Max(rBoss, rTap), MathF.Max(rBore, rTube)) + 2f;
            fitEndZ = qe.Z;
        }
        else
        {
            void AddBoss(float ang, float rc, float zRing, int idx)
            {
                float rS = rc + 0.6f;
                float bx = rS * MathF.Cos(ang * Deg), by = rS * MathF.Sin(ang * Deg);
                bosses.Add(new Boss(bx, by, zRing, zRing, new Vector3(bx, by, zRing), new Vector3(-MathF.Sin(ang * Deg), MathF.Cos(ang * Deg), 0f), idx));
            }
            if (!multi) AddBoss(inAng, rfMid + 0.5f * Hr, 0.5f * (zaI + zbI), -1);
            else
                for (int i = 0; i < rings.Count; i++)
                {
                    var g = rings[i];
                    if (g.Role == "inlet") AddBoss(inAng, g.Rc, g.Zp, i);
                    else if (g.Role == "outlet" && !g.Hi) AddBoss(inAng + 180f, g.Rc, g.Zp, i);
                }
            float rS0 = MathF.Sqrt(bosses[0].X * bosses[0].X + bosses[0].Y * bosses[0].Y);
            envBoss = MathF.Sqrt(rS0 * rS0 + inLen * inLen) + inBossR;
            returnBoss = multi && !rings.Any(g => g.Hi && g.Role == "outlet");
            outPortZ0 = multi && !returnBoss ? rings.First(g => g.Hi && g.Role == "outlet").Zp : (L - 0.5f * Hr);
        }
        waistOut = waistR;
        retR = 9f; retLen = 16f; retZ = L + 6.5f; retPassR = 2.5f; retTapR = 5.7f; retTapDepth = 11f;
        if (p.Has("tc"))
            foreach (var e in p.Obj("tc").EnumerateArray())
                tcs.Add(new Tc(e.GetProperty("name").GetString()!, (float)e.GetProperty("angle_deg").GetDouble(),
                    (float)e.GetProperty("z_mm").GetDouble(), e.GetProperty("kind").GetString() == "wet",
                    (float)e.GetProperty("pilot_d").GetDouble() / 2f, (float)e.GetProperty("boss_R").GetDouble(),
                    (float)e.GetProperty("boss_h").GetDouble(), (float)e.GetProperty("tap_d").GetDouble() / 2f,
                    (float)e.GetProperty("thread_depth").GetDouble()));
        REnv = MathF.Max(Rfl, envBoss) + 4f;
        if (returnBoss) REnv = MathF.Max(REnv, waistR + retLen + 6f);
        foreach (var t in tcs) REnv = MathF.Max(REnv, p.At(p.Rt, t.Z) + Closeout + t.BossH + 4f);
        REnv = MathF.Max(REnv, MathF.Sqrt(oP1.X * oP1.X + oP1.Y * oP1.Y) + rTube + wall + 3f);
        zEnvLo = -baseT - 2f; zEnvHi = MathF.Max(L + flT + 2f, MathF.Max(fitEndZ + rBoss + 1f, oP2.Z + rTube + 1f));
        Bounds = new BBox3(new Vector3(-REnv, -REnv, zEnvLo), new Vector3(REnv, REnv, zEnvHi));
    }

    float Bulge(float z, float za, float zb, float delta)
        => MathF.Max(0f, MathF.Min(delta, MathF.Min(z - (za - delta), (zb + delta) - z)));

    float Outer(float zc)
    {
        float rt = P.At(P.Rt, zc), rf = P.At(P.Rf, zc);
        float h = rt - rf;
        if ((sw || multi) && P.Ro != null) return P.At(P.Ro, zc);
        if (multi || sw) return rt + Closeout;
        return rt + Closeout + Bulge(zc, zaI, zbI, Hr - h) + Bulge(zc, zaO, zbO, Hr - h);
    }

    /// <summary>Swept-ring cavity in (u = r - rf0, z): liner clip, outer side, flat floor to u1 then a 50 degree flank, 50 degree roof.</summary>
    float Cav(float r, float z, in R2 g)
    {
        float u = r - g.Rf0;
        float dIn = g.Uin - (r - P.At(P.Rf, Math.Clamp(z, 0f, L)));
        float dOut = u - g.U;
        float dFl = g.Z0 - z;
        float dFk = ((u - g.U1) * Tn - (z - g.Z0)) * nT;
        float dRf = (z - (g.Z0 + g.H) + (u + 0.5f) * Tn) * nT;
        float d = SMax(SMax(dOut, dRf, kR), SMax(dFl, dFk, kR), kR);
        return MathF.Max(d, dIn);
    }

    /// <summary>Ring cavity in the (u, z) section: u from the closeout surface, 45 degree roof (multi-pass rings).</summary>
    float RingCav(float r, float z, in Ring g)
    {
        float zz = Math.Clamp(z, 0f, L);
        float u = r - ((P.Ro != null ? P.At(P.Ro, zz) : P.At(P.Rt, zz) + Closeout) + LinerMargin);
        float dIn = -u;
        float dOut = u - g.Side;
        float dFl = ((g.Z0 + u * RingTan) - z) * RingN;
        float dRf = (z - (g.Z0 + g.H1) + u * RingTan) * RingN;
        float d = MathF.Max(MathF.Max(dIn, dOut), MathF.Max(dFl, dRf));
        return d;
    }

    float Pickup(float r, float th, float z, in Ring g)
    {
        float dz = z - g.Zp;
        if (MathF.Abs(dz) > pickR + 0.5f) return 1e3f;
        float a = th - P.At(P.Phi, g.Zp);
        float kf = MathF.Round(a / pitch);
        int ki = ((int)kf % N + N) % N;
        if (((g.Mask >> (ki % Pg)) & 1) == 0) return 1e3f;
        float dt = r * (a - kf * pitch) * Deg;
        float d = MathF.Sqrt(dt * dt + dz * dz) - pickR;
        float rt = P.At(P.Rt, g.Zp);
        return MathF.Max(d, MathF.Max(0.5f * (P.At(P.Rf, g.Zp) + rt) - r, r - ((P.Ro != null ? P.At(P.Ro, g.Zp) : rt + Closeout) + LinerMargin + 0.5f)));
    }

    /// <summary>Chamber flange: disc with a 45 degree gusset underneath, a flat bearing land at the rim and a chamfered top edge.</summary>
    float FlangeS(float r, float z)
    {
        float d1 = MathF.Max(r - Rfl, MathF.Max(L - z, z - (L + flT + Stock)));
        float zlow = L - (Rfl - flLand - 18f);
        float d2 = MathF.Max(((r + (L - z)) - (Rfl - flLand)) * 0.70710678f, MathF.Max(z - L, zlow - z));
        float d = MathF.Min(d1, d2);
        return MathF.Max(d, ((r - Rfl) + (z - (L + flT + Stock)) + 0.5f) * 0.70710678f);
    }

    float BoltTap(float x, float y, float z)
    {
        float th = MathF.Atan2(y, x) / Deg;
        float r = MathF.Sqrt(x * x + y * y);
        float dth = Wrap(th - boltPh, 360f / boltN) * Deg;
        float lx = r * MathF.Cos(dth) - pcdR, ly = r * MathF.Sin(dth);
        return MathF.Max(MathF.Sqrt(lx * lx + ly * ly) - tapBoltR, MathF.Max((L + flT - tapBoltDepth) - z, z - (L + flT + 1f)));
    }

    float ChannelSection(float u, float v, float hh, float hw, float rc)
    {
        if (!teardrop) return RoundedRect(u, v, hh, hw, rc);
        // pentagon: flat floor at v = -hw, roof gables to an apex at +vpk (tan = tear_deg) so the roof is >= 45 deg from horizontal
        float nn = 1f / MathF.Sqrt(1f + tearTan * tearTan);
        float vpk = hw + 0.5f * hh * tearTan;                    // mean width stays w
        float dRoof = (v - vpk + MathF.Abs(u) * tearTan) * nn;
        float d = MathF.Max(MathF.Max(MathF.Abs(u) - hh, -hw - v), dRoof);
        return d;
    }

    public float fSignedDistance(in Vector3 p) => Eval(p, 0);
    /// <summary>Coolant void as a solid (channels, rings, ports): negative inside the coolant. For CFD export.</summary>
    public float Coolant(in Vector3 p) => Eval(p, 1);

    /// <summary>Coolant void for CFD with the channels cut flat: the channel region between zIn and zHead is removed (the inlet tube/fitting is kept).</summary>
    public float CoolantCfd(in Vector3 p, float zIn, float zHead)
    {
        float v = Eval(p, 1) - CfdDilate;
        Vector3 w = p - inP;
        float s = Vector3.Dot(w, inD);
        float dAx = (w - inD * s).Length();
        return MathF.Max(MathF.Max(v, p.Z - (L + flT + Stock)), MathF.Min(MathF.Min(p.Z - zIn, zHead - p.Z), dAx - 10.5f));
    }

    float Eval(in Vector3 p, int mode)
    {
        float x = p.X, y = p.Y, z = p.Z;
        Vector3 pp = p;
        float r = MathF.Sqrt(x * x + y * y);
        float far = MathF.Max(r - REnv, MathF.Max(zEnvLo - 1f - z, z - (zEnvHi + 1f)));
        if (far > 1.5f) return far;
        float th = MathF.Atan2(y, x) / Deg; if (th < 0f) th += 360f;
        float zc = Math.Clamp(z, 0f, L);

        // ---- solids
        float rh = P.At(P.Rh, zc);
        float slope = (P.At(P.Rh, zc + 0.25f) - P.At(P.Rh, zc - 0.25f)) / 0.5f;
        float ks = 1f / MathF.Sqrt(1f + slope * slope);
        float ro = Outer(zc);
        float S = MathF.Max(MathF.Max((rh - r) * ks, (r - ro) * ks), MathF.Max(-z - 0.6f, z - L));   // wall runs 0.6 mm into the sacrificial base so no coincident sheet forms at z=0
        // flange (blended into the wall)
        float fS = FlangeS(r, z);
        S = sw ? SMin(S, fS, 3f) : MathF.Min(S, fS);
        // depowdering base ring
        float bd = MathF.Max(MathF.Max(baseIn - r, r - baseOut), MathF.Max(-baseT - z, z - (multi ? 0.6f : 0f)));      // multi-pass: ring slab sits on z = 0, so the base ring runs 0.6 mm into it (no coincident sheet)
        S = MathF.Min(S, bd);
        if (sw)
        {
            if (z > zHeadLo) S = MathF.Min(S, Cav(r, z, head) - wall);
            if (z < inlet.Z0 + inlet.H + 4f) S = MathF.Min(S, Cav(r, z, inlet) - wall);
            // inlet: neck sleeve and boss cylinder, blended
            Vector3 w0 = p - inP;
            if (w0.LengthSquared() < fitR * fitR)
            {
                float neck = ConeCyl(p, inP - inD * 2f, inD, sB0 + 2f, rTube + wall, rTube + wall);
                float boss = CylChamfer(p, inP + inD * sB0, inD, sLs - sB0, rBoss, 0.6f);
                S = SMin(S, MathF.Min(neck, boss), 3f);
            }
            // outlet tube sleeve
            if (z > zOutLo)
                S = MathF.Min(S, MathF.Max(MathF.Min(Capsule(p, oP0, oP1, rTube + wall), Capsule(p, oP1, oP2, rTube + wall)), z - (L + flT + Stock)));      // the sleeve ends at the flange face (it was 2.2 mm proud)
        }
        else
        {
            foreach (var b in bosses)
            {
                S = MathF.Min(S, MathF.Max(CylKeel(p, b.A, b.T, inLen, inBossR, 45f), -z));
                S = MathF.Min(S, CylZ(p, b.X, b.Y, standR, 0f, b.Z + 6f));
            }
        }
        if (multi) foreach (var g in rings) S = MathF.Min(S, RingCav(r, z, g) - (MathF.Max(Closeout, 1f) + ShellMargin));
        if (returnBoss)
        {
            Vector3 d = new(MathF.Cos(outAng * Deg), MathF.Sin(outAng * Deg), 0f);
            S = MathF.Min(S, CylKeel(p, new Vector3(d.X * (waistOut - 2f), d.Y * (waistOut - 2f), retZ), d, retLen + 2f, retR, 45f));
        }
        foreach (var t in tcs) if (MathF.Abs(z - t.Z) < t.BossR + 8f) S = sw ? SMin(S, TcSolid(p, t), 2.5f) : MathF.Min(S, TcSolid(p, t));

        // ---- voids (negative inside)
        float Vg = (r - (z >= L ? Rb - Stock : rh)) * ks;                       // gas path / piston bore
        float Vc = 1e3f;                                                  // coolant
        float Sx = 1e3f;                                                  // wall shell around the ring / port voids (sleeves, blends)
        float Vo = 1e3f;                                                  // everything else (bolts, grooves, taps, pilots, base holes, passages)
        if (sw)
        {
            // channels extended into both rings, then blended into the ring cavities
            float zA = inlet.Z0 + 3f, zB = head.Z0 + 3f;
            if (z > zA - 1f && z < zB + 1f)
            {
                float rf = P.At(P.Rf, zc), rt = P.At(P.Rt, zc);
                float dth = Wrap(th - P.At(P.Phi, zc), pitch) * Deg;
                float u = r - 0.5f * (rf + rt);
                float pr = pitch * Deg;
                float hh = 0.5f * (rt - rf), hw = 0.5f * Wn, rc = MathF.Min(Fillet, 0.45f * MathF.Min(rt - rf, Wn));
                float c = ChannelSection(u, r * dth * HelixCos, hh, hw, rc);
                c = MathF.Min(c, ChannelSection(u, r * (dth - pr) * HelixCos, hh, hw, rc));
                c = MathF.Min(c, ChannelSection(u, r * (dth + pr) * HelixCos, hh, hw, rc));
                Vc = MathF.Max(c, MathF.Max(zA - z, z - zB));
            }
            if (z > zHeadLo) Vc = SMin(Vc, Cav(r, z, head), 1.0f);
            if (z < inlet.Z0 + inlet.H + 4f) Vc = SMin(Vc, Cav(r, z, inlet), 1.0f);
            if (z > zHeadLo || z < inlet.Z0 + inlet.H + 4f)
                Sx = MathF.Min(Sx, Vc - wall);                                  // shell round the blended ring + channel entries (wall = 1.0 mm limit + 0.1 mm margin)
            {
                float rampI = Math.Clamp((inlet.Z0 + inlet.H + 4f - z) / 3f, 0f, 1f), rampH = Math.Clamp((z - (head.Z0 - 4f)) / 3f, 0f, 1f);
                float lm = MathF.Max(rampI, rampH);
                if (lm > 0f) Vc = MathF.Max(Vc, (Liner + LinerMargin * lm) - Vg);   // wall normal to the hot wall: the blend never eats the liner (limit + margin over the ring zones)
            }
            // inlet bore, cone, tube (the tap is the fitting thread; it belongs to the coolant path for CFD)
            Vector3 w0 = p - inP;
            if (w0.LengthSquared() < fitR * fitR)
            {
                float tube = ConeCyl(p, inP - inD * 2f, inD, sTap - 18f + 2f, rTube, rTube);
                float cone = ConeCyl(p, inP + inD * (sTap - 18f), inD, 8f, rTube, rBore);
                float bore = ConeCyl(p, inP + inD * (sTap - 10f), inD, 10.2f, rBore, rBore);
                float tap = ConeCyl(p, inP + inD * sTap, inD, tapDepth + 1f, rTap, rTap);
                float tv = MathF.Min(MathF.Min(tube, cone), MathF.Min(bore, tap));
                float tvc = MathF.Max(tv, (Liner + LinerMargin) - Vg);
                Vc = MathF.Min(Vc, tvc);
                Sx = MathF.Min(Sx, tvc - wall);
            }
            if (z > zOutLo)
            {
                float ov = MathF.Max(SMin(Capsule(p, oP0 - Vector3.Normalize(oP1 - oP0) * 2f, oP1, rTube), Capsule(p, oP1, oP2, rTube), 1.5f), (Liner + LinerMargin) - Vg);
                Vc = MathF.Min(Vc, ov);
                Sx = MathF.Min(Sx, ov - wall);
            }
        }
        else if (!multi && z > zc0 && z < zc1)
        {
            float rf = P.At(P.Rf, zc), rt = P.At(P.Rt, zc);
            float dth = Wrap(th - P.At(P.Phi, zc), pitch) * Deg;
            float u = r - 0.5f * (rf + rt);
            float pr = pitch * Deg;
            float hh = 0.5f * (rt - rf), hw = 0.5f * Wn, rc = MathF.Min(Fillet, 0.45f * MathF.Min(rt - rf, Wn));
            float c = RoundedRect(u, r * dth * HelixCos, hh, hw, rc);
            c = MathF.Min(c, RoundedRect(u, r * (dth - pr) * HelixCos, hh, hw, rc));
            c = MathF.Min(c, RoundedRect(u, r * (dth + pr) * HelixCos, hh, hw, rc));
            Vc = MathF.Max(c, MathF.Max(zc0 - z, z - zc1));
        }
        if (multi)
        {
            float rf = P.At(P.Rf, zc), rt = P.At(P.Rt, zc);
            float a = th - P.At(P.Phi, zc);
            float kf = MathF.Round(a / pitch);
            float u = r - 0.5f * (rf + rt);
            float hh = 0.5f * (rt - rf), hw = 0.5f * Wn, rc = MathF.Min(Fillet, 0.45f * MathF.Min(rt - rf, Wn));
            float c = 1e3f;
            for (int m = -1; m <= 1; m++)
            {
                float km = kf + m;
                int leg = (((int)km % N + N) % N) % Pg;
                float cc = RoundedRect(u, r * (a - km * pitch) * Deg * HelixCos, hh, hw, rc);
                cc = MathF.Max(cc, MathF.Max(zlo[leg] - pickR - z, z - (zhi[leg] + pickR)));
                c = MathF.Min(c, cc);
            }
            Vc = MathF.Min(Vc, c);
            foreach (var g in rings)
            {
                Vc = MathF.Min(Vc, RingCav(r, z, g));
                Vc = MathF.Min(Vc, Pickup(r, th, z, g));
            }
        }
        if (!multi && !sw)
        {
            float rf = P.At(P.Rf, zc);
            float dr = MathF.Max(rf - r, r - rf - Hr);
            Vc = MathF.Min(Vc, MathF.Max(dr, MathF.Max(zaI - z, z - zbI)));
            Vc = MathF.Min(Vc, MathF.Max(dr, MathF.Max(zaO - z, z - zbO)));
        }
        if (mode == 1) return Vc;
        // flange: stud holes (tapped, blind from the face), local seal grooves
        if (sw)
        {
            if (z > zFlLo)
            {
                Vo = MathF.Min(Vo, BoltTap(x, y, z));
                // O-ring groove around the transfer port on the flange face
                float sealR0 = rTube + 1.1f;
                Vo = MathF.Min(Vo, AnnulusZ(p, oP1.X, oP1.Y, sealR0, sealR0 + pasSealW, L + flT - pasSealD, L + flT + 1f));
                // vertical feed into the base plate is in the plates; here the port ends in a Ø port at the face
                // ignition / pressure passages: vertical at r = pasR above, inclined 45 deg into the gas path below the face
                void Pas(float ang, float R)
                {
                    Vector3 a = new(pasR * MathF.Cos(ang * Deg), pasR * MathF.Sin(ang * Deg), L + flT + 0.5f);
                    Vector3 b = new(pasRin * MathF.Cos(ang * Deg), pasRin * MathF.Sin(ang * Deg), L + pasZin);
                    Vector3 d = b - a; float len = d.Length(); d /= len;
                    Vo = MathF.Min(Vo, Cyl(pp, a, d, len + 1.2f, R));
                    Vo = MathF.Min(Vo, AnnulusZ(pp, a.X, a.Y, R + 1.1f, R + 1.1f + pasSealW, L + flT - pasSealD, L + flT + 1f));
                }
                Pas(igAng, pasIgR);
                foreach (float a in ptAng) Pas(a, pasPtR);
            }
        }
        else
        {
            float dth = Wrap(th - boltPh, 360f / boltN) * Deg;
            float lx = r * MathF.Cos(dth) - pcdR, ly = r * MathF.Sin(dth);
            float bh = MathF.Sqrt(lx * lx + ly * ly) - boltR;
            Vo = MathF.Min(Vo, MathF.Max(bh, MathF.Max((L - 15f) - z, z - (L + flT + 1f))));
            float gr = MathF.Abs(r - (Rb + 3.5f)) - 1.2f;
            Vo = MathF.Min(Vo, MathF.Max(gr, MathF.Max((L + flT - 1.4f) - z, z - (L + flT + 1f))));
            float ca = MathF.Cos(outAng * Deg), sa = MathF.Sin(outAng * Deg);
            float xl = x * ca + y * sa, yl = -x * sa + y * ca;
            float vp = MathF.Sqrt((xl - outRp) * (xl - outRp) + yl * yl) - portR;
            if (!returnBoss) Vc = MathF.Min(Vc, MathF.Max(vp, MathF.Max(outPortZ0 - z, z - (L + 4.5f))));
            float sx = MathF.Max(Rb - 0.5f - xl, xl - (outRp + portR));
            Vo = MathF.Min(Vo, MathF.Max(MathF.Max(sx, MathF.Abs(yl) - slotHalf), MathF.Max((L + 4f) - z, z - (L + flT + 1f))));
            foreach (var b in bosses)
            {
                Vc = MathF.Min(Vc, Cyl(p, b.A, b.T, inLen + 1f, inBoreR));
                Vc = MathF.Min(Vc, Cyl(p, b.A + b.T * (inLen - inTapDepth), b.T, inTapDepth + 1f, inTapR));
                Vc = MathF.Min(Vc, CylZ(p, b.X, b.Y, portR, b.ZRing, b.Z));
            }
            if (returnBoss)
            {
                Vector3 d = new(MathF.Cos(outAng * Deg), MathF.Sin(outAng * Deg), 0f);
                Vector3 a0 = new(d.X * outRp, d.Y * outRp, retZ);
                float full = waistOut - 2f + retLen + 2f - outRp;
                Vc = MathF.Min(Vc, Cyl(p, a0, d, full + 1f, retPassR));
                Vc = MathF.Min(Vc, Cyl(p, a0 + d * (full - retTapDepth), d, retTapDepth + 1f, retTapR));
            }
        }
        // base ring holes
        {
            float dth = Wrap(th - boltPh, 360f / baseHoles) * Deg;
            float lx = r * MathF.Cos(dth) - baseHoleRad, ly = r * MathF.Sin(dth);
            Vo = MathF.Min(Vo, MathF.Max(MathF.Sqrt(lx * lx + ly * ly) - baseHoleR, MathF.Max(-baseT - 1f - z, z - 1f)));
        }
        foreach (var t in tcs) if (MathF.Abs(z - t.Z) < t.BossR + 10f) Vo = MathF.Min(Vo, TcVoid(p, t));

        if (sw) S = MathF.Min(S, MathF.Max(Sx, z - (L + flT + Stock)));
        float V = MathF.Min(Vg, MathF.Min(Vc, Vo));
        float F = MathF.Max(S, -V);
        if (multi)
            foreach (var b in bosses)
                foreach (var g in rings)
                    if (!g.Hi && b.RingIdx >= 0 && g.Zp > b.ZRing)
                    {
                        float dxy = MathF.Sqrt((x - b.X) * (x - b.X) + (y - b.Y) * (y - b.Y));
                        float tube = MathF.Max(MathF.Max(dxy - (portR + Closeout), portR - dxy), MathF.Max(g.Z0 - Closeout - 0.5f - z, z - (g.Z0 + g.H1 + Closeout + 0.5f)));
                        F = MathF.Min(F, tube);
                    }
        return F;
    }

    Vector3 TcDir(Tc t) => new(MathF.Cos(t.Ang * Deg), MathF.Sin(t.Ang * Deg), 0f);

    /// <summary>Conical TC boss: 45 degree flanks (self-supporting), flat spot face at the tip, tip radius BossR.</summary>
    float TcSolid(Vector3 p, Tc t)
    {
        float rBase = P.At(P.Rt, t.Z) + Closeout - 1.5f;
        float rTip = P.At(P.Rt, t.Z) + Closeout + t.BossH;
        Vector3 d = TcDir(t);
        Vector3 a = new(d.X * rBase, d.Y * rBase, t.Z);
        float len = rTip - rBase;
        float s = Vector3.Dot(p - a, d);
        float q = (p - a - d * s).Length();
        float R = t.BossR + (len - Math.Clamp(s, 0f, len));       // radius grows 1:1 toward the wall (45 degree flank)
        return MathF.Max(q - R, MathF.Max(-s, s - len));
    }

    float TcVoid(Vector3 p, Tc t)
    {
        Vector3 d = TcDir(t);
        float top = P.At(P.Rt, t.Z) + Closeout + t.BossH;
        float rfl = P.At(P.Rf, t.Z);
        float rTarget = t.Wet ? rfl + 0.2f : rfl;
        Vector3 tapStart = new(d.X * (top - t.Depth), d.Y * (top - t.Depth), t.Z);
        float v = Cyl(p, tapStart, d, t.Depth + 1f, t.TapR);
        Vector3 pil = new(d.X * rTarget, d.Y * rTarget, t.Z);
        return MathF.Min(v, Cyl(p, pil, d, (top - t.Depth) - rTarget + 0.3f, t.PilotR));
    }
}

/// <summary>Coolant volume of the chamber as a solid (channels, rings, ports): for CFD and fluid renders.</summary>
public sealed class ChamberFluid(Chamber c) : IImplicit
{
    public float fSignedDistance(in Vector3 p) => c.Coolant(p);
}

public sealed class ChamberFluidCfd(Chamber c, float zIn, float zHead) : IImplicit
{
    public float fSignedDistance(in Vector3 p) => c.CoolantCfd(p, zIn, zHead);
}
