# Repeat the comparison

[Local review decision](reports/review.md) · [Matched Sol comparison](reports/sol.md) · [Earlier handoff comparison](reports/handoff.md)
· [Display architecture](../../decisions/project-display-reads.md)
· [Separate reader exercise](reader-study.md) · [Adopt ordinary commands](reports/adopt.md)
· [Review sources and replay from Git](reports/sources.md)
· [Keep a comparison through review and handoff](reports/pairs.md)
· [Change a trial and inspect a revision](reports/variants.md)
· [Inspect the evidence for a comparison](reports/evidence.md)
· [Read the validation decision before setup](reports/study-handoff.md)
· [Challenge the interpretation](reports/counterexamples.md)
· [Carry the author’s comparison](reports/evidence-view.md)
· [Discover missing data before a rebuild](reports/local-requirements.md)
· [Check controls across the full comparison](reports/controls.md)
· [Author and deliver a separate study](reports/control-authors.md)
· [Carry an inspected table into handoff](reports/table-review.md)
· [Carry a local build selection](reports/build-selection.md)
· [Identify who checks the local data](reports/input-sources.md)
· [Start with standard Python](reports/short-guide.md)
· [Keep a completed build across an unrelated commit](reports/finished-command.md)
· [Repeat the Lab handoff after the fix](reports/finished-repeat.md)
· [Check replay coverage](reports/coverage.md)
· [Check all declared files and replay the frozen finding](reports/receipt-check.md)
· [Repeat a comparison by step](reports/table-steps.md)
· [Keep exact numeric settings](reports/exact-settings.md)
· [Vary a benchmark panel](reports/benchmark-variants.md)
· [Repeat the complete Lab task](reports/panel-repeat.md)
· [Verify reported case counts](reports/case-counts.md)
· [Retry a failed evaluator](reports/working-retry.md)
· [Repeat Lab with checked counts and working-file reuse](reports/checked-repeat.md)
· [Finish a command with invalid drafts](reports/run-completion.md)
· [Carry measured counts in Git](reports/benchmark-handoff.md)
· [Observe unassisted Lab handoffs](reports/handoff-discovery.md)
· [Read the committed handoff on Overview](reports/overview-handoff.md)
· [Interpret three delivered findings](reports/overview-readers.md)
· [Check a receipt on Overview](reports/overview-replay.md)
· [Challenge the draft in the live workspace](reports/live-overview.md)
· [Repeat the live review after moving the controls](reports/live-repeat.md)
· [Open the exact prediction behind a miss](reports/checked-case.md)
· [Independent case readers](reports/case-readers.md)
· [Full Lab recipient repeat](reports/full-recipients.md)
· [Full Digits replication and extensions](reports/digits-full.md)
· [Receipt and Git summary checks](reports/summary-scope.md)
· [Confirm a reviewed local build](reports/preview-confirmation.md)
· [Check every observation in one inspection](reports/observation-replay.md)
· [Combine independent benchmark changes](reports/benchmark-evaluator.md)
· [Replay the merged study from a clean snapshot](reports/delivered-experiments.md)
· [Reuse the benchmark name in each evaluator](reports/benchmark-name.md)
· [Inspect two receipts on Overview](reports/linked-receipts.md)
· [Read a second report and challenge its interpretation](reports/selected-report.md)
· [Count and assess each limit once](reports/objective-pass.md)
· [Trace the limiting case of a passing control](reports/limiting-case.md)
· [Check shared training runs and return from Benchmarks](reports/shared-fits.md)
· [Read a file and choose which evidence to check](reports/train-evidence.md)
· [Inspect predictions from a receipt](reports/receipt-predictions.md)
· [Check for prior experiments](reports/experiment-notes.md)
· [Recover the same runs after undo](reports/undo-removal.md)
· [Freeze a variant and repeat Digits](reports/frozen-variant.md)
· [Keep the original replay after extending a model](reports/separate-script.md)
· [Preserve three competing Lab extensions](reports/lab-extension.md)
· [Merge independently named experiments](reports/parallel.md)

For new agents using Tuldok as authors, recipients or readers,
use GPT-6.2 Sol with low reasoning effort and a fresh conversation.
Keep the same model and effort across matched routes. Record the
model with each new cohort. Keep earlier results under the settings
actually used. Supply only the task brief, authorized inputs and
public instructions. Record any coaching separately.

See the [full repeat after trial support](reports/first-validation.md),
[earlier candidate](reports/candidate.md) and [recipient repeat](reports/replay.md). Use the separate
[recipient scoring instructions](recipient-repeat.md) for that repeat.
Read [brief.md](brief.md) before provisioning anyone. Use the registered
scientific commits and compatible local runtimes. Set absolute paths for
APP (trusted Tuldok checkout), TU_PYTHON (its interpreter), CPU (the
scientific interpreter), DATA (local digits archive), REPO (scientific
Git repository) and ROOT (new private workspace).
Use Python 3.12, GNU time, Git, PostgreSQL 16 tools and Bash on Linux.
The digit runtime used NumPy 2.5.4 and scikit-learn 1.9.1. For Lab install
the CPU lock from cached wheels and supply cached Cargo and rustup inputs.
Record installation separately. Never reuse live profiles or stores.

