# R31 · How much training history can we recover?

## Protocol before opening the backups

At 2a0321bd the retained research library has 172 entries. A scan
found 58 private project backups in the local research archive,
covering 31 distinct pairs of project ID and revision in the library.
Other backups may cover different revisions or replays. Library
membership does not prove a backup includes a given run.

Verify and recover all 58 independently. Require an original receipt
digest from a separate record or a receipt checked against the original
checksum list. Match the library by both project ID and commit. Keep
the runs and checkpoints of separate snapshots distinct. Never count
overlapping backups as additional fits.

Use a new private PostgreSQL 16 cluster listening only on a local
socket. Give each copy a fresh database, empty product store and new
checkout. Use CPU only, two logical CPUs, one test at a time and a
5 GiB client limit with no swap. Execute no project code. Use only
trusted local archives. Require matching revision, manifest, branch
where declared, counts, complete original run IDs and contents. Check
every relocated database path, including failed runs. Compare all
restored files with the originals independently of Tuldok's verifier.
Record refusals and warnings. Recheck originals after recovery. Report
coverage by entry, separately from reports, source-only recoveries and
verified scientific reproduction.
