# Can the late veto beat equally frequent random skips?

**Yes for the countdown controller on these fits.** With the same
number of skipped thrusts, a random choice increased mean cost by
0.000671. The learned choice reduced it by 0.001349. The difference
favored the learned choice on 20 training seeds, favored random
choice on one and tied on 11.

We tested 32 pairs of policies on 512 fresh starts each. The
simulator first steers the vehicle for ten steps, then hands over
to the network with a zero clock for ten more. We ask the network
with a fixed late reading whether to veto the next proposed thrust.
Only the first veto of a nonzero command takes effect. Control
immediately returns to the zero-clock policy on the changed state.

## Which decision helped?

Each cell is the mean **cost saved** compared with leaving the
commands alone. A negative number means the vehicle did worse.

| What gets skipped | Constant training | Countdown training |
| --- | ---: | ---: |
| Uniform eligible starts, uniform step within each | −0.000509 | −0.000671 |
| Learned starts, uniform step within each | −0.000211 | −0.000443 |
| Learned starts and learned step | −0.000047 | +0.001349 |

For each countdown fit the lottery picks exactly as many starts
as the network did. Across all fits that is 7,850 skips among
15,421 eligible starts. Each eligible start gets an equal chance.
A vehicle that would thrust nine times has nine possible skip steps,
but no higher chance of entering the lottery than one with a single
thrust. We simulated every individual omission and calculated the
expected saving over all such draws. Every unselected start saves
zero. Both reflected versions of a start count together.

Keeping the starts chosen by the countdown network gained 0.000228
over the lottery. Choosing the step on those starts gained another
0.001792, about 89% of the total improvement in this order of changes.
The constant network also beat its own lottery but still lost a
little cost on average compared with leaving its commands alone.

## How does this fit the previous result?

The [transfer study](https://github.com/MrScripty/Tuldok/pull/685)
compared two learned vetoes on the same path. They often chose
different starts. When both chose the same start, moving between
their two selected times made little difference to the overall
mean. Here the alternative can be **any** proposed thrust on a
selected start. Replacing the chosen step with a random one was
costly even on the original panel. These comparisons answer
different questions.

This study cannot tell whether the useful decisions require the
vehicle state or whether a simple schedule would work as well.
The random control sees all proposed commands before it chooses.
This is an offline test of existing policies. Fresh starts test
the same fits again and provide no extra training seeds.

## Reproduce on CPU

Use the model family CPU environment in a trusted Tuldok checkout.
Set `root` to a clean recovery of the retained **Steering veto**
study at `f04c21d4` with its original fits and `base` to an empty
directory. The [protocol](../../../docs/plans/single-computer-ai-research/f13-steering-lottery.md)
describes the checks and the primary comparison.

```sh
export PYTHONPATH=. OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
d=examples/model-families/lottery
git -C "$root" switch -c study/steering-lottery
python "$d/add.py" "$root"
git -C "$root" add code/lottery_eval.py project/benchmarks/lottery.json
git -C "$root" commit -m 'Compare learned and random thrust omissions'
tu plan "$root/project" benchmarks/lottery --save-review "$base/review.json"
```

Check that only 64 evaluations are pending and no GPU work is planned.

```sh
tu build "$root/project" --review "$base/review.json" --evaluation-jobs 2
tu products "$root/project" --save-to "$base/outputs" --with-lineage
python "$d/verify.py" "$root/project" "$base/outputs" > "$base/report.json"
```

The last command also works on a clone of the retained lottery
bundle and its full export. The scores subset omits the parent
evaluations. Read `panels.fresh` for the primary comparison.
The combined benchmark has 1,024 cases and includes 512 old ones.
To verify agreement between two independent restores of the original
study, run `python "$d/verify.py" --repeat first.json second.json`
on both reports. A duplicate of one export fails the producer check.
