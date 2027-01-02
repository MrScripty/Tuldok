# F30 · Can competing requests identify which controllers benefit from priority?

## Protocol before fitting

[Steering cross](https://github.com/MrScripty/Tuldok/pull/751) explained
a large gain on eight existing controllers. The eight had more occasions
to change a forecast and gained more per change. Test the frequency
explanation on **new fits** without using realized trip costs for selection.

Start from the retained Steering cross project at 2ec8dd60. Train 24
new countdown policies, seeds 401–424. Preserve the architecture, 360
updates, 64 episodes per update, training distribution, simulator and
ten-command decision horizon. Use two independent recoveries of the
parent on CPU, CUDA hidden, at most two simultaneous jobs per stage
and four logical CPUs with 4 GiB per build. Leave 10 GiB free.

### Freeze a choice before scoring

Use panels 720801–4, each with 512 starts at 1.5 times the original
starting velocity. Run the two-command policy. Only the first eligible
offer can trigger a longer forecast. For each eligible tick in each
panel, take every common request and the smaller exclusive count as
the exclusive quota, as in Steering priority. Count the added requests
when switching reverse from arrival order to closest absolute gap.
Sum the counts per fit. Use reverse for the eight highest counts, near
for the other sixteen. Break ties by lower seed. Save choices with
model digests before running the outcome benchmark. Calibration uses
the two-command gaps and no full-trip score or four-command outcome.

### Outcomes and decisions

Use fresh panels 720901–4, each with 512 starts at 1.5 times speed.
Keep all panels, starts and ties. Check disjointness from calibration
and the earlier F25–28 panels. Count one start per reflected pair.
Require identical network batch sizes in order across both rules with
both priorities. Ranking and calibration time are extra.

Primary outcome per fit is cost saved per trip by changing arrival
order to close priority under its assigned rule. Compare its mean
with uniform assignment of exactly eight to reverse. Enumerate all
735,471 assignments, counting ties with assignments that did better.
Call the signal useful for predicting priority gains only if the
chosen mean exceeds that expectation, ranks in the top 10% including
ties and still beats expectation dropping each fit or each outcome
panel separately. Omit from the frozen assignment without replacing
a fit. Match the remaining number of reverse assignments in each
omission. The rank describes this finite set of fits.

Separately, prefer this routing policy only if mean **absolute trip
cost** at close priority beats both always-near and always-reverse at
close priority, with the same omissions. Report both answers regardless
of sign. Retain per-fit means, panel sensitivity and assignment counts.
Use equal fit weights. Panels are shared across fits. No claims about
other environments, independent human use or reserved final data.

Require both copies to agree on all decisions, traces, model tensors
and costs with distinct run IDs. Verify saved exports against independent
inventory digests and Tuldok's within-fit comparisons. Replan for zero
builds. Retain the source, evidence, backup and parent links on the Map.

### Frozen assignment before the outcome build

Both calibration copies chose 402, 401, 409, 424, 418, 404, 405
and 410 in that order. Seeds 410 and 419 tied at 24 changes for
the last place. The lower seed won. All 24 fit traces and weights
matched byte for byte between copies with distinct run IDs. The
project revision is 8b4bf786. SHA-256 of each frozen assignment
including its inventory identity and producers follows.

* Study `4fa6e82f5c87c4fdfab5878f88472d69073340ab6aefe054dfeff86490d2ad63`
* Replay `8c1edcf13ce945e2305dd6f44c5143ed43723d71b7d601c6fd6a8ce174a997bc`

## Result

**Both criteria passed.** See the [study and per-fit table](../../../examples/model-families/demand/README.md).
In millionths of cost per start, excess priority gain over uniform
assignment was 4.07. Across all 29 checks it ranged from 2.85 to
5.33. At close priority the assigned policy beat always-near by
2.96–9.88 and always-reverse by 7.78–17.65. The ranking placed 198
assignments above the choice with one tie including itself. An
independent enumeration in exact integer units agreed. The split
into frequency and value of replacements was exploratory after
scoring. Both sets of retained traces gave the same split.

## Reproduce

Protocol 9924c9d3 preceded training at Tuldok b9753ea6. The assignments
and analysis were fixed at c9c1e131 before either outcome build.
Recover the trusted Steering cross backup into each of two new
locations with separate project homes and databases. Its SHA-256 is
`46d24e8468491b48539cc0655192737881e0beb4da948229dd4fb76c112016d5`.
The child project bundle in Steering demand already includes the
changes made by running `add.py` on the parent. Use that exact Git
revision for the pinned verification script. Python 3.12.3,
torch 2.14.0+cpu, NumPy 2.3.5 and safetensors 0.8.0 ran with one
math thread per job. Connect the CPU environment and build
`benchmarks/demand` with two recipe jobs and two evaluation jobs.
Save current products with lineage and select that benchmark with its
inputs. Run `assign.py` on the selected directory and its inventory
digest before building and selecting `benchmarks/transfer`.

For offline replay in the retained Steering demand folder use Tuldok
on the Python path with assertions enabled. Clone `project.bundle` to
`workspace` and use the transfer inventory digest below for each copy.

```sh
python analysis/verify.py workspace/project study-demand study-frozen.json study-transfer "$PIN"
python analysis/replacements.py study-transfer "$PIN" study-frozen.json
```

* Study transfer `e7297844c8f3906405343ad96e9c7dfbad21e730374c3614ad7a9e7cc0dd63a0`
* Replay transfer `ff1f2b3ea0a2077c2b732f8cbc8469d1551eb2b7cabd82b97831d9205d6923d4`

All 144 producer IDs were distinct. The two copies agreed on model
files, fit traces, decisions, actions, cost arrays and 48 paired
changes each. All 20,480 original and speed-adjusted starts checked
across F25–28 and F30 were distinct. Both plans returned zero builds
in both copies. The backup verified 1,160 products. All 104 steering
tests passed. At 390 and 1440 pixels the staged Map preserved 355
previous entries and linked Steering demand to Steering cross.
All 48 evaluation links opened the correct fit and recipe. The private
archive is `steering-demand-2027-01-01`.
