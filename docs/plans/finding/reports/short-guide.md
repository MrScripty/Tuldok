# An ordinary Python program as the first run

The [agent quickstart](../../../agent-quickstart.md) now has 98 lines
and 584 words, down from 618 and 4,252 at 0cd3c714. The [workflow
reference](../../../agent-workflows.md) keeps the detailed examples.
The entry point preserves all eight earlier section anchors.
The [standalone classifier](../../../../examples/first-trial/fit.py)
uses Python's standard library. Copy it into an empty directory.
Follow the guide to fit a baseline, vary one flag, check both against
Git and inspect one regression without copying run IDs or CSV files.

## What the example exposed

The original direct invocation worked. The first Tuldok trial failed
before creating the project. A second test exposed the error text
that the subprocess wrapper had hidden. An empty package declaration
was indistinguishable from a missing choice. No package was needed.

Now `--stdlib` explicitly selects an empty CPU package map. Python
scripts and workspace drafts accept `packages={}`. For a local trial
use `stdlib=True`. The desktop accepts `stdlib` in Required packages.
An omitted choice can reuse a connection. It cannot create a runtime.
The same definition checker requires Python major and minor and
retains the package requirement for CUDA and installation recipes.
This declares requirements only. It cannot prevent other imports.
[Compatibility](../../../contracts/project-folder.md#environment)
matters. The 5318f577 checker rejected the new example at /packages.
The current checker reported zero errors and warnings. Existing
package declarations are unchanged. Use a compatible reader for the
new format or run the example directly with a fresh output directory.

## Independent exercise

Repeat the [registered example](../plan.md#shorten-the-first-run-guide)
and [runtime check](../plan.md#declare-python-without-third-party-packages)
at 57a24775. Put only fit.py in a new Git repository and prepare two
private profiles with installed Python 3.12.9, one numerical thread,
60 seconds per run and 600 seconds per participant. Give a fresh
Sol Low operator the guide, ask for a prediction before the first run,
both models, a comparison with committed work, one loss, limitations,
a next test and a Git handoff. Verify and clone the full bundle for
a fresh Sol Low reader. Ask for a written explanation before building,
a reproduction, one regression and an unchanged repeat. Both used
the public interfaces without live assistance.

| Participant | Setup s | Milestones from start in seconds | Timed commands s | CPU s | Product bytes |
| --- | ---: | --- | ---: | ---: | ---: |
| Author | 1.31 | Baseline 20.79, scaled 27.02, checked 36.46, finish 61.32 | 19.49 | 3.53 | 9,927 |
| Recipient | 1.29 | Explained 14.85, matched 28.15, finish 39.69 | 3.12 | 2.64 | 6,279 |

Setup covers clone, profile and database. Command times include
interactive confirmation. Author commands took 10.94 seconds for
the baseline, 3.52 for the variant and 3.92 for the Git comparison.
The author also read the longer guide for replay and corrected a
distance transcription error. The supplied script was already
committed so copying it and initializing Git were unnecessary.
No agent token or active time estimate. These are teaching cases,
with no matched standalone cohort or preference measurement.

The author committed definitions at a0b8727 and the reviewed handoff
at 6a7e34d. The verified 4,134-byte bundle contained seven tracked
files and no generated predictions. The reader used the empty
saved-decision summary's fallback and REPLAY.md. Exploratory runs
b04fa7b3 and 38228014 matched Git runs 51d855e3 and 6a99355b. Fresh
runs 914d3bb1 and da229189 matched the same hashes, in baseline and
scaled order. Each repeat scheduled zero jobs.

Both predicted class centers are fixed by the four training examples.
The centers are (1, 50) and (5, 70). I independently checked all
predictions using the signed decision boundaries. The raw rule picks
B when (x − 3) + 5(y − 60) is positive. The scaled rule picks B when
80(x − 3) + (y − 60) is positive. The author predicted the change
from 3/5 to 4/5 before running. Cases 1 and 2 improved. Cases 3
and 4 stayed correct. The reader confirmed that case 5, a true A,
changed from A to B. The cases were constructed to illustrate a
trade-off. They do not measure generalization.

## Refusal and recovery

The first recipient build exited 1 in 0.45 seconds when the shell
closed standard input. The reader reviewed the work and confirmed it
in 1.09 seconds. The shell condition was missing from the diagnostic.
The [prompt change](../plan.md#explain-a-closed-confirmation-prompt)
now explains it. On another clean clone I repeated the same invocation,
saw the reason and verified an empty run list. Explicit confirmation
created only 9105e99d and 46ddae4b. Both files matched and case 5 was
unchanged. Repeat inspection preserved the run list. The final guide
also clarifies closed input and plain JSON receipts. The agents saw
the earlier 94-line version.

The broader run passed 154 Python and 11 JavaScript tests. The desktop
form kept a new CPU environment with no packages as a pending change
and started no jobs. The first prompt assertion failed on the old
message. Four focused checks passed after the change, covering trial,
build, replay and the standalone example. All 5,808 prior statistics
still matched at their original tolerances.
