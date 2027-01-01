# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""`bsep testdata`: read a logger's file through a channel map, find the steady window and write the reduced results (docs/models/test-data.md)."""
from __future__ import annotations

from pathlib import Path

BAR = 1e5


def add_cli(sub):
    p = sub.add_parser("testdata", help="test data of any logger: channel map, steady window, events and reduced results with their source")
    p.add_argument("file", help="delimited text file or .xlsx workbook, one row per sample. An AEL .h5 file is read too: without a map its channels are listed")
    p.add_argument("--sheet", default=None, help="sheet of a workbook (default: the one of the map, or the first)")
    p.add_argument("--map", default=None, metavar="MAP.yaml", help="channel map. Without it the file is described and a map is proposed")
    p.add_argument("--propose", default=None, metavar="MAP.yaml", help="write the proposed map here, to be checked and completed")
    p.add_argument("--p-amb", type=float, default=None, help="ambient pressure of the day, bar abs (needed with gauge pressures)")
    p.add_argument("--throat-mm", type=float, default=None, help="measured throat diameter, mm, for c* and the thrust coefficient")
    p.add_argument("--window", type=float, nargs=2, default=None, metavar=("START", "END"), help="steady window, s (default: found)")
    p.add_argument("--mark", action="append", default=[], metavar="TIME:NAME", help="event marker, for example 3.2:valve open. May be repeated")
    p.add_argument("--series", action="store_true", help="also write every sample in SI units")
    p.add_argument("--compare", default=None, metavar="HARDWARE", help="compare the window with the prediction for this engine file or config")
    p.add_argument("--overlay", action="store_true", help="with --compare: also write the predicted traces over the measured ones, overlay.csv and overlay.png (about 20 s)")
    p.add_argument("--follow", choices=("flows", "pressures"), default=None, help="with --overlay: predict the fire moment by moment from its measured flows or delivery pressures (about a minute)")
    p.add_argument("--inferred", action="store_true", help="with --overlay: predict with the c* efficiency and heat load found from this fire")
    p.add_argument("-o", "--out", default=None, help="folder for results.csv, results.xlsx and map.yaml (default runs/<file>_testdata)")


def read_map(path):
    import yaml

    from bsep_sim.data.daq import ChannelMap
    from bsep_sim.textio import read_user_text
    d = yaml.safe_load(read_user_text(path))
    if not isinstance(d, dict):
        raise ValueError(f"{path}: expected a mapping")
    return ChannelMap(**d.get("channel_map", d))


def write_map(path, cmap):
    import yaml
    Path(path).write_text(yaml.safe_dump(cmap if isinstance(cmap, dict) else cmap.model_dump(mode="json", exclude_defaults=True), sort_keys=False, allow_unicode=True), encoding="utf-8")


def proposed(look):
    """The map that `peek` proposes, as plain data: only columns whose header names a quantity. An open unit stays empty for the user."""
    m = {k: look[k] for k in ("sheet", "delimiter", "decimal", "header", "first") if look[k] is not None or k == "header"}
    m.update(time=look["time"], time_unit=look["time_unit"]) if look["time"] else None
    m["channels"] = {c["guess"]: dict(column=c["column"], unit=c["unit"]) for c in look["columns"] if c["guess"] and c["guess"] != "time"}
    return m


def _list_ael(a):
    from bsep_sim.cli import _table
    from bsep_sim.data import daq
    from bsep_sim.data.ael import AELFile
    with AELFile(a.file) as f:
        rows = [dict(f.info(c), **f.timing(c)) for c in f.channel_ids]
        print(f"{Path(a.file).name}: {len(rows)} channels" + (f", {f.meta['summary']}" if f.meta.get("summary") else "") + "\n")
    _table([dict(channel=r["id"], name=r["name"], units=r["units"] or "none", samples="unreadable" if r["samples"] is None else r["samples"], per_second="-" if r["rate"] is None else f"{r['rate']:.6g}" + ("" if r["even"] else " mean, uneven"),
                 from_s="-" if r["start"] is None else f"{r['start']:.6g}", to_s="-" if r["end"] is None else f"{r['end']:.6g}") for r in rows])
    if a.propose:
        write_map(a.propose, proposed(daq.peek(a.file)))
        print(f"\nproposed map written to {a.propose}. Check every line")
    return 0


