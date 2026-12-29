# A17 · Check a study with a concise receipt

## Before implementation

The A16 command loss replay took 196,039 bytes to check a validation
decision. Most bytes described individual files and the local plan.
Keep full inspection as the normal behavior. Measure an opt-in receipt
for one pinned validation study, with exact expansion on request.

Use the very same 73 runs, note 965375e, inspect authority, client
versions and private CPU environment as A16. Require identical verification
and full expansion, less than 10% of the detailed response bytes for
the concise check and a reduction for the entire session including tool
discovery. Report checking and expanding together as a separate cost.
Verify that runs and products remain unchanged.

Show coverage, input identity, observation rows when matched, producer
changes, shared inputs, checks of recorded counts, reproduction results
and objective status separately. A file match must never become an
assertion that a scientific claim passed. Test changed and missing
outputs, different producers, changed report and note identities,
invalid combinations, authorization and v1 compatibility. A summary
may reduce transferred bytes while still doing the full verification.

## Measured on 29 December 2026

Used the A16 project at 965375e with its existing 73 runs in PostgreSQL
16 on CPU Python 3.12.3. The original verification report from A16 was
the oracle. Two new inspect-only sessions used the locked MCP bridge,
protocol 2025-06-18. Each first requested a concise check and then
expanded it. Both expanded studies matched the original JSON exactly.
The observers recorded six and five starts respectively, matching
terminals and no drops. Run history and products stayed unchanged.

The receipt reported all 72 files matched. The check compared 36 files
by bytes and 36 by observations, covering 18,432 rows. All 36 producers
were the cited runs. One input run was shared. The study had no
machine-declared objectives in this benchmark. Its scientific miss
came from the separate paired analysis described in A16.

| Response bytes | A16 baseline | Receipt only option | With study opening and evidence group |
| --- | ---: | ---: | ---: |
| Initialize and list | 201,431 | 202,095 | 50,500 |
| Project and note | 12,858 | 12,858 | 3,405 |
| Check | 196,039 | 2,191 | 2,191 |
| Total through check | 410,328 | 217,144 | 56,096 |
| Total if full detail also needed | 410,328 | 413,183 | 252,135 |

The check used 1.12% of the full bytes. Through the check the session
used 47.1% fewer bytes with this change alone and 86.3% fewer with
A16 and the A14 evidence group preloaded. For that combined measurement
the source included the study opening from 833f51dd and bridge files
from 5ca0a6bc. All sizes count complete UTF-8 JSON-RPC response lines
including text and structured content. They exclude backend traffic
and request bytes.

Expanding incurs a second verification. When the individual files are
needed immediately use the ordinary detailed check. This test measured
a known path on a single project. Client token consumption, researcher
effort and correct selection without guidance remain unmeasured.

## Regression checks

Passed 77 client, protocol and HTTP tests and 76 project, replay and
history tests. The seven focused cases included three history reruns.
A different producer with identical bytes changed the report digest.
A matched replay still exposed a missed scientific objective. Removing
a product left coverage unchecked and refused expansion of the prior
report. The two documented Python snippets ran against the study.

Adding the paired intervals implementation from 4b2540aa to the
combined checkout also passed 25 integration tests and a headless
workspace check in both themes. Local evidence is under
agent-study-receipt-2026-12-29 alongside the original A16 archive
agent-study-opening-2026-12-29.
