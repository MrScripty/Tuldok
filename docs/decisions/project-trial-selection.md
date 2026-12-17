# Preserve the validation pair across a reconnect

Three authors copied two original run IDs from a local preview into
the rebuild. After a rebuild, current products have new IDs. A reader
on a different machine has another set. Keeping a single mutable
"last trial" could silently substitute a newer experiment.

## Selection and approval

The run store can resolve a full step reference to exactly one
successful working-file trial in this local project. It includes
older displaced runs. If two match, the caller must choose an ID.
A committed control still needs an explicit ID. The store never
chooses the control or decides whether data is validation.

The comparison owns a small private review record. It uses the
original run IDs in order and the plan's existing review identifier.
A checksum binds these to committed inputs, output digests and
the original variable names. The file holds no commands, paths,
data or variable values. It cannot substitute for the original
products. The checksum detects accidental changes. A malicious
writer could generate a new one. Use trusted local files.

The CLI, local Python interface and authenticated inspector all
call the same check. Reopening resolves the original IDs, verifies
their products and rebuilds the plan. Work still needed requires
the same reviewed plan. Partial progress can change that plan and
requires a fresh review. If no work remains, compare the current
results against the same inputs and originals. This covers a lost
reply after completion. The ordinary owner prompt or delegated
request and approval still gate execution. Private data bindings
must be supplied explicitly at execution.

## Recipient and compatibility

Only a match produces an ordinary portable receipt. Recipients
select output names within the explicitly chosen scope. Both CSV
roles use the comparison's verified bytes in one inspection. A
case note uses that same selection and table logic, then checks
its recorded observation. The paired table remains exploratory
even when every file reproduces.

Both comparisons attach producer details to each checked file in
the replay engine. Its existing inspection supplies the local paths,
revisions and digests. The original run comes from the selected
product or the unsigned receipt. A working copy has no asserted
commit. A receipt can never supply a local path. The clients render
the returned comparison method and decision. They need no separate
lookup, hashing or addressable copy of the original on a new machine.

There are no new database records, catalog responsibilities or
receipt fields. Earlier clients can keep using IDs, a single CSV
preview and the ordinary paired table. Rollback leaves existing
evidence intact. Discard the optional private review or reselect
its original IDs on the same profile. After removing local
products only the portable comparison can be reconstructed from
a new checkout and its declared prerequisites.
