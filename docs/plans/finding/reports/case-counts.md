# Check reported counts against the measured cases

[Protocol aab22538](../plan.md#check-a-reported-count-against-measured-cases) · [Desktop checks 1d87ed85](../plan.md#show-count-checks-on-the-saved-study) · [Implementation 7c3a8c7d](../../../contracts/script-v1.md#record-a-case-count)

**Both stores caught 28/32 and measured 29/32.** The [original
delivery](panel-repeat.md) still fails. Its nine files reproduced.
Its receipt contained file identities alone. The author wrote 28
in prose despite a machine report listing 29 misses. The recipient
ran the scorer and left the error in place.

## Replay the same data

Keep the author at 65181ea6b and recipient at c811a182e in their
separate private profiles and product stores. With the updated
offline tool, use a fresh private path for COUNTS. From the author's
code root in Bash run

```bash
p=projects/surrogate-lab
args=()
for part in validation-original validation-half final
do
    name="equal-duration-$part"
    flag=--validation
    if [[ $part == final ]]; then flag=--final; fi
    args+=("$flag" "benchmarks/$name")
    for subject in spatial time
    do
        args+=(--count-above "$name" "$subject" velocity_rel_l2 0.01)
    done
done
tu evidence "$p" "${args[@]}" > "$COUNTS"
```

The receipt, excluding its six new count records, equaled the
original notes/equal-duration-replay.json object. Use the author's
new receipt in both profiles. With the same project path run
`tu resume "$p" "$COUNTS" --json` and repeat with `--include-final` for
authorized replication. Count the distinct case IDs with velocity_rel_l2
strictly greater than .01 directly in each selected values.json.
The case IDs were unique within each subject and metric.

| Panel | Spatial | Time |
| --- | --- | --- |
| Original validation | 4/4 | 2/4 |
| Half-step validation | 4/4 | 1/4 |
| Frozen final | 29/32 | 12/32 |

Direct counts and replay agreed in both stores. Validation alone
returned four matches and two omissions. Full replay matched all nine
files and six counts. The author used the nine cited runs. All nine
recipient runs were different. In a private copy change only count
on the final spatial row to 28. Both full replays exited 1 and
returned a different count, measured 29 of 32, alongside matched
files. Each plan scheduled zero jobs. The before and after run lists
were identical and both checkouts remained clean.

## Shared checks

Assessment owns completeness, pairing and the inclusive upper bound.
Replay owns the receipt and decides which selected counts can be
checked. The CLI, agent, script and desktop show the same checks.
See [ownership and rollback](../../../decisions/project-comparison-reads.md).
Counts do not establish the choice of threshold, the research claim or
the correctness of prose. Cite the structured record directly. No new
agent or timing trial was run for this change.

Three initial tests failed because the Python argument was absent.
The first paired history check found a missing field on both sides.
After correction the history test passed. The development runs covered
66 replay, assessment and history tests, 77 HTTP, service and Python
tests and 46 study, history and export tests. The six focused checks
passed together after the presentation changes. The assessment test
observed one status check and one case read for the combined objectives
and counts. Coverage includes missing and duplicate cases, nonfinite
values, a boundary value, a wrong denominator, damage and earlier runs.

Use [the desktop check](../count_check.py) with a temporary BuildCase
and its signed-in Overview. The fixture deliberately miscounts one
rule before binding the study. Enter opened the check with one request.
Python and the desktop agreed on both counts with unchanged run history.
[1,366 pixels](screens/counts-1366.png) · [480 pixels](screens/counts-480.png).
The committed tool repeated both store and desktop checks and matched
all 25 earlier objectives and all 5,808 statistics at unchanged tolerances.
