# A38 · Does the research map cover the retained experiments?

## Check before accepting the expanded collection

The initial map had 54 entries. The paired case comparison used
three Git bundles. Only the decoder recipe set matched the index.
The other two shared model names with earlier studies. Looking at
the presence of a study title or recipe name missed that difference.

Compare the original and rebuilt HTML with an independent reader.
Scan the two private collections for unpacked Tuldok projects and
standalone Git bundle heads. Group identical sets of recipe names
and SHA-256 digests. Verify every design parent and named recipe
input against the original recipe JSON. Count a whole set once even
when several replays used it. Count sets with a different recipe
separately. List any exclusions and require zero missing research
sets. Break a relationship without changing the recipe digest in the
index and require the audit to fail. Check navigation in both views
and retain the before and after files.

This is a retrospective acceptance check. Inventory totals and the
first browser results were known before writing the independent reader.

## Results on December 29, 2026

The [standalone audit](a38_coverage.py) found **20 missing sets**
in the original map and **zero** in the replacement. Deleting just
the Design role from the LoRA branch at seed 17 produced one missing
set. Keeping Design and dropping only the base model input also
produced one. In both tests the name, recorded recipe digest and
other links stayed the same.

| Saved collection | Original | Expanded |
| --- | ---: | ---: |
| Studies, checks and analyses | 54 | 75 |
| Project revisions | 25 | 45 |
| Distinct sets of recipes | 23 | 43 |
| Recipe entries | 511 | 655 |
| Checkpoints | 60 | 60 |
| Verified transfers | 12 | 12 |

Calibration, shift and readout projects share the same recipe set.
Keeping their separate reports matters. The additional entries include
the image and plume case replays, startup and evaluation variants,
JEPA pilots, decoder checkpoint exercise and sweep history replay.
A quick check is not another independent result. A replayed trial
can rank an earlier curve without training another model.

At 10303bcd the offline generator checked source files and both sides
of saved transfers. A Chromium test selected every study and checked
report paths. A second test loaded the collection through the installed
workspace with the library from c103e4de and the small project at
3ac9d28. It counted each study, followed all twelve transfers, opened
four image variants from their shared design and four trial branches
from one validation history. Desktop and narrow layouts passed at
1440 and 390 pixels. Researcher time remains unmeasured.

## Running the audit

Use Python 3.12 and Git with trusted local files. From this directory run

```sh
python a38_coverage.py "$library/Research map.html" "$library" "$archive"
```

The two roots contain the working copies and the full local archives.
The script reads the embedded data without executing HTML. It ignores
the generated Map sources directory, reads project recipes and opens
standalone Git bundles in temporary bare repositories. The December 29 audit checked HEAD
where available, otherwise every listed tip. [A59](a59-retained-branches.md)
also checks all advertised local branches and supports incremental
backups with an explicit reference. The December 29 collection contained
260 bundles with 157 distinct selected revisions. Identical recipe
sets across replays count once. It reports the first path for each
missing set and exits nonzero. Paths are private.

Inspect each mismatch. To reproduce the local exclusions repeat
`--exclude DIGEST` for the four recorded sets in omitted.txt, the two
packaged examples (text intents and tiny project) and the buildable
and minimal software test fixtures. Any change to their recipes
requires fresh review. The private map-coverage-2026-12-29 folder
contains the wrapper, excluded digests, snapshots, logs and browser
evidence. The audit checks recipe coverage and declared links. It
cannot detect a missing copy with identical recipes, unlisted historical
commits, changes confined to training code or a fabricated claim of
weight reuse. Continue verifying actual checkpoints and transfers
separately when adding new studies.
