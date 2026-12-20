"""Channel cross-section data at chosen stations for the BSEP equivalent-channel run: area normal to the flow, wetted perimeter,
hydraulic diameter, rib width normal to the flow at the liner, for the rectangle (A) and the gabled pentagon (A-t).
  ~/.venvs/ahtr-cad/bin/python cad/e5_picogk/channel_sections.py OPT [x_mm ...]   x from the throat, + downstream (z = z_throat - x)
Section is in the plane normal to the channel axis (helix angle from the axis): width w_n across, height h = r_top - r_floor radial."""
import json
import math
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent


def poly_props(pts):
    p = np.asarray(pts, float)
    q = np.roll(p, -1, axis=0)
    area = 0.5 * abs(np.sum(p[:, 0] * q[:, 1] - q[:, 0] * p[:, 1]))
    per = float(np.sum(np.hypot(*(q - p).T)))
    return area, per


def main():
    opt = sys.argv[1]
    xs = [float(a) for a in sys.argv[2:]] or [0.0, -20.0, -100.0, 20.0]
    P = json.loads((HERE / "params" / f"{opt}.json").read_text())
    pr = P["profile"]; dz = pr["dz"]; zr = np.arange(len(pr["r_hot"])) * dz
    zt = float(zr[int(np.argmin(pr["r_hot"]))])
    wn = P["channel"]["width_normal"]; rc0 = P["channel"]["fillet"]; n = P["n_channels"]; hx = math.radians(P["helix_deg"])
    tear = P["swept"]["roof"] == "teardrop"; T = math.tan(math.radians(P["swept"]["tear_deg"]))
    rows = []
    for x in xs:
        z = zt - x
        rf, rt, rh = (float(np.interp(z, zr, pr[k])) for k in ("r_floor", "r_top", "r_hot"))
        h = rt - rf; hh = 0.5 * h; hw = 0.5 * wn
        if tear:
            pts = [(-hh, -hw), (hh, -hw), (hh, hw - 0.5 * hh * T), (0.0, hw + 0.5 * hh * T), (-hh, hw - 0.5 * hh * T)]
            a, per = poly_props(pts)
            w_liner = 2 * hw - 0.5 * hh * T; w_max = 2 * hw + 0.5 * hh * T
        else:
            rc = min(rc0, 0.45 * min(h, wn))
            a = 2 * hh * 2 * hw - (4 - math.pi) * rc * rc
            per = 2 * (2 * hh + 2 * hw) - 2 * (4 - math.pi) * rc
            w_liner = w_max = wn
        pitch_n = 2 * math.pi * rf / n * math.cos(hx)
        rows.append(dict(x_mm=x, z_mm=round(z, 2), r_hot_mm=round(rh, 3), r_floor_mm=round(rf, 3), r_top_mm=round(rt, 3), height_mm=round(h, 3),
                         width_nominal_mm=wn, width_at_liner_mm=round(w_liner, 3), width_max_mm=round(w_max, 3),
                         area_mm2=round(a, 4), wetted_perimeter_mm=round(per, 4), hydraulic_diameter_mm=round(4 * a / per, 4),
                         rib_normal_at_liner_mm=round(pitch_n - w_liner, 3), rib_normal_at_floor_nominal_mm=round(pitch_n - wn, 3),
                         rect_equiv_area_mm2=round(wn * h, 4)))
    print(json.dumps(dict(option=opt, roof="teardrop" if tear else "flat", tear_deg=P["swept"]["tear_deg"] if tear else None, stations=rows), indent=1))


if __name__ == "__main__":
    main()
