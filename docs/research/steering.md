# Why did a countdown help a steering policy even when we froze the clock?

A point mass can thrust left, coast or thrust right. It pays for distance
from its target, speed and effort. A neural policy trained by reinforcement
learning makes the decisions. We asked whether showing it the time left
would help it stop.

**A fixed late reading changed when the policy coasted.** On the tested
controllers, choosing when to skip thrust accounted for much of the
benefit. Giving the policy accurate time throughout the rollout was
less useful than we expected. This finding concerns one simulator and
the policies we trained in it.

## How the explanation changed

1. **The average concealed reversals.** In [F4](../../examples/model-families/time/),
   the countdown reduced mean cost over the last ten commands by 12%,
   but only eight of sixteen training pairs improved. In
   [F5](../../examples/model-families/sources/) we varied initial weights,
   starting states and sampled actions separately. Changing any one
   could reverse the winner.
2. **Timing and training had different effects.** With weights fixed,
   [F6](../../examples/model-families/horizons/) found that freezing the
   clock at −10/19 improved 50 of 64 countdown policies. In a fresh
   training experiment, [F7](../../examples/model-families/timing/)
   gave every controller zero at evaluation. Countdown training won
   16 pairs and lost 16. [F8](../../examples/model-families/reflection/)
   found that enforcing left-right symmetry helped both groups.
3. **We separated coasting from direction.** In
   [F9](../../examples/model-families/coasting/), letting the fixed
   late reading decide only whether to coast cut countdown-trained
   cost by 22.93%. Letting it choose only the thrust direction increased
   cost by 0.38%. [F10](../../examples/model-families/feedback/) showed
   that the next corrective command mattered. [F11](../../examples/model-families/swap/)
   and [F12](../../examples/model-families/veto/) exchanged controllers
   and tested whether a decision to skip one thrust transferred to
   another controller's path.
4. **Which thrust mattered.** On these countdown policies,
   [equally frequent random skips](../../examples/model-families/lottery/)
   increased average cost. Even a [fixed schedule chosen in hindsight](../../examples/model-families/schedule/)
   fell short of the learned rule. Disturbing [position](../../examples/model-families/cues/)
   cost more than disturbing velocity. The effect persisted after
   [matching perturbation distances](../../examples/model-families/scale/).
   This tests sensitivity at the decision. It leaves open how the
   network encodes position.

## When a seemingly better choice backfires

[F17](../../examples/model-families/online/) asked whether the controller
could recognize another chance to coast as it drove. On 2,048 fresh
starts per fit, [F18](../../examples/model-families/lookahead/) compared
a one-step rule with simulating one additional command. Relative to the
original rule that can skip one thrust, the count of countdown policies
that got worse fell from ten to three out of 32.

[F19](../../examples/model-families/tail/) asked how much of
the loss was already unavoidable after those two commands. We took 618
losses from five deliberately selected fits and gave each competing path
its own cheapest possible ending. **452 remained losses and 166 reversed.**
Those counts diagnose selected failures. They cannot estimate a failure
rate on new controllers.

For fit 224, only 14 of 114 losses persisted. For fit 228, 304 of 335
persisted, yet most of the mean disadvantage disappeared. A count alone
would hide how much room remained to reduce the cost. Choosing the path
with the cheapest possible finish then handing control back to the
learned policy made the average result worse on all four countdown
panels.

## Is the controller worth simulating for two more commands?

