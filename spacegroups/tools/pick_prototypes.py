"""Pick one AFLOW prototype per space group; estimate GTH/ETB sizes."""
import json, re, sys
import numpy as np
from pyscf.pbc import gto, df
from pyscf.data.elements import ELEMENTS, MASSES

protos = json.load(open("prototypes.json"))
OK = set()
NAO, NAUX = {}, {}
for el in ELEMENTS[1:87]:
    try:
        c = gto.Cell(a=np.eye(3) * 6, atom=f"{el} 0 0 0", basis="gth-dzvp-molopt-sr",
                     pseudo="gth-pbe", spin=None, verbose=0)
        c.spin = c.nelectron % 2
        c.build()
        NAO[el] = c.nao_nr()
        NAUX[el] = gto.Cell(a=c.a, atom=c.atom, basis=df.aug_etb(c, beta=2.5), verbose=0,
                            spin=c.spin, pseudo="gth-pbe").build().nao_nr()
        OK.add(el)
    except Exception:
        pass

def elements(comp):
    return sorted(set(re.findall(r"[A-Z][a-z]?", comp)))

def stoich_counts(label, natoms):
    # label like A2B_cF12_225_c_a-001: species stoichiometry prefix
    pre = label.split("_")[0]
    parts = re.findall(r"([A-Z])(\d*)", pre)
    ws = np.array([int(n or 1) for _, n in parts], float)
    return ws / ws.sum() * natoms

def estimate(p):
    els = elements(p["compound"])
    if not els or any(e not in OK for e in els):
        return None, None
    # crude: distribute atoms evenly over listed elements weighted by stoichiometry order
    counts = stoich_counts(p["label"], p["natoms"])
    if len(counts) != len(els):
        counts = np.full(len(els), p["natoms"] / len(els))
    nao = sum(c * NAO[e] for c, e in zip(counts, els))
    naux = sum(c * NAUX[e] for c, e in zip(counts, els))
    return int(round(nao)), int(round(naux))

best = {}
for p in protos:
    els = elements(p["compound"])
    runnable = bool(els) and all(e in OK for e in els)
    mass = sum(MASSES[ELEMENTS.index(e)] for e in els if e in ELEMENTS) if els else 1e9
    key = (p["natoms"], not runnable, p["nspecies"], mass)
    if p["sg"] not in best or key < best[p["sg"]][0]:
        best[p["sg"]] = (key, p)
rows = []
for sg in range(1, 231):
    p = dict(best[sg][1])
    p["runnable"] = not best[sg][0][1]
    p["nao_est"], p["naux_est"] = estimate(p)
    if p["nao_est"]:
        p["factor_MiB_est"] = round(p["naux_est"] * p["nao_est"] ** 2 * 16 / 2**20, 1)
    rows.append(p)
json.dump(rows, open("aflow_selection.json", "w"), indent=1)
json.dump({"OK": sorted(OK), "NAO": NAO, "NAUX": NAUX}, open("element_sizes.json", "w"))
na = np.array([r["natoms"] for r in rows])
print("natoms per SG: min", na.min(), "median", np.median(na), "max", na.max())
print("runnable chemistry:", sum(r["runnable"] for r in rows), "/ 230")
fm = [r.get("factor_MiB_est") for r in rows if r.get("factor_MiB_est") is not None]
print("est factor <=128MiB:", sum(f <= 128 for f in fm), "of", len(fm))
print("natoms buckets:", {b: int(((na > lo) & (na <= b)).sum()) for lo, b in [(0, 2), (2, 4), (4, 8), (8, 16), (16, 32), (32, 1000)]})
