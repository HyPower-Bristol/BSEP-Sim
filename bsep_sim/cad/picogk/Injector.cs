using System.Numerics;
using PicoGK;
using static Bsep.Sdf;

namespace Bsep;

/// <summary>
/// Injector stack, machined 316L as E4 (INJ base/mid/top): base plate (IPA side: plug in the chamber bore, IPA swirl
/// chambers, plenum, islands), mid plate (LOx posts with swirl chambers and nozzles, LOx plenum), top plate (LOx inlet,
/// igniter and PT/TC taps). Element geometry is BSEP's swirler table; stack heights are derived here (Stack).
/// w = z - L is the height above the injector face.
/// </summary>
public sealed class Stack
{
    public readonly int NEl, NIn_L, NIn_I;
    public readonly float PcdR, PhaseDeg, TPost, PlenumR, PlugT, PlateFlange;
    // LOx
    public readonly float RnL, RvcL, RinL, rinL, LnL_bsep, LvcL;
    // IPA
    public readonly float RnI, RvcI, RinI, rinI, LnI, LvcI;
    // stack levels (w)
    public readonly float WC0I, WC1I, WIni, IslandR, WIslandTop, WPf, WTop, PostR, TubeR;
    public readonly float WLf, WN1L, WC0L, WC1L, WInl, WMt, TopT, TopZ;
    public readonly float LoxNozzleStraight;
    public readonly float IgR, IgAng, IgTapR, IgPassR, PtR, PtTapR;
    public readonly float[] PtAng;
    public readonly float BoltR, BoltPcd, LobeR, WaistR, BoltPh; public readonly int BoltN;
    public readonly float LoxBossR, LoxTapR, LoxTapDepth, LoxBoreR, TapDepth18;
    public readonly float RbPlug, OutAng, SlotHalf, OutRp, Rf, ExitR, ExitAng, FeedR, GalZ, GalR, PlenumSealW, PassSealD, HexAF;
    public readonly bool Swept;

