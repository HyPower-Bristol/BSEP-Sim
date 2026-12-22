# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Score the 2-propanol conductivity methods (Hopp & Gross 2019 GC; ethanol corresponding states; Chung) against the 2-propanol
conductivity data in data/extracted/props/ipa_transport_exp.csv (Ogiwara 1982).

NOT a held-out test: Hopp 2019 regressed the -OH group to all alcohol data in the Dortmund Data Bank, which almost
certainly contains Ogiwara 1982. Writes data/validation/ipa_conductivity_gc_residuals.csv.
"""
import csv
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from bsep_sim.props import ipa_transport as t

ROOT = Path(__file__).resolve().parents[1]


def run(write=True):
    src = ROOT / "data/extracted/props/ipa_transport_exp.csv"
    rows = [r for r in csv.DictReader(l for l in open(src, encoding="utf-8") if not l.startswith("#")) if r["property"] == "conductivity"]
    out = []
    for r in rows:
        T, p, k = float(r["T_K"]), float(r["p_MPa"]) * 1e6, float(r["value_SI"])
        v = t.conductivity_gc(T, p)
        out.append(dict(doi=r["doi"], table=r["table"], T_K=T, p_MPa=p / 1e6, k_exp=k, U_rel_pct=r["U_rel_pct"],
                        k_gc=v, dev_pct=100 * (v / k - 1), k_chung=t.conductivity(T, p),
                        dev_chung_pct=100 * (t.conductivity(T, p) / k - 1),
                        k_eth_cs=t.conductivity_ethanol_cs(T, p),
                        dev_eth_cs_pct=100 * (t.conductivity_ethanol_cs(T, p) / k - 1),
                        anchor=(T, p) == t.CS_ANCHOR[:2]))
    if write:
        with open(ROOT / "data/validation/ipa_conductivity_gc_residuals.csv", "w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(out[0]))
            w.writeheader()
            w.writerows(out)
    return out


if __name__ == "__main__":
    res = run()
    for r in res:
        print(f"{r['T_K']:7.2f} K  exp {r['k_exp']:.4f}  GC {r['k_gc']:.4f} ({r['dev_pct']:+.2f} %)  "
              f"Chung {r['k_chung']:.4f} ({r['dev_chung_pct']:+.1f} %)  eth-CS {r['dev_eth_cs_pct']:+.2f} %"
              + ("  (anchor)" if r["anchor"] else ""))
    d = [r["dev_pct"] for r in res]
    print(f"n {len(d)}  AAD {sum(map(abs, d)) / len(d):.2f} %  bias {sum(d) / len(d):+.2f} %  range {min(d):+.2f}..{max(d):+.2f} %")
