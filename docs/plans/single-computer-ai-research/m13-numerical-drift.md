# M13 · How much did changing checkpoint cadence move each layer?

## Before implementation

On the three restored G30 CPU projects, compare the changed run
against the pilot. Report each tensor's parameter count, norms,
L2 distance, relative change, cosine, maximum absolute change and
nonfinite count. Include both character flow outputs. Compare raw
against EMA within the changed fit as a positive control. Verify every
source tensor against G30 before and after timing. These same-seed
fits test numerical reproducibility. Do not infer generalization or
byte identity from zero distance.

At c663e70b the NumPy scanner computes the difference and four
reductions even on identical weights. Try sharing work on equal
pieces. Continue reading and checking both files, computing in
float64, detecting nonfinite values on both sides and handling
different storage types. Require the full Tuldok reports to match
exactly. Exercise mixed dtypes, changed final values, nonfinite and
overflow cases, sharding and selection. Repeat on a billion BF16
values per side under the previous scan memory bound.

Use one client CPU, hidden CUDA and one math thread. Bound the
client to 4 GiB without swap. Measure warm Python calls on Linux
with PostgreSQL 16. Give Tuldok the project, two run IDs and paths.
Include project lookup. Give the direct controls the resolved files.
Use SafeTensors with PyTorch and NumPy and a NumPy control that
tests equality before doing redundant reductions. Require matching
names, counts and undefined fields and agreement within 1e-10
relative or 1e-12 absolute on finite quantities. Measure full
reports excluding transport, preparation and interpreter startup.
Include opening and reading both files each time. After warmup,
alternate five methods in balanced cyclic orders and their reverses
twice, 20 observations per method and task. Compare medians. Seek
at least 10% lower decoder time than before, separately 10% lower
than the fastest direct control per project. Flag a median slowdown
over 10% on any comparison. Timings are repeated calls on one host.
Human diagnosis time and release acceptance remain open.

### Stronger direct controls after the first series

On the decoder the 140 ms Tuldok median beat the 316 ms NumPy
shortcut. The first series used SafeTensors' NumPy loader. As in
M12, retest with NumPy viewing PyTorch's mapped storage. Keep the
same comparisons and checks. Include two additional ways to compute
the sum of squares of an equal FP32 tensor in float64, with einsum
and with square and sum over blocks. Use floating-point equality
for einsum and byte equality on the known FP32 layouts for blocks.
Give the controls both resolved files. Include the earlier direct
shortcut as a bridge. After warmup use every order of four methods,
24 observations per method, on the same CPU and client settings.
Require 10% less time than the fastest direct median here too.

### Follow-up after testing mapped storage

At 63ed5f8e the mapped block reader won on the decoder (97.89 ms
against 144.85 ms for Tuldok, with our tests finished). Try squaring
the original encoding directly into float64 scratch space when the
two pieces are identical. Avoid a second temporary copy. Require
the same exact old reports, both earlier timing protocols, the
same direct controls and thresholds. Repeat both scale checks.
Check the effect of the remaining piece size separately before
considering any change in reduction order.

## Results on 30 December 2026

**The decoder met the internal goal. No project met the competitive
goal.** At aa0940f4 the decoder had 132 tensors and 50,563,072
parameters. The two image files each had 24 tensors and 1,399,568
parameters. The plume file had six tensors and 2,981 parameters.
These are G30 CPU models. Only the decoder uses the large configuration.

Changing save cadence left all four sets of weights at zero numerical
distance. Comparing the raw and averaged image weights from the same
run gave a distance of 0.666935, a relative change of 1.405% and a
largest absolute change of 0.003648. A cosine of 0.999902 alone could
obscure this difference. No models were trained in this check.

Median elapsed milliseconds from the final two series. Shared uses
the NumPy loader with the equality shortcut. Mapped and blocks both
read PyTorch storage as NumPy arrays. Each Tuldok column includes
finding the two products. Both direct series start at known paths.

| Files | Original | Revised | PyTorch | NumPy | Shared |
| --- | ---: | ---: | ---: | ---: | ---: |
| Decoder | 383.42 | 112.45 | 829.75 | 633.58 | 307.31 |
| Images EMA | 15.35 | 7.68 | 7.72 | 10.19 | 3.37 |
| Images raw | 15.88 | 7.65 | 8.46 | 11.16 | 3.63 |
| Raw vs EMA | 15.52 | 14.31 | 7.93 | 10.70 | 10.81 |
| Plume | 3.33 | 2.84 | 0.57 | 0.23 | 0.17 |

