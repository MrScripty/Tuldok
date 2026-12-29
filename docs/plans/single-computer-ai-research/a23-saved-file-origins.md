# Trace frozen weights from a saved export

A follow-up experiment imported 24 conservation, 12 readout and 24
replication weight files as local Python inputs. Can we check their
origins without opening each source file again after verification?

Use both the study and independent replay exports. For each export,
run the existing full offline verifier with JSON and hash the selected
leaves separately. Compare a selected verification on the same files.
Require exact agreement on the project, all run metadata and every
file digest. Also check each local copy independently against those
digests. Count CLI requests, runs checked, additional client file
reads and response bytes. Include any larger responses. A reduction
in scope cannot establish faster full verification.

Check the Python reader against the CLI, including aliases. Verify
complete selected trees once each. Refuse missing files, ambiguous
names, changed inventory, paths outside a run, links and corruption
of a sibling file. Make partial scope visible and retain full checks
by default. Keep inventories private. No new workspace operation or
authority. This measures mechanical work on fixed projects. It
cannot establish agent comprehension or provenance authenticity.
