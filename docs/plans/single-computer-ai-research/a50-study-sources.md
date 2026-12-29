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