    public Stack(Params p, float rb)
    {
        var inj = p.Obj("injector");
        NEl = p.I("injector", "n_el"); PcdR = p.F("injector", "pcd_r"); PhaseDeg = p.F("injector", "phase_deg");
        TPost = p.F("injector", "t_post"); PlenumR = p.F("injector", "plenum_R"); PlugT = p.F("injector", "plug_t");
        RnL = p.F("injector", "lox", "R_n"); RvcL = p.F("injector", "lox", "R_vc"); RinL = p.F("injector", "lox", "R_in");
        rinL = p.F("injector", "lox", "r_in"); NIn_L = p.I("injector", "lox", "n_in"); LnL_bsep = p.F("injector", "lox", "l_n");
        RnI = p.F("injector", "ipa", "R_n"); RvcI = p.F("injector", "ipa", "R_vc"); RinI = p.F("injector", "ipa", "R_in");
        rinI = p.F("injector", "ipa", "r_in"); NIn_I = p.I("injector", "ipa", "n_in"); LnI = p.F("injector", "ipa", "l_n");
        LvcL = 4f * rinL; LvcI = 4f * rinI;
        PostR = RnL + TPost; TubeR = RvcL + TPost;
        // IPA stage: nozzle (BSEP l_n), 45 deg cone to the vortex chamber, chamber, island wall 0.8
        WC0I = LnI + (RvcI - RnI);
        WC1I = WC0I + LvcI; WIni = WC0I + 0.5f * LvcI;
        IslandR = RvcI + 0.8f; WIslandTop = WC1I + 0.8f;
        WPf = WIni - rinI - 0.5f;
        PlugT = p.F("injector", "plug_t"); PlateFlange = p.F("injector", "plate_flange_t");
        WTop = MathF.Max(WIslandTop, PlugT + PlateFlange);
        // LOx stage above the IPA plenum roof
        WLf = WTop + 1.2f; WC0L = WLf; WN1L = WC0L - (RvcL - RnL); WC1L = WC0L + LvcL; WInl = WC0L + 0.5f * LvcL;
        LoxNozzleStraight = WN1L;
        WMt = WC1L + TPost + 2.0f;
        TopT = p.F("injector", "top_t");
        TopZ = WMt + TopT;
        Swept = p.Has("swept");
        IgTapR = p.F("igniter", "tap_d") / 2f; IgPassR = p.F("igniter", "passage_d") / 2f;
        PtTapR = p.F("ports18", "tap_d") / 2f; TapDepth18 = p.F("ports18", "thread_depth");
        if (Swept)
        {
            var ps = p.Obj("swept", "passages");
            IgR = ps.GetProperty("r").GetSingle(); IgAng = ps.GetProperty("ig_ang").GetSingle();
            IgPassR = ps.GetProperty("ig_d").GetSingle() / 2f; PtR = ps.GetProperty("pt_d").GetSingle() / 2f;
            PtAng = ps.GetProperty("pt_ang").EnumerateArray().Select(v => v.GetSingle()).ToArray();
            ExitR = p.F("swept", "r_exit"); ExitAng = p.F("swept", "exit_ang"); FeedR = 2.5f; GalR = 2.0f;
            GalZ = PlugT + 3.0f; PlenumSealW = 2.4f; PassSealD = ps.GetProperty("seal_d").GetSingle();
        }
        else { IgR = 19.0f; IgAng = 180f; PtR = 1.0f; PtAng = new float[] { 60f, 300f }; }
        Rf = p.F("flange", "R_f"); HexAF = p.Has("injector", "lox_hex_af") ? p.F("injector", "lox_hex_af") : 0f;
        BoltR = p.F("flange", "bolt_d") / 2f; BoltPcd = p.F("flange", "pcd_r"); LobeR = p.F("flange", "lobe_R");
        WaistR = p.F("flange", "waist_R"); BoltPh = p.F("flange", "phase"); BoltN = p.I("flange", "n");
        LoxBossR = 11.5f; LoxTapR = (p.Has("injector", "lox_tap_d") ? p.F("injector", "lox_tap_d") : p.F("inlet", "tap_d")) / 2f; LoxTapDepth = p.Has("injector", "lox_tap_depth") ? p.F("injector", "lox_tap_depth") : p.F("inlet", "tap_depth"); LoxBoreR = p.F("injector", "lox_inlet_d") / 2f;
        RbPlug = rb - 0.1f;
        OutAng = p.F("ring", "outlet_angle"); SlotHalf = 5f;
        OutRp = p.F("ring", "outlet_r");
    }

    // element-local frame: returns (rho, x', y') for the nearest element
    public (float rho, float lx, float ly) Local(float x, float y)
    {
        float r = MathF.Sqrt(x * x + y * y);
        float th = MathF.Atan2(y, x) / Deg;
        float dth = Wrap(th - PhaseDeg, 360f / NEl) * Deg;
        float lx = r * MathF.Cos(dth) - PcdR, ly = r * MathF.Sin(dth);
        return (MathF.Sqrt(lx * lx + ly * ly), lx, ly);
    }

    public float FlangeOutline(float x, float y)
    {
        float r = MathF.Sqrt(x * x + y * y);
        float th = MathF.Atan2(y, x) / Deg;
        float dth = Wrap(th - BoltPh, 360f / BoltN) * Deg;
        float lx = r * MathF.Cos(dth) - BoltPcd, ly = r * MathF.Sin(dth);
        return SMin(r - WaistR, MathF.Sqrt(lx * lx + ly * ly) - LobeR, 6f);
    }

    public float BoltHole(float x, float y)
    {
        float r = MathF.Sqrt(x * x + y * y);
        float th = MathF.Atan2(y, x) / Deg;
        float dth = Wrap(th - BoltPh, 360f / BoltN) * Deg;
        float lx = r * MathF.Cos(dth) - BoltPcd, ly = r * MathF.Sin(dth);
        return MathF.Sqrt(lx * lx + ly * ly) - BoltR;
    }

