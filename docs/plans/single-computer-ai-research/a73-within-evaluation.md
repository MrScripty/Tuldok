# A73 · Find the starts that made a controller worse

## Protocol before implementation

At e1756b8a the saved case reader requires two different subjects.
The steering experiment records comparable policies in one evaluation.
An aggregate fit loss and a rank across training arms cannot identify
which starting states account for that loss.

Extend compare-saved-cases and its Python v1 descriptor with an explicit
baseline metric in place of a baseline subject. Keep all existing report
formats. Check direction and units, case and group coverage, missing
values, ties, limits, averaging and traces. Check one evaluation once
against its saved identity and historical definition. Refuse ambiguous
requests, changed evidence and invalid pairings. Keep fit verification
separate. Test the CLI including incomplete coverage and discovery.

On the two F18 exports rank lookahead against cheap for countdown fits
202 and 228, and against intact for 208, 214 and 224. Check every case
against ten-step cost replay from saved initial states and commands.
Expect a negative mean in each comparison and identical ranks on the
second copy. Compare counts and the 20 worst cases, including group,
sign and order, with the recorded scores. For each worst case identify
the first different command and separate savings over that command
and the next from all later costs. These are selected examples on
previously inspected trajectories. Make no new generalization claim.

Run offline on CPU with hidden CUDA, one numerical thread, at most
four logical CPUs and 4 GiB. Keep the study archives unchanged.

## Mechanism check before replay

The first CLI read of 228 returned 335 worse, 180 better and 1,533
ties, matching the expected counts. The worst three cases had lower
savings by about 0.011 each. Before inspecting commands, add a
controlled replay. After the first differing command and its successor,
make both trajectories follow the same remaining commands. Do this
twice, once with each recorded suffix. Compare both contrasts with the
actual one and count how often each removes the loss. A loss that
survives both controls can arise from the states at the two-step
boundary alone. A reversal under both controls implicates later action
differences. Report mixed results separately. Use float64 simulation,
check the original savings within 1e-5 of stored float32-derived values,
and count contrasts within 1e-8 of zero separately. Include all affected
starts and show the exact worst example. Crossed actions are simulator
interventions, not outputs of a policy responding to the crossed state.

## Results

**Some losses survive identical later commands. Others depend strongly
on which commands follow.** We compared the two-step rule with the
one-step rule on fits 202 and 228 and with the original veto on 208,
214 and 224. Each row uses 2,048 starts. Reflections and recovered
copies do not increase that count.

| Fit | Baseline | Worse | Better | Tied | Lost with either common suffix | Changed sign between suffixes |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| 202 | One step | 154 | 122 | 1,772 | 128 | 26 |
| 228 | One step | 335 | 180 | 1,533 | 186 | 149 |
| 208 | Original | 6 | 16 | 2,026 | 1 | 5 |
| 214 | Original | 9 | 2 | 2,037 | 1 | 8 |
| 224 | Original | 114 | 62 | 1,872 | 6 | 108 |

The final two columns classify the losses only. None of the 618 losses
became gains under both controls or fell within the near-zero band.

For fit **228** at `p717203-286`, the one-step controller coasted
then thrust. Lookahead thrust then coasted. It saved 0.000506 in those
two commands but lost 0.011988 later. Giving both paths the one-step
controller's eight remaining coasts left a loss of 0.014728. Giving
both the lookahead ending, six coasts then opposing thrusts, left a
loss of 0.011643. The earlier thrust changed the state enough to hurt
under either continuation. Changing the later actions was unnecessary
for this loss.

For fit **224** at `p717202-29`, the two-step rule saved 0.001912
early then lost 0.011306. With the original controller's suffix it
lost 0.217383, while with its own suffix it gained 0.281852. The
sign depends on the continuation. Copying a long sequence of commands
onto a different state can itself be costly. These controls test
sensitivity to later corrections. They do not say which actions a
better feedback policy would choose.

Fit **208** lost on average despite winning 16 of its 22 changed
starts. Its biggest loss came from delaying the second command by
one step, followed by seven identical coasts. Ranking the cases makes
the magnitude visible alongside the win count.

## Reproduction

Use the [F18 study](https://github.com/MrScripty/Tuldok/pull/707)
and its separately recovered replay, both at project revision db771a97.
Give each copy a Git checkout under `workspace` and a full export under
`outputs`. From the Tuldok checkout, set `archive` to their parent.

```bash
export PYTHONPATH=. CUDA_VISIBLE_DEVICES='' OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
python -m tuldok_project compare-saved-cases "$archive/study/workspace/project" \
  "$archive/study/outputs" lookahead timing-clock-228 lookahead --baseline-metric cheap --limit 3
python docs/plans/single-computer-ai-research/a73_replay.py "$archive/study" "$archive/replay"
```

The [replay](a73_replay.py) checks the saved input trees separately
from ranking the evaluation and requires agreement between copies.
The [results](a73-results.json) include the first 20 cases by rank
and the worst command sequence per fit. Where fewer than 20 starts
regressed, ties fill the remaining ranks.

## Verification record

On 1 January 2027, Tuldok 5f56e658 with Python 3.12, PostgreSQL 16
and CPU-only execution passed 89 saved case, condition and offline
evidence tests. The new test initially failed on the missing option.
A subsequent fixture omitted a run from its inventory but left the
directory in place. Removing that unrelated run from the fixture
and correcting the disposable database port resolved the setup
errors. The suite includes a real transferred project. The steering
CLI check used two different evaluation IDs and matched the Python
ranks on both copies.

The five comparisons covered 10,240 start and fit combinations per
copy. All scores matched the independent simulation within tolerance.
All counts, returned ranks and replay results agreed across copies.
Both source exports passed their stored checksums. Nothing trained
or rebuilt. An isolated checkout combining this code with main at
ce53caa1 and the two comparison changes at 536ba7b5 and 1414c32a
passed 93 offline tests and reproduced the same replay output byte
for byte. The branch remains independent of those proposed changes.

This checks a diagnosis on selected examples. It leaves the cost of
diagnosing an unfamiliar model and the separate reference project
comparisons open.
