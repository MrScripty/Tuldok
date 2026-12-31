# B68 · Recover the plume trainer when the newest save is damaged

## Protocol before measuring

Start at 3abd0cd5 with the trusted B33 CPU plume-world trainer,
data and uninterrupted control. Use this checkout's checkpoint library.
The task begins with a stopped run and two recorded publications.
Which state still matches its receipt, how much work was lost,
and how long until a new update?

Use the same seed, one CPU (4), one math thread, a 4 GiB scope without
swap and offline CPU PyTorch, Accelerate and Tuldok. Save after 600
and again at the simulated stop at 602. Preserve both receipts outside
the payloads. Flip one byte in the largest payload of the latest save
in a disposable copy. Do not truncate it. Never load the damaged state.

Start the wall clock before launching a fresh Python reviewer.
Require discovery and full verification of both saves against the
run's recorded identities. Use Tuldok's recent checkpoint review
and the B33 controls' manifest validation. The benchmark approves
only the exact expected decision (602 damaged, 600 intact) and passes
the selected identity to a separate fresh trainer. Require that
trainer to verify the selected bytes again. Include reviewer exit,
approval and trainer launch. Measure through repeated updates 601
and 602 and the first new update 603. Continue to 1200 off the clock.
Require exact control agreement on all updates and final state.
Test refusal of missing or ambiguous evidence, no usable save and
post-review damage. Abort on any disagreement.

Run one warmup per engine then all six permutations, serially.
Report elapsed medians, paired differences and the ratio to the
faster control. Require at least 10% less median time through 603
for a win. Include the range and separate the cost of selection.
Reuse the stopped outputs with fresh copies per trial. Exclude fixture
creation, operator thinking time, staging to another store, project
lookup and GPU work. This measures a scripted recovery with local
access to a known run. It cannot establish usability or recovery
from a real machine failure.

## Findings on 30 December 2026

**No 10% advantage.** Tuldok took 0.2% longer by median than
Accelerate, the faster control. The median within-round difference
favored Tuldok by 48 ms against Accelerate and 53 ms against PyTorch.
Those differences and the ratio of medians answer different questions.
All three methods varied substantially. Keep the slow final rounds
in the [individual measurements](b68-times.jsonl).

| CPU route | Review and approval (ms) | Launch and setup (ms) | Restore (ms) | Through 603 (s) | Range (s) |
| --- | ---: | ---: | ---: | ---: | ---: |
| PyTorch | 80.5 | 1978 | 3.8 | 2.111 | 1.646–3.171 |
| Accelerate | 71.6 | 1844 | 5.8 | 1.956 | 1.780–3.213 |
| Tuldok | 106.9 | 1805 | 4.1 | 1.960 | 1.677–3.169 |

Phase medians need not add to the total. Total includes repeating
two updates and performing a third. Tuldok spent over 90% of its
median total on trainer launch and setup. Even eliminating checkpoint
review and restore would leave limited room on this workload.
The next comparison should measure work preserved before interruption
with matched stopping rules, or time to diagnose a specific bad forecast
from a project and an observed symptom.

At 3a8377c5 on an Intel Core Ultra 9 275HX, all 21 launches including
warmups rejected 602 and matched the uninterrupted trajectory from
601 through 1200. An independent check of the retained JSON and file
hashes verified all 12,600 updates and 21 final states, including
model, optimizer, schedule and both RNG states. All engines rejected
a changed step 600 after approval. The approval check refused a
missing or repeated decision, two bad saves and a wrong selection.
Approval here is an exact test oracle. No product fallback is enabled.

Each control used the [B33 manifest checks](b33-restart-progress.md)
and an engine-specific checkpoint. Damage affected state.pt, optimizer.bin
and state respectively. Tuldok used verify_recent and the trainer
called open_checkpoint. The comparison assumes trustworthy publication
records and static files except for injected damage. It excludes the
time to write custom code for the controls and uses one training seed.
The private plume-damaged-2026-12-30 archive keeps both pristine saves,
the original control, raw traces and a separate audit.

## Repeat from Git

Run at the repository root. Use Python 3.12.3 with torch 2.14.0+cpu,
Accelerate 1.16.0, NumPy 2.3.5 and SafeTensors 0.8.0. Set DEST to a new
absolute directory on local private storage outside the checkout.
Only run trusted code and local saves. Accelerate state can include
pickled objects. The original run reused the B33 trainer and control.
Generating them again from Git matched every byte of train.npz, the
full trace digest and final state.

```sh
set -eu
umask 077
export PYTHONPATH="$PWD:$PWD/tests" CUDA_VISIBLE_DEVICES='' HF_HUB_OFFLINE=1
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
export PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0
plan=docs/plans/single-computer-ai-research
mkdir "$DEST"
SOURCE="$DEST/plume-world"
plume_cpu() {
  systemd-run --user --scope -p MemoryMax=4G -p MemorySwapMax=0 taskset -c 4 python "$@"
}
mkdir -p "$SOURCE/template/code"
for script in train transport simulate; do
  git show "4e2edbbb:examples/plume-world/code/$script.py" > "$SOURCE/template/code/$script.py"
done
plume_cpu "$SOURCE/template/code/simulate.py" "$SOURCE/data"
plume_cpu - "$SOURCE" "$plan" <<'PY'
from pathlib import Path
import sys
from scripts.benchmark_restarts import base, execute
root = Path(sys.argv[1]).resolve()
study = base.read(Path(sys.argv[2]) / 'b33-restarts.json')['plume-world']
base.write(root / 'spec.json', dict(settings=study['settings'], data='train.npz'))
control = execute(root, root, 'pytorch', 'control')
base.require(base.digest(control['trace']) == study['trace'] and control['state'] == study['control'],
             'Different control.')
PY
plume_cpu "$plan/b68_trials.py" prepare "$SOURCE" "$DEST/saves"
plume_cpu "$plan/b68_trials.py" refusals "$SOURCE" "$DEST/saves"
plume_cpu "$plan/b68_trials.py" measure "$SOURCE" "$DEST/saves" "$DEST/replay"
python -m scripts.plume_damage_times "$DEST/replay/times.jsonl"
```

The report needs only standard Python. Run the tests in the application
environment with psycopg from requirements.txt. All 60 passed there
without training packages and in the CPU training environment.

```sh
python -m scripts.plume_damage_times
PYTHONPATH="$PWD:$PWD/tests" python -m unittest test_tuldok_restarts \
  test_plume_damage_times test_checkpoint_audit test_tuldok_checkpoints \
  test_decoder_staged_recovery test_decoder_restore_overlap
```
