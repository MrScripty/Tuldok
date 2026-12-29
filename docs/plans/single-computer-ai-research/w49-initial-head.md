# W49 · Does the 17-parameter training head explain the direct model's shift?

[W48](https://github.com/MrScripty/Tuldok/pull/465) changed all initial
weights together. At fixed sampling streams 227 and 233, switching
initialization from 227 to 233 reduced sharp gradient error via density
in the direct model by 10.54 and 10.76 percentage points to rounding.
The direct model trains through a 16-channel linear projection plus
bias. The direct model discards that head at evaluation. Both use freshly
calibrated probes. Does the training head alone suffice to produce
most of that change, or does the starting backbone matter more?

## Freeze before fitting

Use the same replication data, optimizer, clipping, 698 updates,
batch size eight and linear readouts. Cross backbone initialization,
training head initialization and window sampling stream fully, each
at 227 and 233. Use original batch order only. Take the entire head
from its source initialization after creating that seed's backbone.
Keep the matching head and backbone combinations as reproduction
controls. Never fit on the test set. Reuse the four original-order
JEPA forecasts at matched stream from the W48 archive. No new JEPA
training. These selected seeds and familiar panels do not support
population inferences.

Primary is the direct model's mean relative L2 error in **gradient
magnitude calculated via density** on 64 sharp families. Average
both futures within a family, then average families equally. For
each stream compute the reduction in percentage points from switching
one factor from 227 to 233 at each fixed setting of the other. Require
more than 5.4 points (over half of either original difference) in all
four switches to credit that factor with a consistent large effect.
Allow either, both or neither to pass. Report the difference between
the two head effects within each stream. Also show learned magnitude
error, ordinary panels and how often JEPA wins on learned magnitude
while direct wins via density. For each direct model use each JEPA
initialization separately at the same stream so the comparator can
stay fixed. Keep ties out. No inference from the number of votes.

As descriptive diagnostics retain initial weights and updates 1, 8,
64, 256 and 698. Show when differences appear in the density route
by refitting probes to the same ordinary calibration data at each
snapshot. Record training loss, gradient norm before clipping and
first parameter update size. No checkpoint selection or retuning.

## Evidence

Start with a separate eight-update wiring profile (307 and 311).
Use CPU, one math thread per process, 3 GiB per build, 0.1666 hours
and 0.25 GB per launch. Allow 90 minutes and 6 GB total. Verify all
initial components, optimizer's first update, ordered windows, data,
diagonal control weights and forecasts against independent reconstructions
or W48. Recompute final predictions and scores within 1e-9 with a
separate linear solve. Require identical weights, snapshots, forecasts
and decisions from an isolated full replay. Verify no subsequent work
is scheduled. Preserve both Git projects, study evidence and any misses.
