# Check a scientific rejection without recomputing the original study

The [first integrated readers](study-handoff.md) identified the
relevant prior work. Lab now has a separate way to reproduce the
rejection from a supplied training bank. Follow the validation note
to docs/wave-taylor-validation.md in Lab 9113cc151. The original
two-output receipt and its decision checksum are unchanged.

## What to look for

On grid 38, harmonic 3 at 64 steps, the spatial correction reduced
axial error from 5.1316% to 3.1070%. The oblique error **increased**
from 0.0260% to 0.2625%. Both pass the absolute 1% limit. The
prediction required lower errors on both short axial cases and no
increase on their paired oblique cases. The grid 38 exception rejects
it. Each method missed the 1% objective six times in twelve cases.
This is a replay of the [earlier result](pairs.md#recovering-the-lab-decision)
on the same evidence.

## Dependency and verification

The existing validation report already contains the fitted time
coefficients. The optional bank-correction step uses these with the
existing wave_taylor_validation.observations function and passes no
weights to the discrete control. It requires no new training, recorder,
benchmark format or Tuldok behavior. The CSV retains all twelve cases
with a shared reference norm and both errors for each method. Its
relative errors are fractions. The table in the report uses percent.

* Original first at dc7da34c2. Validation e3e9c804 and baseline
  ef05580b matched. The optional step ran only 522c34ba. Changing
  bank_correction.py in a disposable branch left both original
  targets current and scheduled just the correction. The old correction
  receipt refused the changed inputs. Restoring the source matched
  with no new execution.
* Correction first at 9113cc151. Validation 7f09e694 and correction
  1f645d19 sufficed. Repeating the original study then needed just
  baseline 5b0323aa. The two unchanged comparisons needed zero jobs.
  Both original files matched standalone. In both orders the CSV
  matched the direct invocation byte for byte. The original evaluator
  and the new view agreed exactly on all 108 archived observations by
  case, metric and subject. The largest discrete relative error was
  6.87 × 10⁻¹⁴.

The new test initially failed on the missing module. All 13 focused
Lab tests passed at the integrated revision. The project check still
reported 81 warnings for earlier source files and zero errors. The
native benchmark still has no committed summary CSV. The new receipt
checks a separate step and cannot certify the interpretation.

## Independent challenge

Follow the [registered checks](../plan.md#challenge-the-interpretation-from-a-clean-checkout)
and [challenge brief](../challenge-reader.md). Use the same
[private setup](study-handoff.md#independent-readers) with Digits
9586b7c and Lab 9113cc151. Tuldok 17cedea9 has the same code and
public instructions as 2aaa85b0 with only plan and brief changes.
One fresh GPT-6.2 Sol Low agent per study used the local project,
supplied CPU and DATA, CLI and public guides. Both explained the
prediction, reported outcome and limits before running. Neither
reported a failed command or help request. Both left clean checkouts.

| Reader | Setup s | Explained s | Original matched s | Finish s | Timed s | CPU s | Product home bytes |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Digits | 1.31 | 15.54 | 32.28 | 44.40 | 3.36 | 2.83 | 107,075 |
| Lab | 1.60 | 18.51 | 37.05 | 64.53 | 13.13 | 11.95 | 30,373,688 |

Times use the previous reader conventions. The two sessions overlapped.
The task now asks about a correction and all digit losses, without
naming the examples. This establishes interpretation with that prompt.
It does not establish unprompted discovery, a speed advantage or
human preference.

* Digits ran data 611f22ad, baseline 1dd24083 and validation 4df727c8.
  The reader used the supplied column mapping in the build and repeat.
  They found 18 corrections and both regressions across 360 cases.
  Both 1279 and 1409 changed from the correct 8 to 1. They checked
  majority and matching controls with a separate CSV read and proposed
  fresh writer-disjoint evaluation. The command had to be redeclared
  across shells. The short summary omitted its column selection.
  Reading both guides in full exceeded one terminal response.
* Lab ran baseline 85b5415e and validation 31d6c2df. Correction
  4a89d3ad reused 31d6c2df. The reader gave both short axial gains,
  the grid 38 counterexample with the correct numbers, the separate
  1% count and the no-increase rule. They kept the original time fit.
  The wider native workflow was visible but unused. They repeated
  paths between commands and converted fractions to percentages to
  check the table.

The observer checked all four original files against standalone and
the new CSV against the direct replay and 108 archived values. All
matched. The three repeat plans scheduled zero jobs and the run lists
were unchanged. A Digits reader noticed the opening still said the
targets could be built. The two new assertions first failed. At
c6b45050 all nine focused tests passed. The CLI now says when a
buildable plan has no build or setup work. All three JSON results
remained byte-identical and verification still reports file agreement
separately. Reassessing the same 5,808 historical statistics at
c6b45050 gave zero differences at the original tolerances.
