# One report, two ways to open it

In **Train**, choose **Open report** to browse the committed studies.
Select the question about absolute L2 error. Alternatively, expand
**Common continuum endpoint at 128 and 256 updates**. Its author
cited the exact validation study. **Open report ·** followed by
the question opens it directly. **Back to reports** returns focus
to the same button. Both paths leave the interpretation unchecked.

![The author's table and a direct action for its cited study](screens/continuum-link.png)

Select **Check validation study** to compare local files. The new
checkout shows a file match, different producing runs and unavailable
original run histories. The author’s checkout identifies the cited runs.
The Git summary is unavailable because this benchmark has no committed
summary. Its receipt and the local observations can still be checked.

![What matched and which producing runs were unavailable](screens/continuum-check.png)

## What the experiment established

At fixed duration on four grid-34 periodic waves, the time fit's error
against a common continuum endpoint **increased on all four**.
It stayed within 1% of the discrete stencil in all eight cases.
Agreement with the stencil alone cannot answer the continuum question.

| Mode | Time fit L2 at 128 updates | At 256 | Increase |
| --- | ---: | ---: | ---: |
| Axial × 1 | 1.113868 | 1.219380 | 0.105512 |
| Oblique × 1 | 0.328664 | 0.434070 | 0.105406 |
| Axial × 2 | 0.799157 | 0.886399 | 0.087242 |
| Oblique × 2 | 0.213584 | 0.285895 | 0.072311 |

The discrete solver's continuum error also increased on every mode.
Both independent discrete checks stayed below 2 × 10⁻¹⁴, within
the 10⁻¹⁰ tolerance. The spatial fit stayed invariant and missed
the 1% discrete threshold on three of eight cases. This deterministic
validation panel covers one grid, one original rate and two wavelengths.
The proposed next scientific test varies the grid at fixed wavelength
and duration. There is no new final claim.

## What traveled

[Registration 48e02767](../plan.md#carry-a-lab-benchmark-decision-through-a-fresh-handoff)
and [brief](../lab-recipient-brief.md). One fresh Sol Low participant
used public Tuldok 8b72aa03 with the installed CPU environment,
locked Cargo cache and a private profile, database and product store.
No navigation, implementation or scientific help was given.

1. Exported Lab db5ff74eb as a 9,200,616-byte current-tree bundle.
   Root 6aedf78 had the identical Git tree. Before running anything
   the recipient explained the narrower directional gap, zero joint
   passes on the original final and the quarter-step axial loss.
   They identified the changing discrete reference and the missing
   evidence of continuum accuracy.
2. The recipient replayed all 360 original observations, including
   the frozen final, and 72 from the two quarter-step implementations.
   All 15 counts matched. Strict narrowing held on 8/8 final pairs.
   The quarter-step implementations agreed on the same 36 observations.
   The new benchmark reused the recorder, training bank and two fits.
   Four dependencies, nine original subjects, six quarter-step subjects
   and three new subjects completed in 22 successful jobs out of 25 allowed.
3. The recipient committed protocol 91a2584 before evaluation abffccf,
   then report 72f9f52 and job-count correction 7d7a15d. Six files
   were added. No original changed. The author reported 12 passing
   tests, a roughly 70-second recorder build, a transient Git index
   lock, a search for a logs command resolved with the run inspector,
   and a shell quoting mistake corrected before the report commit.
4. Independently registered a scalar solution at d9329ce before
   inspecting new observations. The initial missing-row test exposed
   an unhelpful lookup error, now an explicit assertion. The audit
   at 8b92fa0 reads the fitted weights and computes the cosine mode
   amplitudes without importing the evaluator. Integrated the recipient
   first and the audit second in the separate local Lab snapshot
   **rc/continuum-study** at dc5ae19. The returned bundle is 9,216,883
   bytes. All three comparisons appeared in export review. Seven older
   cited revisions are unavailable in this snapshot. Preview also flagged
   81 project warnings and 66 summaries with missing source information.
   The original repository retains its history.
5. Cloned the verified bundle into a second clean profile. Preview
   showed five build steps and one environment connection, unknown
   disk and time estimates, and no final targets. After review,
   rebuilding only the new study ran four dependencies and three
   benchmark subjects. No previous campaigns ran. All 14 tests including
   the two audit tests passed. The two profiles used disjoint run IDs.

| Subject | Cited at abffccf | Rebuilt at dc5ae19 |
| --- | --- | --- |
| Discrete | 85ac8b75 | 39a3acde |
| Spatial | d141d9f4 | 86de4597 |
| Time | abdb2cc7 | f85df2e5 |

The independent scalar audit passed for both profiles. All 144
recorded values agreed exactly between the two runs. All four counts
matched, including two checks on the same discrete output. Unchanged
plans scheduled zero jobs. The returned Lab project contains the
full report under exp_common_continuum_87ccae32378a0284/README.md
and replay instructions in docs/common-endpoint-audit.md.

## Verify the handoff

In each trusted local checkout save the private run listing and
observation export as described in the Lab audit. Use separate
directories for the two sets of files. From Tuldok run

```sh
python3 -B docs/plans/finding/merged_study_check.py --continuum "$AUTHOR" "$REBUILT"
```

The [comparison harness](../merged_study_check.py) checks actual
products, producer references and counts. Without the flag it checks
the original and quarter-step panels. The two checks share the same
file and count rules.

[Report navigation registration b6bb9ddc](../plan.md#open-a-cited-report-from-an-experiment-note)
and [decision](../../../decisions/project-replay-coverage.md#open-a-known-report-or-let-the-reader-choose).
The [browser check](../continuum_study_check.py) first failed because
the cited report offered only a path. At fedf3fb7 both signed-in
profiles passed at 1366 and 480 pixels. Exercised the chooser, named
action, keyboard return and refresh. Neither opening checked evidence.
One explicit check agreed with Python. Run histories stayed unchanged.
Separate simulated note lists covered a missing study, images, code,
unrelated paths, fragments and external destinations. The two-study
Digits browser regression and 53 experiment-note and service tests passed.

The independent author succeeded once. Browser navigation was scripted.
This adds no matched productivity, fast-start or human preference result.
The next reader exercise should test whether a researcher can verify
one reported pair in the local benchmark and explain why the conclusion
differs from the passing discrete checks.
