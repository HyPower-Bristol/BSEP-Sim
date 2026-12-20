using System.Globalization;
using System.Numerics;
using System.Text.Json;
using E5;
using PicoGK;

// E5 thrust-chamber assembly as PicoGK voxel bodies, driven by params/<option>.json (tools/e5_picogk_params.py).
//   build.sh run A -- --voxel 0.3 --export [--bodies chamber,base,mid,top] [--shot] [--keep]
string paramsPath = "", outDir = "out";
float voxel = 0.3f;
bool export = false, shot = false, keep = false, cut = false; float cutz = float.NaN; float winLo = float.NaN, winHi = float.NaN; string winName = ""; float fzIn = float.NaN, fzHead = float.NaN;
string bodies = "chamber,base,mid,top";
for (int i = 0; i < args.Length; i++)
{
    switch (args[i])
    {
        case "--params": paramsPath = args[++i]; break;
        case "--out": outDir = args[++i]; break;
        case "--voxel":
            if (!float.TryParse(args[++i], NumberStyles.Float, CultureInfo.InvariantCulture, out voxel) || voxel < 0.04f || voxel > 2f)
            { Console.WriteLine("--voxel needs 0.04..2 mm"); return 2; }
            break;
        case "--export": export = true; break;
        case "--shot": shot = true; break;
        case "--keep": keep = true; break;
        case "--cut": cut = true; break;
        case "--cutz": cutz = float.Parse(args[++i], CultureInfo.InvariantCulture); break;
        case "--fclip": { var q = args[++i].Split(','); fzIn = float.Parse(q[0], CultureInfo.InvariantCulture); fzHead = float.Parse(q[1], CultureInfo.InvariantCulture); break; }
        case "--win": { var q = args[++i].Split(','); winLo = float.Parse(q[0], CultureInfo.InvariantCulture); winHi = float.Parse(q[1], CultureInfo.InvariantCulture); winName = q[2]; break; }
        case "--bodies": bodies = args[++i]; break;
        default: Console.WriteLine($"unrecognised argument {args[i]}"); return 2; }
}
if (paramsPath == "" || !File.Exists(paramsPath)) { Console.WriteLine("--params <file> required"); return 2; }
int exitCode = 0;