def cli_main(a):
    from bsep_sim.cli import _flags, _table
    from bsep_sim.data import daq, export
    if Path(a.file).suffix.lower() in daq.AEL and a.map is None:
        return _list_ael(a)
    if a.map is None:
        look = daq.peek(a.file, tab=a.sheet)
        print(f"{look['file']}: " + (f"sheet {look['sheet']} of {', '.join(look['sheets'])}, " if look["sheet"] else "") + f"columns separated by {dict([(',', 'comma'), (';', 'semicolon'), (chr(9), 'tab'), ('|', 'bar')])[look['delimiter']]}, decimal {'comma' if look['decimal'] == ',' else 'point'}, "
              f"headers on line {look['header'] or 'none'}, data from line {look['first']}\n")
        _table([dict(column=c["column"], unit=c["unit"] or "?", proposed=c["guess"] or "", first_values=" ".join(c["sample"])) for c in look["columns"]])
        if a.propose:
            write_map(a.propose, proposed(look))
            print(f"\nproposed map written to {a.propose}. Check every line and fill in the open units")
        else:
            print("\nwrite a map with --propose MAP.yaml, check it, then give it with --map")
        return 0
    cmap = read_map(a.map)
    if a.sheet:
        cmap = cmap.model_copy(update=dict(sheet=a.sheet))
    if a.mark:
        marks = []
        for s in a.mark:
            t, _, n = s.partition(":")
            try:
                marks.append(daq.Marker(t=float(t), name=n.strip()))
            except ValueError:
                raise ValueError(f"--mark {s!r}: give TIME:NAME, for example 3.2:valve open") from None
        cmap = cmap.model_copy(update=dict(markers=list(cmap.markers) + marks))
    p_amb = None if a.p_amb is None else a.p_amb * BAR
    rec, res = daq.analyse(a.file, cmap, p_amb, a.window, None if a.throat_mm is None else a.throat_mm * 1e-3)
    print(f"{rec.file}: {rec.rows} rows, {rec.t[0]:.3g} to {rec.t[-1]:.3g} s, sha256 {rec.sha256[:16]}")
    print("steady window: " + ("none" if res["window"] is None else f"{res['window'][0]:.3f} to {res['window'][1]:.3f} s, {res['how']}") + "\n")
    k = {"Pa": (1 / BAR, "bar abs")}
    _table([dict(quantity=r["label"], mean=r["mean"] * k.get(r["unit"], (1, ""))[0], unit=k.get(r["unit"], (1, r["unit"]))[1], scatter_95=r["scatter"] * k.get(r["unit"], (1, ""))[0], samples=r["n"], independent=r["n_eff"]) for r in res["rows"]])
    print("\nevents:")
    _table([dict(time_s=e["t"], event=e["name"], source="record" if e["found"] else "user") for e in res["events"]] or [dict(event="none")])
    if res["checks"]:
        print("\nchecks:")
        _table(res["checks"], ["quantity", "sim", "hand", "ratio", "method"])
    if a.compare:
        from bsep_sim.engine import offdesign as od
        c = od.compare_fire(od.load_hardware(a.compare), daq.measured(rec, res["window"]))
        print(f"\nagainst the prediction for {a.compare}: c* efficiency achieved {c.eta_achieved:.4f}")
        _table([dict(quantity=r["quantity"], predicted=r["predicted"], measured=r["measured"], unit=r["unit"], miss_pct=r["residual_pct"]) for r in c.residuals_blind])
    out = Path(a.out or f"runs/{Path(a.file).stem}_testdata")
    out.mkdir(parents=True, exist_ok=True)
    (out / "results.csv").write_text(export.to_csv(rec, res), encoding="utf-8")
    (out / "results.xlsx").write_bytes(export.to_xlsx(rec, res))
    write_map(out / "map.yaml", cmap)
    if a.series:
        (out / "series.csv").write_text(export.series_csv(rec, res), encoding="utf-8")
    if a.overlay:
        if not a.compare:
            raise ValueError("--overlay needs the engine: --compare HARDWARE")
        from bsep_sim.data import overlay
        from bsep_sim.engine.offdesign import load_hardware
        hw = load_hardware(a.compare)
        o = overlay.follow(rec, res, hw, given=a.follow, inferred=a.inferred) if a.follow else overlay.predict(rec, res, hw, inferred=a.inferred)
        (out / "overlay.csv").write_text(overlay.to_csv(rec, o), encoding="utf-8")
        overlay.draw(rec, res, o, out / "overlay.png")
        print(f"\npredicted traces {o.label}, " + (f"each moment from its measured {o.given}:" if a.follow else "clocks set together at ignition:"))
        _table([dict(quantity=r["label"], measured=r["measured"] * k.get(r["unit"], (1, ""))[0], predicted=r["predicted"] * k.get(r["unit"], (1, ""))[0], unit=k.get(r["unit"], (1, r["unit"]))[1], miss_pct="given" if r["given"] else f"{100 * r['miss']:+.1f}",
                     farthest_apart=None if r["worst"] is None else r["worst"] * k.get(r["unit"], (1, ""))[0]) for r in o.rows])
        if o.rise["measured"] and o.rise["predicted"]:
            print(f"10 to 90 % of the pressure rise: measured {1e3 * o.rise['measured']:.0f} ms, predicted {1e3 * o.rise['predicted']:.0f} ms")
        res["flags"] = res["flags"] + o.flags
    _flags(res["flags"])
    print(f"\nwritten to {out}")
    return 0
