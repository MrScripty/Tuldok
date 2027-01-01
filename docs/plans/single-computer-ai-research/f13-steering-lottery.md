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
