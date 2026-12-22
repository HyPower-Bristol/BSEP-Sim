# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Extract pure-component data sets for one compound from NIST TRC ThermoML files to a flat CSV.

Usage: python -I tools/extract_thermoml.py <dir with *.xml> <compound common name> <out.csv>

Only data sets with exactly one component (pure fluid) are kept. Each row carries the property,
its value, the stated expanded uncertainty and its coverage when the file gives them, the state
variables (T, p) and the source DOI and publication year.
"""

import csv
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

NS = "{http://www.iupac.org/namespaces/ThermoML}"


def _t(el, path):
    x = el.find(_p(path))
    return None if x is None else (x.text or "").strip()


def _p(path):
    return "/".join(NS + s for s in path.split("/"))


def extract(xml_path, compound):
    root = ET.parse(xml_path).getroot()
    doi = _t(root, "Citation/sDOI")
    year = _t(root, "Citation/yrPubYr")
    org = None
    for c in root.findall(_p("Compound")):
        names = [n.text.strip().lower() for n in c.findall(_p("sCommonName"))]
        if compound.lower() in names:
            org = _t(c, "RegNum/nOrgNum")
    if org is None:
        return []
    rows = []
    for ds in root.findall(_p("PureOrMixtureData")):
        comps = [_t(c, "RegNum/nOrgNum") for c in ds.findall(_p("Component"))]
        if comps != [org]:
            continue
        phases = [p.text.strip() for p in ds.findall(_p("PhaseID/ePhase"))]
        props = {}
        for pr in ds.findall(_p("Property")):
            num = _t(pr, "nPropNumber")
            name = pr.find(".//" + NS + "ePropName")
            props[num] = name.text.strip() if name is not None else "?"
        variables = {}
        for v in ds.findall(_p("Variable")):
            num = _t(v, "nVarNumber")
            vt = v.find(_p("VariableID/VariableType"))
            variables[num] = vt[0].text.strip() if vt is not None and len(vt) else "?"
        constraints = {}
        for c in ds.findall(_p("Constraint")):
            ctype = c.find(_p("ConstraintID/ConstraintType"))
            ct = ctype[0] if ctype is not None and len(ctype) else None
            val = _t(c, "nConstraintValue")
            if ct is not None and val:
                constraints[ct.text.strip()] = float(val)
        for nv in ds.findall(_p("NumValues")):
            state = dict(constraints)
            for vv in nv.findall(_p("VariableValue")):
                state[variables.get(_t(vv, "nVarNumber"), "?")] = float(_t(vv, "nVarValue"))
            for pv in nv.findall(_p("PropertyValue")):
                unc = pv.find(".//" + NS + "nCombExpandUncertValue")
                cov = pv.find(".//" + NS + "nCoverageFactor")
                rows.append({
                    "doi": doi, "year": year, "phase": "+".join(phases),
                    "property": props.get(_t(pv, "nPropNumber"), "?"),
                    "value": float(_t(pv, "nPropValue")),
                    "U_expanded": float(unc.text) if unc is not None else "",
                    "coverage": float(cov.text) if cov is not None else "",
                    "T_K": state.get("Temperature, K", ""),
                    "p_kPa": state.get("Pressure, kPa", ""),
                    "rho_kg_m3": state.get("Mass density, kg/m3", ""),
                })
    return rows


def main():
    src, compound, out = Path(sys.argv[1]), sys.argv[2], Path(sys.argv[3])
    rows = []
    for f in sorted(src.glob("*.xml")):
        if f.name.startswith("._"):
            continue
        rows += extract(f, compound)
    if not rows:
        raise SystemExit("no pure-component rows found")
    out.parent.mkdir(parents=True, exist_ok=True)
    with open(out, "w", encoding="utf-8", newline="") as fh:
        fh.write(f"# Pure {compound} data extracted from NIST TRC ThermoML files in {src} by "
                 "tools/extract_thermoml.py. Experimental data, internal validation use.\n")
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    by = {}
    for r in rows:
        by.setdefault((r["doi"], r["property"], r["phase"]), 0)
        by[(r["doi"], r["property"], r["phase"])] += 1
    for k, n in sorted(by.items()):
        print(n, *k)


if __name__ == "__main__":
    main()
