# W27 · What improved together?

W26 made separate paired reports on density and gradient accuracy at
60a35dc0. The matrix-only secondary option correctly refused an
ordinary benchmark. The two averages could not tell a researcher
which seeds improved both metrics. Measure this directly on a fixed
evaluation panel. Keep matrix selection and its safeguards unchanged.

## Acceptance

Extend the CLI and v1 uncertainty call opt-in path for fit pairs.
Read both metrics in a single locked, verified capture. Require
identical measurement keys, complete observations, matched seeds
and independent training evidence. Respect the declared directions,
show exact ties and preserve pairing across subject order, groups
and display limits. Report both pointwise intervals, explain the
limits on inference and check both in the interval gate. Preserve
old report shapes when the option is absent. Execute no project code.

Verify arithmetic with known opposite directions and unequal readings.
Test missing data, shared histories, one constant metric and invalid
combinations. Exercise CLI and Python on isolated committed projects.
Compare all six sharp-panel comparisons from W26 and both fresh
builds to the independent audit within 1e-8. Check unchanged run logs.
Use a separate branch from main. Keep acceptance evidence here and
the option contract in docs/contracts/project-folder.md. Human
review of the decision workflow remains open.

## Results on December 28, 2026

At 16bc3651 we ran the command below on both W26 projects (94ef520).
Substitute weak-, joint- or direct- and sharp_center, sharp_aligned
or sharp_magnitude. These are nine comparisons per build, covering
three candidate objectives and three front readouts.

```sh
tu uncertainty project sharp_density --unit fit --pair-seeds test latent- joint- \
  --tradeoff sharp_center --interval-method paired-t --require-interval --json
```

All 144 seed classifications and counts matched the independent audit
of the frozen readouts. Across 396 numerical comparisons of differences,
means and interval endpoints, maximum absolute error was below 1.06e-13.
The original 65-run inventories were unchanged. The private
paired-tradeoffs-2026-12-28 folder retains the reports, the baseline
refusal, both original separate reports and an offline checker.

In the table each entry counts seeds out of eight. The primary outcome
is sharp density error. The second is front strength error. Both are
lower-is-better. The second build is a replay of these same fits.

| Candidate against JEPA | Front readout | Both improved | Only density | Only front | Both worse |
| --- | --- | ---: | ---: | ---: | ---: |
| JEPA + 0.1 density | Local components | 4 | 1 | 1 | 2 |
| JEPA + density | Local components | 1 | 2 | 0 | 5 |
| Density | Local components | 0 | 6 | 0 | 2 |
| Density | Neighbor differences | 6 | 0 | 0 | 2 |

The same six density gains accompanied worse local gradient recovery
and better gradient recovery with neighbor differences. Counts are
descriptive. There is no test of joint superiority or adjustment for
choosing a readout. The walkthrough with an independent researcher
remains open.

The following command passed 106 tests using a disposable PostgreSQL
database and the CPU interpreter with CUDA hidden.

```sh
PYTHONPATH="$PWD:$PWD/tests" python -m unittest test_tuldok_tradeoff \
  test_tuldok_seed_pairs test_tuldok_project_uncertainty \
  test_tuldok_project_condition_change test_tuldok_project_matrix \
  test_tuldok_project_sample_sensitivity test_tuldok_project_v1
```

An isolated integration with bb982256 also passed the 22 seed
pairing, tradeoff and factorial tests. Its sharp density and local
gradient report on the equal-weight study matched the original JSON
byte for byte. Neither branch depends on the other.