    /// <summary>Tangential inlets of one swirler in the element frame: n passages of radius rin, axis tangent at Rin, ending in the chamber.</summary>
    public static float Inlets(float lx, float ly, float w, int n, float Rin, float rin, float Rvc, float wIn, float wall)
    {
        float d = float.MaxValue;
        float lb = MathF.Sqrt(MathF.Max(Rvc * Rvc - Rin * Rin, 0f)) + wall + 1.0f;
        for (int m = 0; m < n; m++)
        {
            float psi = (360f * m / n) * Deg;
            Vector3 t = new(-MathF.Sin(psi), MathF.Cos(psi), 0f);
            Vector3 c = new(Rin * MathF.Cos(psi), Rin * MathF.Sin(psi), wIn);
            Vector3 a = c - t * lb;
            d = MathF.Min(d, Cyl(new Vector3(lx, ly, w), a, t, lb + 0.3f, rin));
        }
        return d;
    }
}

public sealed class BasePlate : IImplicit
{
    readonly Stack S; readonly float L, rb;
    public BBox3 Bounds { get; }
    public BasePlate(Params p, Stack s) { S = s; L = p.F("length"); rb = S.RbPlug; float e = S.Rf + 2f;
        Bounds = new BBox3(new Vector3(-e, -e, L - 1f), new Vector3(e, e, L + S.WTop + 1f)); }

    public float fSignedDistance(in Vector3 p)
    {
        float w = p.Z - L, x = p.X, y = p.Y, r = MathF.Sqrt(x * x + y * y);
        var (rho, lx, ly) = S.Local(x, y);
        // solids
        float plug = MathF.Max(r - rb, MathF.Max(-w, w - S.PlugT));
        float fl = Disc(r, w, S.Rf, S.PlugT - 0.01f, S.WTop, 0.4f);
        float sol = MathF.Min(plug, fl);
        // voids
        float v = float.MaxValue;
        float pocket = MathF.Max(r - S.PlenumR, MathF.Max(S.WPf - w, w - S.WTop - 1f));
        float island = MathF.Max(rho - S.IslandR, w - S.WIslandTop);
        v = MathF.Min(v, MathF.Max(pocket, -island));
        // IPA nozzle, 45 deg cone, vortex chamber, hole for the post above it
        v = MathF.Min(v, MathF.Max(rho - S.RnI, MathF.Max(-1f - w, w - S.LnI)));
        v = MathF.Min(v, MathF.Max(rho - (S.RnI + (w - S.LnI)), MathF.Max(S.LnI - w, w - S.WC0I)));
        v = MathF.Min(v, MathF.Max(rho - S.RvcI, MathF.Max(S.WC0I - w, w - S.WC1I)));
        v = MathF.Min(v, MathF.Max(rho - (S.PostR + 0.05f), MathF.Max(S.WC1I - 0.01f - w, w - S.WTop - 1f)));
        v = MathF.Min(v, Stack.Inlets(lx, ly, w, S.NIn_I, S.RinI, S.rinI, S.RvcI, S.WIni, 0.8f));
        float ca = MathF.Cos(S.OutAng * Deg), sa = MathF.Sin(S.OutAng * Deg);
        float xl = x * ca + y * sa, yl = -x * sa + y * ca;
        if (S.Swept)
        {
            // fuel transfer: vertical feed at the chamber port, then a radial gallery into the plenum (no slot, no groove crossing)
            float dfd = MathF.Sqrt((xl - S.ExitR) * (xl - S.ExitR) + yl * yl) - S.FeedR;
            v = MathF.Min(v, MathF.Max(dfd, MathF.Max(S.PlugT - 0.6f - w, w - (S.GalZ + S.GalR))));
            float dg = MathF.Sqrt(yl * yl + (w - S.GalZ) * (w - S.GalZ)) - S.GalR;
            v = MathF.Min(v, MathF.Max(dg, MathF.Max(S.PlenumR - 1.5f - xl, xl - S.ExitR)));
            // O-ring grooves on the top face: around the IPA plenum, around each passage
            v = MathF.Min(v, AnnulusZ(new Vector3(x, y, w), 0f, 0f, S.PlenumR + 1.2f, S.PlenumR + 1.2f + S.PlenumSealW, S.WTop - S.PassSealD, S.WTop + 1f));
            PassSeals(S, x, y, w, S.WTop, ref v);
        }
        else
            v = MathF.Min(v, MathF.Max(MathF.Max(13.0f - xl, xl - (S.OutRp + 4f)), MathF.Max(MathF.Abs(yl) - S.SlotHalf, MathF.Max(4f - w, w - 8f))));
        // piston-seal groove on the plug
        v = MathF.Min(v, MathF.Max(MathF.Max(rb - 1.4f - r, r - rb - 0.5f), MathF.Max(3f - w, w - 5.4f)));
        // bolts, igniter passage, PT/TC passages (axial, from the top plate down to the face)
        v = MathF.Min(v, MathF.Max(S.BoltHole(x, y), MathF.Max(S.PlugT - 0.5f - w, w - S.WTop - 1f)));
        v = MathF.Min(v, Axial(x, y, w, S.IgR, S.IgAng, S.IgPassR, -1f, S.WTop + 1f));
        foreach (float a in S.PtAng) v = MathF.Min(v, Axial(x, y, w, S.IgR, a, S.PtR, -1f, S.WTop + 1f));
        return MathF.Max(sol, -v);
    }

