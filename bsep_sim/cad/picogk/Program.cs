using System.Globalization;
using System.Numerics;
using System.Text.Json;
using Bsep;
using PicoGK;

// bsepcad --params P.json --part NAME --out DIR --voxel 0.1 [--window a,b] [--tag finish]
//   parts: coupon_ring, plate, jacket_chamber, jacket_nozzle, head_ring, exit_ring, flange, injector_face, injector_posts, assembly
string paramsPath = "", part = "", outDir = "out", tag = "", withParts = "", addStl = "", cutStl = ""; float voxel = 0.2f; float wlo = 0.01f, whi = 20.01f;
for (int i = 0; i < args.Length; i++)
{
    switch (args[i])
    {
        case "--params": paramsPath = args[++i]; break;
        case "--part": part = args[++i]; break;
        case "--out": outDir = args[++i]; break;
        case "--tag": tag = args[++i]; break;
        case "--add": addStl = args[++i]; break;
        case "--cut": cutStl = args[++i]; break;
        case "--with": withParts = args[++i]; break;
        case "--voxel":
            if (!float.TryParse(args[++i], NumberStyles.Float, CultureInfo.InvariantCulture, out voxel) || voxel < 0.03f || voxel > 2f) { Console.WriteLine("--voxel needs 0.03..2 mm"); return 2; }
            break;
        case "--window": { var q = args[++i].Split(','); wlo = float.Parse(q[0], CultureInfo.InvariantCulture); whi = float.Parse(q[1], CultureInfo.InvariantCulture); break; }
        default: Console.WriteLine($"unrecognised argument {args[i]}"); return 2;
    }
}
if (paramsPath == "" || !File.Exists(paramsPath) || part == "") { Console.WriteLine("--params <file> and --part <name> required"); return 2; }
int exitCode = 0;

const float Seam = 0.3f;   // mm: joined bodies overlap by this much so a voxel layer never lands exactly on the shared face
IPart[] Parts(Model M, Wall W, string name, bool asm = false)
{
    float zc0 = M.Zc0, L = W.Length, xt = W.XThroat;
    bool rings = M.Has("parts", "head_ring");
    // channels end inside the ring cavities (the middle of each ring) when the rings are present; a standalone jacket lets them run out of both cut faces
    float chLo = rings && asm ? 0.5f * (M.F("parts", "head_ring", "za") + M.F("parts", "head_ring", "zb")) : -1f;
    float chHi = rings && asm ? 0.5f * (M.F("parts", "exit_ring", "za") + M.F("parts", "exit_ring", "zb")) : L + 1f;
    bool o = W.Outer;      // rings outside the closeout: the channels end by themselves (Wall.Channels) and open into the rings through slots
    if (o) { chLo = -2f * W.Past - 1f; chHi = L + 1f; }
    switch (name)
    {
        case "coupon_ring": return new IPart[] { new Jacket("coupon_ring", M, W, wlo, whi, -wlo, wlo, whi) };
        case "plate": return new IPart[] { new Plate("plate", M.F("parts", "plate", "R"), M.F("parts", "plate", "t"), M.F("parts", "plate", "bore_r"), M.F("parts", "plate", "pcd"),
            M.F("parts", "plate", "hole_d"), M.I("parts", "plate", "n"), M.F("parts", "plate", "phase")) };
        case "jacket_chamber": return new IPart[] { new Jacket(name, M, W, 0f, xt, zc0, chLo, chHi, true, asm ? Seam : 0f, asm ? Seam : 0f, o) };
        case "jacket_nozzle": return new IPart[] { new Jacket(name, M, W, xt, L, zc0, chLo, chHi, true, asm ? Seam : 0f, 0f, o) };
        case "head_ring": return new IPart[] { new RingPart(name, M, W, "head_ring", zc0, o && !asm) };
        case "exit_ring": return new IPart[] { new RingPart(name, M, W, "exit_ring", zc0, o && !asm) };
        case "flange": return new IPart[] { new Flange(M, W) };
        case "injector_face": { var q = new FacePlate(new InjectorPlan(M)); return new IPart[] { new ImplicitPart(name, q, q.Bounds) }; }
        case "injector_posts": { var q = new PostPlate(new InjectorPlan(M)); return new IPart[] { new ImplicitPart(name, q, q.Bounds) }; }
        case "assembly":
            return new IPart[] { new Flange(M, W), new Jacket("jacket_chamber", M, W, 0f, xt, zc0, chLo, chHi, true, Seam, Seam, o), new Jacket("jacket_nozzle", M, W, xt, L, zc0, chLo, chHi, true, Seam, 0f, o),
                new RingPart("head_ring", M, W, "head_ring", zc0), new RingPart("exit_ring", M, W, "exit_ring", zc0) };
        default: throw new ArgumentException($"unknown part {name}");
    }
}

