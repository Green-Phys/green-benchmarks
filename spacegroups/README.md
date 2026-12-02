# Space-group suite

One small crystal for each of the 230 space groups, for testing Green's
crystal-symmetry code paths across every space group. Its first use is the
space-group integral archive (`green.df.space_group.v1`, green-mbtools
#70–#73 and the C++ consumers in green-symmetry, green-mbpt and green-gpu):
does an archive built from the irreducible pairs reconstruct every k-point
pair, for every space group?

The suite lives outside `systems/`, so `tools/run_all.sh` does not pick it
up. Each case is still a valid manifest (`tools/verify_manifest.py
spacegroups/cases/*/manifest.yaml` passes), so the existing init tooling can
consume it.

## Contents

```
spacegroups/
  README.md            this file
  SELECTION.md         one row per space group (generated)
  selection.json       the same, machine-readable (generated)
  cases/sgNNN/manifest.yaml   structure + basis + k-mesh for space group NNN (generated)
  tools/               scripts that regenerate everything above
```

Each manifest adds a `spacegroup_test` block with the space group, the source
(AFLOW or Materials Project) and its ID, the spglib check, the problem size
(nao, naux, size of one three-centre factor) and whether that factor fits
the current 128 MiB limit of the integral archive.

## How the structures were chosen

1. **AFLOW prototypes first.** The AFLOW Library of Crystallographic
   Prototypes covers all 230 space groups. For each space group, take the
   prototype with the fewest atoms in the primitive cell. Ties go to
   chemistry that is runnable with GTH pseudopotentials, then fewer species,
   then lighter elements.
2. **Materials Project where it is clearly better.** The AFLOW pick is
   replaced by the best MP entry with the same space group, only elements
   with GTH pseudopotentials, and an energy above hull ≤ 0.1 eV/atom, when:
   - the AFLOW chemistry is not runnable (no GTH basis or pseudopotential);
     here the hull limit is relaxed to 0.2 eV/atom if nothing else exists;
   - the AFLOW factor is above the 128 MiB limit and the MP one is not; or
   - the MP cell has at most half as many atoms.

   Among MP entries, ones that fit the limit come first, then fewer atoms,
   then experimentally known (non-theoretical) entries, then the smaller
   factor. The reason for each substitution is in `SELECTION.md`.
3. **Symmetry verification.** Every structure is reduced to its primitive
   cell with spglib, its atoms are snapped to the exact symmetric positions,
   and the space group is re-checked at a tolerance of 10⁻⁵. MP structures
   that are slightly distorted at a tight tolerance are idealized at the
   smallest tolerance (≤ 0.1 Å) that gives the intended space group. If none
   does, the case falls back to the AFLOW prototype; this happened for
   space group 51. All 230 cases pass.

Common settings for every case: `gth-dzvp-molopt-sr` basis, `gth-pbe`
pseudopotentials, even-tempered auxiliary basis (β = 2.5), 3×3×3 k-mesh,
the same as the solid-state benchmarks in `systems/`. These are integral
and symmetry tests, not physics benchmarks. Several structures are
hypothetical or metastable, and spin and electron-count parity were not
used as selection criteria.

## Current status

See `SELECTION.md` for the full table.

- 230 cases: 148 AFLOW prototypes, 82 Materials Project substitutes.
- 112 cases fit the 128 MiB per-factor limit of the integral archive. The
  others are blocked by that limit until green-mbtools#84 is decided.
- Space group 222 (Pn-3n) has no runnable structure: its smallest AFLOW
  prototype contains Ce, and Materials Project has no lanthanide-free entry
  in that space group.
- Cells range from 1 to 122 atoms (median 8). Sizes and run times grow
  quickly with cell size; large cases need the workstation pool, not a laptop.

## Regenerating

The scripts are run in order from a scratch directory. They need Python
with PySCF, spglib, ASE and PyYAML, plus a Materials Project API key in
`~/.mp_api_key` (free at next-gen.materialsproject.org). The MP API rejects
Python's default user agent, so the scripts send `User-Agent: mp-api-client`.

```
curl -sLO https://aflow.org/prototype-encyclopedia/prototype_index.html
python tools/parse_aflow_index.py prototype_index.html   # -> prototypes.json
python tools/pick_prototypes.py                          # -> aflow_selection.json, element_sizes.json
python tools/mp_query.py                                 # -> mp_candidates.json (resumable)
python tools/merge.py                                    # -> spacegroup_selection.json
python tools/fetch_structures.py                         # -> cases/sgNNN/structure.json (resumable)
python tools/build_suite.py <green-benchmarks>/spacegroups
```

Database contents change over time, so a rerun can pick different MP
entries. The committed manifests are the reference set.

## Sources and attribution

- AFLOW Library of Crystallographic Prototypes, https://aflow.org/prototype-encyclopedia/.
  M. J. Mehl et al., Comput. Mater. Sci. 136, S1 (2017),
  doi:10.1016/j.commatsci.2017.01.017; D. Hicks et al., Comput. Mater. Sci. 161, S1 (2019),
  doi:10.1016/j.commatsci.2018.10.043; D. Hicks et al., Comput. Mater. Sci. 199, 110450 (2021),
  doi:10.1016/j.commatsci.2021.110450; and Part 4 (2024), doi:10.1016/j.commatsci.2024.112988.
- Materials Project, https://next-gen.materialsproject.org (data under CC BY 4.0).
  A. Jain et al., APL Materials 1, 011002 (2013), doi:10.1063/1.4812323.

The manifests hold primitive-cell geometries derived from these sources.
The downloaded source files are not stored here.
