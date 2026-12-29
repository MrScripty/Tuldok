# Why did plume fits 227 and 233 behave so differently?

**Changing the initial weights reproduced most of the difference on
sharp plumes.** This held on both sampled training streams, even when
we reversed their common batches. The biggest change was in the
direct model's ability to recover gradient magnitude through density.

The [earlier comparison](https://github.com/MrScripty/Tuldok/pull/464)
picked out two extreme fits. On the same 64 sharp plume families,
the winner flipped on five families for seed 227 and 63 for seed 233.
That seed controlled both initial weights and sampling. We trained all
combinations to separate them. This is a diagnosis of these two fits.
It does not estimate how much variance initialization explains in
other seeds or models.

## Which factor moved the ranking?

A flip means JEPA has lower error when a readout learns gradient
magnitude and direct training has lower error when a readout learns
density and we calculate gradient magnitude. The target being scored
is always magnitude. Each family gets one vote after averaging its
two futures. Both inequalities have to hold on that same family.

| Initial weights | Sample stream | Sharp | Sharp reversed | Ordinary | Ordinary reversed |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 227 | 227 | 5 | 7 | 22 | 39 |
| 227 | 233 | 2 | 4 | 26 | 15 |
| 233 | 227 | 41 | 55 | 57 | 48 |
| 233 | 233 | 63 | 64 | 40 | 45 |

The [planned threshold](../plans/single-computer-ai-research/w48-crossed-seeds.md)
was an increase of at least 30 out of 64 at both settings of the other
factor, over half the original difference of 58.

* **Initial weights passed** on sharp plumes. Switching from 227 to
  233 added 36 and 61 flips at fixed streams 227 and 233. In reverse
  order it added 48 and 60.
* **Sampling did not pass.** Changing the stream at fixed initial
  weights changed the count by −3 and +22, or −3 and +9 in reverse.
  The interaction was therefore 25 families in the original order
  and 12 in reverse. The sampling effect depended on the weights.
* **Reversing order alone** added 2, 2, 14 and 1 in table order.
  That permutation preserved batch membership and repetitions.
  Other permutations could behave differently.

On ordinary plumes the initialization effects were +35 and +14,
the stream effects +4 and −17, and the interaction −21. In reverse
order these were +9 and +30, −24 and −3, and +21. Order alone changed
the counts by +17, −11, −9 and +5. Neither factor consistently met
the sharp-panel threshold here.

## Which model changed?

Mean relative errors in percent on sharp plumes, original order.
Lower is better. See [both widths, orders and unrounded gaps](jepa-crossed-seeds.csv).

| Initial | Stream | Learned JEPA | Learned direct | Via density JEPA | Via density direct |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 227 | 227 | 53.35 | 60.13 | 30.46 | 35.89 |
| 227 | 233 | 51.36 | 59.25 | 30.35 | 34.73 |
| 233 | 227 | 54.07 | 56.61 | 33.54 | 25.35 |
| 233 | 233 | 51.17 | 58.86 | 33.89 | 23.97 |

JEPA led on learned magnitude in all four rows. On the density route,
switching initialization improved direct training by about 10.5 and
10.8 percentage points. JEPA got about 3.1 and 3.5 points worse.
That moved the density-route lead from JEPA to direct. Both approaches
still scored much better with the supplied spatial calculation.

We varied the full initialization, including the direct model's
supervised head. We cannot tell whether its initial projection or
the backbone caused the large direct-model shift. A useful next test
would independently transplant the head and backbone at **step zero**
on identical batches and follow the first updates. The existing
[spatial probes](jepa-spatial-access.md) address information available
after training. They cannot answer that initialization question.

## Reproduction

Freeze d97fa075 preceded training. Generator 73a53466 created study
5ea2bf47. Use the [replication environment](../../examples/plume-jepa/REPLICATION.md#run-the-study)
with one CPU thread per trainer and an empty project destination.
Use a separate database and product store for a replay.

```sh
export PYTHONPATH="$PWD" CUDA_VISIBLE_DEVICES=''
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
root="$HOME/plume-crossed"
python examples/plume-jepa/prepare_readouts.py "$root" --crossed-seeds
git -C "$root" init
git -C "$root" add code project
git -C "$root" commit -m 'Cross initial weights, training windows and shared batch order'
python -m tuldok_project connect "$root/project" python "$(python -c 'import sys; print(sys.executable)')"
python -m tuldok_project plan "$root/project" benchmarks/test --save-review "$root-review.json"
python -m tuldok_project build "$root/project" --review "$root-review.json" --recipe-jobs 2 --evaluation-jobs 2
python -m tuldok_project products "$root/project" --save-to "$root-outputs"
python examples/plume-jepa/verify_crossed.py "$root-outputs"
```

For the wiring check add `--quick` to both example scripts. For the
full audit pass `--original` with the matching W19 export. On a fresh
build of the cloned study add `--study` with the first W48 export.

Each of three builds on December 29, 2026 recorded 33 successful
runs, then planned zero launches. The full build took 154 seconds
and replay took 159, including launch overhead. The quick verifier
initially assumed nine possible starts per branch. Training actually
uses 49 frames and 41 possible starts. Correcting the verifier
recovered the original hashes without retraining.

The verifier reconstructed initial backbones, ordered windows,
common prefixes and sorted batches. The four original diagonal models
matched W19 tensors and forecasts exactly. NumPy refit both readouts
on the same frozen forward pass and checked 12,288 scores per full
build at 1e-9 absolute and relative tolerance. A clean clone with
fresh storage reproduced every tensor, field and decision. The
private jepa-crossed-seeds-2026-12-29 collection retains the Git
bundles, exports, individual family IDs, checks and source.
