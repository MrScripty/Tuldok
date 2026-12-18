# Carry measured counts in the Git handoff

[Protocol d2690696](../plan.md#carry-a-checked-comparison-and-its-replay-scope-in-git) · [Original failures](checked-repeat.md) · [Ownership](../../../decisions/project-replay-coverage.md#share-measured-counts) · [Public instructions](../../../agent-workflows.md#hand-off-a-deterministic-comparison)

**The generated table would have shown 29/32.** This is a check of
the retained evidence. Whether a new author will share the table and
a new recipient will follow both replay instructions is still open.
Keep both original failures and the 1/3 score.

## Rehearsal on the second pair

Use the original author at Lab 758fe5e235. In a private directory
outside the worktree save the Markdown from the following command.

```bash
p=projects/surrogate-lab
tu handoff "$p" --validation benchmarks/equal-duration-baseline \
  --validation benchmarks/equal-duration-validation \
  --final benchmarks/equal-duration-final > "$out/HANDOFF.md"
tu resume "$p" "$out/HANDOFF.md" --summary
tu resume "$p" "$out/HANDOFF.md"
tu resume "$p" "$out/HANDOFF.md" --include-final
```

All three subjects used velocity_rel_l2. The two fits have an upper
limit of 0.01. The discrete control uses 1e-10. The baseline overlaps
validation. Do not add those cases twice.

| Panel | Time above | Spatial above | Discrete above |
| --- | ---: | ---: | ---: |
| Baseline | 2/4 | 4/4 | 0/4 |
| Validation | 3/8 | 8/8 | 0/8 |
| Frozen final | 12/32 | 29/32 | 0/32 |

The receipt equaled JSON evidence with the nine explicit selections.
Removing the counts gave the plain JSON receipt. The offline and
configured summaries agreed and labeled the counts unchecked. Editing
29/32 to 28/32 in the generated table caused offline refusal. A separate
claim in prose still needs review. In particular the half-step spatial
subtotal of 13/16 requires the project analysis. The table covers the
whole panel.

The recipient's later continuum experiment changed equal_duration.py.
Ordinary replay refused at 0c8a53141. The first listing attempt used
`--history`, which belongs to saved studies. Selecting the three
original plans from `tu runs "$p" --json` still refused under the newer
source. Preserve that refusal. Use a disposable copy of the recipient
database and a separate checkout at the original 758fe5e235. Rebind
only the copy. The 13 original run records matched exactly. Three
newer continuum runs are absent from listings at the older checkout
because it lacks that definition.

Repeat with `--from-plan` for the baseline and validation plans
(1732d48e and 4f34ad78 here) and include the final plan 18842b4a
only with `--include-final`. Supply full local plan IDs. Both profiles
matched six files and counts with three final counts omitted, then all
nine with zero jobs. The independent observation comparison agreed
on 72 validation and 288 final values. Run listings were unchanged
within each checkout. No new evaluation ran.

## Regression checks

The first tests caught the missing default counts and the late warning.
A subsequent validation study check failed because the draft added
counts after the study checksum. Evidence capture now finishes the
receipt before rendering the table or binding the study. One measurement
read serves each selected benchmark. Explicit counts stay strict.
An incomplete automatic count is omitted with a notice. Relative and
lower bounds remain separate. The reader checks marked rows in the
same scan as the receipt. Older notes without the table still load.

The wider development run passed 278 tests across build, CLI, replay,
history, notes, assessment, service, HTTP, Python and export suites.
After the checksum correction, 33 note tests, 44 replay, history and
export tests and three focused assessment, replay and HTTP checks
passed. These runs overlap. The retained regressions matched all
5,808 statistics and 25 objective lines.
