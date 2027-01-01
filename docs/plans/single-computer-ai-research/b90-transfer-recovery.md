# B90 · Recover the original study from two incomplete transfers

## Protocol before implementation

A recipient can diagnose a broken export. Test whether they can
reassemble it offline from another transfer that lacks most of the
study. Keep the originals unchanged. Never train, substitute by name
or publish a partial inventory. Start with the private copies, an
independently kept SHA-256 of the original products.json and a new
destination. Preserve its exact bytes, including all run IDs and
recorded input edges. This covers exported outputs only.

Repeat the [B71 fault](b71-diagnose-exports.md) on disposable copies
of all three B42 projects. Corrupt one byte in the first fit without
changing its size and omit the second fit. Give the recipient a
second transfer containing only the two fits and its own inventory.
No full healthy copy is available to the recovery procedure. Check
the restored inventory, every tree and all four evaluation chains
against the original. Repeat with damage to the shared dataset,
a missing replacement and a second damaged copy. Test mismatched
metadata, changed inventory, links, duplicate options, destination
overlap, failure during copying and recovery of an older v1 export.

Measure from two directories and a trusted digest through a verified
new export. Compare direct Python with sequential and shared parallel
hashing over the same trees. The controls know the nine-run layout
and may trust ordinary files. Include selecting sources, copying and
hashing the destination before publishing the original inventory.
Each method must reproduce the original export. Exclude fixture
preparation, independent post-checks and cleanup. Clear Tuldok's
digest cache before each method. Use a warm filesystem, one persistent
CPU Python process restricted to four logical CPUs, 4 GiB and no swap.
Warm each method once, then run all six orders twice per project.
Report every timing. Require at least 10% less median time than the
faster direct control per project for an advantage. Count unavoidable
transfer bytes separately from computation. This scripted test
cannot measure human recovery time.

## First results and follow-up protocol

All 117 copies including warmups passed the tree and four-root
input checks. All nine unusable transfers failed. Adding the intact
shared dataset restored all three projects. The [first timings](b90-initial.json)
missed the competitive threshold on every project. The shared
parallel control took 34.99, 59.24 and 78.25 ms by median versus
38.98, 76.07 and 85.00 ms for Tuldok, respectively for the decoder,
image and plume projects.

Before another measurement, try scheduling independent whole runs
together. Start datasets first. Limit active workers to the lesser
of four and available CPUs. Recheck destination content before
publication. Compare with a direct concurrent copy-and-verify control
using the same priority and worker count, plus both earlier controls.
Keep the same correctness and speed criteria, one warmup and each
of the 24 orders once for four methods. Repeat in reverse project
order. Keep both results. Do not attribute between-session differences
to the scheduler alone. Recheck with the pending parallel export
changes separately if practical.
