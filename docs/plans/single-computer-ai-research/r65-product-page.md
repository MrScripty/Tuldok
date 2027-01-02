# R65 · Can a local product index describe a superseded transfer?

## Checks before changing verification

At b82347c1 the plain verifier reads the inventory before checking
all run outputs. The local HTML index uses that result while writing
a private page, then publishes a link. Test changing the project
identity or adding an unexpected directory during the final output
walk, and again during page generation. Use disposable copies.
Keep every run and output unchanged. Require verification to reject
changes visible at its last check and the index to leave no page,
temporary files or changes to the saved products. Preserve existing
pages and refuse a new link if another writer wins publication.

Verify an ordinary transfer and its page against the old release
on the three B42 exports and the complete local versus full
attention decoder export. Require byte-identical pages and matching
run IDs. Check real command exit status and standard output under
injected changes. Keep the layout and recovery paths unchanged.
Use CPU only and no database for the commands. The transfer must
still be held stable by its owner. A last check cannot prevent a
write after that check.
