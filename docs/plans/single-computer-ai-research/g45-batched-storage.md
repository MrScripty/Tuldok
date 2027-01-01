# G45 · Can batched storage inspection meet the continuous logging budget?

## Protocol before implementation

G40 exceeded the 2 ms continuous monitoring target on the full GPU
decoder and its reduced CPU rehearsal. Four phase snapshots dominated
logging time. Test whether crossing the Python tensor interface once
per batch rather than once per property can meet the target. The
question is whether to pursue an optional accelerator. No change to
the installed package, dependencies, reader selection or study formats.

Use the G40 packed data and reduced CPU decoder with the current
training scripts at 9b3439de. Use the mapping fix from aca46d93 in
both readers. Check both source archives before and after. Keep the
public Python walk, phase count, optimizer groups and per-sample
validation. In an isolated process replace only the census used by
a separate copy of the logger during the comparison. Preserve storage
priority, overlapping aliases, zero-size storage and fresh identities at
every sample. Retain no tensors or addresses after a successful read.

### Local experiment boundary

Build one temporary C++ extension from the tracked source using the
same CPython 3.12.3 and PyTorch 2.14.0+cpu installation as the
consumer on x86-64 Linux. Use GCC 13 and the installed PyTorch headers,
runtime and libstdc++ ABI. Check interpreter and torch identity, require
a new private build directory and an exact SHA-256 for the explicit
artifact before import. Do not distribute or reuse the binary. PyTorch's
installed license and notices stay with that environment. There is no
stable ABI or other version claim. No project can request a build.
Only trusted experiment code may load the locally built fixture.

Use CPython calls under the GIL, without callbacks or global references
to inputs. Borrow only exact Tensor or Parameter objects checked by the
installed torch Python binding. Return byte counts only. Reject invalid
shapes, over-limit requests, unsupported layouts, devices or subclasses.
Surface build and loader failures. Do not guess the storage of an
unsupported tensor or silently switch implementations. The existing
general logger stays available without any build.

### Checks

Compare alias priority against independent byte ownership, storage
replacement, empty storage, tied views, AdamW, the mapping regression
and malformed arguments. Check lifetimes and refusal after errors.
For an identical decoder after one update, use three fresh processes
each with ten warmup and 100 measured pairs, alternating order. Require
identical four-phase reports and at least 25% lower median elapsed and
thread CPU times in each process. Report build cost separately.

Run paired training in original, batch, batch, original order at
continuous cadence and repeat at every fifth update. Use six warmups
and 50 timed pairs per process. Require exact traces, state, gradients,
optimizer, schedule, RNG and G40 phase reports. Apply the original limits
of 2 ms median paired cost and a 1.15 ratio of medians for continuous
sampling, 5% total for periodic sampling. Report each session and the
logging thread time separately. Use one logical CPU (6), one math
thread, at most 5 GiB RAM without swap and CUDA hidden. Compile under
the same limits. This CPU trial cannot qualify the desktop GPU.

## Decision on 1 January 2027

**Keep the installed logger in Python.** Batching cleared the fixed
reader target in three processes, but only one of two continuous
training sessions met both limits. The second missed the 2 ms target
in both execution orders. A private binding tied to this particular
torch and interpreter build would be expensive to maintain. We have
no GPU result for the experimental reader.

Protocol baca2d9a preceded the [native reader](g45_storage.cpp),
[build](g45_build.py), [boundary checks](g45_verify.py) and
[timing harness](g45_probe.py) at becd0d4e. The one local build took
29.93 seconds and peaked at 980,892 KiB resident memory, including
the Python launcher in the measured process tree. No build time
enters the timing tables. The private binding borrows a tensor only
during the call. The Python adapter holds the tensors through the
end of each phase, which can extend the lifetime of transient inputs.

### Identical states

The two readers observed the same 1,803,648-parameter decoder after
one update. All 330 paired reports agreed, including the warmups.
The table shows median milliseconds for four samples and a summary.
The last column counts pairs where the batch finished sooner.

| Process | Python elapsed | Batch elapsed | Python thread | Batch thread | Elapsed reduction | Faster |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 6.137 | 2.461 | 6.128 | 2.459 | 59.91% | 97/100 |
| 2 | 5.679 | 2.362 | 5.680 | 2.362 | 58.41% | 100/100 |
| 3 | 3.323 | 1.404 | 3.323 | 1.404 | 57.75% | 100/100 |

Every measured pair used less calling thread CPU time with the batch.
The native code combines storage access, sorting and interval union.
These comparisons cannot separate the three contributions.

### Training sessions in execution order

Each session compares a monitored fit against its own bare fit.
Paired ms uses the median over the updates that actually took samples.
Thread ms covers the four monitored phase calls and summary. The
continuous gate uses paired overhead and ratio of medians. The
every-fifth gate uses extra total elapsed time.

