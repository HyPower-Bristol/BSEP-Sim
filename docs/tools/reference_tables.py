# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Write docs/reference/commands.md and docs/reference/design-file.md from the command line parser and the design schema.

    python docs/tools/reference_tables.py            # write both pages
    python docs/tools/reference_tables.py --check    # exit 1 if a page is out of date (tests/test_reference_pages.py)"""
import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
OUT = ROOT / "docs" / "reference"
NOTE = "The page is written from the code by `docs/tools/reference_tables.py`, so it matches the version it came with."
GROUPS = (
    ("Start the app", "app serve ui"),
    ("Design an engine", "check run report datasheet safety-case diff materials checks sector injector orifice feed igniter joints flaw printstrain ratchet manifold ring mass export cad printcheck readstl extension throttle transient shutdown tc gas layer uncooled view rules contour size nozzle print-limits exhaust sideload"),
    ("Fly it", "flight vehicle apogee"),
    ("Studies", "solve sweep sensitivity global-sensitivity surrogate uncertainty optimise trade preset propellants"),
    ("Test a finished engine", "fire envelope plan coldflow live compare-fire testdata heatflux firefilter clip asbuilt stand readings water hazard"),
    ("Check the software", "verify examples fires handcalc band outside cfd"),
    ("Files", "project versions schema migrate"),
    ("Jobs of the running app", "jobs"),
)

