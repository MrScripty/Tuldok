# W65 · Which change altered the gap between the two models?

The [initialization and sampling study](w63-seed-97.md) crossed
all six values of two settings. The [encoder and predictor study](https://github.com/MrScripty/Tuldok/pull/572)
only needed 16 pairs of settings. Its 32 fits all use training seed 97.
To repeat either analysis use the [offline comparison](../../contracts/project-folder.md#compare-saved-switches-offline)
on the original checkout and product export. For the first study use
`--factors seed stream`. For the second use `--factors encoder_seed predictor_seed`.
Use the alternatives as interventions sharing one anchor. Treating
them as independent replications would misstate the evidence.

## Checks specified before reading the exports

Start from 053665d2 with the two archived Git projects at c144b28
and 36f9d39. Check both the study and replay exports against the
corresponding archived `verified.json`. Use all 64 families and both
futures for ordinary and sharp field and raw magnitude errors. Require
absolute agreement within 1e-10 percentage points for both arm means,
gaps, each change from 97, interactions, means and omissions. Require
identical alternative IDs, majority decisions and replayed contrasts.
No training or GPU access. Keep the earlier study calculations separate.

## Results on 30 December 2026

All 1,968 numerical checks passed. The maximum difference was below
4e-11 percentage points. Decisions matched on all eight outcomes.
On sharp density the initialization switch alone cleared the majority
rule in W63. Separating that switch in W64 reproduced the 4.83 point
joint effect. The encoder change failed the majority rule when leaving
out 127. The predictor failed when leaving out 71. The interaction
was −1.28 points. This does not separate the teacher copy from the
encoder or explain the entire six-versus-twelve result.

## Time to repeat the sharp density comparison

Use one CPU, warm file caches and fresh CPython 3.12 processes.
Include startup, reading and output. A direct script knows the
filenames, parses subject names and assumes complete balanced inputs.
Six alternating pairs after a discarded warmup took a median 76 and
51 ms for the two studies, versus 567 and 306 ms for the CLI.

After seeing that gap, add a control that uses the same product tree
verification as Tuldok before making the same assumptions. Discard
one warmup per route and measure all six orders. Check each result
against the CLI. Report elapsed medians in milliseconds.

| Study | Direct | Direct with tree checks | Tuldok CLI |
| --- | ---: | ---: | ---: |
| Initialization and stream | 74 | 235 | 537 |
| Encoder and predictor | 42 | 115 | 276 |

The CLI remains slower than either direct route. It also checks
historical settings, declarations, subject pairing, measurement
schema, case coverage and export identity. The timings cannot
isolate the cost of each check or measure researcher effort.
The next performance test should compare answering all four
questions together with four independent file scans.

## Reproduce

Use the two trusted archive roots. Each has `verified.json` and
`six/{study,replay}` containing `workspace/project` in Git and an
`outputs` product export. Run [the checker](w65_replay.py) from
the repository root with an available core and a private home.

```bash
export PYTHONPATH="$PWD" CUDA_VISIBLE_DEVICES='' PYTHONHASHSEED=0
export TULDOK_PROJECT_HOME="$(mktemp -d)"
unset TULDOK_DATABASE_URL
systemd-run --user --scope --quiet -p MemoryMax=5G -p MemorySwapMax=0 \
  taskset -c 4 python docs/plans/single-computer-ai-research/w65_replay.py "$W63" "$W64"
```

The local paired-effects-2026-12-30 folder retains the protocols,
timings and test logs. Against a disposable PostgreSQL 16 database
all 90 tests passed in `test_tuldok_saved_switches`,
`test_tuldok_saved_conditions`, `test_tuldok_project_saved_cases`,
`test_tuldok_project_cli` and `test_tuldok_project_saved_products`.
The new command also passed with the database driver unavailable.
