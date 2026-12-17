# Did the two evaluations reuse training?

[Protocol 13d65a5e](../plan.md#verify-shared-fits-within-one-comparison) · [Reader brief e683229d](../shared-fits-brief.md) · [Decision and rollback](../../../decisions/project-history.md#compare-producers-within-a-selection) · [Interface](../../../contracts/script-v1.md#saved-study-history)

**Both implementations evaluated the same two fits.** In the
[combined study](delivered-experiments.md) at db5ff74eb they agree
on four validation waves. Agreement tests the implementations on
these inputs. It supplies no estimate of variability across training
runs and no new frozen result.

| Recorded input | Local run | Quarter-step results using it |
| --- | --- | --- |
| recipes/shear-grid | 072b3de4c14d4a6a84232261a5ae10ad | Both spatial subjects, direct |
| recipes/shear-grid-time | 557f046724434b57b168c19711a36a87 | Both time subjects, direct |
| datasets/shear-wave-v2-train | 03c65b44619240478d2308a1d5d33cf9 | All four fitted results, two steps upstream |
| steps/shear-wave-v2-recorder | 06b5a35c69d848e389038da6df9a954c | All four fitted results, three steps upstream |

Neither discrete control records input runs. Reused code and external
files can still matter. The original validation and frozen results
also use these fits. Run IDs refer to this isolated profile.

[Laptop evidence](screens/inputs-1366.png) · [Narrow view](screens/inputs-480.png)

## Repeat on the retained builds

On Overview select docs/quarter-step-validation.md under **Check
another receipt**. Check validation and expand **Inspect 4 shared
input runs**. For the original HANDOFF.md check validation and final.
From the same Git root compare the two reports with the local records.

```sh
tu resume projects/surrogate-lab docs/quarter-step-validation.md --json
tu resume projects/surrogate-lab HANDOFF.md --include-final --json
tu runs projects/surrogate-lab --json
```

The [signed-in check](../shared_fits_check.py) follows each recorded
recipe, data and solver edge in the independent run listing. It checks
the selected consumers, distances and controls, Python and CLI
results, and the expanded groups by keyboard. Each report makes one
resume request and opening the group issues no case query.
The [Digits check](../history_check.py) covers a single shared data
step in a saved study and an empty profile.

## Cost and compatibility

Run [selection_read_check.py](../selection_read_check.py) twice from
the retained Git root with the same interpreter and private profile.
Set PYTHONPATH to a separate application checkout at d3491c38 and
then 0b119070. The counts below were identical. This measures calls
to Project._execute, verified_files, tree_digest, _read_missing and
_observations during each Python resume. It measures neither elapsed
time nor physical disk activity.

| Report | Database calls | Verified files calls | Tree digests | Extra historical reads | Measurement reads |
| --- | ---: | ---: | ---: | ---: | ---: |
| Original | 51 | 9 | 5 | 0 | 3 |
| Quarter step | 51 | 6 | 5 | 0 | 2 |

Before this change neither result described overlap within its
selection. Each now identifies four shared inputs. The digests of
file evidence, coverage, assessments, receipt checks, counts and
state were unchanged. Both still plan zero jobs. All 360 original
and 72 extension rows matched.

Two new tests initially failed on missing chains and a missing
response field. The completed suites passed 34 replay, three history,
three paired history, eight shared input, eight case inspection and
two agent HTTP checks. All 18 workspace read tests passed. Twelve
focused checks passed again after integration. The historical check
preserved all 25 objective outcomes and 5,808 statistics.

## Independent review

Two fresh GPT-6.2 Sol Low readers used 0b119070 successively in
the [same private browser setup](selected-report.md) with the two
available files. Both identified the full IDs of both fits and the
bank, assigned the inputs to the correct subjects and distinguished
the discrete controls. Both rejected the claim of independent
training. Both proposed fresh training banks and refits with untouched
evaluation data. Neither reported help or prolonged waiting.

| Reader | Inputs | First to last input | Case requests | Successful receipt checks |
| --- | ---: | ---: | ---: | ---: |
| G | 12 | 34.98 s | 0 | 1 |
| H | 49 | 136.48 s | 6 | 0 |

G first opened a definition. After reading the handoff, G chose
the second file, checked all 72 rows and expanded the four shared
inputs before reading the selected note. Response headers arrived
after 0.46 s. G also found the common recorder and limited the
result to validation.

H tried the native selector by exact text, visited Map and System,
then opened review plans from Overview and used Back to reach each
benchmark. H independently traced the input history on all six
subjects. Four exact-text actions timed out. Train's **Open study
view** expects a saved CSV selection. H twice chose the quarter-step
receipt there and got two refusals. H could verify the current local
runs without verifying the handoff files. Only one reader found the
new comparison. Neither navigation time is a productivity measure.

## Return from Benchmarks

[Protocol b5698e86](../plan.md#check-the-return-from-a-benchmark) · [Browser check](../return_check.py) · [Ownership](../../../decisions/project-replay-coverage.md#return-to-the-handoff-after-navigation)

The browser driver available to H could click exact text but could
not select a native option directly or press the arrow keys. A
separate signed-in check used Alt+Down, Home, 27 Down presses and
Enter to reach the first quarter-step benchmark from the initial
selection. The title and selected ID both matched. The text-driver
timeouts alone are insufficient evidence of a broken selector.

At 0b119070 returning to Overview lost the checked file and the open
input list. At cd152bba the same steps kept the original expanded
result and time of verification. The return read the committed note
once and left the total receipt checks at one. A simulated session
replacement event and a separate changed revision response each
discarded the local selection. These controlled checks use a real
signed-in page with simulated invalidation, without changing the Git
checkout or exchanging credentials. The selected report, two-receipt
and shared input browser checks also passed. All 19 runs were unchanged.
