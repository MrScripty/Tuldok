# R50 · Check a long restart history without repeating parser setup

## Before profiling or changing the reader

[R49](https://github.com/MrScripty/Tuldok/pull/661) showed about
19 ms of client CPU time for a 1,200-update plume history. A direct
byte comparison on trusted logs was much faster. A wrong step, a
duplicate field or a nonfinite loss shared by two identical logs must
still invalidate a result. Keep the current evidence requirements.

At 7271bb7a profile [R48](r48-restart-traces.md) with the original
100,000 updates, 10,000 repeats and one changed offset. Try reusing
the strict JSON decoder within a check, validating measurement names
once per field set and accounting for bytes without seeking per row.
Keep parsing every control record and every different attempt record.
Retain the byte limits, file identity checks and exact reports, including
all digests, field types, tolerances and first discrepancies. No shared
parser state across checks. Cover invalid matching logs, malformed
later measurements and growth.

Recover the four R48 backups in private PostgreSQL 16 storage. Require
CLI and Python agreement with the retained reports and correct detection
of each of the twelve injected changes on disposable copies. Separately
compare elapsed and process CPU time through the Python fit check,
starting with a known project, fit ID, final step and control file.
Include finding the attempts, checking the chain and reading every log.
Exclude interpreter startup, recovery, preparation and output encoding.
Compare with the previous reader in the same process. Alternate order
for twelve pairs after warming both paths once per study. Repeat twice
in total, reversing study order on the second pass. Keep busy readings.

Time the large R48 file comparison alone in fresh processes, six pairs
alternating order after warming both readers. Keep the R48 RSS bound
and compare complete reports. Require 10% less median wall time at
scale and 10% less median client CPU time on both plume studies on
both passes. Flag repeated wall slowdowns above 10% on any study.
Use CPython 3.12, one CPU, a 4 GiB client limit, no swap and CUDA
hidden. This checks an internal improvement. No competitive claim
can follow from these two versions of the same reader.
