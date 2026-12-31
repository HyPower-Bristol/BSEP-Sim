using System.Numerics;
using System.Text.Json;
using static Bsep.Sdf;

namespace Bsep;

/// <summary>Reads the JSON written by bsep_sim/cad/params.py (mm). Every number comes from there.</summary>
public sealed class Model
{
    public readonly JsonElement Root;
    public readonly float Zc0;                 // injector face height: flange thickness
    public readonly bool LeftHand, Screw;
    public Model(string path)
    {
        using var doc = JsonDocument.Parse(File.ReadAllText(path));
        Root = doc.RootElement.Clone();
        var f = Root.GetProperty("frame");
        Zc0 = f.GetProperty("zc0").GetSingle(); LeftHand = f.GetProperty("lefthand").GetBoolean(); Screw = f.GetProperty("beta_mode").GetString() == "screw";
    }
    public JsonElement Get(params string[] keys) { var e = Root; foreach (var k in keys) e = e.GetProperty(k); return e; }
    public float F(params string[] keys) => Get(keys).GetSingle();
    public int I(params string[] keys) => Get(keys).GetInt32();
    public bool Has(params string[] keys) { var e = Root; foreach (var k in keys) { if (!e.TryGetProperty(k, out e)) return false; } return e.ValueKind != JsonValueKind.Null; }
    public float[] Arr(params string[] keys) => Get(keys).EnumerateArray().Select(v => v.GetSingle()).ToArray();
    public Vector2[] Poly(params string[] keys) => Get(keys).EnumerateArray().Select(v => new Vector2(v[0].GetSingle(), v[1].GetSingle())).ToArray();
    public Vector3 V3(params string[] keys) { var a = Arr(keys); return new Vector3(a[0], a[1], a[2]); }
}

/// <summary>An IImplicit made of a solid and a void field (negative inside each). Standalone part = solid minus its own void.</summary>
public interface IPart
{
    string Name { get; }
    float Solid(in Vector3 p);
    float Void(in Vector3 p);
    float Port(in Vector3 p) => 1e3f;      // a boss that stands on a ring
    bool Ring => false;
    float Soft(in Vector3 p) => 0f;      // how much of the blend the port takes here, 0 to 1. Not under a boss: the filled corner would be a ceiling that cannot print
    PicoGK.BBox3 Bounds { get; }
}

/// <summary>All solids less all voids. The body, the rings and the ports are blended where they meet, over `blend` mm: the pieces of one group are not,
/// because faces they share would swell. Points more than `far` mm outside every solid skip the voids: the result max(s, -v) is at least s there, so the surface
/// does not change (far must exceed the voxel field's narrow band, 3 voxels each side).</summary>
public sealed class Carved(IPart[] parts, float far, float blend) : PicoGK.IImplicit
{
    public float fSignedDistance(in Vector3 p)
    {
        float body = 1e3f, ring = 1e3f, v = float.MaxValue;
        foreach (var q in parts)
            if (q.Ring) ring = MathF.Min(ring, q.Solid(p)); else body = MathF.Min(body, q.Solid(p));
        float whole = Sdf.SMin(body, ring, blend), s = whole;
        foreach (var q in parts)
        {
            float port = q.Port(p), k = blend * q.Soft(p);
            s = MathF.Min(s, k > 0.05f ? Sdf.SMin(whole, port, k) : MathF.Min(whole, port));
        }
        if (s > far) return s;
        foreach (var q in parts) v = MathF.Min(v, q.Void(p));
        return MathF.Max(s, -v);
    }
}
