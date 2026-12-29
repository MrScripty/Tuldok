# A42 · Keep comparisons in saved maps

## Checks before implementation

At 4775e094, Map receives comparison relationships. Does the library
retain them across a download and reopening? Exercise the existing
stepper comparison, a comparison without ancestry and the two-seed
character flow replay. Require navigation in both directions within
the same study. Keep design, inputs, transfers and tree placement
unchanged. Save references only. No excerpts or explanations in
downloaded snapshots. Older maps must still open. A malformed or
missing comparison target must leave the prior selection usable.
Check in a read-only browser session with a disposable database.

## Results · 29 December 2026

At 4775e094 the downloaded adapter lacked the reference to stepper-k1.
At f0bcad47 the browser read its saved file, followed the comparison
both ways and kept both peers of stepper-k1. A missing recipe in the
next file left the previous selection intact. A comparison-only model
had no parent or children. Notes and excerpts stayed out of the file.

With a disposable PostgreSQL 16 cluster, temporary project home and
headless Chromium, ran the following checks.

```sh
node tests/browser_project_workspace_generations.cjs
node --test tests/test_project_author.cjs tests/test_workspace_reads.cjs \
    tests/test_workspace_approval_summary.cjs
```

The browser journey and 38 Node tests passed. A second journey on the
character-flow study used a read-only session at 1440 and 390 CSS pixels.
Both seeds reached the matching recipe and returned before and after
export. The collection test used a copy of the retained installation.
Of 95 entries, 19 contained 498 comparison declarations. Checked every
declared target against the saved recipe and compared every displayed
peer list with the expected symmetric set. Removing just the additional
field reproduced the earlier index. All 63 retained research recipe sets
were indexed. Two packaged examples and two test fixtures were excluded.

The pre-existing HTML collection has no comparison field. The local
`Research comparisons.map.json` snapshot includes the declared links
from its pinned recipes. It cannot recover comparisons that were never
recorded. The private `matrix-controls-2026-12-29` archive contains the
generation, verification and browser drivers and the previous script.
The retained installation uses the checked library script.