    internal static void PassSeals(Stack S, float x, float y, float w, float wTop, ref float v)
    {
        var pw = new Vector3(x, y, w);
        float m = v;
        float cx = S.IgR * MathF.Cos(S.IgAng * Deg), cy = S.IgR * MathF.Sin(S.IgAng * Deg);
        m = MathF.Min(m, AnnulusZ(pw, cx, cy, S.IgPassR + 1.1f, S.IgPassR + 1.1f + S.PlenumSealW, wTop - S.PassSealD, wTop + 1f));
        foreach (float a in S.PtAng)
            m = MathF.Min(m, AnnulusZ(pw, S.IgR * MathF.Cos(a * Deg), S.IgR * MathF.Sin(a * Deg), S.PtR + 1.1f, S.PtR + 1.1f + S.PlenumSealW, wTop - S.PassSealD, wTop + 1f));
        v = m;
    }

    internal static float Axial(float x, float y, float w, float rad, float angDeg, float R, float w0, float w1)
    {
        float cx = rad * MathF.Cos(angDeg * Deg), cy = rad * MathF.Sin(angDeg * Deg);
        float d = MathF.Sqrt((x - cx) * (x - cx) + (y - cy) * (y - cy)) - R;
        return MathF.Max(d, MathF.Max(w0 - w, w - w1));
    }
}

public sealed class MidPlate : IImplicit
{
    readonly Stack S; readonly float L;
    public BBox3 Bounds { get; }
    public MidPlate(Params p, Stack s) { S = s; L = p.F("length"); float e = S.Rf + 2f;
        Bounds = new BBox3(new Vector3(-e, -e, L - 1f), new Vector3(e, e, L + S.WMt + 1f)); }

