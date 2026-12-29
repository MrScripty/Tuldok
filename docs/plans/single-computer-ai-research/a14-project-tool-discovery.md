# A14 · Discover project tools in a fresh MCP session

The live project review and A13 measured about 200 kB per tools/list,
including unavailable operations. Test an optional project agent mode
on the pinned MCP stdio bridge. Keep the existing full list by default.
Reuse the negotiated schema and server authority for every project call.
Avoid opaque dispatch. Support specialist groups at startup and during
a session through the MCP tool list change notification.

## Checks chosen before implementation

Use two new sessions with the same inspect credential, same project,
same source, same versions and same protocol. Compare all definitions
to a research starting set and then add specialists. Measure separately

* serialized UTF-8 bytes for names, descriptions and input schemas
* complete tools/list JSON-RPC line bytes
* request count and cumulative responses including any list refresh.

Require at least 70% less initial input definition data and 60% fewer
initial list bytes. Verify both on the actual bridge. This is a transport
test. Token use, time to a correct decision and independent agent outcomes
need separate measurement.

Use a successful recipe followed by a failed retry. Recover its failed ID,
exception and earlier producer, then look up its definition through an
added group. Require equal answers on both paths and less total traffic
including the group request and relist. Replay a real JEPA project for
research discovery and benchmark evidence. Keep permissions, history
and products unchanged. Use isolated PostgreSQL and CPU only.

Check all installed project operations are classified. Every loaded
operation must match the negotiated definition exactly. Test scope
filtering, unlisted calls, malformed group inputs, repeated loads,
older versions, session isolation, static startup selection and ordinary
full-profile behavior. A specialist request must never invoke project
code. Unavailable approvals stay unavailable. Keep current owner and
catalog clients separate. Do not count a listed operation as authority
for restricted arguments or proof of scientific validity.

## Evidence on 29 December 2026

Tested bba14948 on Python 3.12.3, Linux, local PostgreSQL 16, the locked
agent environment and MCP 2025-06-18. No GPU work. Each pair used fresh
stdio connections with the same inspect credential. Each HTTP operation
kept its negotiated name, schema, effects and scope requirements.

| Initial discovery | Default | Research |
| --- | ---: | ---: |
| Listed tools including identity, context and any local control | 126 | 14 |
| Tools marked as having side effects | 28 | 0 |
| Compact names, descriptions and input schemas, UTF-8 bytes | 76,866 | 7,403 |
| Full JSON-RPC list line, bytes | 201,291 | 20,790 |

Input definitions shrank 90.4% and list traffic shrank 89.7%. This
includes the local loader and its schema. The default profile includes
operations the server would refuse for this caller. Discovery counts
say nothing about authorization of individual arguments.

| Task | Full requests | Research requests | Full bytes | Research bytes |
| --- | ---: | ---: | ---: | ---: |
| Failed retry with definitions added on demand | 6 | 8 | 212,771 | 61,820 |
| JEPA with statistics added on demand | 7 | 9 | 463,668 | 313,720 |
| Failed retry with definitions preloaded | 6 | 6 | 212,767 | 40,461 |
| JEPA with statistics preloaded | 7 | 7 | 463,668 | 292,373 |

Counted every request with an ID from initialize onward and every
response line, including the change notification. The static runs
were additional checks using the same tasks with a known group.
Each retry pair used a new disposable fixture. Paths and sizes vary.
Adding a group cost two requests, including the relist. Observer v2
recorded four project dispatches for diagnosis and five for JEPA in
each mode. No observation drops. The bridge still negotiates the full
capabilities manifest over loopback. These measures exclude that
traffic, client input tokens and agent reasoning.

* Retry read filtered runs, progress, products and the recipe definition.
  Both sessions recovered the same failed ID, exception, earlier
  producer and definition. Activity and run records were unchanged.
* JEPA read summary, results overview, sharp_response, ranked regressions
  for paired-s1709 against rotated-s1709 and all 288 within-fit intervals.
  All five answers matched exactly. Intervals alone accounted for
  208,649 bytes. They cannot answer the across-fit question.
* Project 095b43d built 73 runs in 151.74 seconds with four CPU jobs per
  stage. The next plan needed zero builds. All 73 run records and product
  listings stayed byte-identical across inspection. The original verifier
  from 9059f800 reproduced the archived report and family CSV. Replaying
  the separate paired fit analysis over 12 seeds reproduced a difference
  of −0.003316 and 95% interval from −0.007890 to +0.001258.

The optional agent test environment ran the following regression suites.

```sh
python -m unittest test_interface_observation test_agent_workflow test_mcp_stdio test_mcp_observer
```

Run from the repository with its root and tests on PYTHONPATH and a
disposable database. The official SDK case verifies notification,
relisting and a specialist call. The process cases check refusals and
absence of extra notifications on repeat loads. These are scripted
checks. Test whether unfamiliar agents choose the right group, unit
and evidence without coaching before making the profile the default.
