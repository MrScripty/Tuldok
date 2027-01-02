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
