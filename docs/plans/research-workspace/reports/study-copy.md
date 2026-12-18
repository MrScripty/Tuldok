# Study copying and source review · 15 December 2026

The independent review reported a successful build with different inputs.
I reproduced the failure in the 43ff163a desktop, then ran the same
review script and a permanent regression through the corrected desktop.
The controlled evaluator uses the length of the supplied argument plus
the parity of the seed as its prediction. Each of two subjects has six
cases. The original and copy must agree exactly on each absolute error.

| Evaluator input or result | Original | Copy at 43ff163a | Copy at 7cb42ecb and 9305806f |
| --- | --- | --- | --- |
| First subject argument | `""` | `"fit-a"` | `""` |
| Second subject argument | `"first\nsecond"` | `"firstsecond"` | `"first\nsecond"` |
| Seed | 9007199254740993 | 9007199254740992 | 9007199254740993 |
| Temperature | 1.0 | 1 | 1.0 |
| Errors different from original | — | 12 of 12 | 0 of 12 |

The line break is shown in JSON notation. An omitted argument uses the
subject ID. A supplied empty string stays empty. The browser now reads the
original definition text before converting numbers. If it lacks exact
number support, it explains how to continue and refuses the numeric copy.
Recording a finding uses the same number handling. Existing definitions
stay as saved. If a study was derived with an earlier version, compare
its controls with its parent before relying on it.

## How to repeat

Follow the [offline setup and GUI checks](../../../researcher-quickstart.md).
Use a separate home, product directory and disposable PostgreSQL cluster
for each run. Tests used Linux CPU, Tk, Xvfb and Chromium. The copy and
Lab feedback checks used 1366 × 768. Replays used 1640 × 980.

1. Run [the author tests](../../../../tests/test_project_author.cjs)
   with Node supporting JSON source text and raw JSON. These cover both
   blank choices, command token boundaries, nested numbers, large counts
   and limits, edits and refusal without browser support.
2. Run [the desktop regression](../../../../tests/study_copy_gui.py).
   The test creates a local Git fixture before authoring. Branch study,
   Keep and Save create an untouched copy and a runnable one. The latter
   changes only the literal result ID in the command. Both have their own
   title and description. The test redraws the controls, compares saved
   definitions, commits, closes and reopens, builds, inspects both sets of
   criteria and records a finding. Python checks the parent bytes, saved
   definitions including tolerances, actual arguments and settings, and
   errors by subject and case. Timing is excluded.
3. Run [the feedback journey](../../../../tests/research_workspace_gui.py)
   on a fresh Lab checkout at 8d22ea4a. After a real build, the researcher
   traces a missed case, returns to its source and saves a copy. All three
   subjects, two metrics, four objectives, twelve cases and other controls
   matched the parent. The parent stayed byte-identical. The registered
   234 statistics matched even though five cases missed the accuracy target.
4. Replay the original project exports. The text check also switches to
   Table view while a source is open, visits both sides of the comparison
   and confirms that an explicit close survives switching back.

## Observed failures and scope

The first fixture setup used the Lab interpreter, which lacked the required
jsonschema 4.26.0. Repeating with Tuldok’s interpreter exposed the twelve
changed errors. The first correction restored the errors but inserted an
empty units field where none existed. The saved-definition check caught
this. The corrected form keeps both absence and explicit empty units.

At 7cb42ecb the published text statistics matched, but the recipe button
became hidden before the test could follow it. A Table view redraw also
closed that source list. The test failed before the change and passed at
9305806f. Source expansion now follows the inspected case, group and run
IDs. The precise trigger of the first redraw was not established.

The Lab snapshot at d9f09a2f matched the three new wave studies. Extending
that run to shear-resolution-v2 produced a successful build and an
unavailable comparison because the snapshot lacks the cited producer
history. That attempt stopped there. Use the full export for older work.
The snapshot result is excluded from the full-history counts.

## Verification record

The retained fix/study-copy-controls branch ends at 7cb42ecb. The
source review fix follows it at 9305806f. Both are local descendants of
rc/researcher-feedback at 43ff163a. A new checkout and offline installation
of each application revision passed pip check.

- Nine author tests passed. A supplemental Chromium form check covered
  57 runnable Lab studies and an extra study with problematic arguments.
  This check compared submitted fields in isolation. The desktop checks
  also exercised the project service, persisted files and actual builds.
- At 7cb42ecb all 25 dependency tests and all 101 tests across build
  requests, case inspection, the store and desktop passed. The second
  fix changes only browser disclosure state and its GUI regression.
  The Lab’s eleven shear and wave scientific tests passed at 1e56cf37.
- Both application revisions passed the separate classifier authoring
  exercise. It covers cancellation, failure, recovery, editing, publishing
  and reconstruction of both subjects and the saved review on a second
  installation. The strong-routing replay uses the published text project
  at b959669e.
- Both workspace browser suites passed on 9305806f. On that installation
  the full Lab export at 1e56cf37 matched 1,350, 918 and 918 statistics
  for wave-direction, wave-reserved and wave-half. The older studies
  shear-resolution-v2 and shear-transfer matched 594 and 234. The text
  export matched 12. All 4,026 registered comparisons had zero differences
  under the original tolerances. All six repeat plans required zero steps.

Git operations, fixture creation, environment setup and independent
output checks used tools outside the GUI. The original published projects
were unchanged. The checks were automated. They do not measure human
usability. The maintainer retains the upstream decision.
