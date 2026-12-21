# Read authored notes without the PostgreSQL client

## Observed obstacle and decision

The existing `tu note PROJECT PATH`, `tu saved-case PROJECT [--note NAME.md]`
and unchecked Python `v1.read_decision` paths previously imported the
configured workspace solely for its confined note reader. Even invalid or
missing notes reached the database driver before returning their intended
refusal. These local reads should not need that driver.

Move the existing reader, unchanged in behavior, to `folder.read_note` with
its original 1 MiB limit. Keep `workspace.read_note` and `workspace.NOTE_LIMIT`
as aliases so configured service and workspace callers retain the same
implementation. The CLI and case reader call the pure owner directly. The
existing receipt and saved-case parsers still own validation and scope.
There is no new note format, migration, fallback database or duplicate
reader. A source revert rolls back the ownership change without touching
research files or stored records. Full installation requirements are not
split; other project-format dependencies remain installed prerequisites.

## Unchanged boundaries

A note path is confined below `notes/`, normalized, regular, within the
size cap and strict UTF-8. No link below the supplied root is followed.
Ordinary note reading does not require a manifest. Saved-case discovery
still checks the project identity and existing note blocks. Only a truly
missing default decision can fall back to the fixed committed `HANDOFF.md`;
a named missing note, malformed note or symlink does not become an absence.
A dirty working handoff cannot replace that committed fallback.

These reads expose author declarations as unchecked. They never verify
outputs, replay a final panel, schedule jobs or grant permissions. Existing
`--check`, build history, paired comparisons and follow-up inspection still
need their configured runtime. The no-check summary refuses execution or
comparison selectors rather than weakening them.

## Evidence

Driver-unavailable subprocesses positively verify the import blocker, then
forbid connections and project processes. The committed-handoff fallback
permits only the existing read-only Git commands. Tests cover CLI/Python
results, nested notes, missing and malformed decisions, traversal, links,
UTF-8, the size cap, unchanged files, summary selector refusals and Git
fallback scope. A configured test checks workspace alias identity only
when its actual driver is installed; it is skipped otherwise. Configured
service, replay and workspace regressions remain admission gates in a
suitable existing runtime. No database, model, training or simulation ran.
