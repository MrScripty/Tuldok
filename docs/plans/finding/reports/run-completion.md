# A draft no longer erases a recorder completion

[Original failure](checked-repeat.md#why-one-recorder-ran-twice) · [Protocol 0b898cea](../plan.md#keep-a-completed-run-when-unrelated-drafts-are-invalid) · [Repeat 7af610de](../plan.md#repeat-with-the-evaluator-present) · [Decision](../../../decisions/project-finished-commands.md#record-completion-independently-of-folder-import)

The Lab author saw a 78.06 s failed build. The recorder produced
an executable, but importing three invalid draft benchmarks prevented
Tuldok from recording the outcome. After repair the run appeared
unknown. The replacement compilation alone took 73.5 seconds.
The two executables had the same SHA-256.

At 7e4c8ac9 both the runner and the request worker can complete
existing work using the original project lock. The runner verifies the
files needed by the selected command. Starting another command still
requires a valid project. Invalid drafts can still block ordinary
inspection until repaired. An unknown historical run stays unknown.

## Repeat the failure

Start at Lab 7c02c8c5f with a fresh [private profile](../README.md)
and the installed CPU interpreter and locked offline Cargo wrapper.
Keep the second author's Git repository separate from the trial.
Connect lab-cpu. Plan and approve both recipes in one command.

```bash
p=projects/surrogate-lab
tu plan "$p" recipes/shear-grid recipes/shear-grid-time
timed fits tu build "$p" recipes/shear-grid recipes/shear-grid-time --yes
```

After the recorder starts add the three equal-duration benchmark files
from baff84f4b. In the exact repeat also include the evaluator, report
and test added in that commit. Keep the checkout at the original
revision during compilation. Check that the recorder ends successfully,
the next command never starts and the overall build exits 1. Confirm
that a new plan still refuses the invalid folder. Compare all added
files with their draft bytes, move them aside and switch the disposable
checkout to the author's corrected 112569c93.

```bash
tu runs "$p" --json
target=benchmarks/equal-duration-baseline
tu plan "$p" "$target" --json
timed repair tu build "$p" "$target" --yes
tu runs "$p" --json
tu products "$p" --json
tu plan "$p" "$target" --json
tu build "$p" "$target" </dev/null
tu runs "$p" --json
```

| Trial | Recorder run | Recorder | First build | Corrected baseline |
| --- | --- | --- | --- | --- |
| Draft definitions only | 4f846e9ba20d44b08759ec4ce2f16b32 | 75.07 s | 78.95 s | 8.35 s |
| All six original draft files | f66e5ae41bfd426a930c1a1a5fade6dc | 73.83 s | 77.72 s | 8.62 s |

The first check also reported three missing evaluator paths. The
repeat with the evaluator present reported exactly the original three
empty objective lists. In each profile the same recorder run retained
its original commit, the executable matched the original author's
bytes and the repaired plan reused it. Six further runs completed the
dataset, two fits and three validation subjects. All 36 baseline values
matched the corrected author results exactly and passed the independent
scalar check. Repeating the unchanged build scheduled zero commands
and left all seven records unchanged. Timings are diagnostic. No new
final data or agent timing evidence was collected.

## Regression evidence

Before the change, local tests lost a completion, left a run running
and masked an interruption with a folder error. The first fix failed
another test when a refresh imported new labels before a working
freeze finished. The final check also compares the labels to the
staged digest.

The [completion tests](../../../../tests/test_tuldok_project_completion.py)
exercise a running agent request under owner approval, interruption,
actual process failure, changed or missing inputs, a conflicting score
file, refusal of the following command and reuse after repair. A
separate test checks that acceptance does not scan the full folder.
[Dependency tests](../../../../tests/test_tuldok_project_dependencies.py)
cover working labels with and without an intervening import.

The private browser checks covered approval, cancellation, refusal,
conflicts and read-only access. Store, result, build, dependency,
worker, service, script, sweep, annotation, assessment and recovery
regressions passed. The historical review retained the 25 objectives
and counts and all 5,808 statistics at the existing tolerances,
including 594 shear, 234 transfer, 3,186 wave and 12 text comparisons.
