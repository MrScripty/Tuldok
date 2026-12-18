# One project opening per refresh

[Protocol](../plan.md#one-project-opening-per-workspace-refresh) ·
[Design and audit procedure](../../../decisions/project-display-reads.md#finding-and-removing-competing-rules) ·
[Driver](../refresh_cost.py)

## What changed

The old browser sent separate run, request, save status, environment
and summary calls. Each entered the same project. The adapter now asks
the service for the whole refresh. On a quiet active tick, it compares
only activity. On a due check it checks the products and the inputs of
saved measurements. An explicit refresh also returns all requested
views. Only the shared project service can decide whether a conditional
response may omit a view.

The initial page still waits for its opening summary and map. The study
index becomes usable before background status and result counts arrive.
A later read can see a different project. It takes one full inspection
before conditional omission is safe.

## Measurements

Control e9779397 and the candidate used the same private projects and
stores on Linux CPU. Five warm service calls per cell, in separate
blocks. Milliseconds, median [range]. Each mode had a separate counted
call. This excludes service startup, painting, progress and optional
panels. All displayed values agreed with individual calls and across
revisions. The cross-revision comparison excludes the opaque view key.
The driver checks it inside each revision.

| Study | Read | Control | Candidate |
| --- | --- | ---: | ---: |
| Digits | Activity | 80.8 [66.2–93.1] | 33.6 [29.6–79.0] |
| Digits | Due | 383.2 [276.4–425.4] | 84.8 [69.8–119.9] |
| Digits | Forced | 290.0 [247.9–364.2] | 113.7 [73.9–120.6] |
| Lab | Activity | 109.6 [75.4–121.1] | 30.9 [30.1–45.9] |
| Lab | Due | 845.4 [803.5–1327.1] | 829.2 [526.3–1501.9] |
| Lab | Forced | 2118.4 [1834.5–2734.9] | 814.0 [742.0–840.7] |

Machine load varied substantially. The Lab scheduled ranges overlap
widely. There is little evidence of a speedup there. The required work
counts are more informative than the elapsed ratios.

| Read | Project opens | Listings of each file family | Build status calls | Lab source proposals |
| --- | ---: | ---: | ---: | ---: |
| Activity | 2 → 1 | 2 → 1 | 0 → 0 | 0 → 0 |
| Due | 5 → 1 | 6 → 2 | 1 → 1 | 1 → 1 |
| Forced | 5 → 1 | 6 → 2 | 1 → 1 | 2 → 1 |

The two file families are definitions and results. Save status looks at
disk again after attach to catch intervening edits. The forced digit
read already made one source proposal. The two series agreed on counts
otherwise. The final Lab forced profile spent 1.02 of 1.66 seconds
inside build status. A second graph for dependency blocking can see
different inputs from the graph used to label the map.

## Failed attempts and corrections

The initial combined Lab forced median rose from 1610.5 to 2032.0 ms.
Activity fell from 69.3 to 34.1 and due from 559.8 to 437.8. Digit
medians fell from 35.1 to 19.0, 125.8 to 60.6 and 133.0 to 67.9.
A profile showed 1.07 seconds checking observations. The query compared
large benchmark documents for each distinct producer. Deduplicating
only the producer keys and sharing the proposed source snapshot brought
the second Lab forced pair to 1569.5 and 485.0 ms. The digit pair was
184.8 and 77.0. These intermediate versions missed external changes.

* Replacing 0.875 with 0.876 in a clean CSV preserved row counts and
  save status. Use the exact digest already computed and include plotted
  evidence and group settings in the display key.
* Changing an evaluator could leave a saved observation on the map.
  Recheck provenance before omitting the map. The test edits and
  restores the evaluator with and without local products. Each read
  makes one source proposal.
* An import between the initial summary and the background request
  paired an old map with new sources. Only one inspection supplies a
  reusable pair. A change outside the plotted metric also invalidates
  cached details.
* A filtered run list could say running after the global list showed
  failure. Retain only the exact argument sets that were refreshed.
  The drawer asks again for the model's own history when needed.
* The desktop test initially waited for network idle while deliberately
  holding a response. Waiting for the history element let it exercise
  the slow response. It typed a query and saw the matching study before
  releasing status and counts, retained keyboard focus and made one
  workspace request on focus.

## Repeat

Use a trusted, disposable, idle project with the same installed runtime,
private TULDOK_DATABASE_URL and TULDOK_PROJECT_HOME for both revisions.
Run from the study checkout. Set control and candidate to the two
Tuldok source roots, python to the installed interpreter and scratch
to a private evidence directory. Repeat for each study.

```sh
driver="$candidate/docs/plans/finding/refresh_cost.py"
PYTHONPATH="$control" "$python" -B "$driver" "$project" > "$scratch/before.json"
PYTHONPATH="$candidate" "$python" -B "$driver" "$project" \
  --compare "$scratch/before.json" > "$scratch/after.json"
```

The driver assumes quiet inputs. Concurrent request and refusal tests
use separate service and browser fixtures. This experiment measures
workspace costs only. Agent effort and human preference remain separate.

## Local verification

The initial suites passed 188 file, result and chart tests, 139 service,
workspace, display, HTTP and registry tests and 88 build, request and
assessment tests. After consolidating the definition labels, the first
two groups passed 188 and 140. These counts overlap. Browser checks
covered actions, live training, annotation review and both themes.
The in-place test observed three activity ticks with one progress and
one training request each. It caught the second session after 13.6 s,
kept the marker through the first build until publication and detected
same-size damage and restoration.

On local rc/finding at ff02ebd5 all 27 selected Python and 16 adapter
checks passed. The held desktop responses and focus check passed.
Reassessing existing private products matched 594 shear, 234 transfer,
3,186 wave, 12 text and 1,782 equal-duration statistics with zero
differences at the original tolerances.

Reviewing the early screenshot revealed an incorrect Idle label while
the requests were outstanding. The follow-up test failed on Idle.
The corrected version passed 17 adapter tests. The desktop showed
Checking activity… with the typed query and matching study, then Idle
after both lists arrived. The private digit evidence is under
`watch-activity/questions-before-status.png`.
