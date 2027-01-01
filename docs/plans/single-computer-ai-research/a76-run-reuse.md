# A76 · Follow a reused run across saved studies

## Before changing the Map

Start on 9b3439de. The retained library has 346 studies. The steering
margin evaluation reuses 24 steering depth controllers. For each fit,
the producing study records two inventories and the later study one.
Both evaluations should be reachable from the same fit, wherever the
reader started. Search by exact run ID should still identify its producer.

Use an isolated copy of the native library, private PostgreSQL and a
CPU-only loopback server. Before and after, start from each margin score
and follow its subject. Compare the fit and both consumer IDs with the
two original study reports, independent of the Map. Follow the earlier
score to the fit and back to the later score. Open the exact recipe run.
Check focus and narrow layout at 390 and 1440 pixels and inspect images.

Also exercise two different fits of one recipe at one revision, repeated
inventory copies, distinct projects with matching IDs, ambiguous producers,
and the distinction between recorded inputs and declared sources.
Keep graph validation and search scoped to their original files and
projects. Preserve input roles and inventory digests. Do not infer use
from matching outputs, recipe names or revisions. No change to stored
data, project code, training, permissions or checkpoint ancestry.

Run the existing library browser, startup and relevant Map tests.
Retain the private browser procedure and results. Report any limits on
what a reader can conclude from the exports.

## Results on 1 January 2027

Before the change, the first steering margin score led to the right
fit but **Used by** showed only the margin score. The earlier depth
score was missing. A second browser fixture reproduced the omission
with two fits of one recipe that had identical output digests.

At 9f02eb39 the [native library](../../research-projects.md) indexes
each consistent run once per file and project. Study search still
identifies where it was produced. Recorded uses, inventory digests and
researcher declarations remain distinct. An ambiguous destination
outside the current study gets a readable ID and no navigation button.

Both the staged reader and installed desktop reader passed at 390 and
1440 pixels. For each of the 24 fits, we followed margin score → fit →
depth score → fit → margin score, then opened the exact fit in its
producing study. IDs agreed with the two study reports. Both inventory
digests matched the original products.json files, even when the same
inventory was listed twice. The 346-study library stayed byte-identical.
We checked keyboard focus, overflow, screenshots, reload and sign-out.
The private map-reuse-2027-01-01 archive holds the browser procedure,
results and previous reader. No live project or database was used.

### Recheck

From the repo root with a disposable PostgreSQL 16 database configured
in TULDOK_DATABASE_URL and a private settings directory, these passed
on Python 3.12 and Node 24. The Python runs covered 60 Map tests and
32 desktop tests. The startup suite rejected conflicting output and
role records. The browser suite passed all 24 checks, including separate
files, unrelated projects, repeated links and ambiguous destinations.

```sh
export PYTHONPATH="$PWD:$PWD/tests" CUDA_VISIBLE_DEVICES=''
python3 -m unittest test_research_map test_research_map_coverage \
  test_tuldok_map_results test_tuldok_map_sources test_tuldok_refresh_map \
  test_tuldok_map_inputs test_tuldok_map_backups
TULDOK_TEST_DESKTOP=1 xvfb-run -a python3 -m unittest test_tuldok_project_desktop
node tests/test_research_library_startup.cjs
node tests/browser_project_workspace_generations.cjs
```

The result concerns saved input links only. Runs without exported input
history and unrecorded reuse remain outside the evidence. These were
automated tests. Independent usability assessment remains open.
