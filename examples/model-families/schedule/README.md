# Would a simple schedule steer just as well?

The countdown policy benefited from **which start got which skip time**.
In this simulator, always skipping the last thrust made the average
result worse. Even the best fixed target selected after seeing all
the costs fell short of the learned decision.

We kept the starts the policy chose in each fit. We changed only
the time of the one omitted thrust. The zero-clock controller took
over again at the next step on the changed trajectory. The
[earlier experiment](https://github.com/MrScripty/Tuldok/pull/687)
explains how the late clock reading triggers a veto.

## The same commands can require different decisions

Consider two of the 512 new starts for countdown seed 202. The original
commands were identical. Both used positive thrust on the first step,
coasted seven times, then used negative and positive thrust. The table
shows cost saved relative to leaving the commands alone.

| Case | Starting position | Velocity | Skip first | Skip ninth |
| --- | ---: | ---: | ---: | ---: |
| pair-425 | +0.02859 | −0.04625 | **+0.013675** | −0.000331 |
| pair-433 | −0.06273 | −0.03056 | −0.009479 | **+0.000108** |

Bold marks the policy's choices. Reversing those two decisions hurt
both starts. We chose this example after inspecting the results to
illustrate the mechanism. The first vehicle is already moving toward
the origin. The second is moving away. Their positions, velocities
and subsequent feedback all differ. This pair cannot establish which
of those differences caused the network to act differently.

## Results over all 32 training seeds

Each entry is mean cost saved, including zero for every unselected
start. Larger is better. Reflections count with the original start.

| Timing rule | Countdown training | Constant training |
| --- | ---: | ---: |
| Uniform over available thrusts | −0.000393 | −0.000214 |
| First thrust | −0.000358 | −0.000342 |
| Last thrust | −0.000418 | −0.000222 |
| Best fixed target for each fit | +0.000052 | −0.000104 |
| Redistribute times among identical thrust opportunities | +0.000161 | −0.000090 |
| Learned timing | **+0.001333** | **−0.000057** |

A fixed target uses the nearest actual thrust, with ties going
to the earlier one. Even with hindsight the best of ten targets
lost to learned timing on 17 seeds, won on three and tied on 12.
On ten seeds the countdown network never skipped a thrust.

Redistributing the learned times preserves both the timing histogram
and the exact steps when a thrust is available on each path. Among
7,833 selected countdown starts, 5,217 could receive another time.
Learned timing beat this control on 18 seeds and tied on 14. This
rules out a preference for certain steps alone as a full explanation
on this panel. Both controls use information from the future.

## Exploratory check after seeing the results

We then required identical **signed** commands on all ten steps.
That left 2,770 starts with an alternative time. The mean advantage
over redistribution was +0.000528 across all starts. All 18 seeds with
a possible swap favored learned timing on average. In 10,187 of the
23,617 within-fit pairs with different skip times, both original skips
saved cost and both swapped skips increased it. This happened on 17
seeds. Pairs can share starts and one seed contributed 5,230 pairs.
The pair count describes opportunities in these trajectories. Use
training seeds for comparisons across fits.

A useful next test would vary position and velocity independently
while holding the proposed thrust fixed. The results here leave open
whether a simpler state-dependent decision would recover the benefit.

## Replay on CPU

Use a clean recovery of **Steering lottery** at 003ccdf9, the original
fits, and the CPU model family environment. Set root to its checkout
and base to a fresh directory outside it. Run from the Tuldok repository.

```sh
export PYTHONPATH=. OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 CUDA_VISIBLE_DEVICES=''
d=examples/model-families/schedule
git -C "$root" switch -c study/steering-schedule
python "$d/add.py" "$root"
git -C "$root" add code/schedule_eval.py project/benchmarks/schedule.json
git -C "$root" commit -m 'Test fixed schedules and time assignments'
tu plan "$root/project" benchmarks/schedule --save-review "$base/review.json"
```

Confirm the pending work consists of 64 CPU evaluations and no fits.
Then build and verify the complete copy.

```sh
tu build "$root/project" --review "$base/review.json" --evaluation-jobs 2 --yes
tu products "$root/project" --save-to "$base/outputs" --with-lineage
python "$d/verify.py" "$root/project" "$base/outputs" > "$base/report.json"
python "$d/swaps.py" "$base/outputs" "$base/report.json"
```

For an existing full export use the final two commands alone. The
smaller scores folder omits the earlier lottery evaluations used to
check fit identity. Compare independent reports with
`python "$d/verify.py" --repeat first.json second.json`. The
[protocol and verification record](../../../docs/plans/single-computer-ai-research/f14-steering-schedule.md)
identify the controls selected before scoring.
