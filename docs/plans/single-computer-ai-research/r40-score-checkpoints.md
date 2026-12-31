# R40 · Are the checkpoints behind this score still intact?

## Before implementation

At c663e70b, run --lineage follows the recorded input IDs and
checkpoint selections for a scored fit. The records survive lost
or damaged payloads. Verifying recent saves on each interrupted
parent separately can read irrelevant states and omit an older
selected step. A successful historical lookup alone cannot tell
a researcher whether that specific state remains available.

Add an explicit read from one committed, successful run. Follow
the original input graph and all recorded restoration chains.
Check the exact parent, step, manifest identity, state size, SHA-256
and preceding checkpoint link for each selection. Close the project
before hashing. Bound the total payload read to 8 GiB and keep the
lineage limits. Identify any incomplete evidence. A complete check
requires at least one selection and confirmed restoration records.
No trainer execution, deserialization, automatic fallback or edits.
A successful check covers the selected checkpoint files. It cannot
prove what an arbitrary trainer loaded, validate all score inputs
or guarantee future compatibility.

Exercise two stops, incomplete and unconfirmed histories, absent
selections, missing or changed bytes with the original timestamp,
late replacement, mismatched identities and parent links, a tight
budget and an invalid unrelated save. Require CLI, Python and
capability discovery, no ambiguity between empty and verified,
no implicit checkpoint hashing on ordinary history reads, and
unchanged histories. Combine with the pending recent audit code
for regression checks. Use isolated CPU storage with hidden CUDA.

## Comparison before timing

Recover the three [measured stops](r21-measured-stop.md) in fresh
storage. Give every method the project and validation run ID only.
Find the resumed fit, its exact checkpoint, interrupted attempt
and parent commit. Return the same ordered answer including the
selected step, manifest identity and verified byte count. Check
against retained receipts independently. Compare the earlier
lineage reader plus recent verification and the new Python call
with direct Python over the same PostgreSQL records and files.
Use fresh connections. Give the direct control knowledge of the
three studies' single-fit, single-parent topology. Include opening
the project or reading its ID, lookup and SHA-256 verification.
Exclude startup, restore setup, display and writing the controls.

Use a persistent Python 3.12 interpreter on one CPU with 4 GiB and
no swap. Warm each method once, then execute each of six orders twice
per project with warm filesystem caches. Compare medians. Require
exact answers, refusal after selected payload damage, recovery
after byte repair and unchanged runs. Record every observation.
Seek 10% less time than the prior workflow on projects with multiple
saves. Separately require 10% less time than direct Python for a
competitive gain. Flag any median slowdown over 10% against the prior
reader. This scripted check cannot establish human diagnosis time.

### Correction after the first read, before timing

The two-stop fixture had one save on the resumed attempt. All three
R21 trainers instead linked a later save to an earlier save within
one attempt. The first implementation treated the previous save as
the previous restore and rejected all three. Step 932 points to 800,
739 to 600 and 27 to a retired slot. Check the parent digest as part
of the exact selected manifest. Return it as manifest_parent. A link
to a retained or retired save does not imply a separate restoration.
Keep the recorded attempt chain and require a matching interrupted
producer and confirmed selection on each hop. Refuse a changed link
when it breaks the selected identity. No additional payload reads.
