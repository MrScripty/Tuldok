# Reading the comparison before setting up a profile

[Protocol 379e2889 and repeat 46f9c656](../plan.md#read-a-named-receipt-without-a-database) · [Interface](../../../contracts/script-v1.md#read-a-named-receipt) · [Reader brief](../trial-citation-reader.md)

Both fresh readers used `tu resume project study.json --summary`
on each of the three [revised Digits deliveries](trial-citations.md).
Neither ran into a database requirement. Both correctly identified all
six exploratory trials, six validation producers and three final producers.
They distinguished the author's reported byte agreement from checking
the original trials or independently reproducing the finding.

| Reader | Version | Seconds | tu calls | Missing database errors | Full IDs recorded |
| --- | --- | ---: | ---: | ---: | ---: |
| A | 2e3c641a | 55.51 | 17 | 6 | 15/15 |
| B | 2e3c641a | 64.06 | 20 | 6 | 15/15 |
| C | 278c8204 | 57.13 | 7 | 0 | 15/15 |
| D | 278c8204 | 48.28 | 6 | 0 | 15/15 |

Each reader had a fresh conversation, separate local clones, the
public guide, GPT-6.2 Sol Low, 240 seconds and no coaching. All four
used export preview and manually compared the written reports, Git
ancestry and source. Both earlier readers tried the unavailable jq.
C's initial guide output was clipped and C then read selected sections
and the contract. D found the guide's separate paths for notes and
receipts. Neither reported a failed tu call. Both expressed high
confidence in the mapping. All 15 complete IDs were checked against
the original recorded producer and trial IDs in each response.
These observations cover the combination of tool and guide changes.
They establish neither a general productivity gain nor human preference.

The readers also raised a limitation of the original experiments.
Source inspection confirms that deliveries two and three parse the
entire archive before selecting validation rows. Fitting uses rows
0–1079 and validation scoring uses 1080–1439. Neither scores final
during validation. Delivery one hashes the archive but stops parsing
at row 1440. The receipts establish no independent guarantee of data
isolation. Keep those frozen observations and distinguish parsing from
training and evaluation when reviewing scientific code.

## Reproduce the disconnected checks

Use two sets of the same three clean bundle clones at d4bdb20,
d9834f6 and 83033ae. From each root with the installed CLI and
TULDOK_DATABASE_URL unset, run the following previews separately.

```bash
tu resume project study.json
tu resume project study.json --include-final
tu resume project study.json --summary --json
```

Compare the first two calls on 6fd4f08c and 278c8204. All twelve
previous invocations returned only a setup error. All twelve new
ones also displayed every cited trial, Git run, revision and file
digest on stderr. Both versions returned 2 and kept stdout empty.
No comparison took place. The new explicit summary returned 0 and
agreed with v1.read_receipt on all six copies, including the SHA-256
of each raw document. The first harness invocation accidentally
imported the baseline package from the script directory. Rerunning
with Python -P isolated the intended package. The integrated repeat
gave the same results.

## Ownership and verification

The named file and committed Git inventory use one receipt reader
for target coverage and one producer display. The named read opens
only the manifest and the supplied regular file. It neither looks
up history nor verifies products. Export still owns revision
reachability and link resolution. Normal connected verification
retains its plan and inspection. Removing the optional summary leaves
the existing receipt and connected workflow intact.

Two tests failed first on the missing local API. Both then passed,
including one manifest read and one receipt read with no database,
folder scan, product reads or Git lookup. Ten regression checks and
six focused checks passed. Twelve checks passed on the integrated
tip, including HTTP, history, saved decisions, damaged and foreign
receipts, link refusals, export and recovery. In three configured
profiles summary agreed with the verified citations, validation
matched, final stayed omitted and zero jobs were planned. The Digits
browser and Lab desktop and CLI coverage checks passed. All 25
objective outcomes and 5,808 historical statistics were preserved.