**Predicting the controller's response helped.** In
[F20 · Steering depth](https://github.com/MrScripty/Tuldok/pull/719),
all 24 newly trained countdown policies reduced mean cost when the
forecast grew from two commands to four. Giving the simulator the
same horizon but assuming the controller would simply coast for
the extra two commands made mean cost worse. That control suggests
that predicting the next corrective actions mattered.

[F21 · Steering packing](https://github.com/MrScripty/Tuldok/pull/724)
ran the same forecasts with fewer network calls. Batching kept
every command and cut four-step CPU time by about 29%. Four steps
still took 41–42% longer than two with both implementations batched.

We then asked which decisions deserved extra work. On fresh starts,
[F22 · Steering margin](https://github.com/MrScripty/Tuldok/pull/725)
extended the closest quarter of decisions at each tick, rounded down.
These were decisions where the predicted costs of coasting and applying
thrust were similar. This recovered 49.29% of the full improvement,
just short of the 50% target, on 24.28% of the extra network inputs.

**Counting inputs overstated the time saved.** In
[F23 · Steering latency](https://github.com/MrScripty/Tuldok/pull/727)
the same rule still made 79% of the additional calls. It saved 7–8%
of elapsed CPU time against full depth, missing the 10% target.
Extending every decision in batches of four or more and skipping
smaller batches retained 99.41% of the mean benefit at a 6% time
saving. Eight controllers lost ground against full depth. We chose
that rule after seeing the timings. It needs new validation starts.

## Which studies trained new policies?

Open **Research library** in the Map and search for **Reinforcement
learning**. Search for “forecasts actually save time” to find the latest
timing analysis. Follow **Study family** to “Which steering decisions
deserve extra predictions?” and select a recorded evaluation. Its
**Subject model** leads to the training run in Steering depth.
Steering packing sits between those studies in the family tree
because it changed how we computed a forecast, without training a
new controller.

| Study | Training runs used | What changed |
| --- | ---: | --- |
| [F3](../../examples/model-families/steering/) | 2 | Rebuilt the original control fits from Small research experiments and evaluated them against stronger controllers. |
| F4 | 32 | Trained 16 pairs from scratch. |
| F5 and F6 | 128 | F5 trained two policies per cell in a four-by-four-by-four design. F6 evaluated those same runs. |
| F7 | 96 | Trained countdown, zero and shuffled inputs at 32 fresh seeds. |
| F8 through F18 | 64 from F7 | Reused the same 32 countdown and zero pairs. Each study added 64 evaluations. |
| F19 | 64 from F7 | Analyzed the existing F18 scores and added no training or evaluation runs. |
| F20 | 24 | Trained fresh countdown policies and compared forecasts on the same starts. |
| F21 | 24 from F20 | Timed implementations against F20's existing evaluations. |
| F22 | 24 from F20 | Kept the original fits and added 24 evaluations on new starts. |
| F23 | 24 from F20 | Timed policies using F22's exports and recorded an exploratory comparison. |

F3 through F23 are **21 follow-ups**. On January 1 we checked all 21 Git
parents and Map links. Across the original exports we found 1,424 distinct
product run IDs including 282 fit IDs. The F18 folder alone contained
896 products because it also carried earlier work. Counting those files
as independent fits would overstate the evidence.

The F19 replay of F18 had 128 different run IDs. All 64 evaluation trees
matched their originals byte for byte. The 64 fits matched on model
weights, training trace and step-180 checkpoint state. Their full
directories differed, including timing and resource records. The replay
checks reproduction and contributes no new independent seeds.

The F20 replay trained 24 new copies with matching weights, traces and
checkpoint states. The F22 replay used the original F20 run IDs with
24 distinct score IDs. Both sets of scores matched their originals
byte for byte. The F21 and F23 timing records point to the exact fit
and evaluation IDs for each export. Timing repetitions add no fits.

### Verify the retained collection

The [record](../plans/single-computer-ai-research/steering-lineage.json)
pins the original inventories and Git revisions. From the repository
root with the offline Python environment, give the
[checker](../plans/single-computer-ai-research/steering_lineage.py)
the folder containing the Map, model-families Git repository and
Reinforcement learning exports.

```sh
PYTHONPATH=. python docs/plans/single-computer-ai-research/steering_lineage.py \
  "$HOME/Documents/Tuldok Research"
```

This read-only check requires the retained January 1 branches and
exports. For a new collection start with the
[model-family instructions](../../examples/model-families/) and
follow the linked experiments. New runs will have different IDs.