void Task()
{
    try
    {
        var t0 = DateTime.Now;
        var M = new Model(paramsPath);
        var W = new Wall(M);
        Directory.CreateDirectory(outDir);
        var ps = Parts(M, W, part, part == "assembly");
        BBox3 bb = ps[0].Bounds;
        foreach (var q in ps) { bb.Include(q.Bounds.vecMin); bb.Include(q.Bounds.vecMax); }
        string suffix = "";
        var all = ps.ToList();
        if (withParts != "") { foreach (var n in withParts.Split(',')) all.AddRange(Parts(M, W, n, true)); suffix = "_ctx"; }   // supporting neighbours, meshed inside this part's box only: for the overhang check
        IImplicit f = new Carved(all.ToArray(), 5f * voxel);
        if (tag == "finish")
        {
            var j = ps.OfType<Jacket>().First();
            f = new FuncImplicit(p => j.FinishBody(p));
            suffix = "_finish";
        }
        var vox = new Voxels(f, bb);
        // outside body features (cad/body.py), already blended with the wall
        if (addStl != "") { using var am = Mesh.mshFromStlFile(addStl); using var av = new Voxels(am); vox.BoolAdd(av); }
        if (cutStl != "") { using var cm = Mesh.mshFromStlFile(cutStl); using var cv = new Voxels(cm); vox.BoolSubtract(cv); }
        using Mesh msh = vox.mshAsMesh();
        double v6 = 0;
        for (int t = 0; t < msh.nTriangleCount(); t++)
        {
            msh.GetTriangle(t, out Vector3 a, out Vector3 b2, out Vector3 c);
            v6 += Vector3.Dot(a, Vector3.Cross(b2, c));
        }
        double vol = Math.Abs(v6 / 6.0);
        var topo = Topo.Topology(msh);
        BBox3 mb = msh.oBoundingBox();
        string path = Path.Combine(outDir, $"{part}{suffix}.stl");
        msh.SaveToStlFile(path);
        double secs = (DateTime.Now - t0).TotalSeconds;
        Console.WriteLine($"{part}{suffix}: {msh.nTriangleCount()} triangles, volume {vol / 1000:F3} cm3, {secs:F0} s");
        var rep = new Dictionary<string, object> { ["part"] = part + suffix, ["voxel_mm"] = voxel, ["stl"] = path, ["volume_mm3"] = vol, ["triangles"] = msh.nTriangleCount(),
            ["bbox_min"] = new[] { mb.vecMin.X, mb.vecMin.Y, mb.vecMin.Z }, ["bbox_max"] = new[] { mb.vecMax.X, mb.vecMax.Y, mb.vecMax.Z }, ["seconds"] = secs, ["topology"] = topo };
        File.WriteAllText(Path.Combine(outDir, $"{part}{suffix}.json"), JsonSerializer.Serialize(rep, new JsonSerializerOptions { WriteIndented = true }));
    }
    catch (Exception e)
    {
        exitCode = 1;
        Console.WriteLine("BUILD FAILED");
        Console.WriteLine(e.ToString());
    }
}

