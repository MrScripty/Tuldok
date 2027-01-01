# R56 · How much does checking for leftover processes cost?

## Protocol before implementation

A CPU profile of 15 warm validation-to-checkpoint checks on a
restored plume project spent 212 of 306 ms checking for leftover
processes. The profile included a proposed confirmation check.
Isolate the process scan on merged main d7ec7b7c. Preserve exact
run membership, ownership, exit handling, sorted results and run ID
validation. Never cache a process list or alter cancellation, reaping
or signaling. Exercise nonmembers, disappearing processes, zombies,
identity changes and actual child processes.

Use [R44](r44-score-checkpoints.md) with the three recovered R21
projects and original answers. Compare the previous and updated
readers and direct Python, one warmup each and two passes through
all six orders. Include opening, lookup and hashing. Use one logical
CPU, warm filesystem caches, 4 GiB and no swap. Require all answers
to agree and a 10% median reduction for both smaller projects,
without a 10% slowdown on the decoder. Report the same 10% target
against the direct reader separately. Check live process membership
with a fresh process before and after this measurement.

## Measurements on 1 January 2027

Only processes carrying the exact run ID now need a status read
during a read-only lookup. Check the run ID again after reading
status. Ignore the caller, zombies and processes that disappeared
or stopped carrying the label. The custodian keeps its existing
process group, reaping and termination logic.

[Median times](r56-times.jsonl) in milliseconds on an Intel Core
Ultra 9 275HX with CPU 4, PostgreSQL 16 and Python 3.12.

| Project | Original | Updated | Time saved | Direct Python |
| --- | ---: | ---: | ---: | ---: |
| Byte decoder | 250.61 | 244.70 | 2.36% | 238.13 |
| Character flow | 20.50 | 16.40 | 19.97% | 11.75 |
| Plume | 12.65 | 8.47 | 33.06% | 4.30 |

All 117 answers including warmups matched R44. Both smaller projects
passed the internal target. Direct Python still won every comparison.
It knows the study layout and skips the live process check. The
original timing includes installing and removing the previous
lookup function inside each call. The cost depends on process count,
other applications and the size of the selected checkpoint.

## Verification

Follow the [R44 setup](r44-score-checkpoints.md) with the same
three recovered studies. Run the [comparison](r56_timing.py) from
the repository with the application environment active.

```sh
python -m unittest test_tuldok_project_launcher.StrayTests
systemd-run --user --scope --quiet -p MemoryMax=4G -p MemorySwapMax=0 \
  taskset -c 4 python docs/plans/single-computer-ai-research/r56_timing.py "$ROOT"
python -m unittest test_tuldok_project_launcher.StrayTests
```

All four process checks passed before and after timing. The broader
launcher, recovery, backup, checkpoint audit and selected restoration
checks passed 103 tests. Ruff passed on the four changed Python files.

A separate [integration run](r56-joint.jsonl) applied the launcher
change alongside [the trainer confirmation fix](https://github.com/MrScripty/Tuldok/pull/700)
at f33b05f2. All 21 focused tests and all 117 timed answers passed.
The 12 missing, wrong, linked or replaced confirmation checks returned
the same incomplete reports as the fix alone. All run listings
remained unchanged. The lookup saved 21.66% on images and 31.91% on
plumes. Decoder time increased by 2.86%. Direct Python stayed ahead.
Use the paired comparisons within each session. Large shifts between
sessions make a comparison of the two decoder medians misleading.
Logs are retained privately under restore-attestation-2027-01-01.
