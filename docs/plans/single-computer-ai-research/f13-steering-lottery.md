# F13 · Is a late veto better than skipping thrust at random?

## Protocol before scoring

The [transfer experiment](https://github.com/MrScripty/Tuldok/pull/685)
found that many gains came from starts on which only the countdown
network vetoed thrust. Would skipping equally often suffice?

Recover both independent backups at study revision `f04c21d4`. Use
the same 32 pairs of constant and countdown fits. Test each network
on its own ten-step history, taking control again immediately after
a skip. Use a **fresh** primary panel of 512 mirrored starts with
generator seed 717196. Also repeat the old panel 717195 for diagnosis
and agreement with the parent. Never count a reflection, replay,
time step or repeated panel as another training seed.

For each model and panel, follow the zero-clock commands. An eligible
start has at least one nonzero command. Let M count starts on which
the network would suppress a thrust at a fixed late reading (−10/19).
Compute the original cost minus the cost after one omission, returning
to zero-clock feedback at the next step. Unselected starts save zero.
Keep all 512 starts in the denominator.

* **Lottery** chooses exactly M distinct eligible starts uniformly,
  then one nonzero step uniformly on each chosen history.
* **Selected** keeps the learned set of M starts but randomizes the
  step as above.
* **Learned** uses the first nonzero step at which the late network
  would coast.

Enumerate all possible individual skips. Use linearity of expectation
to integrate the lottery exactly. A start with ten commands has the
same selection probability as a start with one. This retrospective
control has access to the complete unmodified command sequence.
No inference about the performance of a deployable random agent.

The primary contrast is learned minus lottery for countdown on the
fresh panel. Report a positive selection advantage only if its mean
is positive, more seed pairs favor it than oppose it and every
leave-one-pair-out mean stays positive. Show raw savings against
doing nothing as well. Decompose the advantage into selected minus
lottery (which starts) and learned minus selected (which step).
Describe constant training, the between-arm difference and the old
panel separately. Report ties and counts of skipped and eligible
starts. The panels share training seeds. This test probes the
mechanism on existing fits, without a population significance claim.

## Checks

One CPU thread per evaluation, two workers, 4 GiB and no swap.
Require 64 evaluations and no new training per restore. Reconstruct
commands and costs from weights independently (exact actions and
absolute cost tolerance 1e-5). Match original learned savings on
the old panel exactly. Cross-check the weighted formula against
explicit enumeration on a small fixture. Compare all three per-fit
means and three paired changes across both panels to Tuldok within
1e-12. Require matching scores and actions from independent exports,
verify backups and trace each score to its fit on the research Map.

## Findings on 1 January 2027

The primary comparison passed all three criteria. Countdown saved
0.002019502 more cost than random. Of 32 training seeds, 20 favored
learned timing and start selection together, one favored random and
11 tied. Mean advantage after removing each seed in turn ranged
from 0.001909742 to 0.002084820. This describes sensitivity to the
sample, without an interval for retraining.

| Fresh panel | Better choice of starts | Better timing on those starts | Total gain over lottery |
| --- | ---: | ---: | ---: |
| Countdown | +0.000227523 | +0.001791980 | +0.002019502 |
| Constant | +0.000297292 | +0.000164293 | +0.000461585 |

The difference in advantage was +0.001557917 (19 positive, four
negative and nine ties). On the old panel countdown gained
0.001843829 over its lottery, including 0.001677700 from timing.
The [full results](f13-results.json) contain paired differences in
seed order 201 to 232. The [example](../../../examples/model-families/lottery/README.md)
reports absolute savings and reconciles this result with the
comparison between the two learned vetoes.

## Verification

Tuldok `6c3a5ddc` evaluated study revision `003ccdf9` on CPU in two
isolated PostgreSQL restores. Each ran 64 evaluations and reused all
64 fits. Each verified backup held 576 products. The verifier checked
15,728,640 commands per copy, including forced zero on inactive steps
which the lottery excludes. It matched all 196,608 savings and the
prior learned decisions. All three pooled paired changes agreed
within 1e-12 per seed. Both copies had identical weights, actions,
scores and summaries, with 384 distinct fit and evaluation IDs.
The 60 targeted tests passed, including the explicit lottery.

The private archive is `steering-lottery-2027-01-01`. The library
retains **Reinforcement learning / Steering lottery** on branch
`study/steering-lottery` below `study/steering-veto`. All 64 new
scores led to their original fits, recipe and revision on the
337-study Map at widths 390 and 1,440 pixels.
