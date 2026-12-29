# A22 · Can we see the cost of an evaluator edit before launching it?

A full plan on 120 JEPA evaluations repeats one reason per subject.
For an initial local decision, ask how many recipe definitions stay
current, which definitions need work, how many evaluations or sweep
trials that expands to, and what resources are declared. Keep the
ordinary plan for detailed inspection and execution review.

Use one plan read. Summarize all action counts by kind, pending
launch limits with undeclared counts, GPU steps, blocked targets,
skipped subjects, exploratory reuse, and examples of reasons and
affected definitions with explicit omission counts. Keep plan notes,
including capacity advice. Do not pass through commands, an approval
token or permission to launch. A summary must never replace review.
Leave existing CLI, Python and negotiated operation defaults intact.

Compare complete CLI JSON output sizes on the W33 archived pending
plan and a fresh evaluation change. Require at least 60% fewer bytes
on the archived plan, fewer on the fresh one and exact agreement on
the above decisions. Require 24 already built recipes, 120 pending
evaluations, 30 GB and 19.992 summed run hours on the archive.

Rebuild the retained W33 quick project at 2de2075 on CPU in a new
database. Check cold, note only, evaluator only and unchanged states.
Compare every predicted pending evaluation and recipe count with
actual execution, check all model IDs and result values and verify
that reads add no runs. Exercise setup, blocked, scratch, sweeps and
limited displays separately. Measure bytes sent to a local caller,
without inferring researcher time, token consumption or MCP savings.

## Observations on December 29, 2026

The original full planner at 5d0d316a has launch totals but no impact
view. At 8f7ba003 we applied the projection to the archived W33
plan and to fresh plans using the normal CLI JSON formatting with
two-space indentation. The full archived plan predated combined
limit notes. Kept its original notes and derived limits from its
steps. Setup and cold data were also captured before the new view
and passed through the same projection. Both edits were measured
with the CLI and read directly with Python.

| Plan | Full bytes | Impact bytes | Saved | Pending launches |
|---|---:|---:|---:|---:|
| Archived evaluator change | 40,923 | 1,775 | 95.66% | 120 |
| Quick project before connection | 8,858 | 2,928 | 66.95% | 25 after setup |
| Quick project after connection | 8,852 | 2,728 | 69.18% | 25 |
| Note edit | 7,059 | 959 | 86.41% | 0 |
| Separate evaluator | 10,043 | 1,920 | 80.88% | 20 |

The archived view showed 24 current recipes, one dataset, one
pending benchmark definition and 120 pending subjects. Explicit
limits summed to 30 GB and 19.992 run hours. It kept two examples
of reasons and counted 118 more. A full plan remains necessary to
review the entire list. No archive jobs ran.

In a fresh CPU project the 25 original launches comprised one
dataset, four fits and 20 evaluations. A question in the notes
(b05fa64) required no work. An uncommitted edit to a source file
shared with training would have launched 24 commands in scratch
mode. We inspected that plan and restored the file without running
it. A separate evaluator (4406556) imported the original scoring
function and counted negative predictions. This required just
20 evaluations. All 20 ran and kept the dataset and four original
fit IDs. The 1,440 original values and every field matched exactly.
We independently counted negative pixels in the original arrays
and verified the new diagnostics. The next plan scheduled zero
launches. The reads left all run records unchanged.

These are output sizes on two related projects. They exclude
internal service traffic, backend cost and time to a correct answer.
The summary still computes the complete plan. It retains unbounded
lists of targets and advisory notes from that plan. Comparisons
between reads excluded free-space text that can change between
calls. The measurements used Linux, Python 3.12.3, CPU torch
2.14.0, one math thread and PostgreSQL 16 with CUDA hidden.
See [the local contract](../../contracts/script-v1.md#preview-the-impact-of-an-edit)
and the retained jepa-plan-impact-2026-12-29 projects and verifier.

The 72 tests below passed in 198.669 seconds. The three impact tests
also passed after adding a direct check that submitting the summary
fails locally without making another service call.

```sh
python -m unittest test_tuldok_plan_impact test_tuldok_pending_limits \
  test_tuldok_project_plan test_tuldok_project_v1 test_tuldok_project_cli
```

Use a disposable local TULDOK_DATABASE_URL and include the repository
and its tests directory on PYTHONPATH. For the archived comparison
run verify.py with the retained inventories and NumPy installed.
