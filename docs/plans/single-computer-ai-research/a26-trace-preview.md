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
