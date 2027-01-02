# A85 · Can the exact study bundle be recovered?

## Decision before editing the reader

At db77199b the retained Map has 364 studies. The source guide covers
283 of 325 entries with Git revisions. The 42 missing commands include
Steering fork and earlier steering, plume and decoder experiments.
[A84](https://github.com/MrScripty/Tuldok/pull/771) found only 175
entries on a new scan of local tips. Preserve the accumulated Map.

Reproduce a second gap with two trusted bundles. Both contain the
requested historical commit. Only one contains a second experiment.
Restoring with --keep-branches should allow an owner who recorded the
full archive SHA-256 to detect substitution of the smaller file before
Git reads it. Keep today's behavior when the caller omits the digest.
Accept an optional --expect on restore-study and the equivalent Python
keyword. Reject malformed and mismatched digests. Verify a private copy
so later edits to the supplied file cannot change the selected branches.
Preserve checked revision, recipe and settings identities, local-only
operation, remote exclusion and no-clobber publication. Never run
project code. The digest identifies bytes, not their authorship.

Rehearse every recorded revision from trusted local sources on CPU.
Use the original independently recorded bundle digests where available.
Capture current branches for the steering project and identify other
archives by revision. For each recovered checkout compare manifest ID,
Git HEAD, clean status, branch and tag targets, and recipe and settings
digests. Require no remote. Keep every failure and verify no partial
checkout. Prepare private commands only for successful cases. Separate
unversioned entries and source recovery from training and data recovery.
Use Python 3.12, CUDA hidden, four logical CPUs, up to two concurrent
restores, 4 GiB without swap and no database. Never change the live Map,
the source repositories or any measured checkout.

## Findings on 1 January 2027

At 1fc488e1, **all 325 versioned entries** in the private 364-study
Map restored to clean editable checkouts. They covered 155 project
IDs, 325 distinct revisions and 188 distinct bundle digests. The 42
additions to the guide include 31 steering studies, seven decoder
studies and four plume studies. The four-rotation decoder commit
78f91375 was an ancestor of c6c38bce. Inspecting advertised tips
alone missed it.

We rechecked the 283 existing guide entries against their original
archive manifests. We also checked the decoder and plume sources
against separate checksum records. For the steering project we
captured the current local branches and tags and compared their
names and object IDs with the bundle. This establishes a new digest
for the current collection, not a historical record of every earlier
branch pointer.

| Check | Result |
|---|---:|
| CLI source restores passing identity, clean status and no remote | 325 of 325 |
| Restores preserving multiple advertised branches or tags | 124 |
| Recipe files checked against the Map, counting repeated recipes | 10,776 |
| External settings digests checked where recorded | 12 |
| Entries without Git coordinates | 39 |
| Archived report entry points and linked model or recipe files verified separately | 30 and 69 |

The smaller Steering routing bundle restored 3322fbb0 with one
local branch. The complete bundle restored that same commit with
33 branches including Steering fork. Supplying the complete digest
with the smaller bundle produced a refusal without a destination.
The corrected retry at the same path succeeded. A local fixture
also replaced the supplied file between verification and Git checkout.
The verified copy still produced the expected commit. Passing a digest
requires temporary storage for one complete bundle.

## Repeat on trusted sources

1. Freeze the library JSON, study IDs, source files and independently
   recorded checksums. Keep them private. Do not trust a path embedded
   in a Map as a source of code. Use the [bundle procedure](../../research-projects.md#keep-other-experiments-for-the-next-backup)
   to verify each selected bundle. Keep the Map separately because a
   bundle digest does not cover the Map.
2. For each study with a revision, use a new temporary destination,
   the exact Map entry ID, the bundle and its digest. Run the following
   checks in the restored repository and compare the full revision
   with the saved entry. Match all advertised local branch and tag
   targets. An earlier selected commit may require a new local branch.

```sh
tu restore-study "$MAP" "$ID" "$BUNDLE" "$NEW" --keep-branches --expect "$PIN" --json
git -C "$NEW" rev-parse HEAD
git -C "$NEW" status --porcelain
git -C "$NEW" remote
git bundle list-heads "$BUNDLE"
git -C "$NEW" for-each-ref --format='%(objectname) %(refname)' refs/heads refs/tags
```

3. Compare the returned manifest's project ID and every recorded
   recipe and settings digest directly against the checkout. On
   refusal check the destination is absent. Recheck the original Map.
   Run the restore, backup, source-only, project recovery, Map backup,
   refresh and offline evidence tests. The isolated suite passed
   108 tests with private PostgreSQL 16. Source recovery itself needed
   no database.

The private study-bundles-2027-01-01 archive retains the trusted
reader, manifests, commands, rehearsal script, results, prior guide
and the Map. The new **Study sources.txt** lists all source commands.
We checked all 325 generated commands against their rehearsals and
also exercised human-readable output for six. The 39 entries with
only files remain separate. External data, environment packages,
training state, artifacts linked from reports and scientific replay
are outside this source check.