| Files | Revised | Shared | Mapped | Blocks |
| --- | ---: | ---: | ---: | ---: |
| Decoder | 112.31 | 300.31 | 94.26 | 92.45 |
| Images EMA | 7.79 | 2.98 | 3.33 | 3.42 |
| Images raw | 8.01 | 2.89 | 3.19 | 3.30 |
| Raw vs EMA | 13.72 | 9.57 | 10.39 | 10.62 |
| Plume | 3.97 | 0.16 | 0.34 | 0.35 |

The decoder median dropped 70.7% in the first table. In the second
it took 21.5% longer than the block control. Tuldok lost all 24
rounds against the fastest direct median in each row. All 1,025
answers including warmups passed the per-tensor checks across both
tables. The full Tuldok reports matched exactly in the first series.
Only the direct controls and the revised code ran in the second.
Both series rechecked the source tensor hashes. These comparisons
apply to verified finite inputs. The direct controls assume that
the input files remain stable during each call.

### Scale and earlier attempts

The first implementation took 28.52 s to compare two different
billion-value BF16 models. On 100M changed values it took 3.11
and 3.08 s against 1.52 and 1.69 s before. Reusing scratch arrays
brought the smaller check down to 0.98 and 0.96 s. The decoder
median then fell from 397 to 140 ms. The first mapped run shared
a core with the test suite. Repeating after those tests finished
reduced the decoder median from 280 to 145 ms. Both runs favored
the mapped controls. The final version also skips copying an
identical piece into a separate float64 array before squaring it.

At a billion BF16 values per model the final scanner took 2.16 and
2.24 seconds on identical weights and 8.20 and 8.57 seconds on
changed weights. All four checks covered 77 tensors on eight versus
nine shards. The two expected distances were zero and 19,364.916731.
Both matched exactly. Peak process RSS stayed below 47 MiB.
The equal test checks every norm against the generated pattern.
These scale checks use synthetic inputs on a separate core.

## Repeat

Restore the three [G30](g30-checkpoint-intervals.md) tuldok.backup
directories under ROOT in isolated PostgreSQL 16 storage, named
byte-decoder, character-flow and plume-world. Use the project home
from that recovery. Use Linux, Python 3.12.3, NumPy 2.3.5, CPU
PyTorch 2.14.0 and SafeTensors 0.8.0. The measured host was an Intel
Core Ultra 9 275HX. Run the commands in a 4 GiB client scope with
no swap. Use the original reader only from a trusted checkout.

```sh
export PYTHONPATH="$PWD:$PWD/tests" CUDA_VISIBLE_DEVICES=''
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
p=docs/plans/single-computer-ai-research
git show c663e70b:tuldok_project/inside_weights.py > "$ROOT/original.py"
taskset -c 4 python "$p/m13_drift.py" "$ROOT" "$ROOT/original.py"
taskset -c 4 python "$p/m13_drift.py" "$ROOT" "$ROOT/original.py" --mapped
for flag in '' --identical
do
  taskset -c 6 python scripts/check_weight_comparison.py --scan numpy --shards 8 \
    --parameters 1000000000 --dtype BF16 --runs 2 $flag
done
python -m unittest test_tuldok_project_weights test_tuldok_project_inside test_tuldok_project_saved_products
```

The [timing file](m13-timings.jsonl) keeps the initial series
(times), its mapped follow-up (mapped), that follow-up with tests
finished (idle), both final series (repeat, mapped-repeat) and both
final scale checks. The [runner](m13_drift.py) lists the method
orders. Run IDs and input digests come from [G30](g30-intervals.json).

### Why keep pieces of 262,144 values?

On the decoder, changing only the piece size in a private process
reduced median scan time from 103.63 ms to 96.04 ms at 131,072
and 89.58 ms at 65,536. However, two and three of the 132 tensor
reports respectively differed from the original in every round.
These checks used one warmup and two cycles of all six orders.
Keep the existing reduction boundaries. A future comparison could
time the complete investigation from an interrupted training run
to verified weights, including locating the correct products
on all paths.

All 94 focused tests passed. A separate temporary tree combining
this scanner with the pending exact reader in [PR #626](https://github.com/MrScripty/Tuldok/pull/626) passed 27
comparison and sharding checks.
