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
