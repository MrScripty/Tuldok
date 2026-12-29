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

## Results

Tested ad17b844 against the three private source exports of the
[plume motion study](https://github.com/MrScripty/Tuldok/pull/446).
Counts were identical in the study and its independent replay. Each
row used one process per route with JSON, without a database.

| Export | All runs | Selected runs | Full stdout bytes | Selected stdout bytes |
| --- | ---: | ---: | ---: | ---: |
| Conservation | 145 | 24 | 49,110 | 11,021 |
| Readouts | 26 | 12 | 8,656 | 5,591 |
| Replication | 49 | 24 | 16,254 | 10,973 |
| Total per project | 220 | 60 | 74,020 | 27,585 |

Both routes took three CLI requests. Additional client source reads
fell from 60 to zero. We still read each destination to check the
copy. All project IDs, seven inventory fields per product and all
60 leaf hashes agreed for each project. The Python result matched
the CLI. The selected responses were 62.7% smaller. They include
less coverage. Full verification remains the default.

To repeat, use the 24 recipe references for conservation with
`probes.safetensors` and the 12 and 24 earlier recipes with
`probe.safetensors`. For each source run `tu verify-products DIR --json`,
then hash each file under its run ID with Python hashlib. Compare with
one [selected request](../../contracts/project-folder.md#check-individual-file-origins)
per export. Count UTF-8 stdout including the trailing newline.
The retained projects include the check script, raw reports and a
committed table mapping each local path to its source.
