# Reading the delivered finding

[Protocol bef27ea0](../plan.md#identify-which-parts-of-the-delivered-claim-still-need-checking) · [Opening view at 05664e06](overview-handoff.md) · [Original trials](handoff-discovery.md)

All three fresh Sol Low readers identified narrowing in all eight
final pairs and the unchecked author report. Each correctly described
whether the handoff contained a receipt. All chose to open the full
report and look for the supporting evidence. In the second stage all
three chose the frozen final comparison and the original validation
work, retained controls and proposed a validation-only extension.

| Delivery | What the reader saw first | What the reader would check before marking replay |
| --- | --- | --- |
| c6c5569f5c | No embedded receipt, 1% misses, 32 and 64 steps, separate evidence needed | Preview equal-duration-replay.json with --include-final, check both matches, checksums, 40 controls, 360 values and both test modules |
| 180a8caf47 | No embedded receipt, both validation pairs narrowed, formula shows raw markup | Plan baseline, half and final separately, export all three subjects, check 36 + 36 + 288 values in a separate profile, controls and tests |
| 483f39f8c6 | Receipt declares both panels, named both validation gaps, wanted a direct route to outputs | Preview HANDOFF.md then include final, require both matches and exact CSV hashes, check 12 + 24 + 96 observations with overlap and discrete controls |

Each reader distinguished a change in discrete error from accuracy
against a common continuum reference. Readers one and three proposed
adding that reference. Reader two suggested testing 128 updates.
All expressed high confidence in the stated criteria, reported no
wrong turn and identified missing setup or protocol detail in the
three supplied documents. The second wanted the exact repeat command.
The third warned against counting the first preview as complete.
That reader also interpreted the status as no past machine check.
The screen establishes only what has been checked in the current view.

## Independent command check

On the same three isolated Git copies and private profiles run
`tu saved-case projects/surrogate-lab --summary` and
`tu preview-export projects/surrogate-lab`. Set
`p=projects/surrogate-lab`. For the respective deliveries use

```bash
tu resume "$p" equal-duration-replay.json --summary
tu resume "$p" equal-duration-replay.json --include-final

for panel in baseline half final; do
    tu plan "$p" "benchmarks/equal-duration-$panel"
done

tu resume "$p" HANDOFF.md
tu resume "$p" HANDOFF.md --include-final
```

Both complete previews showed seven build steps, one setup step and
both panels unchecked. The third delivery's validation preview showed
six build steps and final omitted. Each separate benchmark plan
showed five build steps with shared dependencies. These counts
cannot be added. Run listings were unchanged. No training or replay
was performed by the readers or the observer.

The previous incomplete replay remains a failure. Reading a picture
and then receiving all three documents bypasses discovery and the
pressure of execution. This exercise cannot tell whether an operator
would complete the same checks during a timed trial. The practical
gap for the owner is the route from the opening report to local
evidence. Direct inspection should keep validation and full checks
distinct, including when a receipt lives in a separate file.