# Texts for options and fields that carry no help of their own in the code.
OPTION = {
    "--shape": "flat plate, a curve that turns the gas to 90 degrees, or a wedge that splits the jet",
    "--mode": "motion with six degrees of freedom, or of a point that turns into the wind", "--eps": "range of area ratios to search", "--ullage": "share of the tank volume left for gas",
    "--ring": "ring to size, the one at the inlet or the one at the outlet of the jacket", "--concept": "how the wall survives the fire", "--emissivity": "emissivity of the outer surface, needed for radiation",
    "--T-limit": "highest wall temperature allowed. Left out, it is the end of the conductivity data", "--frozen": "hold the composition of the chamber through the nozzle",
    "--port": "port on this computer", "--workers": "number of processes to use", "--seed": "start value of the random search",
    "--no-regen": "leave out the cooling march", "--no-band": "leave out the residual band", "--no-transient": "leave out the start-up and shutdown", "--no-sensitivity": "leave out the what-if sensitivity",
    "--n2o-model": "flow model for boiling nitrous oxide", "--purge-T": "temperature of the purge gas, K", "--pdms": "silica layer on the hot wall, on or off",
    "--label": "name to print with the result", "--no-memory-check": "start even if the memory may not be enough", "--json": "write the result to this JSON file", "--model": "wall model for the reading",
    "--axis": "vertical axis of the map, chamber pressure or fuel flow", "--heat-factor": "multiplies the heat from the gas",
    "--of": "mixture ratio of the planned fires", "--burn": "length of each fire, s", "--test-id": "row of the tests file to use",
}
FIELD = {
    "modes.inputs": "State of each input, by the name of its field",
    "operating.of": "mass of oxidiser over mass of fuel", "name": "name of the design, used for the result folders", "operating.ipa_dfh_source": "source of the enthalpy of formation of IPA",
    "chamber.theta_conv_deg": "half angle of the cone before the throat", "chamber.divergent": "shape of the nozzle after the throat",
    "chamber.theta_n_deg": "angle of the bell just after the throat", "chamber.theta_e_deg": "angle of the bell at the exit",
    "cooling[].coolant": "liquid in the channels", "cooling[].layout": "path of the coolant through the channels", "cooling[].direction": "against the gas or with it",
    "cooling[].correlation": "heat transfer to the coolant", "cooling[].n_stations": "number of stations in the march",
    "cooling[].manifold.ports_in": "connections to the inlet ring", "cooling[].manifold.ports_out": "connections to the outlet ring",
    "cooling[].manifold.K_in": "loss coefficient where a channel starts", "cooling[].manifold.K_out": "loss coefficient where a channel ends",
    "feed.dp_inj_over_pc_fuel": "fuel injector pressure drop over chamber pressure", "feed.dp_inj_over_pc_ox": "oxidiser injector pressure drop over chamber pressure",
    "feed.dp_lines_fuel": "pressure lost in the fuel lines", "feed.dp_lines_ox": "pressure lost in the oxidiser lines", "feed.dp_orifice_ox": "pressure lost in an oxidiser orifice",
    "feed.mdot_fuel_max": "largest fuel flow of the supply", "feed.mdot_ox_max": "largest oxidiser flow of the supply",
    "feed_system.gas": "gas that presses the tanks", "pressurisation": "gas supply to the tank", "open_at": "time at which the valve starts to open",
    "close_at": "time at which the valve starts to shut", "feed_system.trapped[].name": "name of the line segment", "feed_system.trapped[].side": "propellant in the segment",
    "feed_system.trapped[].nu": "Poisson's ratio of the pipe", "structures.tensile_condition": "material table for yield and ultimate strength",
    "structures.modulus_condition": "material table for the modulus", "structures.expansion_condition": "material table for the thermal expansion",
    "structures.required_sf_yield": "yield factor that a design has to reach", "structures.required_cycles": "number of fires that a design has to reach",
    "structures.flange.n_bolts": "number of bolts", "film.x_injection": "place where the film enters, a name or a distance from the throat",
    "channel_fault.circuit": "cooling circuit with the fault, counted from 0", "transient.profile": "shape of the start and stop",
    "transient.shutdown_ramp": "time for the pressure and flows to fall", "transient.n_stations": "stations along the engine", "transient.n_liner": "rings through the liner",
    "operating.user_fuel.name": "name of the propellant", "operating.user_oxidizer.name": "name of the propellant",
    "feed_system.sequence.chill.metal[].name": "name of the metal part", "feed_system.fires[].name": "name of the fire",
    "feed_system.sequence.chill.wall": "wall thickness of the pipes that have none of their own", "feed_system.trapped[].wall": "wall thickness of the pipe. Left out, the wall is rigid",
    "feed_system.fires[].fuel.mdot": "mass flow", "feed_system.fires[].ox.mdot": "mass flow",
    "injector.layout.seals[].width": "width of the groove",
    "deposit.thickness": "thickness of the deposit, published values are 30 to 140 µm", "deposit.conductivity": "conductivity of the deposit, 0.62 for porous silica",
    "coating.thickness": "thickness of the coating",
    "fittings.inlet.size": "tube and thread size, inches", "fittings.inlet.thread": "male thread form", "fittings.inlet.file": "your own STL or STEP model in the fittings folder. Empty draws the plain shape", "fittings.inlet.flip": "turns a model end for end",
    "fittings.outlet.size": "tube and thread size, inches", "fittings.outlet.thread": "male thread form", "fittings.outlet.file": "your own STL or STEP model in the fittings folder. Empty draws the plain shape", "fittings.outlet.flip": "turns a model end for end", "body.ribs.count": "number of ribs, equally spaced", "body.ribs.start": "first end, fraction of the length from the injector face", "body.ribs.end": "second end, fraction of the length", "body.ribs.height": "height off the wall", "body.ribs.width": "thickness", "body.ribs.bridge": "straight outer edge across the throat", "body.scallop": "depth of the flange scallops", "body.fillet": "blend radius where a rib meets the wall", "coating.conductivity": "conductivity of the coating",
    "injector_face.thickness": "thickness of the plate between the fuel gallery and the chamber", "uncooled.conductivity": "conductivity of a material that is not in the library, with cp and density",
    "transient.re_turb": "Reynolds number above which the coolant is fully turbulent", "injector.layout.seals[].name": "name of the seal",
    "inlet_count": "number of tangential inlets", "orifice_injector.n_holes_ox": "number of oxidiser holes", "orifice_injector.n_holes_fuel": "number of fuel holes",
    "orifice_injector.cd_ox": "discharge coefficient of the oxidiser holes", "orifice_injector.cd_fuel": "discharge coefficient of the fuel holes",
    "gas_side.scale": "multiplies the heat flux of the Bartz equation. 1 leaves it as published", "injector.cone_ox_deg": "full cone angle of the LOx sheet, from the free-surface formula, in degrees",
    "injector.n_inlets_ox": "tangential LOx inlets in each element", "injector.n_inlets_fuel": "tangential fuel inlets in each element",
    "injector.t_post": "wall of the LOx post with its clearance, m. No published value is held, so there is no default",
    "orifice_injector.n2o_model": "flow model for boiling nitrous oxide",
}
# Sizes that are given at three places along the engine, and what the size is.
ALONG = {"width": "channel width", "height": "channel height", "wall": "liner thickness"}
PLACE = {"chamber": "at the chamber", "throat": "at the throat", "exit": "at the exit",
         "points": "as a list of points in place of the three values. Each point is a distance from the throat over the throat radius, and the value there in m"}
