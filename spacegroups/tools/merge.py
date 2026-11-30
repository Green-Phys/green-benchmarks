"""Merge AFLOW per-SG picks with MP candidates where MP has an obvious advantage."""
import json, re

CAP_MIB = 128.0
aflow = {r["sg"]: r for r in json.load(open("aflow_selection.json"))}
mp = {int(k): v for k, v in json.load(open("mp_candidates.json")).items()}
sizes = json.load(open("element_sizes.json"))
OK, NAO, NAUX = set(sizes["OK"]), sizes["NAO"], sizes["NAUX"]


def formula_counts(formula, nsites):
    parts = [(e, float(n) if n else 1.0) for e, n in re.findall(r"([A-Z][a-z]?)(\d*\.?\d*)", formula)]
    tot = sum(n for _, n in parts)
    return {e: n * nsites / tot for e, n in parts}


def mp_estimate(c):
    counts = formula_counts(c["formula"], c["nsites"])
    nao = sum(n * NAO[e] for e, n in counts.items())
    naux = sum(n * NAUX[e] for e, n in counts.items())
    return int(round(nao)), int(round(naux)), round(naux * nao**2 * 16 / 2**20, 1)


def best_mp(sg, e_hull_max=0.1):
    good = []
    for c in mp.get(sg, []):
        if c["sg_check"] != sg or not set(c["elements"]) <= OK:
            continue
        if c["e_hull"] is None or c["e_hull"] > e_hull_max:
            continue
        nao, naux, f = mp_estimate(c)
        good.append(dict(c, nao_est=nao, naux_est=naux, factor_MiB_est=f))
    good.sort(key=lambda c: (c["factor_MiB_est"] > CAP_MIB, c["nsites"], c["theoretical"], c["factor_MiB_est"], c["e_hull"]))
    return good[0] if good else None


rows = []
for sg in range(1, 231):
    a, m = aflow[sg], best_mp(sg)
    if not a["runnable"] and m is None:
        # Unrunnable AFLOW chemistry: accept a less stable MP structure (symmetry test only).
        m = best_mp(sg, e_hull_max=0.2)
    a_f = a.get("factor_MiB_est")
    a_fits = a["runnable"] and a_f is not None and a_f <= CAP_MIB
    reason = None
    if m:
        m_fits = m["factor_MiB_est"] <= CAP_MIB
        if not a["runnable"]:
            reason = "AFLOW chemistry not runnable (no GTH basis/pseudo)"
        elif not a_fits and m_fits:
            reason = f"AFLOW factor ~{a_f} MiB > cap; MP ~{m['factor_MiB_est']} MiB fits"
        elif m["nsites"] * 2 <= a["natoms"]:
            reason = f"MP cell much smaller ({m['nsites']} vs {a['natoms']} atoms)"
    if reason:
        pick = dict(source="MP", id=m["id"], compound=m["formula"], natoms=m["nsites"],
                    nao_est=m["nao_est"], naux_est=m["naux_est"], factor_MiB_est=m["factor_MiB_est"],
                    e_hull=m["e_hull"], theoretical=m["theoretical"], reason=reason)
    else:
        pick = dict(source="AFLOW", id=a["label"], compound=a["compound"], natoms=a["natoms"],
                    nao_est=a.get("nao_est"), naux_est=a.get("naux_est"), factor_MiB_est=a_f,
                    runnable=a["runnable"], reason=None)
    pick.update(sg=sg, aflow_label=a["label"], aflow_compound=a["compound"], aflow_natoms=a["natoms"],
                mp_alternative=(m or {}).get("id"))
    f = pick["factor_MiB_est"]
    pick["fits_cap"] = f is not None and f <= CAP_MIB and pick.get("runnable", True)
    rows.append(pick)

json.dump(rows, open("spacegroup_selection.json", "w"), indent=1)
n = len(rows)
src = sum(r["source"] == "MP" for r in rows)
print(f"{n} space groups: {n - src} AFLOW, {src} MP")
print("runnable + under 128 MiB cap:", sum(r["fits_cap"] for r in rows))
for why in ["not runnable", "> cap", "much smaller"]:
    print(f"  switched ({why}):", sum(1 for r in rows if r["reason"] and why in r["reason"]))
print("still over cap or unrunnable:", [r["sg"] for r in rows if not r["fits_cap"]])
import statistics
print("natoms median:", statistics.median(r["natoms"] for r in rows), "max:", max(r["natoms"] for r in rows))
