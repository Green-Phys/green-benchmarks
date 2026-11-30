#!/usr/bin/env python3
"""Parse the AFLOW prototype index into prototypes.json.

Input: prototype_index.html, downloaded from
https://aflow.org/prototype-encyclopedia/prototype_index.html
Output: prototypes.json (one record per prototype) in the current directory.
"""
import json
import re
import sys

html = open(sys.argv[1] if len(sys.argv) > 1 else "prototype_index.html").read()
out = []
for row in re.findall(r"<tr>(.*?)</tr>", html, re.S)[1:]:
    cells = [re.sub(r"<[^>]+>", "", c).strip() for c in re.findall(r"<td[^>]*>(.*?)</td>", row, re.S)]
    if len(cells) < 9:
        continue
    compound = re.sub(r"\$_\{([^}]*)\}\$", r"\1", cells[1]).replace("$", "")
    out.append(dict(hash=cells[0], compound=compound, nspecies=int(cells[2]), natoms=int(cells[3]),
                    pearson=cells[4], strukt=cells[5], label=cells[6], sg=int(cells[8]),
                    notes=cells[9] if len(cells) > 9 else ""))
json.dump(out, open("prototypes.json", "w"), indent=0)
print(len(out), "prototypes;", len({p["sg"] for p in out}), "space groups")
