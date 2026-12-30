# W74 · Does a prediction on empty space explain the widening JEPA lead?

## Protocol before observing scores

[W72](https://github.com/MrScripty/Tuldok/pull/619) reduced the amount
of material without narrowing the plume. Both learned magnitude errors
grew in relative terms and direct training lost more. Test whether
a nonzero prediction at zero input accounts for most of the extra gap.
The earlier material response analysis concerns differences between
commands on density. Here the primary outcome is absolute predicted
gradient magnitude learned from the representation, scored separately
under both commands.

Keep the twelve W19 fit pairs, calibration and commands fixed. At step
8 multiply each ordinary observation by 1, 0.75, 0.5, 0.25 or the
ratio of that family's sharp to ordinary mass. Include zero as an
input only. Simulate to 16. Check that the true fields scale with
amount. Use all 256 previous families starting at 183000000 and a
separate 256 starting at 197000000. Check initial IDs and fields
against the fit inventory and within and across panels. Reproduce
both W72 endpoints on the first panel to absolute tolerance 1e-12.
Never include the rejected W72 revision.

For a fraction a and final prediction p(a), separate two ways the
forecast can fail to scale. Define

    base = a p(1)
    offset = (1 − a) p(0)
    remainder = p(a) − base − offset

Compute relative L2 error against the true scaled future for base,
base plus offset, base plus remainder and the actual prediction.
Average the two orders of adding the terms so each receives half
their interaction in the error. Apply the same analysis separately
to density and to gradient magnitude computed from predicted density.
On that last route, decompose after taking the gradient magnitude.
No claim that the intermediate fields are outputs of real networks.

For the family-specific mass ratio, predict that the offset explains
more than half of a **positive** increase in direct minus JEPA error
on learned magnitude on the fresh panel. Require the same verdict
for both commands separately and after dropping each pair in turn.
Average commands within family, families within fit and then pairs.
Use unrounded values. Report failures, per-fit variation, both
secondary routes and fixed fractions. No generalization from twelve
fits to other architectures or from this accounting to a training
mechanism. A nonzero empty prediction could arise anywhere in the
network or its calibration.

Run as a CPU Tuldok project. Require a separately implemented check
to 1e-9 on all observations, a clean rebuild, another preparation from
replay inputs, a restored project with zero pending builds, and source
and result links in the native research library.

## Amendment after simulator check and before model scoring

The first study revision b315425e stopped before the first forecast.
The assumption that every cell scales failed on the first reduced
panel. At 75% mass the maximum absolute difference was 0.009822.
The diffusion coefficient depends on density. Keep the failed attempt.
The conserved quantity is total mass. Check that instead, and use
the actual resimulated future for every error, as in W72.

Retain both offset orders and the original threshold on **all**
growth from full to matched mass. Account for the target change first.
The change in error gap between full and base at the reduced level
is the effect of changing the simulated target and its norm with a
proportionally scaled predictor. The offset and remainder terms then
explain the rest. This sequential accounting makes no claim of
unique causal shares. Check the simulated fields with a second
implementation of the transport equation. Keep absolute tolerance
1e-9 for scores.

## Exploratory check specified after the first W74 result

On the fresh panel the offset term accounted for 18.17 of 18.35
points of growth. The stored base-plus-remainder errors show that
subtracting (1 − a) p(0) reduced learned magnitude errors on both arms.
Check whether the effect requires a forecast of empty space for every
command. Compare subtracting only its spatial mean to subtracting a
single constant per fit, evaluated once with zero material **and**
zero commanded velocities. Use the same fraction (1 − a) at matched
mass. Do not refit or clip. Keep the two panels separate. Require the
uncorrected and full subtraction errors to agree with all corresponding
W74 readings within 1e-9. Report both arms, the remaining gap and the
number of paired fits where each arm improved. This uses a known
experimental mass ratio. It is a diagnostic, not a deployment method.

## Result on 30 December 2026

The [fresh and previous panels](w74-summary.csv) support the prediction
for learned magnitude. On fresh families the gap grew 18.346 points.
The target contribution was −0.275, the offset +18.170 and the
remainder +0.450. The offset exceeded half of positive growth for
both commands separately, all twelve paired fits individually and
every leave-one-pair-out average within either command or pooled.
Individual contributions averaged over commands ranged from 9.26
to 24.10 points. Repeated omissions are sensitivity checks.

| Fresh command | Gap growth | Target | Offset | Remainder |
| --- | ---: | ---: | ---: | ---: |
| Continue | 17.711 | −0.306 | 17.668 | 0.348 |
| Turn | 18.981 | −0.244 | 18.673 | 0.552 |

See [interpretation and limits](../../research/jepa-empty-response.md)
and the [exploratory corrections](w74-constants.csv). For example, the
constant left 10.05 points of the fresh matched gap. The full empty
pattern left 1.83. These use the same model observations as the
declared test. They do not constitute an independent replication.

The corrected local project at 5795e676 and the clean clone each built
one step. Both files matched byte for byte. Reopening a private backup
in another database recovered the exact products and planned zero
builds. The initial failed attempt remains in that backup. The
original build review was retained when the correction needed a new
review file. The independent reader shared the model forward
implementation and simulator initialization. It reconstructed all
1,474,560 errors with NumPy projections, checked the transport
calculation independently and matched all 30 rows.

| Product | SHA-256 |
| --- | --- |
| errors.npz | f21653abe578cd7b78bbcff8f50dcf1872575e0cb0903d6818d51f3f711342ba |
| summary.csv | c17f053e4097873b5ab576c2d217633546f39515a5225bdbded33760492ba160 |

## Reproduce

Use trusted, digest-checked outputs from the [W19 replication](../../../examples/plume-jepa/REPLICATION.md)
and the [corrected W72 project](https://github.com/MrScripty/Tuldok/pull/619).
The preparation pins the W72 output tree digest. Supply unused ROOT
and OUT paths. Use Python 3.12, CPU PyTorch 2.14.0, NumPy 2.3.5,
SafeTensors 0.8 and a private Tuldok PostgreSQL 16 installation.
The run used one math thread, two available CPUs, 4 GiB and no swap.

```sh
export CUDA_VISIBLE_DEVICES='' PYTHONPATH="$PWD" PYTHONDONTWRITEBYTECODE=1
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
ex=examples/plume-jepa
python "$ex/prepare_empty_response.py" "$ROOT" "$W19" "$W72"
mkdir -p "$ROOT/project/notes"
cp docs/plans/single-computer-ai-research/w74-empty-response.md "$ROOT/project/notes/protocol.md"
git -C "$ROOT" init -b response
git -C "$ROOT" add project code
git -C "$ROOT" commit -m 'Measure how frozen forecasts scale with material'
python -m tuldok_project connect "$ROOT/project" python "$(python -c 'import sys;print(sys.executable)')"
python -m tuldok_project plan "$ROOT/project" steps/response --save-review "$ROOT-plan.json"
python -m tuldok_project build "$ROOT/project" --review "$ROOT-plan.json" --yes
python -m tuldok_project products "$ROOT/project" --save-to "$OUT" --with-lineage
python "$ex/verify_empty_response.py" "$W19" "$OUT"
python "$ex/check_empty_constant.py" "$W19" "$OUT"
python -m unittest discover -s tests -p 'test*jepa*.py'
```

The scores axes in errors.npz are amount, seed, arm, intervention,
route, family and command. The intervention labels offset and
remainder each include the proportional base. The last axis is
continue then turn. Use signed direct minus JEPA differences in
percentage points. The CSV base column holds the gap with proportional
predictions scored on the current target. Subtract the full-mass
gap from that column to recover the target contribution.

## Replay and retention

The independent preparation at e5ea682c used W19 and W72 replay
inventories. Its files matched the two hashes above. All three runs
had distinct output IDs. The original, clean and replay steps took
196.5, 206.8 and 178.1 seconds. These are observed CPU durations
on a shared workstation. No new training took place.

The private jepa-empty-response-2026-12-30 archive retains project
bundles, outputs, backup receipts, database dumps, protocol revisions
and checks. The native desktop library now holds 322 entries with
283 recorded revisions. Search for **What does an empty plume**.
The stopped revision is an earlier Git revision with no scores. Both
the study and replay point to the appropriate twelve-pair and width
inventories. We restored all three source revisions and verified the
project identities. The installed reader followed both source links
and returned at 1440 and 390 pixels. A refresh of a copy of the
installed index and offline map left both byte-identical. The local
report passed all 90 choices at each width.

The branch passed 67 JEPA tests, and a temporary integration tree
including the ongoing studies passed 72. The base checkout exceeded
the 10 KiB help limit by 43 bytes. We shortened two offline research
descriptions and kept the original limit. All 26 CLI guide, case
context and offline evidence tests passed.
