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
