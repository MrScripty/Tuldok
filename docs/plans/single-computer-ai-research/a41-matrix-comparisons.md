# A41 · Which control goes with this model?

## Checks before implementation

At d4c9ea10 a matrix creates variants and controls with the same design
parent. Check whether a researcher selecting one variant on Map can
reach its own control, and from the control every same-seed variant.
Keep comparison, design ancestry and training inputs distinct. Report
planned steps and specify which settings differ. Avoid exposing setting
values in the link. No new build dependency or implied weight transfer.

Exercise a nonalphabetic arm order, a control with its own edits, more
than one candidate, different per-step costs, repeated seeds across
arms, the draft and CLI paths and separate validation and final panels.
Cover old reports and selection from an old validation panel. Reject
tampering, including removing an expected link or switching a seed.
Require preview digests to cover the new definitions. Verify rollback,
plan reuse and unchanged independent-fit checks.

For a real check, clone the saved CPU character-flow project twice in
isolated PostgreSQL 16 databases with separate homes. Run the original
study at 54df891 and regenerate from a286747 with the new code. Keep
the original two seeds, two arms, 1,600 updates, one thread per fit and
the declared finalist. Require identical template, training commands,
settings, design identity, raw and EMA weight hashes, validation and
test measurements. Compare full historical reports using both readers
on the same records. Verify navigation in a read-only browser session
and check for unrequested builds. Use CPU-only PyTorch, no visible
GPU, 3 GiB per study and preserve both projects privately. These are
replays for testing provenance, not additional independent observations.

## Results · 29 December 2026

Before the change the three-arm fixture produced zero of four expected
comparisons. At 9bd0926f each variant points to its own control. A changed
or removed reference fails report verification. The exact previous
validation panel still requires the exact old recipes. A pending preview
from that format cannot save the new definitions. Invalid finalist and
metric requests are checked before looking up the saved panel.

Ran on Python 3.12.3, PostgreSQL 16 and PyTorch 2.14.0+cpu with a
disposable home and database, `PYTHONPATH=.:tests`, CUDA hidden and
`TULDOK_KMNIST_CACHE` pointing to the verified image files.

```sh
python -m unittest test_tuldok_project_matrix
python -m unittest test_tuldok_project_uncertainty test_tuldok_project_workspace
python -m unittest test_tuldok_character_flow
python -m unittest browser_project_matrix.Browser.test_inspect
```

All 49 matrix, 95 uncertainty and workspace, 16 character flow tests
and the matrix browser journey passed. This includes continuation and
direct CPU checks. In a separate read-only Chromium session, selecting
`chars-gate-s17` on Map led to `chars-add-s17` and back at 1440 and
390 CSS pixels. Both retained their parent `recipes/flow`.

### Character flow replay

The old checkout had all four fits defined. Rebuilt from committed
inputs, then read both panels with the old and new readers on the same
records. In a fresh checkout generated from the original template,
reviewed and saved the validation panel, trained, then saved and
committed its summary before selecting gate. Reused all four fits for
test. Both checkouts had 13 runs before and after report inspection.
Both exports verified, neither plan required building any step, and
the old reports matched exactly. Both designs retained the same ID.

All 560 measurements matched exactly. Raw and EMA weights matched by
the example verifier's sorted tensor fingerprints, including names,
shapes, dtypes and bytes. All four schedule hashes and training trace
identities matched the original retained run. **Zero of eight whole
SafeTensors files had identical file hashes.** Each pair had identical
tensor payloads and equal decoded headers with different metadata key
order. Retain both container hashes for product identity.

Gate minus add mean energy distance was +0.000274 on validation and
−0.000213 on test, with opposite test directions at seeds 17 and 29.
This reproduces the original uncertainty. It adds no independent seeds.

The local `matrix-controls-2026-12-29` collection keeps the regenerated
study at 2ee38579959170371713b2f0c822bac96d04fbbf with KMNIST credit,
screenshots, reports and checks. Its full archive contains both Git
bundles, the replay and verification drivers, outputs, file hashes,
test logs and source. The earlier collection remains separate.
