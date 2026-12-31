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