void Task()
{
    try
    {
        var P = new Params(paramsPath);
        string opt = P.S("option");
        Directory.CreateDirectory(outDir);
        var chamber = new Chamber(P);
        var stack = new Stack(P, chamber.Rb);
        var report = new Dictionary<string, object>
        {
            ["option"] = opt, ["voxel_mm"] = voxel,
            ["lox_nozzle_straight_mm"] = stack.LoxNozzleStraight, ["lox_nozzle_bsep_l_n_mm"] = stack.LnL_bsep,
            ["stack_w"] = new Dictionary<string, float> { ["WC0I"] = stack.WC0I, ["WC1I"] = stack.WC1I, ["WPf"] = stack.WPf, ["WTop"] = stack.WTop,
                ["WLf"] = stack.WLf, ["WC0L"] = stack.WC0L, ["WC1L"] = stack.WC1L, ["WMt"] = stack.WMt, ["TopZ"] = stack.TopZ },
        };
        var bodyList = new List<(string name, IImplicit f, BBox3 bb)>();
        foreach (var b in bodies.Split(','))
        {
            switch (b.Trim())
            {
                case "chamber": bodyList.Add(("chamber", chamber, chamber.Bounds)); break;
                case "fluidcfd": bodyList.Add(("fluid_cfd", new ChamberFluidCfd(chamber, fzIn, fzHead), chamber.Bounds)); break;
                case "fluid": bodyList.Add(("fluid", new ChamberFluid(chamber), chamber.Bounds)); break;
                case "base": { var f = new BasePlate(P, stack); bodyList.Add(("base_plate", f, f.Bounds)); break; }
                case "mid": { var f = new MidPlate(P, stack); bodyList.Add(("mid_plate", f, f.Bounds)); break; }
                case "top": { var f = new TopPlate(P, stack); bodyList.Add(("top_plate", f, f.Bounds)); break; }
                default: throw new ArgumentException($"unknown body {b}");
            }
        }
        var vols = new Dictionary<string, object>();
        foreach (var (name, f, bb) in bodyList)
        {
            var t0 = DateTime.Now;
            IImplicit ff = cut ? new HalfCut(f, 0.031f, false) : !float.IsNaN(cutz) ? new HalfCut(f, cutz, true) : f;
            string suffix = cut ? "_cut" : !float.IsNaN(cutz) ? "_cutz" : "";
            BBox3 vb = bb;
            if (!float.IsNaN(winLo))
            {
                bool zc = winName.StartsWith("z");
                ff = new Slab(zc ? f : new HalfCut(f, 0.031f, false), winLo, winHi);
                suffix = (zc ? "_cutz_" : "_cut_") + winName;
                vb = new BBox3(new Vector3(bb.vecMin.X, bb.vecMin.Y, winLo), new Vector3(bb.vecMax.X, zc ? bb.vecMax.Y : 0.031f + 0.5f, winHi));
            }
            var vox = new Voxels(ff, vb);
            using Mesh msh = vox.mshAsMesh();
            double v6 = 0;
            for (int t = 0; t < msh.nTriangleCount(); t++)
            {
                msh.GetTriangle(t, out Vector3 a, out Vector3 b2, out Vector3 c);
                v6 += Vector3.Dot(a, Vector3.Cross(b2, c));
            }
            double vol = Math.Abs(v6 / 6.0);
            BBox3 mb = msh.oBoundingBox();
            Library.Log($"{name}: {msh.nTriangleCount()} triangles, volume {vol / 1000:F2} cm3, {(DateTime.Now - t0).TotalSeconds:F0} s");
            vols[name] = new Dictionary<string, object> { ["volume_mm3"] = vol, ["triangles"] = msh.nTriangleCount(),
                ["bbox_min"] = new[] { mb.vecMin.X, mb.vecMin.Y, mb.vecMin.Z }, ["bbox_max"] = new[] { mb.vecMax.X, mb.vecMax.Y, mb.vecMax.Z } };
            if (export)
            {
                string path = Path.Combine(outDir, $"E5_{opt}_{name}{suffix}.stl");
                msh.SaveToStlFile(path);
                Library.Log($"exported {path}");
            }
            if (shot) { Library.oViewer().Add(vox, 0); }
        }
        report["bodies"] = vols;
        if (!cut && float.IsNaN(cutz) && float.IsNaN(winLo)) File.WriteAllText(Path.Combine(outDir, $"E5_{opt}_build_{string.Join("-", bodyList.Select(b => b.name))}.json"), JsonSerializer.Serialize(report, new JsonSerializerOptions { WriteIndented = true }));
    }
    catch (Exception e)
    {
        exitCode = 1;
        Library.Log("BUILD FAILED");
        Library.Log(e.ToString());
    }
}

Library.Go(voxel, Task, bEndAppWithTask: !keep);
return exitCode;

/// <summary>Keeps y &lt;= y0 (or z &lt;= y0 when alongZ): watertight cutaway for section renders (offset off the voxel plane).</summary>
sealed class HalfCut(IImplicit inner, float v0, bool alongZ) : IImplicit
{
    public float fSignedDistance(in Vector3 p) => MathF.Max(inner.fSignedDistance(p), (alongZ ? p.Z : p.Y) - v0);
}

/// <summary>Keeps lo &lt;= z &lt;= hi: window for high-resolution section views.</summary>
sealed class Slab(IImplicit inner, float lo, float hi) : IImplicit
{
    public float fSignedDistance(in Vector3 p) => MathF.Max(inner.fSignedDistance(p), MathF.Max(lo - p.Z, p.Z - hi));
}
