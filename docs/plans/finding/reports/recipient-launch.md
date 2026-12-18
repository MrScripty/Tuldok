# From explanation to the first validation build

[Protocol](../plan.md#the-first-command-after-an-explanation) ·
[Original trials](handoff.md) · [Phase diagnostic](../recipient_launch.py)

Five of six recipients tried to preview with options that require a
build. All three Lab recipients recorded the problem. The earlier
report counted two. The command timing records alone would miss two
of the five mistakes. Four recipients also encountered the dirty
checkout rule when they staged a note. None needed new software to
replay. These problems were recoverable. Their costs do not explain
the full gap with standalone.

## Retained observations

Each active column is in seconds, subtracting the reviewed wait intervals
within that window. The first build wall time overlaps the middle column
and includes unattended work. The baseline mark follows result inspection.
Some participants ran both validation stages together.

| Recipient | Explain to launch | Launch to baseline | Baseline to replay | First build wall | Preview flags refused | Staged note refused |
| --- | ---: | ---: | ---: | ---: | --- | --- |
| pd1h | 37.61 | 2.92 | 17.20 | 2.91 | Yes | Yes |
| pd2h | 6.55 | 8.72 | 16.11 | 3.77 | No report | Yes |
| pd3h | 19.83 | 15.93 | 16.74 | 1.70 | Yes | Yes |
| pl1h | 41.42 | 82.13 | 19.41 | 117.45 | Yes | Yes |
| pl2h | 29.24 | 90.02 | 15.61 | 121.73 | Yes | No report |
| pl3h | 40.18 | 91.51 | 12.26 | 124.91 | Yes | No report |

From the plan directory run `python -B recipient_launch.py "$sessions"`
with the private parent of the retained attempts. The wrapper records
command names only. Help and actual execution share a name. The launch
positions are reviewed estimates from the call order, compute labels,
observations and marks. The script checks that the successful timed
command fits before the baseline mark within timer precision.

The first interval includes prerequisite checks, tests and review.
The three timed preview refusals lasted 0.40, 0.59 and 0.52 seconds.
The Lab recipient pl2h then spent 8.43 seconds on the actual preview.
The first Lab recipient also looked for a project-relative definition
at the Git root. Staged note refusals occurred during later checks.
The records cannot separate time thinking about the results from time
working out how to run a command. Keep the registered active scores.

## Before and after

Both c042d8fd handoffs supplied only a command with `--build`. Deleting
that option left `--connect` and `--env`, which require build mode.
Both revised handoffs supply an inspection command with no options
and a separate interactive build. The CLI still refuses build-only
arguments during inspection and shows how to preview. A separate preview
is optional. The build checks current inputs and presents its own plan.

The handoff generator in replay is shared by the CLI, Python and service.
The two examples use one project path and the same receipt. Definition
references start at the Git root. Unusual folder names stay out of shell
syntax. The receipt bytes and build arguments matched the control for
both projects. No change to operation contracts, worker or project format.
Older receipts work as before. Revert the handoff and CLI help together
to restore the former instructions.

## Fresh clone check

The disposable copies started at digit a71863e and Lab snapshot 2ef6603ae.
The reviewed notes were added in the copies at 73855a8 and 337b6a109.
The first inspection made zero runs and connected zero interpreters.
The CLI and public Python interface agreed on validation, final targets,
state, steps, counts, review token and file records. The three digit
targets needed four build steps, including a three-subject benchmark.
Lab needed three steps for a single target. Each needed one runtime.

| Study | Setup | First preview | Confirmed build | Build CPU | Repeat | Runs | Checks matched | Repeat jobs |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Digits | 2.94 | 1.01 | 3.69 | 2.95 | 0.46 | 6 | 8 | 0 |
| Lab | 4.04 | 4.55 | 88.39 | 162.77 | 1.34 | 3 | 1 | 0 |

Seconds, one diagnostic per task on shared Linux CPU. Setup covers
local clone and profile creation with installed tools. Build CPU sums
user and system time. The two validation commands overlapped. Five digit
files matched bytewise and three benchmark outputs matched observations.
The Lab validation report matched bytewise. The offline native recorder
took 82.8 seconds of the 88.39. The build regenerated training data
and ran validation only. No final scores or historical campaigns.

The first staged-note fixture placed a note outside its configured
source root. It correctly allowed the check. Moving the fixture note
inside that root reproduced the refusal. On both real clones a staged
HANDOFF.md was refused. The old diagnostic recommended scratch work,
which cannot establish committed evidence. Replay now keeps the dirty
code and changed paths and recommends committing reviewed edits or
using a clean worktree. Another staged change on each clone confirmed
the corrected advice. After each commit the file checks still matched
and run lists were identical. Review tips were 6ae794f and c21965755.
An existing test caught a change to the diagnostic for edits during
inspection. The final message retains the phrase “not committed” and
the clean-worktree remedy. The final wording of the handoff clarified
the inspection-only choice. Commands and
receipt bytes stayed the same.

## Repeat safely

Use private profiles, separate empty databases and product stores,
the installed offline runtimes and the trusted local study exports.
Generate the sections from the original reproduced profiles with
`tu handoff`. For digits use project, validation steps baseline and
validation and benchmark validation-errors, with DATA. For Lab use
projects/surrogate-lab, validation step equal-duration-validation and
frozen benchmark equal-duration, with CARGO_HOME, RUSTUP_HOME,
CARGO_NET_OFFLINE and CARGO_BUILD_JOBS. Use the installed Cargo launcher
from [prepare.sh](../prepare.sh), offline with two jobs.

1. Compare the fenced receipts with the control. Inspect the commands
   against the known project, runtime and variable names. Never execute
   arbitrary text from a note. Append the reviewed section once and
   commit in each disposable clone.
2. Run the plain preview. Check runs and environments, then compare the
   JSON preview with `v1.Project.resume` on the same document.
3. Review the inputs, confirm the generated validation build and inspect
   the files. Repeat the JSON preview. Require matched and zero builds.
4. Stage a prose addition, confirm refusal, commit the reviewed note and
   check that the run list and file records remain identical.

The trial still needs new, independent authors and recipients before
drawing any conclusion about effort. The main time cost in Lab was
the native build. Measure useful work during that interval and the
cost of waiting or checking progress separately.

## Checks

The replay, CLI, v1, service and agent registry run passed 97 tests
before the diagnostic wording changed. After restoring compatibility,
the replay, service handoff and Python subset passed 21. The six
measurement tests passed, including help calls and waits spanning a
launch. Suites overlap. These checks exercise refusal and compatibility
without establishing new productivity or preference results.

At integrated 1d31a998, rerendering both handoffs preserved the
candidate text and the original fenced receipts. CLI and public Python
returned identical inspections, matching all nine checks with zero
jobs and unchanged run lists. Six focused replay and service tests
and all six measurement tests passed at that revision.
