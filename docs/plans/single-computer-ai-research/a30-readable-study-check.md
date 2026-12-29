# A30 · Read a checked study at the command line

The current --text flag supports history and two selections but
rejects one study verification. Reading a study summary and then
checking its outputs leaves the reader with a large JSON object.
The motion study also exposed confusion between matching files and
reusing original runs. Extend --text under the existing --check
to render a single receipt without a second inspection or new tool.

Keep file coverage and producer counts separate. Always identify
unchecked work, byte versus observation comparisons, recorded counts,
reproduction, objectives, shared inputs and the scope of a successful
check. Distinguish missing information from zero. Support historical
plan selection. Omit untrusted free text. Reject contradictory or
irrelevant options. Keep JSON, permissions, history and pair behavior
unchanged. Provide enough information to request the full evidence.

Verify a named and default saved study, a pending build, an original
run, a repeat with identical bytes and a mixed selection, a changed
checksum and a failed scientific criterion. Reuse the live steering
project in private PostgreSQL and check that a read schedules no work.

## Verification on December 29, 2026

The 3e70d454 CLI refused the W43 steering check with exit 2.
At bec1a7d1 the same study showed two files matched by bytes,
with one cited run and one different run after rebuilding scale.
The full default JSON remained byte identical in the mixed case.
A named note, historical plans, mixed producer identities, a missing
output, malformed options, a stale selection and a missed scientific
objective are covered by 46 passing tests across paired history,
offline notes and CLI on CPU with isolated PostgreSQL 16.

Nine tests also passed in the paired history suite with the other
pending changes combined locally. On that checkout the same check
included the selected strength output reused by scale. The additional
lineage evidence changed the full report digest. File coverage,
producer counts and the run inventory stayed unchanged. The earlier
branch lacks the selected input detection. Missing producer coverage
on a partial build remains explicitly unknown there.

The private agent-jepa-facts-2026-12-29 directory holds the two
reports, input bundles, original refusal and test logs. This verifies
command behavior. It does not prove faster or more accurate reading.
