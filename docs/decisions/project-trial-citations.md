# Preserve a checked trial in a Git receipt

The [export exercise](../plans/finding/reports/export-evidence.md)
found four exploratory runs whose validation outputs agreed with
the committed runs. The only direct links were in private logs.

Use the [optional trial citation](../contracts/script-v1.md#trial-citations).
A single replay inspection already owns the committed product digests.
Both the trial checker and ordinary evidence capture now ask the same
reader for the displaced trial definition and file hashes. A receipt
can cite a working-file run only after all its named outputs agree.
A table review continues to select the committed evidence before
these optional citations are added. A saved decision covers the whole
receipt including citations. The receipt size limit applies after linking.

Keep the committed run and its file map as the sole replay target.
Only the trial ID and a checksum travel alongside them. The receipt
reader checks the binding before returning any links. Export and replay
project those same links into the review. Neither searches a local
database for the author's trial ID. A recipient can rebuild the Git
work but cannot independently confirm the original trial from a
checksum alone.

No catalog, storage or permission changes. No migration of existing
files. Opt in only for compatible readers. Older strict readers require
a freshly generated ordinary receipt or handoff without the option.
Keep previous decisions and their Git revisions for review.
