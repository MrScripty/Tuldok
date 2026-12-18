# Can two contributors extend the same benchmark?

[Independent exercise c2f9e6ed](../plan.md#extend-a-benchmark-while-preserving-its-original-replay) · [Merge check 9c794e07](../plan.md#verify-the-combined-benchmark-definitions) · [Scripted exercise 9f6cf32a](../plan.md#isolate-the-editing-mechanism-from-discovery) · [Decision](../../../decisions/project-experiment-names.md#extend-a-saved-benchmark) · [Usage](../../../contracts/script-v1.md#change-a-saved-benchmark)

**Four contributors preserved the study. Neither pair merged cleanly.**
The [original recipient](full-recipients.md) had edited the shared Lab
evaluator. In this exercise each participant independently added a new
one. Both pairs used the same paths for the benchmark, evaluator and
tests. The second pair also chose the same findings file. Both merge
attempts were aborted in review clones. The individual branches survive.

## Unassisted attempts

Each fresh GPT-6.2 Sol Low participant received a private copy of the
Lab author checkout 180a8caf4, its 13 runs, the same [companion
receipt](observation-replay.md), CPU runtime and five-minute brief.
Within each pair the clocks overlapped. Times are elapsed seconds per
participant including tests and builds. All used local guides or CLI
help, received no coaching, reported high confidence in the measured
results and passed nine tests each.

| Tuldok | Method | Finding | Elapsed | Tests | Build |
| --- | --- | --- | ---: | ---: | ---: |
| fbc0a7a3 | 8ab3f5be8 | f7f0ac8a3 | 90.166 | 0.32 | 4.81 |
| fbc0a7a3 | 4eafc4202 | 49f161139 | 101.315 | 0.41 | 4.72 |
| 582a982b | 6e5c71a82 | 32957342e | 109.243 | 0.45 | 0.26 failed + 4.83 |
| 582a982b | 0edeb2410 | 0f9b5f8ae | 114.435 | 0.42 | 4.86 |

The first author initially looked for HANDOFF.md outside the checkout.
The third supplied both a target and a saved review. Exit 2 came before
execution and retrying with the review alone succeeded. The other two
reported no recovery. All wrote their own definitions. Neither pair
used the variant editor. These attempts show no improvement in
unassisted merging or timing.

## Controlled reconstruction

The original editor refused a separate benchmark module. At 582a982b
the editor shares Python entry and source checks with step variants.
It can preview a separate evaluator and preserve the original inputs.
Both handwritten command forms could be reproduced by editing the half
benchmark. The source review also included the package initializer.

In two additional copies use `tu experiment quarter --name-only` and
place each first-pair method and test under its suggested directory.
Update imports, mock targets and benchmark identities. Use `tu vary`
on benchmarks/equal-duration-half with the new module, drop the half
argument and replace or drop the old identifier as required by each
method. Review the changes and save the preview without running it.
Both saved definitions matched their previews. Each branch passed its
two method tests.

Lab b742c1d3b and 65191195e merged unchanged at d69f5dbec. In a new
copy the combined tests took 0.31 s. The approved build ran six
subjects in 8.53 s on one numerical thread and reused four upstream
steps. This tests the editing mechanism separately from discovery.

## Checks at every tip

Only files were added. Every original run record stayed unchanged.
All nine original outputs retained their cited producers and all 360
observations, including final. All count checks matched. Repeat plans
needed zero jobs for the frozen study and each extension.

Each method ran the discrete, spatial and time subjects. All 36
observations per extension matched the earlier 6713eae36 method
exactly by subject, harmonic, orientation and metric. All four
discrete controls passed. At 128 updates the oblique minus axial
gain gaps fell to 0.008548 and 0.143197. The multiplier-two axial
case favored the spatial fit. These two reused validation pairs on
one grid and rate provide no new generalization evidence.

The committed editor passed 14 focused checks. Digits retained all
360 matches and the two known regressions. All 5,808 historical
comparisons across 25 objectives agreed. No original runs were rebuilt
for the extension checks. The matched productivity decisions stand.