UNITS = {"m", "m2", "m3", "K", "Pa", "kg", "kg/s", "deg", "s"}
BLOCK = {
    "modes": "The state of each input in the app: Solve, Range, Limit or Target, with its values. The app writes it on save. No solver reads it. See [The app](../ui.md).",
    "fittings": "Fittings of the coolant ports, drawn on the 3-D view. Their size and thread set the tapped ports of the CAD parts. No solver reads them. See [CAD parts](../models/cad-parts.md#fittings).",
    "body": "Outside features of the body. No solver reads them. The scalloped flange has a strength check, the ribs have none. See [CAD parts](../models/cad-parts.md#body-features).",
    "isogrid": "A rib pattern on the outer shell. No solver reads it. See [CAD parts](../models/cad-parts.md#isogrid).",
    "mount": "How the engine is held. No solver reads it. Its strength checks are UNVALIDATED. See [CAD parts](../models/cad-parts.md#mounting).",
    "engraving": "Lettering, logos and patterns on the body. No solver reads them. See [CAD parts](../models/cad-parts.md#engraving).",
    "engraving.marks": "One entry for each mark, up to 8.",
    "body.ribs": "Outside ribs.",
    "fittings.inlet": "The coolant inlet fitting.",
    "fittings.outlet": "The coolant outlet fitting.",
    "collector": "How the fuel leaves the cooling jacket, drawn on the 3-D view and built into the CAD parts. No solver of the engine reads it. See [CAD parts](../models/cad-parts.md#fuel-outlet).",
    "igniter": "The torch or other device that lights the engine. See [Igniter](../guide/igniter.md).",
    "manifold_shape": "Ports and size limits of the ring that feeds the jacket. See [Jacket manifold shape](../models/manifold-shape.md).",
    "injector_face": "The plate between the fuel gallery and the chamber. See [Injector face](../models/heat-injector-face.md).",
    "uncooled": "A chamber without a jacket for a short fire, in place of `cooling`. See [Chambers without a jacket](../models/heat-uncooled.md).",
    "operating": "Propellants and the design point. See [Combustion](../guide/combustion.md).",
    "chamber": "Size and shape of the chamber and nozzle. See [Nozzle](../guide/nozzle.md).",
    "cooling": "One entry for each cooling circuit. Leave the block out for an uncooled engine. Sizes along the engine are given at the chamber, the throat and the exit, "
               "or as a list of points. See [Cooling](../guide/cooling.md).",
    "feed": "Pressures of the supply and losses on the way to the engine. See [Feed](../guide/feed.md).",
    "feed_system": "Tanks, lines, valves and the gas bottle. See [Lines, tanks and burn](../models/feed-system.md).",
    "structures": "Material tables and what the stress checks need. See [Structure](../guide/structure.md).",
    "film": "A film of fuel along the wall. The model failed its test, so take no credit for it. See [Fuel film](../models/heat-film.md).",
    "deposit": "A layer of silica on the hot wall. See [Regenerative cooling](../models/regen-cooling.md).",
    "coating": "A ceramic coating on the hot wall. See [Extra cooling checks](../models/heat-survival-screens.md#ceramic-coating).",
    "channel_fault": "One blocked or rough channel. See [Extra cooling checks](../models/heat-survival-screens.md#one-blocked-or-rough-channel).",
    "screens": "Extra checks that change no other result. See [Extra cooling checks](../models/heat-survival-screens.md).",
    "gas_side": "Heat transfer from the gas. See [Gas-side convection](../models/heat-gas-side.md).",
    "transient": "Start and shutdown. See [Transient and manifold settings](../models/engine-sequence-api.md).",
    "injector": "The injector element, one of 11 types, and its layout. See [Injector](../guide/injector.md).",
    "orifice_injector": "An injector with plain holes. See [Orifices and N2O](../models/injector-n2o.md).",
    "losses": "Losses of specific impulse. See [Delivered Isp losses](../models/nozzle-losses.md).",
    "limits": "Limits that travel with the design. See [the app](../ui.md).",
    "stated_errors": "Errors of measured or made inputs, each with its source. See [Ranges that have a source](../models/sensitivity-presets.md#stated-ranges).",
}


