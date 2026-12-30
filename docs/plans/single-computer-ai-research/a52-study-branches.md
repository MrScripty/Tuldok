# A52 · Keep alternate experiments through a second backup

## Protocol before implementation

At ee3cb785, bundle the 32 retained JEPA repositories with HEAD, all
local branches and tags. Keep the originals read-only. For every mapped
revision in those repositories compare the default study restore and a
plain clone with an explicit request to preserve branches. Create a
second bundle from each recovery with the same Git arguments. Compare
the original branch and tag names and object IDs with that second
bundle. Check the selected map revision independently from the refs,
including recipe bytes, a clean working tree and absence of remotes.

Exercise an unrelated branch with a unique tip, an annotated tag, an
older measured revision, a detached bundle HEAD, conflicting branch
names and a damaged ref. Preserve default restore behavior. Do not
import remotes, hooks or replacement refs. Use isolated local storage,
no project database, CPU only, no training or external services. This
tests source continuity, separate from the availability of run data.

## December 29 results

Prepared a private full bundle per repository with
`git bundle create FILE HEAD --branches --tags`. For each saved
revision, recovered it into a new directory, then repeated the bundle
command from the new checkout. Required the original local branch and
tag names to refer to the original objects in that second bundle.
The 49 selections include 17 pairs of measured and annotated sources.
They represent 32 projects, not 49 independent experiments.

| Method | Right checkout | All original names and tips kept | Both |
| --- | ---: | ---: | ---: |
| Plain Git clone, default checkout | 32/49 | 15/49 | 15/49 |
| Default restore-study | 49/49 | 15/49 | 15/49 |
| [Keep branches](../../research-projects.md#keep-other-experiments-for-the-next-backup) | 49/49 | 49/49 | 49/49 |

A clone put the earlier measured branches under origin. The default
study restore created one local study branch at the selected commit.
Neither preserved both local branch names in the paired projects.
The measured commit was often reachable through an ancestor. A missing
branch name alone does not imply missing commit bytes.

On the twelve-pair replication the measured checkout selected 5d24de06
and the design checkout selected 3baf64d6. Both retained measured and
study. Alternated the Python and CLI interfaces across all 49 selections.
All resulting local refs matched exactly. The originals remained clean
with unchanged branch and tag tips.

### Reopen the second generation

Kept one of the second bundles per project. Mounted empty directories
over the original library, control clones, first recoveries and database
in a Linux process without networking. Used a separate empty destination
for every selection. The first attempt failed because filtering the
map to 49 entries left references to omitted studies. Retained the full
107-entry map. All 49 selections reopened with the exact local refs,
expected active branch, revision, project ID and recipe digests. Every
Git object check (`git fsck --full`) succeeded. No working tree changes
or remotes were present. The private jepa-recovery-2026-12-29 directory
keeps the bundles, map, index, checks and comparison records. This covers
committed sources, excluding historical run stores and external data.

### Can a researcher back up and continue an interrupted branch?

An additional integration test included the relocation and backup changes
at 1fc4122d and a83ddd66. On the standard buildable CPU fixture, interrupted
a trainer on a new fit branch after saving steps 2 and 4. Switched to
main, saved the project, moved the checkout and products out of the way,
restored the database into a fresh PostgreSQL 16 database and applied a
review of the new product paths. A plain clone's next backup refused the
missing local fit branch. Reopened the same map entry from the original
bundle with branch preservation and rebound the restored database.
The second project backup verified and retained the two runs, both
checkpoints and the exact fit branch commit. Switched to fit and resumed
from step 4. The new run succeeded and emitted the restored value 4.
This is a trainer contract test. It uses neither GPU training nor the
historical JEPA run database.

### Regressions

On Linux and Python 3.12 with CUDA hidden and a disposable local database,
all 71 tests passed. The three new tests first failed on missing options.
They cover a divergent experiment, tag object identity, excluded remote
refs, conflict-free branch names, a detached HEAD and an invalid ref.

```sh
PYTHONPATH=.:tests python -m unittest -v test_tuldok_restore_study test_tuldok_refresh_map \
  test_tuldok_project_v1 test_tuldok_project_cli test_tuldok_project_offline_evidence_v1
```