| Reader | Cadence | Extra total | Ratio | Paired ms | Thread ms | Within limits |
| --- | --- | ---: | ---: | ---: | ---: | --- |
| Python A | Every | 8.292% | 1.0748 | 4.901 | 5.407 | No |
| Batch A | Every | 5.331% | 1.0713 | 1.443 | 1.633 | Yes |
| Batch B | Every | 5.696% | 1.0576 | 3.162 | 3.092 | No |
| Python B | Every | 21.151% | 1.1196 | 6.270 | 6.364 | No |
| Python A | Fifth | 33.870% | 1.0072 | 7.458 | 6.627 | No |
| Batch A | Fifth | 0.303% | 1.0003 | 2.498 | 3.215 | Yes |
| Batch B | Fifth | −9.297% | 0.9969 | 2.895 | 3.266 | Yes |
| Python B | Fifth | 5.999% | 1.0264 | 9.212 | 6.798 | No |

The periodic totals were particularly noisy. In Python A, 867 of
986 extra milliseconds fell on the 40 updates where neither fit
sampled. In Batch B, those updates accounted for 244 of the apparent
323 ms saving. The workstation was shared. These totals tell us
little about the cost of the reader itself. Keep the
[G40 recommendation](g40-qualified-meter.md) to measure periodic
snapshots in the intended training environment. The next useful
control is a bare-versus-bare pair under the same conditions.

All 448 update pairs including warmups matched on trace rows and RNG.
Each final state matched on model parameters, gradients, AdamW and
schedule. All eight published reports matched the prior G44 report
byte for byte and the G40 CPU memory reports by value. The independent
checks passed for all 100 randomized seven-group storage unions and
100 mappings with short-lived wrappers. The tests also checked a
tied view, empty storage, replacement, successful and failed call
lifetimes, invalid digests, argument bounds and unsupported inputs.

### Replay

Run `python -S docs/plans/single-computer-ai-research/g45_check.py`
from the checkout with Python 3.12. The [checker](g45_check.py)
recomputes the flags and compares the [recorded samples](g45-measurements.json)
with G40. Training equality and native checks require a fresh run.

For a new local experiment use a private directory, the pinned CPU
environment above, NumPy and SafeTensors. Copy the two G40 rehearsal
inputs there. The SHA-256 of `train.bin` is
`2ffff77c45b6d0de954128b4869d6251052895e0a3638a1e0983b1165eb161e6`.
Use the [packed study data](../../../examples/byte-decoder/README.md#check-gpu-memory-before-a-study)
and set the recipe's run settings to width 96, layers 16, heads 3,
context 32, window 0, batch 2, BF16, one thread, seed 17, CPU,
4,094 steps, lr 0.0004, dropout 0.1 and save interval 512.
The probe replaces the step count for timing.

Use [the corrected walk](https://github.com/MrScripty/Tuldok/commit/aca46d93e5279a9e8f9d90a0d420a8bc0fd5f9fd)
and its oracle for both readers. The following Bash commands assume
the two inputs are in a fresh `$work` directory, an absolute path.
Use a trusted checkout and run from its root.

```bash
set -eu
umask 077
plan=docs/plans/single-computer-ai-research
home="$PWD/$plan"
export PYTHONPATH="$work/fixed:$PWD" CUDA_VISIBLE_DEVICES='' PYTHONHASHSEED=0
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
mkdir "$work/fixed"
git archive aca46d93 tuldok_log | tar -x -C "$work/fixed"
git show "aca46d93:$plan/g44_oracle.py" > "$work/fixed/g44_oracle.py"
cp examples/byte-decoder/code/{train,model,corpus}.py examples/byte-decoder/{pilot,probe_cost}.py "$work"
cd "$work"
bounded() {
  systemd-run --user --scope --quiet -p MemoryMax=5G -p MemorySwapMax=0 nice -n 10 taskset -c 6 "$@"
}
digest=$(bounded python "$home/g45_build.py" "$work/build")
probe() {
  bounded python "$home/g45_probe.py" "$1" "$work/build" "$digest" "${2:-}"
}
probe verify
for i in 1 2 3
do
  probe fixed > "reader$i.json"
done
for entry in original1a batch1a batch1b original1b original5a batch5a batch5b original5b
do
  export TULDOK_MEMORY_REPORT="$work/$entry-report.json"
  probe "${entry%??}" "${entry: -2:1}" > "$entry.json"
done
```

To score fresh runs, copy the checker, `g40_check.py` and
`g40-sessions.json` into a new directory. Run that copy of the
checker with the absolute work directory as its sole argument.
The original private evidence, including host load, input hashes,
build log and raw reports, is in `batched-storage-2027-01-01`
under Tuldok Research. Both source archives passed their checksum
inventories before and after the experiment.
