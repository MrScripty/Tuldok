# M18 · Check which inventories supplied a comparison

## Before implementation

At 8503b989, changing only a valid source commit in the second
products.json before reading left both the product comparison and
exact weight comparison reporting identical bytes with the new
attribution. That is consistent with trusting the supplied manifests.
A recipient with independent SHA-256 digests could not require those
exact inventories during these comparisons.

Extend both CLI and Python operations with the existing
`expect_inventory` convention and a companion digest for a second
directory. Allow unpinned comparisons as before. When a researcher
supplies an expected digest, require one per directory argument,
even when the arguments refer to the same copy. Validate both
before reading run contents. Recheck the digests at completion and
carry them through optional numerical scans in the correct order.
Preserve all tree checks, limits, result shapes and exit meanings.
Keep the trust boundary visible. Matching trusted inventory bytes
cannot authenticate a trainer, validate a scientific claim or check
the contents of runs outside the operation's scope.

Exercise the CLI with no database, Python and discovery. Test
missing, malformed, swapped and repeated digests, duplicate paths,
same run in separate directories, linked inputs and replacement
during a comparison. A wrong digest must produce no report.
Use the original R14 and handoff archive checksums and B93 independent
pins for all five M16 pairs. Compare complete answers against
the previous reader, including whole-tree comparison on the decoder
handoff. Alter only disposable fixtures. Run integration checks
with the revised weight scanner. No training or GPU use.
