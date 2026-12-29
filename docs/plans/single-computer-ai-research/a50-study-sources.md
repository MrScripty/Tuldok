# A50 · Recover the editable project behind a research map entry

At 53d870ca a saved map entry could show a recipe but the study
folder under Documents sometimes contained only reports. The original
Plume JEPA study had a full project in a separate local archive.
A source directory with the same subjects can come from a replay
with a different project ID. Git clone alone can silently open the
bundle's latest commit instead of the intended study revision.

## Checks before implementation

On the 105-entry retained collection search for JEPA as in Map.
Count which entries record a project and revision, which have a
matching committed checkout under Documents, and which have an
available bundle. Only declare a source recovered if the exact
revision, project ID and complete recipe set with SHA-256 digests
match, the new Git checkout is clean and Tuldok can check it. Keep
all original IDs. Check analysis-only entries using their recorded
inventory and step digest. Exercise missing or swapped inputs,
altered recipes, ambiguous IDs, nested manifests, existing targets,
a historical commit other than HEAD and a moved checkout. Require
no database, network or execution of study code for source recovery.

Compare a plain clone with a map-directed restore when the desired
version is present but is the parent of the default branch. Exercise
both CLI and Python. Restore the original and annotated revisions into
fresh storage. Prefer a single working folder per project ID with
the other exact revisions available on named Git branches. Preserve
earlier work. Never rebind the existing local database or modify a
running desktop. Check the project chooser on isolated copies. Run
the original JEPA validation on CPU with CUDA hidden and at most
two worker processes, one math thread each and a 3 GiB limit. Compare
every validation measurement against the original, verify the resulting
products, inspect actual model ancestry and require zero remaining builds.
Report missing inputs, incomplete reproductions and checkout-only
results separately. These are software checks, not user timings.

## Evidence on December 29, 2026

The 105-entry library yielded 76 JEPA search matches. Only 49
specified both project and revision. Five of those had exact source
copies under Documents. Adding the full archive yielded 15 unpacked
matches. The bundle index covered all 49. The other 27 entries lack a
pinned project revision. No checkout was inferred for them.

At dac3ebaf the [source restore command](../../research-projects.md#restore-the-project-behind-a-saved-study)
recovered all 49 revisions, including two analyses and 1,000 recipe
definitions across 47 entries. Each of the 17 annotated bundles
opened at the design revision with plain Git clone. None opened at the
earlier measured revision. All 17 measured revisions restored directly
by study ID and matched the respective Git parent. Both Git and Tuldok
can recover the same history when given the right revision. This
measures correct selection from a map, not a speed advantage.

A separate file reader checked all recipe hashes, 32 distinct project
IDs, exact Git heads, clean status and empty remote lists. The local
Open JEPA.sh chooser gives each project one working directory. Seventeen
open on a study branch with design links and keep the earlier commit
on a measured branch. The other fifteen have one saved version each.
Selection leaves the current Git branch alone. Under Xvfb, Tk selected
and validated all 32 folders, found the twelve-pair replication by
name and opened the first workspace in an isolated profile. Repeated
on the installed folders. A launcher refresh found 68 projects in 70
checkouts with zero additions and byte-identical map JSON. The original
project IDs are retained. Existing bindings can require a fresh profile.

### Rebuild check

The frozen validation commit 1a90149b and mapped head 41b3a2d7
differ only by the final benchmark and two results CSVs. On Linux,
CPU PyTorch 2.14.0, Python 3.12.3, NumPy 2.3.5, SafeTensors 0.8.0
and private PostgreSQL 16, the mapped head produced 17 new products.
The eight training recipes ran 510 updates each. All eight weight files
were byte-identical to the originals. The independent check matched
all 384 validation observations and 41 arrays. Each evaluation's
recorded recipe input referred to its own new fit. The common JEPA
design parent supplied no training weights. A second plan showed no
work. This check did not repeat final evaluation or rebuild all studies.

Use the archive's original.map.json and plume-jepa.bundle in a
fresh directory with a disposable project home and database. Inspect
the scripts and the saved plan before approving a build.

```sh
export CUDA_VISIBLE_DEVICES='' OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
tu restore-study original.map.json plume-jepa plume-jepa.bundle rebuild
tu connect rebuild/project python "$CPU"
tu plan rebuild/project benchmarks/forecast-validation --save-review review
systemd-run --user --scope -p MemoryMax=3G -p MemorySwapMax=0 taskset -c 8,10 \
  "$CPU" -m tuldok_project build rebuild/project --review review --recipe-jobs 2 --evaluation-jobs 2 --yes
tu products rebuild/project --save-to validation
tu runs rebuild/project --json > runs.json
tu plan rebuild/project benchmarks/forecast-validation
```

The private study-sources-2026-12-29 archive retains the map,
selection records, hashes, scripts, new validation export and logs.
Copy recount.py alongside the fresh rebuild and validation folders
and pass the original plume-jepa-2026-12-28 archive root. All 39
restore, library refresh, Python v1 and offline evidence tests passed.
The tests include an older commit, wrong identities, missing recipes,
links, an invalid bundle, duplicate manifests, an occupied destination
and a swapped analysis digest.
