# A33 · Detect regressions in a complete study handoff

## Protocol before running the comparison

At 3734cd3b the CLI EntryGuide checks the first twelve lines and the
bridge tests check permitted tools. A32 measured live response bytes
on a retained JEPA study. A smaller listing can still lead to more
work later. Measure a real check and its expansion on every change.

Use the buildable CPU fixture, a disposable project host and its
inspect credential. Set a zero error ceiling before the build. Write
a study claiming success. Require an unchecked opening, matching files,
cited producers and a missed objective in both a receipt and the
digest-bound detailed report. Refuse a stale selection without a new
comparison. Require unchanged runs and products.

Compare the default MCP bridge with research followed by evidence
discovery. Include newline framing, notifications, both representations
of replies and the second listing. Record request and response bytes
by stage, initial and refreshed tool counts, project operations,
comparison passes and refused calls separately. Expect one summary
and one check through the receipt, one extra comparison on expansion
and a single deliberate stale refusal. Require the same evidence on
both routes. Keep the existing parser and permission checks.

Use the A32 full and scoped discovery sizes as baselines. Allow 5%
growth rounded up to the next KiB for each listing and require the
scoped listing to save at least 85% against full. Calibrate separate
reply limits on the fixture before testing on an integrated checkout.
Check the guard with deliberately enlarged or misleading responses.
These are change review thresholds, not acceptance scores.

Repeat the retained steering study separately using its own citations
and new CPU producers. Compare the two discovery routes on the same
outputs. Keep this evidence separate from the synthetic CI task.
Neither test measures agent judgment, token consumption or human time.

## Results on December 29, 2026

At 69b477a4 all 57 focused tests passed. Run these with PostgreSQL,
the locked agent environment and the repository and tests on PYTHONPATH.

```sh
python -m unittest test_tuldok_project_cli.EntryGuide test_tuldok_project_cli.WithoutDatabase \
  test_decision_proposal_surface test_agent_study_handoff test_project_study_check test_mcp_stdio
```

The existing lifecycle job discovers the new test under test_agent_*
in the SDK environment. Its two sessions took about 12 seconds together
including building the fixture. Both returned the same unchecked claim
of success, then two cited producers and two missed objectives. Each
sent four project requests including expansion and a deliberate stale
checksum. Each performed two comparisons, one through the receipt,
another for detail and none for the refusal. Runs and products stayed
unchanged. Neither session had execution authority.

The original CLI examples took up to 84 columns. Two lines failed the
new 80-column check. The longest is now 79 and the full help is 9,610
UTF-8 bytes on Python 3.12. The first twelve lines must fit, the route
examples must parse and total help must stay within 10 KiB.

| MCP reply in bytes | Branch | With PRs 462 and 463 | Review above |
| --- | ---: | ---: | ---: |
| Full list | 203,975 | 203,973 | 215,040 |
| Research list | 21,215 | 21,215 | 22,528 |
| Load and notification | 845 | 845 | 1,024 |
| Refreshed list | 50,367 | 50,365 | 53,248 |
| Summary | 1,771 | 1,771 | 2,560 |
| Receipt | 2,233 | 2,519 | 3,072 |
| Detail | 19,289 | 19,289 | 22,528 |
| Stale selection | 370 | 370 | 512 |

The fixture limits leave room for local paths and the typed findings.
Initialization is capped at 256 bytes. Logs give actual bytes in each
direction. A larger interface may be worthwhile. Reproduce the task and
explain the benefit before moving a limit. Counts cover project service
calls and comparison invocations, excluding transport bootstrap from
those counts. Response sizes include initialization in the totals below.

On a local merge with b19e1a59 and 26730cdb, 33 focused tests passed,
including study findings and SDK tests. Three disposable modifications
failed independently as intended. Appending 120 characters per tool
pushed the full listing to 219,093 bytes. Reporting a missed objective
as met contradicted the fixed outcome. Repeating comparison inside
one request increased the check count through the receipt to two.

## Retained JEPA replay

Rebuilt strength and scale on CPU from 9e2e6ef. Both CSVs matched their
original hashes with two new producers. The same selected input fed
another diagnostic. The study declared no machine-readable objective.
All six routes preserved the author fields and identical detailed JSON.
The integrated receipt added exactly the expected findings and left
interpretation unchecked. The four combined sessions used the same
two PR heads as above before the CLI spacing adjustment.

| Revision and route | Initial tools | Requests through receipt | Reply bytes through receipt | Through expansion |
| --- | ---: | ---: | ---: | ---: |
| 3734cd3b full | 126 | 4 | 209,497 | 223,336 |
| 3734cd3b add evidence later | 14 | 6 | 77,967 | 91,806 |
| Combined full | 126 | 4 | 209,797 | 223,636 |
| Combined add evidence later | 14 | 6 | 78,267 | 92,106 |
| Combined preload evidence | 25 | 4 | 56,207 | 70,046 |
| Combined preload project_saved_case | 15 | 4 | 30,136 | 43,975 |

These are JSON-RPC request counts excluding notifications. If the
client already knows it needs a study check, naming that tool saved
two requests and 48,131 response bytes over adding evidence later.
The frequency of that need remains unknown. Keep scoped discovery
optional. No human or agent interpretation was scored.

The private handoff-regression-2026-12-29 collection contains the Git
bundle, captures, six-route comparison, environment details, fault
injection and replay scripts. Run python3 verify.py there to check the
recorded evidence without a database. See README.txt for a fresh replay.
