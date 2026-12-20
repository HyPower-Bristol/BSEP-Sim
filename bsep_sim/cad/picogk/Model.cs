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
    PicoGK.BBox3 Bounds { get; }
}

public sealed class Carved(IPart[] parts) : PicoGK.IImplicit
{
    public float fSignedDistance(in Vector3 p)
    {
        float s = float.MaxValue, v = float.MaxValue;
        foreach (var q in parts) { s = MathF.Min(s, q.Solid(p)); v = MathF.Min(v, q.Void(p)); }
        return MathF.Max(s, -v);
    }
}
