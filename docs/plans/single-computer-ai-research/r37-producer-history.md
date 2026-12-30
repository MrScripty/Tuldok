# R37 · Find earlier producers in the Git history of retained studies

The R36 output inventory identified 117 project and commit pairs absent
from the 192-entry Map. Of those, 21 commits are reachable in local
study repositories. The exports include 925 distinct project and run
pairs attributed to them. Reachability alone cannot identify a study.
Require a matching manifest and committed definitions at each producer
commit. Preserve the curated Map, original Git refs, dirty edits and
all existing recovery records. Reject missing or ambiguous selections.
Never use an older study with the same recipe names as a substitute.

Before changing the library, measure coverage at fc794951 using the
same local repositories, then preview and recover the exact revisions.
Check that only selected commits are indexed, that branch names apply
only to their observed tips and that history links follow Git parents.
Compare a repeat with the first application and verify the output
links separately. Require an isolated native browser check at two
widths. Work offline with two logical CPUs and 4 GiB client memory.

## Findings on December 30

All 21 candidates matched the expected project manifest and full
commit ID. We independently read 226 committed recipe definitions
using Git and checked their SHA-256 values. Selection worked from
15 repositories without switching branches. The added revisions
account for **925 distinct runs**, including both training and
evaluation. No additional database recovery was claimed.

For the six-pair JEPA comparison, the new **Six pairs · Frozen
readouts** entry at 13072ba5 has 12 recipes. It appears between the
earlier calibration work and the later magnitude and density revision
in Git history. Ten analyses now have exact inventory links to this
producer. Nine had only a project-level match before the scan. One
gained an additional source. Other earlier metadata, curated links
and reports were unchanged. These links identify recorded sources.
They cannot settle which readout explains a performance difference.

| Local collection | Before | After |
| --- | ---: | ---: |
| Studies and analyses | 192 | 213 |
| Recorded revisions | 153 | 174 |
| Entries matched to saved product inventories | 75 | 96 |
| Distinct project and run ID pairs on those entries | 4,472 | 5,397 |
| Entries matched to a full project backup | 53 | 53 |

The supplied product directories still have 1,085 pinned records
without a matching entry, representing 1,030 distinct runs across
96 other project and commit pairs. The search used reachable objects
in retained checkouts. Unexamined bundles might contain more commits.
The 103 scratch or adopted records stay separate. Product counts use
the [verified inventory procedure](https://github.com/MrScripty/Tuldok/pull/611).

### Verification

At 8fc85c81, [select the commits](../../research-projects.md#find-an-earlier-training-revision)
in one checkout per invocation. We previewed, applied and repeated
each request. Independent checks compared manifest IDs, recipe hashes,
Git parent IDs and clean source recoveries from 15 bundles. The
original checkouts retained their HEAD, refs and working status.
The final replay reproduced the earlier library JSON byte for byte.
The verifier treats an absent optional updated list as no metadata
updates. Its initial direct lookup failed on a no-change response.

The separate product reader at 48da3d23 verified the same 263 copies.
A SQLite join independently matched all 171 revision and inventory
records across 96 entries. The installed desktop application at 1440
and 390 pixels reached the six-pair producer from the pattern replay
source and listed all ten follow-ups. The check also covered saved
result counts and digests, all backup links, a JEPA fork, reload and
sign-out. Refreshing from 113 local repositories preserved the library.

```sh
PYTHONPATH=.:tests python -m unittest test_tuldok_refresh_map \
  test_tuldok_map_backups test_tuldok_restore_study
```

All 34 focused tests passed. The local integration tree d611f6f2
also included the pending settings, result, source and checkpoint
changes. Its 113 tests passed with a disposable PostgreSQL 16 profile,
as did the library startup check in Node. Historical indexing requires
neither a database nor execution of the selected study.
