# A52 · Find an experiment without switching branches

## What was missing

The retained steering study had a manually curated link to its
predecessor. Refreshing a new collection from its Git folder only saw
the steering checkout. A second branch with different Python but the
same recipes also disappeared under definition deduplication. The
[branch option](../../research-projects.md#find-experiments-on-other-branches)
preserves separate revisions and reports observed names. Commit
history alone makes no claim about training or the use of weights.

## Local verification on December 29

Started at ef1c07a9. Reproduced the missing option and the separate
failure on benchmark-only projects. Used isolated PostgreSQL 16, Python
3.12, CPU only, one math thread and a 4 GiB scope. The 25 refresh and
restore tests passed. The Chromium journey checked a branch named
trial/三, a skipped revision, both navigation directions and unchanged
model ancestry. It also exercised comparisons, imported weights and
mobile layout. Ruff and both JavaScript syntax checks passed.

```sh
PYTHONPATH="$PWD:$PWD/tests" python -m unittest -v test_tuldok_refresh_map test_tuldok_restore_study
node tests/browser_project_workspace_generations.cjs --shots "$OUT"
```

On a copy of the private collection the initial branch scan grew 108
entries to 117. Comparing against Git directly found two unindexed tips.
Both were restart comparisons with script subjects, no training recipes
and no steps. Including those benchmarks produced 119 entries across
71 repositories. All prior entries matched after excluding the three
new Git fields. Recipe counts include repeated definitions. None of
these numbers measures independent fits.

Checked all 81 distinct indexed tips against local heads, parent lines
in Git commit objects and the first-parent walk. The viewer could
follow 21 direct and seven more distant relationships. Exported Git
bundles and reopened all 11 additions through the study source reader.
Every checkout was clean and matched the recorded project and commit.
No models were trained and no database history was restored.

An isolated desktop using the installed viewer found 80 JEPA matches
at widths of 1440 and 390 pixels. Followed steering to the pattern
study and back, then followed the density branch three commits back
to the twelve-pair replication. Both restart analyses appeared without
model nodes. A repeat refresh of the retained collection left the JSON
and offline guide unchanged. Private evidence, bundles, audit scripts
and screenshots are in map-branches-2026-12-29 on the research disk.

The scan captures tips observed at refresh time. It can miss branches
deleted before discovery, unindexed intermediate work and older forks.
A branch name can also be reused in another repository. Verify the
project ID and indexed revision before restoring a study. Independent
researcher usability remains open.
