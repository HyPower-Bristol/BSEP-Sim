using System.Text.Json;

namespace Bsep;

/// <summary>Key reader for the injector classes (params "injector" block, same structure as the earlier PicoGK build JSON).</summary>
public sealed class Params
{
    public readonly JsonElement Root;
    public Params(JsonElement root) { Root = root; }
    public float F(params string[] keys) { JsonElement e = Root; foreach (var k in keys) e = e.GetProperty(k); return (float)e.GetDouble(); }
    public int I(params string[] keys) { JsonElement e = Root; foreach (var k in keys) e = e.GetProperty(k); return e.GetInt32(); }
    public JsonElement Obj(params string[] keys) { JsonElement e = Root; foreach (var k in keys) e = e.GetProperty(k); return e; }
    public bool Has(params string[] keys) { JsonElement e = Root; foreach (var k in keys) { if (!e.TryGetProperty(k, out e)) return false; } return true; }
}
