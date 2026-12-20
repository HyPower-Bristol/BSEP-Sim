using System.Text.Json;

namespace E5;

/// <summary>Reads params/&lt;option&gt;.json written by tools/e5_picogk_params.py. Every number comes from there.</summary>
public sealed class Params
{
    public readonly JsonElement Root;
    public readonly float[] Rh, Rf, Rt, Phi;
    public readonly float[]? Ro;
    public readonly float Dz;

    public Params(string path)
    {
        using var doc = JsonDocument.Parse(File.ReadAllText(path));
        Root = doc.RootElement.Clone();
        var pr = Root.GetProperty("profile");
        Rh = Arr(pr, "r_hot"); Rf = Arr(pr, "r_floor"); Rt = Arr(pr, "r_top"); Phi = Arr(pr, "phi_deg"); Ro = pr.TryGetProperty("r_out", out _) ? Arr(pr, "r_out") : null;
        Dz = (float)pr.GetProperty("dz").GetDouble();
    }

    static float[] Arr(JsonElement e, string k) => e.GetProperty(k).EnumerateArray().Select(v => (float)v.GetDouble()).ToArray();

    public float F(params string[] keys)
    {
        JsonElement e = Root;
        foreach (var k in keys) e = e.GetProperty(k);
        return (float)e.GetDouble();
    }
    public int I(params string[] keys)
    {
        JsonElement e = Root;
        foreach (var k in keys) e = e.GetProperty(k);
        return e.GetInt32();
    }
    public string S(params string[] keys)
    {
        JsonElement e = Root;
        foreach (var k in keys) e = e.GetProperty(k);
        return e.GetString() ?? "";
    }
    public JsonElement Obj(params string[] keys)
    {
        JsonElement e = Root;
        foreach (var k in keys) e = e.GetProperty(k);
        return e;
    }
    public bool Has(params string[] keys)
    {
        JsonElement e = Root;
        foreach (var k in keys) { if (!e.TryGetProperty(k, out e)) return false; }
        return true;
    }

    public float At(float[] a, float z)
    {
        float f = z / Dz;
        if (f <= 0f) return a[0];
        int n = a.Length - 1;
        if (f >= n) return a[n];
        int i = (int)f; float t = f - i;
        return a[i] + (a[i + 1] - a[i]) * t;
    }
}
