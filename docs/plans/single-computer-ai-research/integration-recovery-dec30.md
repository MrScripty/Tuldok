# Does a score still point to the right checkpoint after recovery?

## Combined check on 30 December 2026

We restored the three [R21 CPU studies](r21-measured-stop.md) under
new paths with an empty project home and a fresh PostgreSQL database.
Each stored validation run led to the same interrupted parent, fit,
commit, step, manifest and verified byte count through three routes.
We compared the recent checkpoint audit, the recorded selection and
the direct reader from R44. These are historical studies with dense
metrics. This check measures correctness only.

| Study | Selected step | All verified steps | Total checkpoint bytes | Resumed rows | First new logged step |
| --- | ---: | --- | ---: | ---: | ---: |
| Byte decoder | 27 | 27 | 606,915,037 | 21 | 28 |
| Character flow | 932 | 932 and 800 | 44,879,894 | 668 | 933 |
| Plume world | 739 | 739 and 600 | 108,074 | 461 | 740 |

Independent SHA-256 reads of all five manifests and states matched.
All 1,150 logged step numbers matched the respective update traces.
The first metric after each save and after the last parent log matched
the previously recorded R46 step and trainer time. These older
restoration reports retain their original fields. We ran the new
reader on the recovered files separately.

We changed one byte in each state in turn on disposable copies,
preserving length and modification time. The recent audit flagged
only the damaged step in all five trials. For each of the three
selected states, the score check marked verification incomplete.
The CLI exited with status 1. Damage to steps 800 and 600 left
the selected states verified. The API and CLI
agreed throughout. Replacing the original byte restored the clean
answers every time. All run lists were byte-identical before and
after. The original archives were read only.

## Recreate the combined source

Use the merge-tree procedure in the [earlier integration check](integration-dec30.md).
Start at `94c2bb6286f3e42b2fab539fba4863f2169578ac` and combine
the following revisions in order. The resulting tree was
`1a5edb2f0ab8ba86a5bfab53df45d867c575e500`. These were local
test merges. The individual pull requests still target main.

```text
622 77e9d9c3c0ee8a860b72442278039e0e94c3e0d1
623 1d45d626538561b60c0482610df38961b3699f30
625 1b8273744cbabc02573fbfbcf9d532054f48c8c8
631 6609af91db07519b464a7329a4f7608d96a66d48
632 a5ea75ee2bd3bfbbfe3d47efe168fff3450e4540
633 b29587c86592fd528b3acc29c6da8c55281ddf25
634 0c230b8c5b132483adfba3f71c86386b9a9dec0c
635 c24e5c7dfa11c6f9c2a6803b7e2f7f70688902db
636 a5a717a85c872238705e8a6bf07c853e5af18044
637 5d169c1f116bacc44a0a2d36411f4b8c905fd53f
638 7a0b7c7e756de9da471eb6a70d670be1858d2d2a
639 25416d793d6d410a593af59435898e07c87bda27
640 7e8b72979b1fad1a2acd1cc366892eb830dfba66
641 6314a11835cb9f3c36d3d118b7806c115f991744
```

Run the R44 recovery procedure in this checkout on trusted private
R21 archives. Check the recorded backup digests before restoring.
Compare each validation ID with its answer in r44-times.jsonl using
the three readers in r44_restore.py. Compare the selected and recent
states with the manifest digests, then the child metrics and trace
against r46-readings.json using r46_observations.py. For each state
in disposable storage only, invert the low bit of the middle byte,
restore the original modification time, repeat both audits and repair
the byte before proceeding. Check run lists before and after with
`tu runs PROJECT --json`. The private plume-guarded-stop-2026-12-30
archive holds recovered41.py, selection41.py, logs and screenshots.

## Automated checks

Use the Python environment in the earlier integration check. Run
the test modules changed since the base above and add
test_tuldok_project_cli.EntryGuide. Use separate disposable databases
for the case inspection tests, the private volume and each browser
journey. Run GPU scheduling fixtures in a private network namespace
with access to PostgreSQL over a Unix socket, no GPU devices and
CUDA hidden.

Of 299 Python tests, 297 passed on CPUs 14 and 16 with 4 GiB and
no swap. The two [private volume tests](plan.md#r8-linux-verification)
passed separately on CPU 18 using an isolated 8 MiB tmpfs. The
Node author suite passed all 20 checks and the research library
startup test passed.

```sh
node tests/test_project_author.cjs
node tests/test_research_library_startup.cjs
python -m unittest acceptance_case_inspection
```

## Workspace regression

The combined training test timed out on reload during a pending
checkpoint stop. An instrumented repeat showed five requests from
the discarded document still counted after 31 seconds. In a minimal
local Chromium check, five out of five delayed fetches received no
terminal network event across navigation. The drawer already showed
the pending stop.

With the document tracking change in the training test and
workspace_reads.cjs from `bb69e17a`, the pending reload completed.
All 12 training checks and 21 Map checks passed. The trainer verified
step four and the child confirmed that exact parent without a gap.
The five case inspection browser tests passed on the original combined
tree. Software Chromium ran with GPU access disabled on disposable
projects. These checks cannot establish human usability.