    public float fSignedDistance(in Vector3 p)
    {
        float w = p.Z - L, x = p.X, y = p.Y, r = MathF.Sqrt(x * x + y * y);
        var (rho, lx, ly) = S.Local(x, y);
        float fl = Disc(r, w, S.Rf, S.WTop, S.WMt, 0.4f);
        float post = MathF.Max(rho - S.PostR, MathF.Max(-0.0f - w, w - (S.WTop + 0.3f)));      // hangs below the plate into the IPA stage; 0.3 mm overlap into the plate so no voxel layer lands on the shared face
        float sol = MathF.Min(fl, post);
        float v = float.MaxValue;
        // LOx plenum pocket (open at the top) around the tubes
        float tube = MathF.Max(rho - S.TubeR, w - (S.WC1L + S.TPost));
        float pocket = MathF.Max(r - S.PlenumR, MathF.Max(S.WLf - w, w - S.WMt - 1f));
        v = MathF.Min(v, MathF.Max(pocket, -tube));
        // LOx nozzle (straight), 45 deg cone, vortex chamber, inlets
        v = MathF.Min(v, MathF.Max(rho - S.RnL, MathF.Max(-1f - w, w - S.WN1L)));
        v = MathF.Min(v, MathF.Max(rho - (S.RnL + (w - S.WN1L)), MathF.Max(S.WN1L - w, w - S.WC0L)));
        v = MathF.Min(v, MathF.Max(rho - S.RvcL, MathF.Max(S.WC0L - w, w - S.WC1L)));
        v = MathF.Min(v, Stack.Inlets(lx, ly, w, S.NIn_L, S.RinL, S.rinL, S.RvcL, S.WInl, S.TPost));
        v = MathF.Min(v, MathF.Max(S.BoltHole(x, y), MathF.Max(S.WTop - 1f - w, w - S.WMt - 1f)));
        if (S.Swept)
        {
            v = MathF.Min(v, AnnulusZ(new Vector3(x, y, w), 0f, 0f, S.PlenumR + 1.2f, S.PlenumR + 1.2f + S.PlenumSealW, S.WMt - S.PassSealD, S.WMt + 1f));
            BasePlate.PassSeals(S, x, y, w, S.WMt, ref v);
        }
        v = MathF.Min(v, BasePlate.Axial(x, y, w, S.IgR, S.IgAng, S.IgPassR, S.WTop - 1f, S.WMt + 1f));
        foreach (float a in S.PtAng) v = MathF.Min(v, BasePlate.Axial(x, y, w, S.IgR, a, S.PtR, S.WTop - 1f, S.WMt + 1f));
        return MathF.Max(sol, -v);
    }
}

public sealed class TopPlate : IImplicit
{
    readonly Stack S; readonly float L;
    public BBox3 Bounds { get; }
    readonly float top, bossTop;
    public TopPlate(Params p, Stack s) { S = s; L = p.F("length"); float e = S.Rf + 2f;
        top = S.TopZ; bossTop = top + 12f;
        Bounds = new BBox3(new Vector3(-e, -e, L + S.WMt - 1f), new Vector3(e, e, L + bossTop + 1f)); }

    public float fSignedDistance(in Vector3 p)
    {
        float w = p.Z - L, x = p.X, y = p.Y, r = MathF.Sqrt(x * x + y * y);
        float fl = Disc(r, w, S.Rf, S.WMt, top, 0.4f);
        float boss = S.HexAF > 0f ? HexZ(new Vector3(x, y, w), 0f, 0f, 0.5f * S.HexAF, top - 0.01f, bossTop) : MathF.Max(r - S.LoxBossR, MathF.Max(top - 0.01f - w, w - bossTop));
        float sol = MathF.Min(fl, boss);
        float v = float.MaxValue;
        v = MathF.Min(v, MathF.Max(r - S.LoxBoreR, MathF.Max(S.WMt - 1f - w, w - bossTop - 1f)));            // LOx bore into the pocket
        v = MathF.Min(v, MathF.Max(r - S.LoxTapR, MathF.Max(bossTop - S.LoxTapDepth - w, w - bossTop - 1f))); // 1/2 BSPP tap
        v = MathF.Min(v, MathF.Max(S.BoltHole(x, y), MathF.Max(S.WMt - 1f - w, w - top - 1f)));
        v = MathF.Min(v, BasePlate.Axial(x, y, w, S.IgR, S.IgAng, S.IgPassR, S.WMt - 1f, top + 1f));
        v = MathF.Min(v, BasePlate.Axial(x, y, w, S.IgR, S.IgAng, S.IgTapR, top - 11f, top + 1f));            // 1/4 BSPP igniter tap
        foreach (float a in S.PtAng)
        {
            v = MathF.Min(v, BasePlate.Axial(x, y, w, S.IgR, a, S.PtR, S.WMt - 1f, top + 1f));
            v = MathF.Min(v, BasePlate.Axial(x, y, w, S.IgR, a, S.PtTapR, top - S.TapDepth18, top + 1f));
        }
        return MathF.Max(sol, -v);
    }
}
