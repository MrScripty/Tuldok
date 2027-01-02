# G53 · Why did a decoder update take longer?

## Protocol before decomposing the timings

Elapsed forecasts on identical workloads have missed in both
directions. Check whether a calling thread waiting for CPU time
can account for most of a large change. A busy host alone cannot
establish this. Neither historical restart log has per-step scheduler
readings. Do not assign either of those misses a cause.

Use all 32 completed 50,563,072-parameter CPU fits in the local
paired-clocks-2027-01-01 archive. Keep the four code inventories
separate. Within each compare the two repeats of each engine and
activation mode. Require identical training inputs and scientific
fingerprints within each pair. Use the existing profile_decoder
window, from after warmup through the last update. A difference
of at least 15% of the faster window is large. Report all 16 pairs,
including missing counters. Orient from faster to slower. Attribute
a majority to recorded runnable wait only when the increase exceeds
half the elapsed difference. Also report the change in scheduled
runtime and the residual. Do not sum process CPU or system pressure
with these terms. These runs overlapped and used verification mode.
No engine ranking or independent replication claim.

## Controlled test

Can an ordinary trainer distinguish extra CPU work, deliberate sleep
and CPU competition with numeric readings in its existing training
log? Use a private project based on the quick byte decoder on CPU
with one math thread, BF16, seed 17, batch 2 and context 128. Use
four rotations of four 12-update blocks in the order ordinary,
extra CPU, sleep and competition. Add 25 ms of calling-thread
work or sleep per update. For competition run one bounded peer
on the same logical CPU during the block. Limit the process group
to one logical CPU and 4 GiB without swap, lower its priority and
hide CUDA. Keep checkpoints outside the measured update.

Discard the first two updates of every block for timing only.
Compare medians at identical block positions across rotations.
Require identical complete training traces, decoded weights and
checkpoint bytes across rotations. Require at least three of four
positions to distinguish each intervention from ordinary training.

* Extra CPU must add at least 18 ms of thread time.
* Sleep must add at least 18 ms of elapsed time outside thread CPU
  and measured runnable wait, with less than 10 ms of extra thread CPU.
* Competition must add at least 8 ms of runnable wait.

Read the metrics through Tuldok's existing training reader. Verify
missing and invalid counter handling, including a measured zero.
Measure the cost of reading clocks separately against 1% of an
ordinary update. Keep the probe optional. No automatic changes to
the forecast, workload, default logging or checkpoint key.

## Results on 1 January 2027

**Waiting for a CPU accounted for most of the delay in five of 13
large differences.** In the other eight, scheduled runtime increased
more than recorded wait. The runtime increase alone cannot distinguish
more instructions from slower execution of the same instructions.
All 16 comparisons had counters. Clocks were sampled separately, so
small negative residuals are possible.

For example, the direct recomputation pair from G50 with byte
validation took 209.392 and 293.831 s. Runnable wait increased
80.901 s and scheduled runtime increased 3.585 s. On the same
source inventory with ordinary activations, the slower direct run
took 25.346 s longer despite waiting 2.386 s less. Scheduled runtime
rose 27.766 s. A CPU pressure warning cannot answer which happened.

### What the controlled changes looked like

[Protocol ba9ab0d1](https://github.com/MrScripty/Tuldok/commit/ba9ab0d1)
preceded the decomposition. The trainer used [host_timing](../../contracts/project-folder.md#distinguish-cpu-work-from-time-waiting-to-run)
from 059a3a37. Each entry is the difference in median milliseconds
per update against the ordinary block in the same position.

| Position | Extra CPU, thread | Sleep, residual | Sleep, thread | Competition, runnable wait |
| ---: | ---: | ---: | ---: | ---: |
| 1 | 25.36 | 25.14 | +0.40 | 36.05 |
| 2 | 24.00 | 25.13 | −2.71 | 32.99 |
| 3 | 27.16 | 25.09 | +1.89 | 35.97 |
| 4 | 25.40 | 25.11 | −0.43 | 33.00 |

All three interventions cleared their thresholds in all four positions.
In position one, extra work and sleep both produced roughly 59 ms
updates. Only the extra work raised thread time by 25 ms. We know
what filled the residual because we inserted the sleep. An unexplained
residual on a real fit does not identify a cause.

The service returned all 192 updates across four runs with the exact
scalar values in the logs. Relative to an empty context, the median
added time per measurement was 26.03 microseconds across ten pairs
of 2,000 contexts in alternating order. That is 0.077% of the
median ordinary block rate expressed as time per update. This cost
excludes writing and reading the log. There was no uninstrumented
training control or test of GPU synchronization.

All four traces, tensor contents, decoded metadata and 4,479,965-byte
step 24 checkpoints matched. A later commit selected the four fits
for validation. All four evaluations reused the training runs, gave
identical scores on 32 cases and wrote identical samples and per-byte
predictions. The next plan required zero builds. These are the same
seed and data throughout. Keep this result separate from a test of
independent model quality or future prediction accuracy.

## Repeat

Run `python -S docs/plans/single-computer-ai-research/g53_check.py`
to recalculate the results from [saved measurements](g53-observations.json).
Historical rows contain the two windows in trial order as elapsed,
scheduled runtime and runnable wait in seconds. The four fresh series
contain elapsed, thread CPU and runnable wait in nanoseconds in step
order. Probe costs contain the empty and measured time per context in
nanoseconds. The historical archive keys overhead, current, pace and
joint denote d9581304, 01782d44, 20e99204 and 2093d283 respectively.

For a fresh controlled study use Linux with the CPU environment in
[G51](g51-decoder-length.md), a new disposable database and product
home, and a new destination outside Git. Use revision 49ea6936
for the original generated sources. Set DEST to the new path.
Only run the setup on this fresh example. It edits its trainer
and recipes in place. Review the [bounded peer](g53_load.py) first.
It exits when the block ends or fails after ten seconds.

```sh
export CUDA_VISIBLE_DEVICES='' PYTHONDONTWRITEBYTECODE=1 PYTHONPATH="$PWD"
plan=docs/plans/single-computer-ai-research
python examples/byte-decoder/prepare.py "$DEST" --profile quick
git -C "$DEST" init -b baseline
git -C "$DEST" add code project design.json
git -C "$DEST" commit -m "Prepare the quick decoder"
git -C "$DEST" switch -c study/host-timing
python "$plan/g53_setup.py" "$DEST"
git -C "$DEST" add code project
git -C "$DEST" commit -m "Rotate four timing conditions"
python -m tuldok_project connect "$DEST/project" python "$(command -v python)"
for recipe in decoder decoder-1 decoder-2 decoder-3
do
  systemd-run --user --scope -p MemoryMax=4G -p MemorySwapMax=0 \
    nice -n 10 taskset -c 12 python -m tuldok_project build "$DEST/project" "recipes/$recipe" --yes
done
```

For the additional validation check, add four subjects named
`rotation-0` through `rotation-3` to `project/benchmarks/validation.json`
in the recipe order above with argument `{recipe}/model.safetensors`.
Commit only that file and build `benchmarks/validation` after checking
the four fits are current. The local Map entry **What slowed the
decoder?** records this revision and its parents. The private
`host-timing-2027-01-01` archive keeps the exact inputs, Git bundle,
nine products, observation client and service responses.
