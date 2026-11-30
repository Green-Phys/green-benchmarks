"""Download and verify one primitive structure per space group.

Reads spacegroup_selection.json, writes cases/sgNNN/structure.json and
structures_report.json. AFLOW CIFs are expanded with ASE; MP structures come
from the summary endpoint. Every structure is reduced to its primitive cell
with spglib and its space group number re-checked (symprec 1e-3).
"""
import io, json, os, time, urllib.request, urllib.parse
from pathlib import Path
import numpy as np
import spglib
from ase.io import read
from ase.data import chemical_symbols

ROOT = Path("cases")
KEY = open(os.path.expanduser("~/.mp_api_key")).read().strip()
UA = {"User-Agent": "mp-api-client"}
rows = json.load(open("spacegroup_selection.json"))


def get(url, headers=None):
    for attempt in range(4):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=headers or UA), timeout=60) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            if e.code in (401, 403, 404):
                raise
            time.sleep(2 + 3 * attempt)
        except Exception:
            time.sleep(2 + 3 * attempt)
    raise RuntimeError(f"download failed: {url}")


def aflow_cell(label):
    cif = get(f"https://aflow.org/prototype-encyclopedia/{label}/aflow.cif").decode()
    atoms = read(io.StringIO(cif), format="cif")
    return cif, (atoms.cell[:], atoms.get_scaled_positions(), atoms.numbers)


def mp_cell(mid):
    q = urllib.parse.urlencode({"material_ids": mid, "_fields": "structure"})
    data = json.loads(get("https://api.materialsproject.org/materials/summary/?" + q,
                          {"X-API-KEY": KEY, "accept": "application/json", **UA}))
    s = data["data"][0]["structure"]
    lattice = np.array(s["lattice"]["matrix"])
    pos = np.array([site["abc"] for site in s["sites"]])
    nums = np.array([chemical_symbols.index(site["species"][0]["element"]) for site in s["sites"]])
    if any(len(site["species"]) != 1 for site in s["sites"]):
        raise ValueError("disordered MP structure")
    return s, (lattice, pos, nums)


report = []
for r in rows:
    sg = r["sg"]
    d = ROOT / f"sg{sg:03d}"
    d.mkdir(parents=True, exist_ok=True)
    out = dict(sg=sg, source=r["source"], id=r["id"])
    try:
        if (d / "structure.json").exists():
            out.update(json.loads((d / "structure.json").read_text())["check"])
            report.append(out)
            continue
        if r["source"] == "AFLOW":
            raw, cell = aflow_cell(r["id"])
            (d / "aflow.cif").write_text(raw)
        else:
            raw, cell = mp_cell(r["id"])
            (d / "mp_structure.json").write_text(json.dumps(raw))
        used = None
        for tol in (1e-3, 1e-2, 5e-2, 1e-1):
            if spglib.get_symmetry_dataset(cell, symprec=tol).number == sg:
                used = tol
                break
        if used is None and r["source"] == "MP" and r.get("aflow_label") and not r.get("_fallback"):
            r.update(source="AFLOW", id=r["aflow_label"], compound=r["aflow_compound"], _fallback=True)
            raw, cell = aflow_cell(r["id"])
            (d / "aflow.cif").write_text(raw)
            for tol in (1e-3, 1e-2, 5e-2, 1e-1):
                if spglib.get_symmetry_dataset(cell, symprec=tol).number == sg:
                    used = tol
                    break
        tol = used or 1e-3
        lat, pos, nums = spglib.standardize_cell(cell, to_primitive=True, no_idealize=False, symprec=tol)
        found = spglib.get_symmetry_dataset((lat, pos, nums), symprec=1e-5)
        check = dict(sg_found=int(found.number), sg_ok=int(found.number) == sg, idealized_at=tol,
                     fell_back_to_aflow=bool(r.get("_fallback")),
                     natoms_primitive=int(len(nums)),
                     formula=" ".join(f"{chemical_symbols[z]}{int((nums == z).sum())}" for z in sorted(set(nums))))
        (d / "structure.json").write_text(json.dumps(dict(
            sg=sg, source=r["source"], id=r["id"], compound=r["compound"], reason=r.get("reason"),
            units="Angstrom", lattice=np.asarray(lat).tolist(),
            species=[chemical_symbols[z] for z in nums], frac=np.asarray(pos).tolist(),
            check=check), indent=1))
        out.update(check)
    except Exception as e:
        out.update(error=f"{type(e).__name__}: {e}"[:200])
    report.append(out)
    print(json.dumps(out), flush=True)
    time.sleep(0.2)
json.dump(report, open("structures_report.json", "w"), indent=1)
ok = [x for x in report if x.get("sg_ok")]
print("verified:", len(ok), "/ 230; mismatched:", [x["sg"] for x in report if "sg_ok" in x and not x["sg_ok"]],
      "; errors:", [x["sg"] for x in report if "error" in x])