def _text(s):
    """Help text for a table cell: no raw pipes, one idea to a sentence, no code notes."""
    s = re.sub(r"\s*\((?:see )?(?:docs/|bsep_sim[./])[^)]*\)", "", " ".join(str(s or "").split()))
    s = re.sub(r",? ?\bbsep_sim[.][\w.]+|\. See (?:docs/|bsep_sim)\S*", "", s)
    s = re.sub(r"[.;:]? [Ss]ee(?: docs/[\w./-]+)?$", "", s)
    s = re.sub(r"; (\w)", lambda m: ". " + m[1].upper(), s).replace("%%", "%").replace("|", "\\|").replace("<", "&lt;").replace("*", "\\*")
    return s[:1].upper() + s[1:] if s[:1].islower() and not re.match(r"[a-z]+[_0-9]", s) else s


def _words(s):
    return set(re.findall(r"[a-z0-9]+", s.lower())) - {"the", "a", "of", "per", "from"}


def _value(v):
    if v is None:
        return ""
    if v is True or v is False:
        return "yes" if v else "no"
    if isinstance(v, (list, tuple, dict)):
        return f"`{json.dumps(v)}`" if v else ""
    return f"`{v:g}`" if isinstance(v, float) else f"`{v}`"


def _commands(parser):
    sub = next(a for a in parser._actions if isinstance(a, argparse._SubParsersAction))
    about = {c.dest: c.help for c in sub._choices_actions}
    return {n: (about.get(n), p) for n, p in sub.choices.items()}


def _below(parser):
    """Tables for a command that has commands of its own below it."""
    sub = _commands(parser)
    L = ["| Command | Meaning | Options |", "|---|---|---|"]
    for n, (about, p) in sub.items():
        args = " ".join(str(a.metavar or a.dest).upper() for a in p._actions if not a.option_strings)
        L.append(f"| `{' '.join(x for x in (n, args) if x)}` | {_text(about)} | {', '.join(f'`{a.option_strings[-1]}`' for a in p._actions if a.option_strings and a.dest != 'help')} |")
    opts = {a.option_strings[-1]: a for _, p in sub.values() for a in p._actions if a.option_strings and a.dest != "help"}
    L += ["", "| Option | Meaning |", "|---|---|"]
    for name, a in opts.items():
        L.append(f"| `{name}` | {_text((a.help or ('print the result as JSON' if name == '--json' else OPTION.get(name))).replace('%(default)s', str(a.default)))} |")
    return L


def _cfd():
    from bsep_sim.cfd.__main__ import parser
    return parser()


def _outside():
    from bsep_sim.validation.outside_cli import parser
    return parser()


# Commands with a parser of their own, outside bsep_sim/cli.py.
OWN = {"outside": _outside}

# Commands with commands below them: how to type them, what they do, and where the parser is if it is not in bsep_sim/cli.py.
NESTED = {
    "cfd": (" COMMAND [FOLDER] [options]", "Write, run, follow and read OpenFOAM cases. See [Run CFD with OpenFOAM](../models/openfoam-runner.md)", _cfd),
    "preset": (" COMMAND CONFIG [options]", "Make a new design from a finished one. See [Sensitivity, presets and datasheet](../models/sensitivity-presets.md)", None),
}


def commands():
    from bsep_sim import cli
    cmd = _commands(cli.parser())
    listed = [n for _, names in GROUPS for n in names.split()]
    if set(listed) != set(cmd):
        raise SystemExit(f"GROUPS in {Path(__file__).name} does not match the commands: {sorted(set(listed) ^ set(cmd))}")
    L = ["# Commands", "",
         "Every command of `bsep` with its options. Type `bsep COMMAND --help` for the same list in the terminal. " + NOTE, "",
         "`CONFIG` is a design file, such as `configs/demo_3kN_40bar.yaml`. Pressures are absolute and in bar unless the option says otherwise. "
         "Add `--debug` before the command to see the full error message. Exit code 3 means that the case was solved and a check failed ([exit codes](../models/design-report.md#exit-codes)).", ""]
    for title, names in GROUPS:
        L += [f"## {title}", ""]
        for n in names.split():
            about, p = cmd[n]
            p = OWN[n]() if n in OWN else p
            pos = [a for a in p._actions if not a.option_strings]
            opt = [a for a in p._actions if a.option_strings and a.dest != "help"]
            use = "".join(f" {str(a.metavar or a.dest).upper()}" for a in pos)
            if n in NESTED:
                use, about, find = NESTED[n]
                L += [f"### bsep {n}", "", about + ".", "", "```bash", f"bsep {n}{use}", "```", ""] + _below(find() if find else p) + [""]
                continue
            L += [f"### bsep {n}", "", _text(about).rstrip(".") + ".", "", "```bash", f"bsep {n}{use}{' [options]' if opt else ''}", "```", ""]
            if opt or any(a.help for a in pos):
                L += ["| Option | Meaning | Default |", "|---|---|---|"]
                for a in pos:
                    if a.help:
                        L.append(f"| `{str(a.metavar or a.dest).upper()}` | {_text(a.help)} | |")
                for a in opt:
                    arg = "" if a.nargs == 0 else " " + ("\\|".join(map(str, a.choices)) if a.choices else str(a.metavar or a.dest.upper()) if not isinstance(a.metavar, tuple) else " ".join(a.metavar))
                    d = None if a.default in (None, False, argparse.SUPPRESS) or "default" in (a.help or "") else a.default
                    L.append(f"| `{', '.join(a.option_strings)}{arg}` | {_text(a.help or OPTION.get(a.option_strings[-1]))} | {_value(d)} |")
                L.append("")
    return "\n".join(L).rstrip() + "\n"


