# A13 · Diagnose a failed recipe without losing the earlier producer

The live agent review on 6ba30b0f showed a difference between targets.
After a successful build and a failing retry, decision-review for an
ordinary step gave both IDs in one call. For recipes the agent used
runs with limit one, progress for the failure, and products to identify
the retained result. A workspace refresh included history but could
not establish which run owned the current product.

Extend the existing read to explicit recipes. Keep bare CLI names
step-only. Keep step behavior, the response format and inspect authority.
Allow a recipe to name a recorded weights or file output. Return only
metadata. Keep logs behind a separate, intentional progress read.
Refuse changed identities, ambiguous histories, subjects, invalid output
selections and unsupported requests. Preserve negotiated v1 and v2
unchanged, including their refusal of recipe targets. Maintain browser
run checks when the server advertises the new version.

## Before changing code

Use the disposable buildable fixture, a local CPU interpreter, isolated
PostgreSQL and real MCP bridge with locked packages. On the same failed
recipe compare these cold-session diagnosis reads after connection.

* Existing route uses runs filtered to one, progress and products.
* Candidate uses decision_review and progress on the ID it returns.

Require both routes to identify the exact failed run, exception and
retained producer. Require two client requests instead of three, fewer
compact envelope bytes and fewer wire bytes. Count all three measures
separately. No disclosure of the diagnostic before the progress read.
Verify the owner approval boundary, stale checks, no additional runs,
unmodified older contracts and matching CLI, Python and HTTP views.
Keep the existing server-side rechecks. This is a deterministic path
comparison. It cannot establish fewer database reads, client tokens,
fresh-agent success, human usability or a general productivity gain.

## Result on 28 December 2026

The two routes ran against the same completed fixture on CPU Python
3.12.3 with a private PostgreSQL 16 cluster. The client used separate
fresh stdio bridges with inspect credentials. Both listed the same 126
tools. Totals below cover responses to the diagnosis calls after discovery.
Compact bytes count the UTF-8 structured envelope once. Wire bytes count
the complete JSON-RPC response line, including text and structured content.

| Route | Calls | Compact bytes | Wire bytes |
| --- | ---: | ---: | ---: |
| Filtered runs, progress, products | 3 | 3,473 | 7,539 |
| Decision review, progress | 2 | 1,903 | 4,184 |

Decision review alone returned 827 compact bytes. Both routes found
the failed retry, the same injected exception and the original successful
producer. The pinned CLI review matched the MCP result. Both attempts
to approve as the submitting agent returned 403. The owner approved
each build separately. The first harness incorrectly expected the
activity log to be empty after those requests. Comparing against the
pre-inspection history confirmed all four entries and all runs unchanged.

Response traffic for this path fell 44.5%. Each bridge also received
201,325 bytes from tools/list, so the difference is small for a whole
new session. Client call count fell by one third. The server still
rechecks both histories. Discovery cost, correct statistical interpretation
and unfamiliar-agent task completion remain open.

The automated HTTP case in `test_tuldok_project_http.py` starts from a
successful training recipe and commits a failing revision. It checks the
retained weights, separate log read, stale IDs, older contracts and
Python parity. The workspace browser case checks a failed first recipe
with no product using an inspect-only session. The view test checks
version changes and keeps a step and a recipe of the same name distinct.
