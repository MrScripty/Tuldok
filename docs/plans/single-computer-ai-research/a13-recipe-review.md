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
