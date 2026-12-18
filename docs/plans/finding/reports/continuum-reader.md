# Challenge a passing solver check

**Both readers rejected the proposed conclusion.** For the same
multiplier-2 oblique wave, the time fit's absolute error rose from
0.21358427005809447 at 128 updates to 0.28589538376320217 at 256.
That is an increase of about 0.07231 field L2 at equal duration. The
passing 1% test compared the fit with a different discrete reference
at each cadence. It could pass while the error against a common
continuum endpoint increased.

[Study and independent calculation](lab-recipient.md) ·
[Brief](../continuum-reader-brief.md) ·
[Registration 0e304a64](../plan.md#trace-one-reported-error-pair-to-local-benchmark-evidence) ·
[Decision](../../../decisions/project-replay-coverage.md#identify-the-observations-in-the-ranked-case-list)

## Try the comparison

1. On Overview open **Experiment notes**, expand **Common continuum
   endpoint at 128 and 256 updates** and follow **Open report** with
   the question about the time fit. Check the validation study.
2. In Train inspect the benchmark and choose **Shear grid time**.
   Select the absolute L2 error against the continuum endpoint.
   The ranked cases show the producing run. Look for
   `n34-m2-a11-oblique-128` and `n34-m2-a11-oblique-256`.
   Read both values before interpreting the sign of the change.
3. Return to **Train** and expand **Sources and runs**. On the
   fresh checkout the local time run is f85df2e5 at dc5ae19.
   The author cited abdb2cc7 at abffccf. The checked local run is
   the one in the ranked list. The original run history is unavailable
   here. Independent production cannot be inferred from matching files.

![Local time-fit errors and run identity in the case inspector](screens/continuum-cases.png)

## Observed readers

Two fresh GPT-6.2 Sol Low agents used the same guarded browser,
public guide for each revision, seven-run recipient profile and Lab
dc5ae19. They had five minutes or 45 browser inputs. No operator
help, builds, final checks or writes occurred. Neither saw the other's
work. The two input counts include page reads and failed actions.
Each also read the guide once.

| Evidence | A at 9e030ab8 | B at dbb07b48 |
| --- | --- | --- |
| Found and checked | Train chooser, README link | Overview notes, README link |
| Local absolute errors in field L2 | 0.214 → 0.286 | 0.21358427005809447 → 0.28589538376320217 |
| Reported increase | 0.072 locally, 0.072311114 from author | 0.0723111137051077 locally |
| Returned and identified both time runs | Yes | Yes |
| Explained discrete versus common reference | Yes | Yes |
| Next test | Refine grid at fixed wavelength and duration | Same proposal and reason |
| Browser inputs | 28 including two timeouts | 14 including page reads |
| Report checks and ranked reads | One each | One each |

A first opened an older handoff. Both attempts to select one row
by exact label timed out in the text-driven browser. The row included
both a duplicated ID and its formatted score. The list already showed
the rounded values. Only the author's text gave A more digits.
B filtered a long Overview, read the full precision of both measurements
in the list and used the run comparison before returning to the report.
B estimated 13 inputs. The recorded count is 14. B did not need to
click an individual case. The script tested that interaction separately.

Both reported high confidence in the local pair. Both recognized the
missing original histories and absent prediction trace. Only the
requested pair was independently read in this exercise. The
[scalar audit](lab-recipient.md#what-the-experiment-established)
covers all four modes. Both readers suggested testing whether spatial
and temporal errors offset one another on finer grids. This proposal
also appears in the author's report. These two observations cannot
establish a productivity advantage or human preference.

## Verification

The [signed-in check](../continuum_study_check.py) first failed on
missing run identity. The next attempt exposed a drawer covering the
case list at 480 pixels. Both profiles passed on the integrated revision
at 1366 and 480 pixels. The full group key reached the service after
selecting the shorter label. A simulated replacement producer with
identical values prompted a fresh check. The original report still
showed the previous local run. The seven runs remained unchanged.

[See the case list with the drawer below it](screens/continuum-narrow.png).
Eight case inspection tests and four browser scenarios passed,
including repeated IDs in separate groups, missing values, paging
and delayed recovery. JavaScript syntax checks passed.

At dbb07b48, reassessment of stored Lab 2ef6603ae and text b959669
products found zero differences in 594 shear, 234 transfer, 3,186 wave,
12 text and 1,782 equal-duration statistics. All seven JSON assessments
including tolerances and 25 objective outcomes equaled the previously
retained results. No historical training or evaluation campaign ran.
