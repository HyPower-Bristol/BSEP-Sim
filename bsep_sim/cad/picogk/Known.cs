using System.Text.Json;

namespace Bsep;

/// <summary>Stops on a parameter this generator does not read. A size under an unknown name would otherwise be left out of the part without a word, which is
/// what an older generator does with parameters written for a newer one. Keys that are notes for the reader of the file are listed with the rest.</summary>
public static class Known
{
    const string Prim = "kind a b r r1 clip_n clip_p clip2_n clip2_p chamfer";
    const string SplitKeys = "W P L b0 rn sn x_c m0";

    public static string[] Unknown(JsonElement root)
    {
        var bad = new List<string>();
        void Keys(JsonElement e, string at, string allowed)
        {
            if (e.ValueKind != JsonValueKind.Object) return;
            var ok = allowed.Split(' ');
            foreach (var p in e.EnumerateObject())
                if (!ok.Contains(p.Name)) bad.Add(at + p.Name);
        }
        static JsonElement At(JsonElement e, string k) => e.ValueKind == JsonValueKind.Object && e.TryGetProperty(k, out var v) ? v : default;
        void Each(JsonElement list, string at, string allowed)
        {
            if (list.ValueKind == JsonValueKind.Array)
                foreach (var e in list.EnumerateArray()) Keys(e, at, allowed);
        }

        Keys(root, "", "version config name units frame limits wall finish flange parts injector injector_note defaults notes body isogrid mount engraving manifold");
        Keys(At(root, "frame"), "frame.", "zc0 lefthand beta_mode phase_deg");
        var wall = At(root, "wall");
        Keys(wall, "wall.", "dz z0 z L x_throat_c r_t n9 helix_deg clo fillet fillet_liner split split_exit ends lean angle_rule branches passage bore_stock r m t h w t1 t2 fap rl Phi tb ro");
        Keys(At(wall, "passage"), "wall.passage.", "head_end head_top cham_head cham_exit exit_slot tan into cap cap_out top back_cut tip_cut exit_flat tip_slot");
        Keys(At(wall, "ends"), "wall.ends.", "past tan clear exit_r exit_z exit_top exit_floor head_floor head_r head_z exit_apex h_head h_exit");
        Keys(At(wall, "split"), "wall.split.", SplitKeys);
        Keys(At(wall, "split_exit"), "wall.split_exit.", SplitKeys);
        Keys(At(root, "finish"), "finish.", "z_c stock skin");
        var flange = At(root, "flange");
        Keys(flange, "flange.", "t R pcd bolt_d n phase bore_clear voids solids passages bbox");
        Each(At(flange, "voids"), "flange.voids.", Prim);
        Each(At(flange, "solids"), "flange.solids.", Prim);
        var parts = At(root, "parts");
        Keys(parts, "parts.", "head_ring exit_ring plate extra round");
        foreach (var name in new[] { "head_ring", "exit_ring" })
        {
            var ring = At(parts, name);
            Keys(ring, $"parts.{name}.", "cavity shell solids voids za zb area bbox port H U area_req soft_axis");
            Each(At(ring, "solids"), $"parts.{name}.solids.", Prim);
            Each(At(ring, "voids"), $"parts.{name}.voids.", Prim);
        }
        var extra = At(parts, "extra");
        if (extra.ValueKind == JsonValueKind.Array)
            foreach (var e in extra.EnumerateArray())
            {
                const string at = "parts.extra.";
                Keys(e, at, "name solids voids prisms lofts wall_gap wall_gap_top void_outside_wall void_gap tear bbox");
                Each(At(e, "solids"), at + "solids.", Prim);
                Each(At(e, "voids"), at + "voids.", Prim);
                Each(At(e, "prisms"), at + "prisms.", "o ex ey ez poly w0 w1 cone above side");
                Each(At(e, "lofts"), at + "lofts.", "o eu en et lo hi width u");
                Each(At(e, "tear"), at + "tear.", "a b r deg");
            }
        return bad.Distinct().ToArray();
    }
}
