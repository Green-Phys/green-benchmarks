"""For each space group, fetch the smallest-cell MP entries (no structures yet)."""
import json, os, time, urllib.error, urllib.parse, urllib.request

KEY = open(os.path.expanduser("~/.mp_api_key")).read().strip()
FIELDS = "material_id,formula_pretty,nsites,elements,energy_above_hull,theoretical,symmetry"
out = json.load(open("mp_candidates.json")) if os.path.exists("mp_candidates.json") else {}
for sg in range(1, 231):
    if str(sg) in out:
        continue
    q = urllib.parse.urlencode({
        "spacegroup_number": sg, "_fields": FIELDS, "_sort_fields": "nsites",
        "_limit": 60, "deprecated": "false"})
    req = urllib.request.Request("https://api.materialsproject.org/materials/summary/?" + q,
                                 headers={"X-API-KEY": KEY, "accept": "application/json", "User-Agent": "mp-api-client"})
    for attempt in range(4):
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                data = json.load(r)["data"]
            break
        except urllib.error.HTTPError as e:
            err = f"HTTP {e.code}"
            if e.code in (401, 403):
                raise SystemExit(f"sg {sg}: {err} -- authentication/access refused, stopping")
            time.sleep(2 + 3 * attempt)
        except Exception as e:
            err = str(e)
            time.sleep(2 + 3 * attempt)
    else:
        print(sg, "FAILED", err[:120], flush=True)
        continue
    out[str(sg)] = [dict(id=d["material_id"], formula=d["formula_pretty"], nsites=d["nsites"],
                    elements=d["elements"], e_hull=d.get("energy_above_hull"),
                    theoretical=d.get("theoretical"),
                    sg_check=(d.get("symmetry") or {}).get("number")) for d in data]
    json.dump(out, open("mp_candidates.json", "w"))
    print(f"{len(out)}/230 done (sg {sg}: {len(data)} entries)", flush=True)
    time.sleep(0.15)
json.dump(out, open("mp_candidates.json", "w"), indent=0)
print("space groups with MP entries:", sum(1 for v in out.values() if v), "/ 230")