// the library on its own, without its viewer window: less memory, and it runs where there is no screen
using (var lib = new Library(voxel))
{
    Library.RegisterGlobalLibrary(lib);
    try { Task(); }
    finally { Library.UnregisterGlobalLibrary(); }
}
return exitCode;

sealed class ImplicitPart(string name, IImplicit f, BBox3 bb) : IPart
{
    public string Name => name;
    public BBox3 Bounds => bb;
    public float Solid(in Vector3 p) => f.fSignedDistance(p);
    public float Void(in Vector3 p) => 1e3f;
}

sealed class FuncImplicit(Func<Vector3, float> f) : IImplicit
{
    public float fSignedDistance(in Vector3 p) => f(p);
}


static class Topo
{
public static Dictionary<string, object> Topology(Mesh msh)
{
    int nt = msh.nTriangleCount();
    var tri = new (int a, int b, int c)[nt];
    int maxv = 0;
    for (int i = 0; i < nt; i++) { var t = msh.oTriangleAt(i); tri[i] = (t.A, t.B, t.C); maxv = Math.Max(maxv, Math.Max(t.A, Math.Max(t.B, t.C))); }
    // edge use: a directed edge a->b must be matched by exactly one b->a (closed, consistently oriented, 2-manifold)
    var keys = new long[3 * nt];
    int k = 0;
    foreach (var (a, b, c) in tri) { keys[k++] = ((long)a << 32) | (uint)b; keys[k++] = ((long)b << 32) | (uint)c; keys[k++] = ((long)c << 32) | (uint)a; }
    Array.Sort(keys);
    long open = 0, nonman = 0;
    var rev = new long[keys.Length];
    for (int i = 0; i < keys.Length; i++) rev[i] = (keys[i] << 32) | (long)((ulong)keys[i] >> 32);
    Array.Sort(rev);
    // duplicates of a directed edge mean non-manifold; a directed edge without its reverse is an open edge
    for (int i = 0; i + 1 < keys.Length; i++) if (keys[i] == keys[i + 1]) nonman++;
    int j = 0;
    for (int i = 0; i < keys.Length; i++)
    {
        while (j < rev.Length && rev[j] < keys[i]) j++;
        if (j >= rev.Length || rev[j] != keys[i]) open++;
    }
    // components over vertices, volume per component
    var par = new int[maxv + 1];
    for (int i = 0; i <= maxv; i++) par[i] = i;
    int Find(int x) { while (par[x] != x) { par[x] = par[par[x]]; x = par[x]; } return x; }
    foreach (var (a, b, c) in tri) { int ra = Find(a), rb = Find(b), rc = Find(c); par[rb] = ra; par[Find(rc)] = Find(ra); }
    var vol = new Dictionary<int, double>(); var cnt = new Dictionary<int, int>();
    foreach (var (a, b, c) in tri)
    {
        Vector3 pa = msh.vecVertexAt(a), pb = msh.vecVertexAt(b), pc = msh.vecVertexAt(c);
        int r = Find(a);
        vol[r] = vol.GetValueOrDefault(r) + Vector3.Dot(pa, Vector3.Cross(pb, pc)) / 6.0; cnt[r] = cnt.GetValueOrDefault(r) + 1;
    }
    var comps = vol.Select(kv => new { v = kv.Value, n = cnt[kv.Key] }).OrderByDescending(x => Math.Abs(x.v)).ToList();
    const double Speck = 0.01;                                    // mm3: a body this small is a mesher artefact, not a part or a void
    int inner = comps.Count(x => x.v < -Speck), specks = comps.Count(x => Math.Abs(x.v) < Speck);
    return new Dictionary<string, object> { ["open_edges"] = open, ["nonmanifold_edges"] = nonman, ["components"] = comps.Count, ["inner_shells"] = inner, ["specks"] = specks,
        ["component_volumes_mm3"] = comps.Take(8).Select(x => Math.Round(x.v, 3)).ToList(), ["watertight"] = open == 0 && nonman == 0 };
}
}
