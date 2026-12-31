# F6 · Does a steering policy use time to choose a better action?

## Protocol before evaluation

Recover both F5 backups at model-families revision `afb5edc3` in
separate storage and PostgreSQL databases. Keep all 128 fits and
their run IDs within each copy. Only the evaluation should build.
Use CPU PyTorch 2.14, one thread per worker, three workers per copy,
4 GiB per build, no swap and 300 seconds per evaluation. Reproduce
the handovers after ten fixed decisions from F5's 512 starts (81629).
This diagnostic reuses observed cases and crossed training settings.
It has no independent new training replicates or population test.

At the same handover state, vary the remaining horizon over 1, 4,
7 and 10. For each first action compute the immediate cost plus
minimum possible discrete tail cost with the pilot planner in
float64. Subtract the best of the three values. Call this the
first action regret. Compare the policy's greedy choice with the
correct time against its choice with the time for 11 minus the
true horizon. This reversal preserves the set of displayed times.
Keep the physical dynamics and scoring horizon fixed.

Primary contrast is mean reversed minus correct first action regret
on the clock policies, equally weighting horizons, states and fits.
Report the fraction of changed actions and both regret directions.
Break out states where the best action sets at paired horizons are
disjoint (ties within 1e-10). The constant-input policies must be
invariant. Compare against exhaustive enumeration on all handovers.

Also replay all ten decisions with correct, reversed and fixed
(mean of the last ten) time. Decompose clock minus constant late
cost into clock minus fixed and fixed minus constant. Count changes
of the winner and compare the correct and reversed trajectories.
Require lower mean regret and lower mean rollout cost with correct
time versus reversal before claiming a benefit of correct order on
this grid. A frozen input can be off distribution. These interventions
cannot isolate the effect of a particular training update.

Require exact F5 late actions and scores, complete fit reuse and
exact reproduction of arrays and scores across the two copies.
Check costs independently to 1e-5 and regret to 1e-10. Link the
retained child study and its actual inputs on the research Map.

## December 30 results

Protocol `3140caf1` preceded evaluation. Tuldok `4a31febe` recovered
the two separate F5 backups and evaluated model-families revision
`fcd35030`, a direct child of `afb5edc3`. See the [results and
commands](../../../examples/model-families/horizons/) and the
[observed contrasts](f6-results.json). The correct clock lowered
first action regret but increased actual rollout cost relative to
reversal. The adoption criterion failed. The intervention by
decision and final thrust analysis are post hoc.

* Each plan had one new benchmark, 128 reused recipes and no GPU
  steps. All 256 new evaluations across the two copies succeeded.
  Both subsequent plans requested zero work.
* Within each copy the original 256 products and all recorded input
  links persisted in a 384-product export. All 128 model files were
  unchanged. Each verified backup contained 128 output checkpoints.
* The independent verifier expanded all discrete action sequences
  for every handover to depth ten. All first action costs agreed
  within 1e-10. The constant policies were invariant. The original
  late actions and scores matched exactly. NumPy replay agreed with
  all three rollout scores to 1e-5 absolute per case.
* The two exports had distinct training run IDs. All new arrays
  and 327,680 individual scores agreed exactly. The two exploratory
  reports matched byte for byte. The second copy checks reproduction
  of the same experiment. It adds no independent samples.
* The retained Map connects the experiment to its Git parent and
  all 128 historical fits. Used the run graph writer at `536a4477`.
  Tested an isolated copy of the installed desktop library in
  headless Chromium at 1440 and 390 pixels. Search by each new
  evaluation ID reached the correct fit, earlier commit and recipe.
  Reload and sign-out checks passed. No human walkthrough occurred.

The original and new exports, exact run IDs, study bundle, database
backup and verification receipts are retained locally. The public
contrast file omits per-policy IDs. Rebuild the report with
`verify.py` to obtain the IDs specific to a new study.

The first exploratory simulator multiplied the velocity penalty
left to right. This differed from squaring first by up to 1.49e-8
in rollout cost. After matching the original order, the script
requires exact agreement for all 65,536 endpoint costs as well
as the commands. The independent NumPy check keeps its tolerance.