From this directory with these variables exported, create one author.
Use a new short alphanumeric name for every author and recipient.
For Lab change the source repository, revision and CPU together.
Supply a trusted, complete local Git repository and a commit reachable
there. The harness resolves the revision in the source and fetches
only that history into a new private branch. No source remote, tags,
other branches or working edits travel. Check the selected history for
answers, private inputs and credentials before sharing. This transfer
is part of setup. Earlier matched trials timed the local clone from
a separately prepared single-revision export and excluded that export.
Repeat with tuldok in place of standalone on each product revision.

```bash
bash prepare.sh "$ROOT/d1s" "$REPO" 3c37ebb standalone
```

Give a fresh agent the route, task and env.sh path. Have them source
it, mark start and follow the copied brief. After finish inspect the
Git state, review the code, then give a new participant the same
instructions for [recipient.md](recipient.md), with their own env.sh.

```bash
author="$ROOT/d1s/work"
bash prepare.sh "$ROOT/pd1s" "$author" "$(git -C "$author" rev-parse HEAD)" standalone
cp recipient.md "$ROOT/pd1s/"
```

For the [complete handoff repeat](reports/full-recipients.md), copy
`recipient-full.md` to the recipient's `recipient.md` instead. Use this
assignment only when authorized to repeat the committed final method.
Keep the original brief for reproducing the original exercise.

Reserve setup, marks, compute and observations for the harness. Record
host sleep as an interruption and retain the incomplete attempt.
Capture setup seconds, marks, compute, observations, Git revisions, source
and infrastructure lines and local storage. Use git diff --numstat from
the protocol and du -sb excluding Git and the private database (report
database separately). Read explanation before accepting reproduction.
Check per-case predictions, controls, provenance and tests. Record the
review decisions for one task and route in a JSON object keyed by author
directory name, one entry per attempt. Example entry inside that object

```json
"d1s": {"baseline":true,"second":true,"author":true,"recipient":true,
        "peer":"pd1s","author_waits":[],"recipient_waits":[]}
```

Use false for rejected stages and null for absent peer. Wait intervals
are pairs of seconds relative to that participant's start. Document each
deduction. Do not infer unattended time from command duration. Review
missing marks and failed commands manually. Run these checks

```bash
python3 -m unittest test_measure test_prepare
python3 measure.py "$ROOT/reviews.json" "$ROOT"
```

For an account of work on failed or late handoffs, add `--observed`
to the paired command. This adds `observed.active` and five
`observed.phases` to each trial with ordered marks. Missing or
out-of-order stages leave `observed` null. The observations use
the same clipped waits as successful pairs. The original `score`,
completed-only `phases` and summary retain every failure charge.
Keep the original reviews, including failed author and recipient
decisions. Only the charged score determines the gate.

The [prior Lab cohort](reports/checked-repeat.md#attempt-records)
gave observed seconds of 283.58, 317.18 and 326.57. Charged seconds
were 283.58, 1131.00 and 721.99. The default command reproduced its
saved JSON byte for byte. All eleven harness tests passed.

For recipient timing only, a second diagnosis or recovery moves both
kinds of event to a chronological `diagnostics` list of [name, seconds].
Keep the raw marks untouched. Only start, explain, replay and finish
define the recipient intervals. Duplicate scored marks, repeated author
marks and backwards clocks still fail. See the
[checks](plan.md#keep-repeated-recipient-diagnostics-outside-the-scored-boundaries).

The score uses elapsed time less documented waiting. It cannot measure
unreported overlap, actual inference time or token use. The output includes
raw commands and minimum, median, maximum seconds. Keep raw trial files
private. Stop each private server from a separate shell after use.

```bash
source "$ROOT/d1t/env.sh"
"$TU_PYTHON" "$APP/scripts/local_postgres.py" stop --directory "$D/pg"
```

## Offline toolchain check

The Lab harness now requires the cached Linux x86-64 Rust 1.92.0
toolchain. A private cargo launcher selects the installed binaries
directly and sets offline mode, two jobs and the cache location. The
setup probe resolves locked metadata with a minimal child environment.
The public build runner filters the parent environment. For Lab builds
also pass these options so cache selection is explicit.

```bash
tu build projects/surrogate-lab benchmarks/equal-duration \
  --env CARGO_HOME="$CARGO_HOME" --env RUSTUP_HOME="$RUSTUP_HOME" \
  --env CARGO_NET_OFFLINE=true --env CARGO_BUILD_JOBS=2
```

Use a trusted code checkout and review every command. The launcher
covers the recorder build. It does not sandbox arbitrary project code.

The current wrapper additionally records one entry timestamp and a
known operation name or other in the local calls file. It discards
arguments and unrecognized names. Use these observations to locate
delays before the first command. The registered marks and timed
commands remain the scoring inputs. Each wrapper call incurs a clock
read and one file append.

The [handoff comparison](plan.md#handoff-comparison) uses the same
marks. For complete pairs the scorer also reports elapsed and active
seconds for baseline to recovery, recovery to author finish, recipient
start to explanation, explanation to replay and replay to finish.
These diagnostics omit incomplete phases. The primary score always
retains failed attempts and charges the original caps. The handoff
interval includes scientific checks, tests and writing.
