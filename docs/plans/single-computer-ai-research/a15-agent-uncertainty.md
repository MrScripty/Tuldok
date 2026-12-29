# A15 · Ask the agent for uncertainty across paired fits

In A14 the JEPA agent read 288 within-subject intervals, 208,649 MCP
response bytes. The actual question concerns the mean change in sharp
response across training seeds on one fixed panel. The agent needs the
same verified comparison as the local researcher.

## Before implementation

Extend project.intervals by negotiation. Preserve v1 and benchmark-only
calls. Label the unit and scope of the case read. Make paired analysis
an explicit selection of metric, two subject prefixes and independent
unit. Keep the existing recorded seed matching, verified benchmark,
lineage, coverage and inference checks. Return a concise answer with
direction, observed units, uncertainty, assumptions and limitations.
Allow expansion bound to exactly that evidence. An invalid or unsupported
comparison must never silently turn into a different analysis.

Test against real HTTP and the locked MCP bridge with inspect credentials
and isolated PostgreSQL. Use CPU only. Replay the retained command study
095b43d. Compare against the independently saved A14 answer and local
tu uncertainty on the same runs. Require exact agreement in status,
sample size, contrast, estimate, interval and warnings. Full expansion
must match the local JSON. Require less than 10% of the complete
benchmark-wide case response bytes for the first fit answer. The two
analyses answer different questions. Use full paired detail as a second
size comparator. Test missing, reused and reordered evidence, wrong
selectors, stale expansion, authorization and older contract refusal.
Compare history and products before and after. A script with the intended
design in hand cannot measure whether a new agent selects that design.

## Observed on 29 December 2026

A clean checkout of the retained project completed 73 runs in 179.144
seconds on CPU with four recipe and four evaluation slots. The next plan
needed no builds. The original offline verifier reproduced A14's JSON
and per-family CSV byte for byte. This replay adds no independent seeds.

Using Python 3.12.3, PostgreSQL 16 and the locked MCP dependencies, an
inspect-only client negotiated project.intervals v2 over loopback. It
compared paired- against rotated- on sharp_response using a paired t
interval. The 12 paired training seeds had 64 cases each. Mean error
fell from 0.043717 to 0.040401. The candidate minus baseline estimate
was −0.003316, with a 95% interval from −0.007890 to +0.001258. The
sign is uncertain. The interval assumes independent, identically and
normally distributed paired differences on this panel. It cannot
explain a mechanism or establish generalization to new cases.

The summary matched the local command and A14 for every predeclared
statistical check. Full detail matched the local JSON on these runs.
Requesting sharp_density under the sharp_response report digest returned
409 stale. Run and product listings were byte-identical before and after.

| MCP response | Complete line in bytes |
| --- | ---: |
| Benchmark only, 288 within-subject rows | 209,001 |
| Paired fit summary | 2,475 |
| Paired fit detail | 34,023 |
| Refused expansion | 374 |

The summary used 1.18% of the benchmark-wide bytes and 7.27% of the
corresponding paired detail. These UTF-8 lines include both text and
structured content. They exclude startup. Fetching summary and detail
together costs more than detail alone. Both reads verify the evidence
and run the analysis. No saved computation or token count is inferred.

Repeating with A14's statistics group preloaded gave the same answers
and sizes. Tool listing cost 202,798 bytes with the full profile and
31,485 with statistics preloaded. The expanded schema added 1,507 bytes
in each profile relative to A14. Each session recorded six starts, six
terminals, four dispatches and zero drops. Both were scripted with the
design supplied. Whether an unfamiliar agent chooses the right unit,
recognizes a scientific miss and explains the limitations remains open.

Browser workspace checks passed in both themes with A14 combined locally.
The authenticated tests cover v1 and v2, shared training, missing data,
misleading names, invalid selections, authority and mismatched replies.
The local archive agent-fit-uncertainty-2026-12-29 includes the project,
source, products, test drivers, observer totals and verification results.

Local regression runs passed 44 client, protocol and paired interval
tests plus 147 project, uncertainty and seed pairing tests.
