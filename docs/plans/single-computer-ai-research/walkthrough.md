# Observing a first research session

Give the researcher only the [task sheet](../../research-walkthrough.md)
and the paths described below. Keep this page with the facilitator.
The exercise measures setup, first result, diagnosis and reuse in one
small CPU project. It cannot show that a researcher works faster than
with another tool or that a GPU project will be as easy to run.

## Prepare without rehearsing the answers

Invite a researcher who did not develop Tuldok or the example and has
not studied its results. Ask whether they agree to local notes about
timing, help and errors. Skip the session if they decline. Avoid names,
private paths, credentials, screenshots and transcripts. Keep the notes
local unless they explicitly agree to share a redacted record.

Use a trusted full Git clone on Linux with Python 3.12, PostgreSQL 16
and a local Git identity. Pick a new directory on a disk with 3 GiB
free. From a trusted source checkout with the same versions, prepare
the kit before the clock starts. The wheel download requires a network
unless you already have a compatible local set.

```bash
kit=$(mktemp -d)
git clone --no-local --single-branch . "$kit/clone"
cd "$kit/clone"
git rev-parse HEAD
git diff --exit-code a5f5cb62 HEAD -- examples/text-intents
python3 -m venv "$kit/study"
export WHEELS="$kit/wheels" CPU="$kit/study/bin/python"
export PROFILE="$kit/profile" PROJECT=examples/text-intents/project
export CUDA_VISIBLE_DEVICES="" OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
python3 -m pip download --only-binary=:all: --dest "$WHEELS" -r requirements.txt numpy==2.3.5
```

Stop if the study differs or history is incomplete. Start in the clone
with the variables above set. Give the researcher the checkout location,
the new private profile destination, study interpreter and wheel paths.
Tell them to keep the profile outside Git, use only these local wheels
and review any code before running it. Do not preinstall the profile or
study packages. Start the clock when they receive the tasks. Use one
continuous elapsed clock including waiting and wrong turns. At 45 minutes,
record unfinished tasks. Allow an earlier stop at any time.

## Record the session

Use one copy of this table per session. Record OS, processor, Python,
PostgreSQL, checkout commit, prior experience with similar tooling and
whether the researcher had seen any expected answers. Time each event
from the same start. Use a blank or “unreached” for missing observations.

| Event | Elapsed min and sec | Evidence seen | Wrong turns, help or answer exposure |
| --- | --- | --- | --- |
| Working private profile | | | |
| First correct diagnosis before launch | | | |
| Plan reviewed and prediction stated | | | |
| First completed comparison | | | |
| Reproduction and objective explained | | | |
| Largest regression verified and attributed | | | |
| Recommendation, follow-up and reuse check | | | |

Record actual builds, unnecessary launches, unsuccessful commands,
number of facilitator interventions and the first point of confusion.
Let the researcher use documentation, CLI help and the workspace.
Provide hints only on request and record exactly which task they
helped. Interrupt unsafe actions immediately. If a guide reveals an
answer, mark that diagnosis as prompted even if later verified.
Record assisted or incomplete sessions too. Require all tasks correct
within 45 minutes with no hints, answer exposure or unnecessary builds
to count an unaided success. Report the individual outcome, including
any limitations. Keep elapsed time distinct from command runtime.

## Verify after the session

Use the local runs and published observations as the answer key.
No particular sequence of clicks or commands is required. For a
separate automated rehearsal use the following from the prepared clone.
Read each plan before accepting it.

```bash
python3 -I scripts/install_research.py --directory "$PROFILE" --wheels "$WHEELS"
export PATH="$PROFILE/bin:$PATH"
tu doctor
tu doctor "$PROJECT" --interpreter "$CPU" --benchmark routing
```

The project check should detect the missing NumPy package while
recognizing both published rows. Verify that no project run started.

```bash
"$CPU" -m pip install --no-index --find-links "$WHEELS" numpy==2.3.5
tu doctor "$PROJECT" --interpreter "$CPU" --benchmark routing
tu connect "$PROJECT" cpu "$CPU"
tu plan "$PROJECT" --all
tu build "$PROJECT" --all
tu assess "$PROJECT" routing
tu cases "$PROJECT" routing --subject light-smoothing --metric log_loss \
  --baseline laplace --rank regression --limit 9 --json
tu runs "$PROJECT" --json > "$kit/before.json"
tu products "$PROJECT" --json > "$kit/products.json"
```

Check seven build targets and eight successful runs including two fits
and two evaluations. All 12 summary statistics should match. The
Laplace objective fails on one of nine messages. A separate
`tu assess "$PROJECT" routing --require-objectives` should exit 1.

In both evaluation products read `values.json`. Join the nine pairs
by case and subtract Laplace loss from light-smoothing loss. The
largest increase is on `messages.txt__6`, from 2.393323 to 7.451806.
Both predict access for a delivery message. Check both traces and
match the recipe runs in `lineage` and `comparison.lineage` against
the products. The mean rises from 0.500442 to 0.896964 while the
median falls from 0.287860 to 0.011752. Accept a reasoned choice that
acknowledges the tradeoff and the need for new data.

After writing the decision, check the reuse prediction. Save these
files outside the clone. Compare sets of run IDs and product producer
IDs before and after, including both fits. Expect no new runs.

```bash
git add decision.md
git commit -m "Record the smoothing tradeoff"
tu plan "$PROJECT" --all
tu build "$PROJECT" --all
tu runs "$PROJECT" --json > "$kit/after.json"
tu products "$PROJECT" --json > "$kit/after-products.json"
```

Once all workspaces are closed and runs finished, stop the disposable
profile with `tu profile stop`. Retain any requested local evidence
before cleaning up the disposable kit.
