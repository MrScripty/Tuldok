# A26 · Find a case in a large diagnostic CSV

The W45 replay at 0287df9c built the original 41,472 rows in 28.2 s
with a single trainer thread. Its CSV matched the archive exactly.
The first filtered page failed with “Choose an output no larger than
2 MiB.” The W44 table also exceeds the 20,000 row parser limit.
The researcher has to export results and parse them separately to
check even one observation. These tables have repeated family IDs.

Use the existing single-file table and manual receipt preview. No new
operation or permission. Keep full product verification before parsing,
exact run and file identities, existing row and filter semantics,
20-row pages and a full validation pass even on a one-row request.
Allow up to 32 MiB and 250,000 rows in this path. Keep only verified
bytes, parser buffers and a page of decoded values. The stricter
classification, controls, saved reviews and figure budgets stay intact.

Check current and historical run selection, first and last matches,
quoted multiline cells and malformed or changed data after the page.
Exercise the CLI, Python service and manual replay against a W45 clone
and check the W44 export too. Compare with an independent CSV read.
Require one integrity walk on a direct request, no new runs and total
process peak RSS below 192 MiB for the W45 CLI read. Include a generated
250,000-row case and check that late errors prevent partial answers.
Record per-read cost and distinguish verified bytes from tool traffic.

## Local checks on 29 December 2026

At 8622c1fd Python 3.12.3 and PostgreSQL 16.15 rechecked a rebuilt
W45 project. The original CSV and both rebuilt copies were identical.
On W44 we also rebuilt and compared the archived table byte for byte.
Timing includes a fresh CLI process and excludes database startup.
These are single local reads, with the files recently produced and
other CPU tests running. CLI bytes count the formatted JSON returned
to the caller. These figures do not measure model tokens or human time.

| Table | CSV bytes | Rows | Matches | First row JSON bytes | Seconds | Peak RSS KiB |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| W45 | 6,911,052 | 41,472 | 6,912 | 1,279 | 0.80 | 70,184 |
| W44 | 13,485,694 | 123,516 | 2,304 | 1,167 | 0.98 | 82,244 |

From the checkout with the project roots set, run

```bash
tu table "$W45/project" steps/empty scores --where panel sharp --where arm jepa --limit 1
tu table "$W44/project" steps/regions scores --where panel sharp --where arm jepa --where cut 0.5 --where region front --limit 1
tu resume "$W45/project" "$W45/project/notes/validation-case.md" --table steps/empty scores --where panel sharp --where arm jepa
```

The direct W45 Python read called product verification once. The first
and last CLI and Python matches and the last 20 receipt matches agreed
with a separate CSV scan. Both projects kept their run lists. The first
request pinned the producer used for the second Python read. The W44
CLI row, count and digest matched a separate read. The W46 diagnostic
also returned 2,304 matches out of 36,864 rows with four filters.

A generated 250,000-row CSV of exactly 32 MiB returned the last row.
Adding one byte failed with unsupported. This standalone script including
generation, both product digests and reads peaked at 114,688 KiB. Raw
verified bytes and a bounded decoding stream still take memory. Paging
again repeats verification and parsing. There is no fast random access.

All 99 tests passed in the large CSV, output table, figure, case note
and replay suites. They include quoted records, filtered late errors,
large trials through CLI and Python, stale sibling files, the unchanged
paired and review limits and a ceiling on malformed multiline records.
The first CLI test used an unsupported --json flag and passed after
using the command's existing JSON output.
