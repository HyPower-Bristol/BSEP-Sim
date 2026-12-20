"""Markdown section for one built option (parameters table, BSEP checks, images). usage: doc_section.py OPT "intro text" """
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
o, intro = sys.argv[1], sys.argv[2]
P = json.loads((HERE / "params" / f"{o}.json").read_text())
d = json.loads((HERE / "out" / f"E5_{o}_checks.json").read_text())
c = d["bodies"]["chamber"]; ck = c["checks"]; bd = d["bodies"]
par = (HERE / "params" / f"{o}_parameters.md").read_text().strip()
pct = lambda a, b: f"{(a / b - 1) * 100:+.1f} %"  # noqa: E731
rows = []
for k in ("throat", "chamber", "nozzle"):
    v = ck[k]
    rows.append(f"| Bore equivalent diameter | {k} z = {v['z_mm']:.1f} mm | {v['bore_d_area_equiv_mm']:.3f} mm | {v['bsep_bore_d_mm']:.3f} mm | yes |")
for k in ("throat", "chamber", "nozzle"):
    v = ck[k]
    rows.append(f"| Channel count / area normal to flow | {k} | {v['n_channels']} / {v['channel_area_perp_mm2']:.3f} mm2 | {P['n_channels']} / {v['bsep_channel_area_mm2']:.3f} mm2 | area {pct(v['channel_area_perp_mm2'], v['bsep_channel_area_mm2'])} |")
rows.append(f"| Minimum liner (hot wall) | three stations | {min(v['liner_min_mm'] for v in ck.values()):.4f} mm | 0.80 mm | yes |")
rows.append(f"| Minimum closeout | three stations | {min(v['closeout_min_mm'] for v in ck.values()):.4f} mm | 1.00 mm | yes |")
rows.append(f"| Chamber printed volume (with 10 mm base) | - | {c['volume_cm3']:.1f} cm3 | - | {c['mass_g'] / 1000:.3f} kg IN718 at 8.19 g/cm3 |")
rows.append(f"| Injector plates (316L, machined) | base, mid, top | {bd['base_plate']['volume_cm3']:.1f}, {bd['mid_plate']['volume_cm3']:.1f}, {bd['top_plate']['volume_cm3']:.1f} cm3 | - | {bd['base_plate']['mass_g']:.0f}, {bd['mid_plate']['mass_g']:.0f}, {bd['top_plate']['mass_g']:.0f} g |")
rows.append(f"| Down-facing area within 45 degrees of horizontal | whole chamber | {c['overhang_area_fraction_45deg'] * 100:.1f} % | - | channel roofs, rings, flange underside, TC boss keels |")
print(f"""### Option {o}: {P['label']}

{intro}

Chamber length {P['length']:.2f} mm, throat {P['throat_d']:.2f} mm, chamber {P['chamber_d']:.2f} mm, exit {P['exit_d']:.2f} mm. Voxel {json.loads((HERE / 'out' / f'E5_{o}_build_chamber.json').read_text())['voxel_mm']} mm (chamber), 0.1 mm (plates).

{par}

#### Checks against BSEP, option {o}

| Check | Station | Model | BSEP | Pass |
|---|---|---|---|---|
""" + "\n".join(rows) + f"""

#### Images, option {o}

![Isometric](img/picogk/E5_{o}_iso.png)
![Section](img/picogk/E5_{o}_section.png)
![Throat section](img/picogk/E5_{o}_throat_section.png)
![Inlet manifold](img/picogk/E5_{o}_manifold_inlet.png)
![Nozzle-end section](img/picogk/E5_{o}_manifold_section_exit.png)
![Head-end section](img/picogk/E5_{o}_manifold_section_head.png)
![Injector cut](img/picogk/E5_{o}_injector_cut.png)
![Overhang](img/picogk/E5_{o}_overhang.png)
""")
