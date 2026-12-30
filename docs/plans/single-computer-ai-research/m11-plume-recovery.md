# M11 · What can the interrupted plume model learn by training longer?

## Before reading the validation scores

The two interrupted gather attempts of the retained S6 study belong to
one seed (17). Use all four verified saves, at steps 2,000, 2,500,
3,000 and 3,500. Compare 2,500 to 3,500 as the primary pair because
the continuation started at the former checkpoint. The other two saves
check whether a change is consistent across the intervening trajectory.
Use CPU FP32 inference with CUDA hidden, the original PyTorch build and
one math thread. Use only the twelve validation families, keeping both
command sequences together. Do not run training, score reserved test
cases, alter the preselected finalist or treat saves as independent fits.

1. Does continued optimization help? Compute the mean of each family's
   two relative L2 errors at step 48. Report the mean change and count
   of families that got worse. Compare one-step errors using the true
   previous field. Show the worst regression with synchronized fields.
2. How much one-step squared error is unavoidable for any gather rule?
   For every true previous field, compute the smallest and largest of
   the five densities available at each destination on the periodic
   grid. The softmax mixture cannot leave this interval. Project the
   true next density onto the interval. Sum squared projection errors
   across cells, times and branches and divide by total squared
   one-step error. Also report the range across families. This is a
   lower bound that permits independent coefficients for every cell.
   Verify that actual one-step predictions stay within the interval
   and the bound holds within 1e-6 absolute tolerance per density.
3. Can a wrong total alone explain the endpoint error? Scale each
   forecast's last frame to its known initial mass. Report its mean
   relative error and count of improved families. A mean residual
   above 1% rules out a pure global scaling error at this tolerance.
   The correction tests the last frame only. It cannot identify the
   dynamics responsible for the spatial error.

Reject unverified checkpoints, incompatible trainer or data, mixed fits
and incomplete or nonfinite forecasts. Preserve exact run and checkpoint
identities and all case scores. Compare aggregate metrics independently
within 1e-6 and repeat from the restored database. Use an offline
interactive view to inspect both commands and the signed errors. Report
the limits of this single trajectory and leave final evaluation untouched.

## Results on December 29, 2026

Continuing from 2,500 to 3,500 updates **increased** mean endpoint
error by 0.788 percentage points. Ten of the twelve families got worse.
Scene 50 had the largest increase, from 81.14% to 83.77%. Scene 91
improved by 1.64 points. [Check each family](m11-validation.csv).
There is only one training trajectory.

| Update | Checkpoint prefix | One step | Step 48 | Mass adjusted at 48 | One-step squared error bound |
| ---: | --- | ---: | ---: | ---: | ---: |
| 2,000 | `0a15179ba499` | 3.120% | 63.46% | 55.67% | 1.56% |
| 2,500 | `1b3db47d6beb` | 3.083% | 64.20% | 55.84% | 1.60% |
| 3,000 | `c23f79983897` | 3.103% | 64.61% | 55.96% | 1.58% |
| 3,500 | `b39ddef8fcc5` | 3.081% | 64.99% | 56.57% | 1.61% |

A nearly unchanged one-step error coexisted with a worse rollout.
Rescaling helped every family at each save. At 3,500 updates, mean
error remained 56.57% after correction. A uniform change in density
therefore cannot account for the spatial discrepancy. Rescaling the
last frame cannot undo earlier transport mistakes.

The simulator sometimes produces densities outside the range of the
five inputs to a gather cell. Even ideal local averages would incur
at least 1.61% of the measured one-step squared error at update 3,500.
The fraction ranged from 0.74% to 2.09% across families. This is a
weak lower bound. It cannot establish how much of the remaining
error can be trained away or explain how errors interact over 48 steps.
An informative next test is to enforce the initial mass after every
step and compare against final-only correction on the same commands.

## Reproduction

Use the trusted simulator and interrupted attempt directories from the
December 29 plume study. Attempt `84830634f1` was cancelled. Its child
`9dbf8d65fd` stopped during GPU contention. The simulator product digest
was `240f82304114cd602644706f9c8d7ac070268235a45899c6784126f5f6c54378`.
No output was promoted to a completed fit. The [example guide](../../../examples/plume-world/README.md#inspect-an-interrupted-gather-continuation)
explains how to repeat this on another stopped pair.

At 6e7023e0 use the study interpreter (Python 3.12, PyTorch 2.10.0+cu128,
NumPy 1.26.4) and configure the project database and product home.
Use CPU only. Supply an empty destination path and set BROWSER to a
Chromium headless shell.

```bash
export CUDA_VISIBLE_DEVICES="" OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
export PYTHONPATH="$PWD:$PWD/tests"
python examples/plume-world/diagnose.py "$root" 9dbf8d65 "$out"
node examples/plume-world/check_viewer.cjs "$out/comparison.html"
```

Two restores of the project schema into separate empty databases
produced byte-identical scores and interactive pages from the same
saved files. A separate local implementation used the raw layer
weights, explicit periodic indexing and a padded stencil. It compared
384 family scores and 32 aggregate values. Maximum absolute difference
was 1.50e-7 or less. The private copy retains the calculation and data.

With CPU-only PyTorch, `python -m unittest -v test_tuldok_plume_world`
passed 17 tests in 75.547 s. The browser checks covered playback,
the shared history through step eight, the fork at step 48, all 12
scenes, the checkpoint table and four viewport widths. The original
quick comparison also passed the spatial check for all 48 rollouts.
