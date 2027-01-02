# F31 · How much steering work pays for choosing a rule?

## Decision before measuring latency

Use the two independently trained copies of Steering demand, project
8b4bf786. Reuse all 24 controllers and the published choice, including
the tie at 24 requests. We already know trip costs. This is a timing
follow-up on validation data. The two copies are checks of repeatability
and timing order, with the same seeds and trips.

Measure one calibration over the cohort and subsequent blocks of
2,048 starts per controller. A block has four panels, each processed
in batches of 512. Charge calibration for the short policy on the
original starts at 1.5× speed on panels 720801–4, counting replacements
and choosing the top eight with lower seed first. Exclude mirrored
checks. Repeat six times after one warmup. Include the cost of choosing
the rule from the stored assignment on every outcome batch.

Replay panels 720901–4 on CPU. Use both fixed close priorities,
the assigned policy with close and arrival priority, short and deep.
Time a complete ten-command simulation, including neural calls, ranking,
state updates and final cost reductions. Warm each route once per panel.
Use six orders balancing position and preceding method within each
panel. Reverse the orders, controller sequence and panels for the
second copy. Report wall and thread time separately. Use one CPU
thread on core 6, a 4 GiB cap, no swap, no CUDA and a ten-minute
limit per copy. Exclude file reads, model setup, verification and
training. Keep interruptions from the shared host in the observations.

Use the sum over controller and panel of median time across the six
orders for a typical block. Add one median whole-cohort calibration
to the assigned routes only. Compare one, ten and one hundred blocks.
A fixed baseline can be replaced on this workload if assignment lowers
mean cost and takes at most 5% longer on wall and thread clocks on
both copies at that horizon. Also report the first integer block count
meeting the time bound, or no finite count when the steady rate
prevents it. Compare short and deep separately for the tradeoff with
different neural work. Do not infer real-world deployment latency,
statistical significance, or performance at a different batch size.

Require both pinned exports per copy to verify before and after reading.
Check the original producers, weights, calibration counts, actions,
offers, gaps, first skipped command, selections, costs and call shapes.
Check reflections outside timing. Require identical decision evidence
and distinct fit and evaluation IDs across copies. Do not schedule
training or evaluations. Preserve the raw observations, project parent,
Map links, replay instructions and refused mismatches.

## Additional calculation after seeing the costs and times

Short and deep span a larger cost range than the improvement from
routing. For a simpler comparison, use deep on two of four panels
and short on the other two. Try every pair, keeping the same panel
choice for every controller. Count network calls and rows. Use the
recorded costs and median times of complete batches, charge no
calibration to either side, and give the assigned policy its original
choice for free. Report whether all six mixtures cost less and use
less wall and thread time in both passes. Check sensitivity to omitting
each controller. This is a retrospective calculation on recorded
batches. It excludes dispatch overhead and cannot establish how
running a mixed policy would affect timing. Do not choose a best pair.

## Direct check after reconstructing the six schedules

All six used less time in the reconstruction. Now time complete
four-batch loops, allowing the policy to change depth between batches.
Run both alternating orders (deep or short first) and assigned on
the original validation panels in order. Retain one warmup per
method. Time all six permutations per controller. Reverse controller
and permutation order on the second copy. Include the choice on each
batch, exclude calibration, and check costs and decisions against
the original traces. Use the same caps, clocks and median aggregation
as above. Require lower cost and at least 5% faster elapsed and thread
time for both alternating schedules in both copies to recommend a
fresh validation study. Report individual contrasts and retain
misses. These starts and costs are already known.

## Results on 1 January 2027

[The study](../../../examples/model-families/routing/README.md)
reports costs and times. Against near the projected elapsed overhead
was 73.2–76.0%, 7.3–7.4% and 0.6–0.7% at one, ten and one hundred
blocks. Against reverse it was 73.6–76.3%, 7.6% and 0.7–1.0%.
Assignment met the replacement rule against both only at the last
of those three horizons. See the [two clocks and cutoffs](f31-results.json).
We did not establish a time saving against either fixed policy.

[All six mixtures](f31-mixture.json) reduced cost, calls and
reconstructed time, even after omitting each controller. The
[direct check](f31-alternating.json) missed the advancement rule.
In 42 of 432 timed blocks on the first copy, elapsed time exceeded
twice the thread time. This occurred twice on the second copy.
Counting time on the thread alone would have changed the decision.
An investigation of intermittent delays should retain the timing
order, controller, workload and both clocks together.

### Audit and replay

Tuldok 99422ccf recovered the trusted Steering demand backup in
private PostgreSQL 16. The study branch at 3322fbb0 has 8b4bf786
as its only parent. Both plans for demand and transfer had 26
built entries and zero builds. Both backup copies verified 1,160
products. The native Map showed the follow-up and its parent at
390 and 1440 pixels, with all 48 evaluation links on the parent.
The child has no additional training or evaluation runs.

All 144 original producers were distinct across the two projects.
A separate calculation verified the weights against the original
digests, batch costs against individual traces, thresholds by
integer search, all six mixtures and omissions, and the alternating
costs and timings. The archives preserve both copies of the raw
measurements. Rerunning a clock need not give identical times.

For offline reanalysis use the retained Steering routing study.
Set R to its folder, D to the adjacent Steering demand folder
and PROJECT to a clean checkout of the trusted routing bundle.
The raw JSON files and readers are also in evidence/routing in
that checkout. Keep the four pinned exports and both frozen
decisions in D. Use CPU PyTorch 2.14.0, Python 3.12, NumPy 2.3.5,
SafeTensors 0.8.0 and this Tuldok checkout. Use assertions.

```sh
export CUDA_VISIBLE_DEVICES='' PYTHONDONTWRITEBYTECODE=1
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
export PYTHONPATH="$PWD:$PROJECT/code:$D/analysis"
A="$PROJECT/evidence/routing"
python "$A/routing_clock.py" "$A/study.json" "$A/replay.json"
python "$A/mixture.py" "$A/study.json" "$A/replay.json"
python "$A/alternate.py" --read "$A/alt-study.json" "$A/alt-replay.json"
python -m unittest discover -s tests -p 'test_steering*.py'
```

To repeat the timing on the original Linux workstation, use a fresh
output folder. Calibration timing includes the count and ranking,
using the original 512 starts per panel. File and reflection checks
run separately. All neural inputs are on the CPU.

```sh
dest=$(mktemp -d)
for method in measure alternate; do
  for copy in study replay; do
    timeout 600 systemd-run --user --scope --quiet -p MemoryMax=4G \
      -p MemorySwapMax=0 nice -n 10 taskset -c 6 \
      python "$A/$method.py" "$D" "$copy" >"$dest/$method-$copy.json" || exit 1
  done
done
python "$A/routing_clock.py" "$dest/measure-study.json" "$dest/measure-replay.json"
python "$A/mixture.py" "$dest/measure-study.json" "$dest/measure-replay.json"
python "$A/alternate.py" --read "$dest/alternate-study.json" "$dest/alternate-replay.json"
```
