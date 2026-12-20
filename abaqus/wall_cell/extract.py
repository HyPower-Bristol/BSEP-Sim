# abaqus python extract.py  -> abaqus_results.csv (nodal-averaged S at the probe nodes; NT11 from the heat job)
import csv
from odbAccess import openOdb
from abaqusConstants import ELEMENT_NODAL
probes = {'max_q': {'hot_mid': 1, 'hot_root': 625, 'cold_mid': 17, 'cold_root': 485}, 'chamber': {'hot_mid': 1, 'hot_root': 625, 'cold_mid': 17, 'cold_root': 485}, 'exit': {'hot_mid': 1, 'hot_root': 625, 'cold_mid': 17, 'cold_root': 485}, 'plate': {'hot_mid': 1, 'hot_root': 409, 'cold_mid': 17, 'cold_root': 323}
rows = []
for tag, pr in sorted(probes.items()):
    so = openOdb(tag + "_stress.odb", readOnly=True)
    fr = so.steps["LOAD"].frames[-1]
    S = fr.fieldOutputs["S"].getSubset(position=ELEMENT_NODAL)
    acc = {}
    for v in S.values:
        acc.setdefault(v.nodeLabel, []).append((v.data, v.mises))
    T = {}
    if tag != "plate":
        ho = openOdb(tag + "_heat.odb", readOnly=True)
        for v in ho.steps["HEAT"].frames[-1].fieldOutputs["NT11"].values:
            T[v.nodeLabel] = v.data
        ho.close()
    for name, n in sorted(pr.items()):
        d = acc[n]
        k = len(d)
        s = [sum(x[0][i] for x in d) / k for i in range(4)]
        mises = sum(x[1] for x in d) / k
        rows.append([tag, name, n, T.get(n, ""), s[0] / 1e6, s[1] / 1e6, s[2] / 1e6, s[3] / 1e6, mises / 1e6])
    so.close()
with open("abaqus_results.csv", "w") as f:
    w = csv.writer(f)
    w.writerow(["station", "point", "node", "T_K", "S11_MPa", "S22_MPa", "S33_MPa", "S12_MPa", "Mises_MPa"])
    w.writerows(rows)