def design_file():
    from bsep_sim.server import schema
    fields = schema.field_list()
    L = ["# Design file", "",
         "Every field of a design file. The app shows the same fields as inputs. " + NOTE, "",
         "A design file is written in YAML. Numbers are in the unit given here, which is the SI unit, and the app converts them to the units you choose. "
         "A field without a default is off or worked out by the software when you leave it out. **Needed** marks the ones that you have to give.", "",
         "`[]` marks a list. Fields of `cooling[]` go under `- ` once for each cooling circuit.", ""]
    top, shown = None, set()
    for f in fields:
        path = f["path"]
        head = path.split(".")[0]
        if head != top:
            top = head
            block = "." in next((g["path"] for g in fields if g["path"].startswith(head + ".")), "")
            title = f"`{head}`" if block else None
            if title:
                L += ["", f"## {title}", ""]
                L += [BLOCK[head.replace("[]", "")], ""]
                L += ["| Field | Meaning | Unit | Default |", "|---|---|---|---|"]
                shown.add(head)
            elif "Single fields" not in shown:
                shown.add("Single fields")
                L += ["", "## Single fields", "", "| Field | Meaning | Unit | Default |", "|---|---|---|---|"]
        if f["kind"] == "block":
            continue
        leaf = path.split(".")[-1]
        own, unit = FIELD.get(path) or FIELD.get(leaf), f.get("unit")
        part = re.fullmatch(r"cooling\[\]\.(width|height|wall)\.(chamber|throat|exit|points)", path)
        if part:
            own = f"{ALONG[part[1]]} {PLACE[part[2]]}"
        elif (f.get("help") or "").strip() in UNITS and not own:                                             # the help is only a unit
            own, unit = leaf.replace("_", " ") if len(leaf) > 1 else "temperature", unit or f["help"].strip()
        label, text = _text(f.get("label")), _text(own or f.get("help"))
        if _words(label) <= _words(text):                                                                    # the help says it all again
            label = ""
        text = re.sub(r", (?:m|K|deg|Pa abs|kg/s)$", "", text) if unit and "abs" not in text else text              # the unit has its own column
        made_up = label.lower() == leaf.replace("_", " ").replace("[]", "").lower()                     # the label only repeats the name
        mean = text if text and (own or made_up or len(label) < 3 or text.lower().startswith(label.lower()[:12])) else ". ".join(x.rstrip(".") for x in (label, text) if x)
        if f.get("choices") and "`" not in mean:
            mean += ": " + ", ".join(f"`{c}`" for c in f["choices"])
        unit = {"deg": "°", "um": "µm", "m2": "m²", "m3": "m³"}.get(unit, unit or "")
        L.append(f"| `{path}` | {mean} | {unit} | {'**Needed**' if f.get('required') else _value(f.get('default'))} |")
    return "\n".join(L).rstrip() + "\n"


PAGES = {"commands.md": commands, "design-file.md": design_file}


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--check", action="store_true")
    check, old = p.parse_args(argv).check, []
    for name, make in PAGES.items():
        text, f = make(), OUT / name
        if check:
            old += [] if f.is_file() and f.read_text(encoding="utf-8") == text else [name]
        else:
            f.write_text(text, encoding="utf-8")
    if old:
        print(f"out of date: {', '.join(old)}. Run python docs/tools/reference_tables.py", file=sys.stderr)
    return 1 if old else 0


if __name__ == "__main__":
    sys.exit(main())
