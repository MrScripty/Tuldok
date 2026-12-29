# A32 · Open, verify and expand a retained study through MCP

## Before changing discovery

A31 measured evidence group discovery at 50,365 response bytes on an
integration tree. A known study handoff only used project_summary and
project_saved_case. Measure the entire route at 2df47246 before choosing
a change. Keep the full profile the default.

Use the archived W43 steering and scale study, project commit 9e2e6ef.
Replay both diagnostics on CPU in one disposable PostgreSQL database.
Check both CSV hashes against the original note and require different
producer IDs. Keep the same project, outputs and inspect credential
within each comparison. Use the real project host and pinned MCP bridge.

Compare full discovery, research with a later evidence group load,
and preloaded evidence. If a specialist group adds unnecessary cost,
test starting research with just the named project operation added.
Keep the negotiated operation unchanged. No extra permission or new
server operation. Refuse unavailable requests. Require an unchanged
research-only route and unchanged full, group and runtime discovery.

Use a fresh bridge per route. Open the research question, carry its
verification selection, check the concise receipt and expand it with
the returned report digest. Separately count JSON-RPC request and
response bytes, list refreshes, local tool calls and remote project
operations. Require identical research notes, receipts and detailed
reports, no extra study runs and no changed product selection. Check
rejected stale evidence separately. Measure the cost of a summary
alone and the full report requested directly as alternative endpoints.

For a startup option to earn its place, require at least 10% fewer
response bytes through verification than preloaded evidence, no extra
requests, and a reduction after expansion. Report the costs if users
later need more tools. This is a transport benchmark. It measures
neither token usage nor agent or researcher performance. It cannot
tell us how often any route will be needed in practice.

## Results on December 29, 2026

At e1f975c9 the additional startup choice
`--project-tools project_saved_case` passed the 10% threshold.
The client sent the selection returned by `project_summary` unchanged
alongside `receipt_only=true`. The study matched both CSVs by bytes
and identified two different producers. All routes refused a changed
checksum. No author claim was graded.

### Total response bytes from initialization

| Discovery | Tools at startup | Summary only | Through receipt | Receipt then expansion | Direct detail |
| --- | ---: | ---: | ---: | ---: | ---: |
| Full | 126 | 207,235 | 209,424 | 223,275 | 221,086 |
| Research, add evidence after summary | 14 | 24,572 | 77,973 | 91,824 | 89,635 |
| Preload evidence | 25 | 53,724 | 55,913 | 69,764 | 67,575 |
| Preload project_saved_case | 15 | 27,653 | 29,842 | 43,693 | 41,504 |

The named preload cut bytes through verification by 46.6% relative
to preloaded evidence. The two preloads each used four requests
including initialization and listing, plus the initialized notification.
Two of the requests were project operations. The late route required
a local loader call and another list request, plus a change notification.
The real project service saw exactly one summary call and one study
check through the receipt on every route. Each expansion required
one more full evidence check. No training or evaluation ran during
these reads.

The [session counts](a32-sessions.csv) include newline framing, the
two representations of tool replies, and notifications in the relevant
direction. The direct detail totals substitute the measured full call
for the receipt. The late group cost after a named preload uses the
measured loader and refresh alone, excluding the separate expansion,
direct read and stale probes. Every measured request ID was one digit.

### When this helps

* For a summary alone, research had the smallest listing. Naming
  project_saved_case in advance added 3,081 bytes.
* If another evidence tool is needed later, adding the group after
  the named preload costs 51,168 more bytes, for 81,010 through the
  receipt and refresh. Preloading the group is cheaper if more than
  about 51% of otherwise identical handoffs will need that refresh.
* A full study reply cost 13,851 bytes and its receipt cost 2,189.
  If more than about 84% of checks need expansion, requesting detail
  directly is cheaper in expected response bytes here. It also avoids
  verifying twice. When expanding, keep the digest guard.

The thresholds describe this study's message sizes. No expansion or
specialist usage frequency was estimated. Other projects, permissions,
schemas, SDK versions and transports can change these costs.

### Verification

A rehearsal lost the full response capture to a colliding filename.
After separating the files, an overlapping host changed the worker
field from running to elsewhere. That mismatch was correctly rejected.
For the recorded comparison the two hosts ran sequentially. Each route
used a separate connection to the same host within a revision. All
three original routes retained their identical listings, event sizes
and replies across the change. The new route returned the same question,
receipt and expanded JSON. Run history and products stayed unchanged.
The comparison used MCP 2025-06-18, Python 3.12, CPU PyTorch 2.14,
PostgreSQL 16 and a private inspect credential. All 27 bridge tests
passed in the agent SDK environment, including unavailable and version 1
preloads, static clients, group expansion and scope filtering.

The private research library entry `study-discovery-2026-12-29`
includes the project bundle, pinned environments, code snapshots,
raw captures, observer logs, comparison and repeat scripts. Use a
fresh PostgreSQL database and run
`bash repeat.sh /absolute/path/to/cpu/bin/python /absolute/path/to/mcp`.
