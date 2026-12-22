# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""User-defined propellants for the CEA layer (docs/models/propellants.md, "User-defined propellants"). SI units, molar values per mole.

A propellant is one or more components. Each has a chemical formula and an assigned enthalpy at a stated temperature, given
  directly      formula, enthalpy in J/mol and its temperature,
  by name       a record of CEA's thermo.inp, for example CH3OH(L),
  as a card     the reactant lines of a CEA or RocketCEA input.
The enthalpy is moved from the stated temperature to the injection temperature with cp when that is given.
The propellant travels through the performance calls as one string, "USER:" and compact JSON, so that caches keep working.
"""
from __future__ import annotations

import functools
import json
import re
from pathlib import Path

CAL = 4.184
# IUPAC standard atomic weights (abridged), kg/kmol
ATOMIC = dict(H=1.008, He=4.0026, Li=6.94, Be=9.0122, B=10.81, C=12.011, N=14.007, O=15.999, F=18.998, Na=22.990, Mg=24.305, Al=26.982, Si=28.085, P=30.974,
              S=32.06, Cl=35.45, Ar=39.95, K=39.098, Ca=40.078, Ti=47.867, Fe=55.845, Cu=63.546, Br=79.904, I=126.90)


def parse_formula(text):
    """'C3H8O' or 'C 3 H 8 O 1' -> {'C': 3.0, 'H': 8.0, 'O': 1.0}. Fractional counts are allowed."""
    s = re.sub(r"\s+", "", str(text))
    parts = re.findall(r"([A-Z][a-z]?)(\d+(?:\.\d+)?)?", s)
    if not s or "".join(a + b for a, b in parts) != s:
        raise ValueError(f"formula {text!r}: write element symbols and counts, for example C3H8O")
    out = {}
    for el, n in parts:
        if el not in ATOMIC:
            raise ValueError(f"formula {text!r}: element {el!r} is not available")
        out[el] = out.get(el, 0.0) + (float(n) if n else 1.0)
    if any(not v > 0 for v in out.values()):
        raise ValueError(f"formula {text!r}: every count must be above 0")
    return out


def molar_mass(formula):
    """kg/mol of a formula dict."""
    return sum(ATOMIC[e] * n for e, n in formula.items()) * 1e-3


@functools.lru_cache(maxsize=1)
def _records():
    """{name: (formula, enthalpy J/mol, T_ref K, condensed)} of thermo.inp: products at 298.15 K, reactants with one tabulated temperature at that one."""
    import rocketcea
    lines = (Path(rocketcea.__file__).parent / "thermo.inp").read_text(encoding="utf-8", errors="replace").splitlines()
    out, i = {}, 0
    while i < len(lines) - 2:
        head = lines[i + 1]
        if lines[i][:1] in ("!", " ", "") or not re.match(r"\s?\d+\s", head[:3]) or len(head) < 80:
            i += 1
            continue
        n = int(head[:2])
        f = {}
        for j in range(10, 50, 8):
            el, cnt = head[j:j + 2].strip(), head[j + 2:j + 8].strip()
            if el and float(cnt or 0) != 0.0:
                f[el.capitalize()] = float(cnt)
        T = 298.15 if n else float(lines[i + 2][:11])
        out.setdefault(lines[i][:18].split()[0], (f, float(head[65:80]), T, head[50:52].strip() != "0"))
        i += 2 + 3 * max(n, 0) if n else 3
    return out


def from_thermo(name):
    """Component dict of a thermo.inp record."""
    try:
        f, h, T, _ = _records()[name]
    except KeyError:
        near = [k for k in _records() if k.lower().startswith(str(name)[:3].lower())][:8]
        raise ValueError(f"{name!r} is not in CEA's thermo.inp" + (f" (similar: {', '.join(near)})" if near else "")) from None
    if any(e not in ATOMIC for e in f):
        raise ValueError(f"{name}: an ion or an element outside the supported list")
    return dict(name=name, formula=f, h=h, T_ref=T, w=1.0, cp=None)


def from_card(text):
    """[component dict] from CEA reactant lines: fuel|oxid NAME El n El n ... wt%=.. h,cal=.. t(k)=.. (h,j / h,kj and t(c), t,k also)."""
    joined = []
    for ln in str(text).splitlines():
        ln = ln.split("!")[0].strip()
        if not ln:
            continue
        if re.match(r"(?i)(fuel|oxid|name)", ln):
            joined.append(ln)
        elif joined:
            joined[-1] += " " + ln
        else:
            raise ValueError("card: the first line must start with fuel, oxid or name")
    out = []
    for ln in joined:
        s = re.sub(r"\s*=\s*", "=", ln)
        head = re.match(r"(?i)(?:fuel|oxid|name)\w*[\s=]+(\S+)\s*(.*)", s)
        if not head:
            raise ValueError(f"card: no species name in {ln!r}")
        name, rest = head.groups()
        kv = {k.lower(): float(v) for k, v in re.findall(r"([A-Za-z][\w,()%]*)=([-+\d.Ee]+)", rest)}
        f = re.sub(r"[A-Za-z][\w,()%]*=[-+\d.Ee]+", " ", rest).strip()
        w = next((v for k, v in kv.items() if k.startswith("wt")), 100.0)
        T = next((v for k, v in kv.items() if k in ("t(k)", "t,k", "t")), None)
        T = next((v + 273.15 for k, v in kv.items() if k in ("t(c)", "t,c")), T)
        h = next((v * {"cal": CAL, "kcal": CAL * 1e3, "j": 1.0, "kj": 1e3}[k[2:]] for k, v in kv.items() if k[:2] == "h," and k[2:] in ("cal", "kcal", "j", "kj")), None)
        if h is None or not f:
            c = from_thermo(name)
            if h is not None:
                c.update(h=h, T_ref=T or c["T_ref"])
        else:
            if T is None:
                raise ValueError(f"card: {name} gives an enthalpy without its temperature t(k)")
            c = dict(name=name, formula=parse_formula(f), h=h, T_ref=T, w=1.0, cp=None)
        c["w"] = w / 100.0
        out.append(c)
    if not out:
        raise ValueError("card: no reactant lines")
    return out


def spec(name, components):
    """The string that carries a user propellant: components need formula, h, T_ref, w and cp (or None). Mass fractions must add to 1."""
    tot = sum(c["w"] for c in components)
    if not abs(tot - 1.0) < 1e-3:
        raise ValueError(f"user propellant {name!r}: the mass fractions add to {tot:g}, they must add to 1")
    comp = [dict(n=c["name"], f=c["formula"], h=round(c["h"], 3), t=c["T_ref"], w=c["w"] / tot, c=c.get("cp")) for c in components]
    return "USER:" + json.dumps(dict(name=name, comp=comp), separators=(",", ":"), sort_keys=True)


def is_user(s):
    return isinstance(s, str) and s.startswith("USER:")


def decode(s):
    return json.loads(s[5:])


def enthalpy(c, T):
    """J/mol of a decoded component at the injection temperature."""
    return c["h"] + (c["c"] * molar_mass(c["f"]) * (T - c["t"]) if c["c"] is not None and T is not None else 0.0)


def card(s, kind, T):
    """(card text, mass-weighted molar enthalpy J/mol) for RocketCEA. kind: 'fuel' or 'oxid'. Names are kept out of thermo.inp so that CEA
    uses the formula and the enthalpy given."""
    lines, n, h = [], 0.0, 0.0
    for i, c in enumerate(decode(s)["comp"]):
        hc = enthalpy(c, T)
        f = " ".join(f"{e} {v:g}" for e, v in c["f"].items())
        lines.append(f"{kind} U{i + 1}-bsep {f} wt%={100 * c['w']:.6f} h,cal={hc / CAL:.4f} t(k)={T if T is not None else c['t']:.3f}")
        mol = c["w"] / molar_mass(c["f"])
        n, h = n + mol, h + mol * hc
    return "\n".join(lines), h / n
