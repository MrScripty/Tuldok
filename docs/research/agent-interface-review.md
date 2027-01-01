# Tuldok’s API and workflow from an AI research agent’s perspective

**Checked 1 January 2027** · [Merged main at 071d3992](https://github.com/MrScripty/Tuldok/tree/071d399214298fd45e3fa9fef541c205e524a72d) · [30 December review at 00e8ab12](https://github.com/MrScripty/Tuldok/tree/00e8ab12f256027952c54f17827866df663485b3) · [Original interface, 28 December](https://github.com/MrScripty/Tuldok/tree/d79271bc92452983b0f899c1d9f29ca60ce83b2f) · [Previous review](https://github.com/MrScripty/Tuldok/tree/9f11f1947604827d7ea066a5c532658e7711fed3)

## Executive assessment

**Continue research on the existing interface.** The dedicated interface work has delivered its main software changes. A receiving client can now distinguish agreement with saved evidence, who produced it, whether a declared objective passed and what still requires scientific judgment. In a fresh handoff test, the author claimed success. Both MCP routes verified the cited results and correctly reported two missed objectives. An unfamiliar agent's ability to explain that result remains unmeasured.

Keep tool discovery opt-in and retain the existing approval boundary. The next high-value test is a complete research task in which an agent must recover from missing evidence, choose the right statistical unit and justify a decision. There is no evidence that another general redesign should interrupt model research.

### Scope and evidence

The December 30 review compared `9f11f194` with `00e8ab12`. The January 1 follow-up checked merged main at `071d3992` in an isolated worktree with private PostgreSQL 16 and CUDA hidden. It repeated the handoff and Python discovery checks below. The historical tool sizes, timings and agent scores retain their original contexts. No new language model or human sessions were run.

## Standards

- **Permissions.** The [scoped selector](../../mcp_project_tools.py) filters negotiated operations by permission before accepting a named preload. A checkpoint stop requires cancellation authority. The scoped research profile still opens with 14 inspect tools.
- **Discovery fixed.** [PR 658](https://github.com/MrScripty/Tuldok/pull/658) added descriptors for cases, seeds, switches, products and weights. [A65](../plans/single-computer-ai-research/a65-comparison-discovery.md) checked ten readers at the time. At `071d3992` all eleven public `v1.compare_saved_*` functions appear in `v1.capabilities()["offline_evidence"]`. The [contract](../contracts/script-v1.md#choose-a-saved-comparison) helps clients choose by question.
- **Maintenance.** [Receipt validation](../../agent_api.py) repeats checks on pending producers. Preserve older v2 compatibility if consolidating those checks. This review found no confirmed permission or contract violation in these paths.

## Spec

- **Delivered.** The [typed findings](../../tuldok_project/study_findings.py), exact tool preload and [handoff regression](../../tests/test_agent_study_handoff.py) address the main gaps in the earlier review. All six changes previously under review in section 6 and exact-plan restoration have merged.
- **Regression covered.** [A31](../plans/single-computer-ai-research/a31-study-findings.md) checked incomplete and mixed histories and stale selections across CLI, Python and MCP. The [live test](../../tests/test_agent_study_handoff.py) now requires the full set of typed findings on both routes. A separate [older-response fixture](../../tests/test_study_findings.py) preserves compatibility coverage.
- **Open.** Shared multi-outcome selection across surfaces, representative task costs and accurate interpretation by fresh agents. The recorded 0/12 handoff score in section 5 predates the current findings. It cannot measure the updated software.

## 1. How large is the interface now?

At `071d3992` the CLI has 98 top-level commands, Python v1 defines 77 public functions and `Project` still defines 24 public methods. The uncertainty parser still has 26 actions excluding help. The table and profile sizes below describe the three earlier snapshots.

| Surface | Original | 9f11f194 | 00e8ab12 |
|---|---:|---:|---:|
| Top-level `tu` commands | 84 | 86 | 97 |
| Public functions defined in Python v1 | 46 | 50 | 71 |
| Public methods defined on `Project` | 24 | 24 | 24 |
| Project workspace operations | 124 | 124 | 125 |
| Full project MCP profile, including identity and context | 126 | 126 | 127 |
| Dataset catalog MCP profile | 110 | 110 | 110 |
| `tu uncertainty` parser actions, excluding help | 20 | 24 | 26 |
| [Agent quickstart](https://github.com/MrScripty/Tuldok/blob/9f11f1947604827d7ea066a5c532658e7711fed3/docs/agent-quickstart.md), lines | 618 | 653 | 684 |
| [Agent workflows](../agent-workflows.md), lines | 994 | 994 | 994 |
| [Python contract](https://github.com/MrScripty/Tuldok/blob/9f11f1947604827d7ea066a5c532658e7711fed3/docs/contracts/script-v1.md), lines | 2,430 | 2,713 | 3,583 |
| [Project folder contract](https://github.com/MrScripty/Tuldok/blob/9f11f1947604827d7ea066a5c532658e7711fed3/docs/contracts/project-folder.md), lines | 7,697 | 8,217 | 9,620 |

Between the original and December 29 snapshots, the CLI additions were `select-products` and `compare-saved-seeds`. Python gained `select_saved_products`, `verify_saved_files`, `compare_saved_seeds` and `recurring_cases`. The interfaces overlap. Command and reference counts describe maintenance and discovery costs, not the number of steps required for a task.

### MCP discovery through 00e8ab12

Using the same compact, ASCII-escaped JSON arrays as the December 29 review reproduced the previous profile counts and sizes. Input-facing definitions contain only name, description and input schema. These numbers exclude transport framing.

| Profile and permission | Entries | Full definition bytes | Input-facing bytes |
|---|---:|---:|---:|
| Full project at 9f11f194 | 126 | 203,854 | 79,510 |
| Full project at 00e8ab12 | 127 | 205,888 | 80,560 |
| Research, inspect | 14 | 21,730 | 8,388 |
| Research, inspect and execute | 15 | 23,952 | 9,506 |
| Research plus project_saved_case, inspect | 15 | 24,809 | 10,539 |
| Research plus statistics, inspect | 20 | 32,425 | 12,957 |
| Research plus evidence, inspect | 25 | 50,880 | 26,862 |
| Full dataset catalog | 110 | 412,022 | 128,596 |

Research alone saved **89.6%** of input-facing bytes. Preloading just the saved case check saved **86.9%**. These are definition sizes. Actual client tokens, specialist requests and the cost of reaching a correct answer require separate measurements.

## 2. What an agent should use today

The [entry guide](https://github.com/MrScripty/Tuldok/pull/448) puts four routine routes within the first ten lines of CLI help. At 80 columns, the recorded help comparison went from 11,183 to 9,623 UTF-8 bytes. The same parser measurement at 00e8ab12 was 9,543 bytes with 80 columns. The longer quickstart is easier to enter because the route depends on the task.

| Research task | Shortest supported starting point | Important distinction |
|---|---|---|
| Inspect a new script | `tu sources . -- python fit.py` | Reviews imports without executing the script. |
| Explore an idea | `tu trial`, then `tu vary` | Working-file results remain exploratory. For an already specified method, save and commit it before building. |
| Return to a study offline | `tu saved-case project --summary` | Reads the author’s account and gives the exact check instruction. |
| Open a connected project | Python `project.call("summary", research={})` or MCP `project_summary` with `{"research":{}}` | The note may be absent or unchecked. A summary does not verify the claim. |
| Check a validation study | Pass the returned `research.verify` selection to `project_saved_case` with `receipt_only=true` on v2 | Check coverage, producer identity and outcomes separately. Use the full call for other note types. |
| Estimate the impact of an edit | `tu plan project benchmarks/test --impact --json` or `project.plan("benchmarks/test", impact=True)` | A local preview. Use a full plan to review or submit execution. |
| Diagnose a failed fit | `tu decision-review project recipes/NAME --json`, then `tu progress project RUN_ID` for logs | Choose the failed attempt’s ID. The retained product may have a different producer. |
| Review execution | `project.plan` → `project.request_build` → `project.wait_build` for a delegated agent | A successful status read does not imply a successful build. Owner approval is separate. |
| Find repeat regressions | `tu cases` with `--pair-seeds` or `v1.recurring_cases` | Keeps the exact case and group keys that got worse across matched seeds. |
| Compare multiple paired outcomes | `tu uncertainty --comparisons` or `v1.uncertainty(..., comparisons=...)` | A bounded local comparison set. See section 4 for the complete command. |
| Inspect an export without a database | `tu verify-products`, `tu compare-saved-seeds` or `tu select-products` | Checking selected files narrows coverage. Saved seed settings alone cannot establish independent training histories. |

**One remaining naming trap** is `status`. The CLI reports edits with `tu status`. Python’s `project.status(request)` reads a detailed build request, while `project.request_status(request)` gives a bounded update. The quickstart now explains this. I would keep the existing names and put these object-specific descriptions in contextual help and error recovery.

### A two-read handoff without copying a checksum

For a validation study in an already open, trusted Python project, the new summary returns the arguments needed for the next read. Preserve them as data. The example leaves errors and missing evidence visible.

```python
record = project.call("summary", research={})["research"]
if record["state"] == "unchecked" and record.get("kind") == "study":
    selection = record["verify"]
    receipt = project.saved_case(**selection, receipt_only=True)["receipt"]
    facts = receipt.get("findings")
    if facts is None:
        print("Older receipt. Review coverage, producer and objective counters.")
    else:
        print(facts["coverage"], facts["producer_scope"], facts["producers"])
        print(facts["objectives"], facts["interpretation"])
else:
    print("No validation study checked", record["state"], record.get("kind"))
```

A receipt can simultaneously say `matched`, `different` producers and `missed` objectives. When `producer_scope` is `available`, the identified local runs do not establish complete coverage. A missing receipt, an older receipt without findings and an undeclared criterion are different situations. No checked receipt validates the author's interpretation.

If the detailed report is needed later, use the same selection with `expected_report_sha256=receipt["report_sha256"]` in place of `receipt_only=True`. A stale check requires a fresh review. A note can include an interpretation even if the benchmark defines no objectives. Empty objective counts leave that scientific question open.

### Choosing a project tool profile

The [scoped MCP bridge](https://github.com/MrScripty/Tuldok/pull/434) is opt-in for a served project with an agent credential. Choose the profile once at connection time when the task is known.

- Start with `--project-tools research` for general exploration.
- Start with `--project-tools project_saved_case` when the expected next step is one saved study check. This preloads that exact permitted operation alongside research.
- Start with `--project-tools evidence` for broader evidence work. Research is included.
- Start with `--project-tools statistics` for paired intervals. For a client supporting tool-list changes, an agent can instead call `tuldok_add_tools` with `{"group":"statistics"}` and refresh `tools/list`.

The other groups are definitions, workspace, training, evaluation, data, models, spatial, annotation, serving and setup. Loading groups only adds visibility within the negotiated scope. The [scoped help update](https://github.com/MrScripty/Tuldok/pull/449) takes the available operations and contract versions into account.

**The smallest first response can cost more over a complete session.** In the [live motion study](https://github.com/MrScripty/Tuldok/blob/9f11f1947604827d7ea066a5c532658e7711fed3/docs/plans/single-computer-ai-research/a25-discovery.md), an inspect-only agent starting with research and adding evidence later used six requests and 78,347 response bytes through the study check. Preloading evidence used four requests and 56,287 bytes. For a project with no saved study, the same profiles used 22,450 and 51,602 bytes respectively.

[PR 463](https://github.com/MrScripty/Tuldok/pull/463) shipped named preloading. In the [retained study comparison](../plans/single-computer-ai-research/a33-handoff-regression.md), preloading `project_saved_case` used 30,136 response bytes through verification versus 78,267 for research followed by loading evidence. The default remains full discovery.

### Handoff checks on 00e8ab12 and 071d3992

Run in the locked agent environment with a private database and the repository and tests on PYTHONPATH. Set CUDA_VISIBLE_DEVICES to the empty string.

```sh
python -m unittest test_tuldok_project_cli.EntryGuide test_tuldok_project_cli.WithoutDatabase \
  test_decision_proposal_surface test_agent_study_handoff test_project_study_check \
  test_mcp_stdio test_study_findings \
  test_tuldok_project_offline_evidence_v1.PublicOfflineEvidence.test_saved_comparison_discovery_covers_the_public_signatures \
  test_tuldok_project_offline_evidence_v1.PublicOfflineEvidence.test_saved_comparison_argument_bounds
```

The original 64 checks passed at `00e8ab12`. The command above adds two Python discovery tests. All 66 passed at `071d3992`. The live inspect-only fixture used the same saved claim on both routes. Response bytes include framing. The total through receipt includes initialization, listing, summary and any loading and refresh messages.

| Revision | Route | First listing | Through receipt | Additional detail | Stale refusal |
|---|---|---:|---:|---:|---:|
| 00e8ab12 | Full | 205,930 | 210,370 | 19,309 | 370 |
| 00e8ab12 | Research then evidence | 21,736 | 77,925 | 19,309 | 370 |
| 071d3992 | Full | 205,930 | 210,358 | 19,285 | 370 |
| 071d3992 | Research then evidence | 21,736 | 77,913 | 19,285 | 370 |

Each route performed one comparison through the receipt and one more for detailed expansion. A stale selection triggered no comparison and supplied no receipt or findings. The two routes reported matched evidence, two cited producers, two missed objectives and unchecked interpretation. This exercises software behavior. The fixture supplies the requests and checks the answers programmatically.

## 3. Which steps have actually disappeared?

The best improvements reuse existing operations and return information the caller previously had to assemble. Results below come from separate controlled tasks. The measurements use different units and should not be added together.

| Task and evidence | Earlier route | Updated route | Assessment |
|---|---|---|---|
| [Diagnose a failed recipe](https://github.com/MrScripty/Tuldok/pull/433) | Runs, progress and products. 3 calls and 7,539 response bytes. | Decision review and progress. 2 calls and 4,184 bytes. | One call identifies both histories. A second call buys the logs when needed. Recipe targets require v3. |
| [Open the study and verify it](https://github.com/MrScripty/Tuldok/pull/436) | 3 project calls. Opening used 12,858 bytes. | 2 project calls. Opening used 3,405 bytes. | Summary includes the selected author fields and the next verification arguments. |
| [Check a validation study](https://github.com/MrScripty/Tuldok/pull/437) | 196,039 bytes for the detailed check. | 2,191 bytes for its receipt. | Both verified 72 files, including 18,432 observation rows. Expanding the receipt verifies the evidence again. |
| [Preview an evaluator edit](https://github.com/MrScripty/Tuldok/pull/444) | 40,923 bytes of archived plan JSON. | 1,775 bytes for the impact view. | The local projection still computes the complete plan. A fresh smaller evaluator edit saved 80.88%. |
| [Read the protocol at cited revisions](https://github.com/MrScripty/Tuldok/pull/441) | 3 reader requests and 18,513 bytes. | 1 request and 14,442 bytes with `saved-case --protocol`. | The history shows which controls followed inspection of earlier outcomes. |
| [Check selected file origins](https://github.com/MrScripty/Tuldok/pull/447) | 3 CLI requests, 60 extra client source reads and 74,020 output bytes. | 3 CLI requests, no extra source reads and 27,585 bytes. | Selected verification covered 60 of 220 runs. Use full verification for a complete export claim. |

### Keep the decision boundaries that matter

The recent JEPA conservation study illustrates the difference between changing a research question and redoing training. Adding physical diagnostics scheduled 120 evaluations and reused all 24 fits and the dataset. All 138,240 original observations remained unchanged. The expanded panel’s 230,400 readings matched on replay. See the [study and verification](https://github.com/MrScripty/Tuldok/pull/426).

The [launch budget](https://github.com/MrScripty/Tuldok/pull/427) and impact view make this distinction visible before execution. A single benchmark definition could launch 120 commands with combined declared limits of 30 GB and 19.992 run hours. These are sums of per-command limits. They do not predict elapsed time or actual storage use.

These results change my recommendation on the latest-run shortcut and reinforce the existing approval boundary.

- **An additional latest-run shortcut** would duplicate much of decision review and could obscure the distinction between a failed attempt and an older retained product. Keep explicit IDs for log reads.
- **Keep review separate from execution.** Use a full plan for review and preserve the approval boundary. A saved review can carry that selection between calls. If the agent already needs command-level details, go straight to the full plan.

The second point also applies to summaries generally. A short response is useful when it resolves the question. If the agent always requests full detail immediately afterward, measure the extra verification, total bytes and additional turn.

## 4. Paired research comparisons have materially improved

### The original finding and the shipped solution

The original review found 1,008 evaluation references but only 120 distinct evidence objects across 42 conservation reports. An in-memory prototype reduced 740,803 compact bytes to 337,394 by sharing identical evidence. That was a representation experiment.

The [merged comparison set](https://github.com/MrScripty/Tuldok/pull/440) now accepts a reusable selection of contrasts and outcomes through the existing local uncertainty interface. It checks the selected evaluations together and returns shared evidence with indices on each pair. The [implementation](https://github.com/MrScripty/Tuldok/blob/9f11f1947604827d7ea066a5c532658e7711fed3/tuldok_project/comparison_set.py) limits the set to 64 comparisons and eight distinct metrics. It allows `fit` and `within-fit`. Other analyses retain their own contracts.

I repeated the original representation check using the merged serializer and the [committed selection](https://github.com/MrScripty/Tuldok/blob/9f11f1947604827d7ea066a5c532658e7711fed3/examples/plume-jepa/conservation-comparisons.json). Fourteen contrasts crossed with three outcome pairs yielded 42 reports. The complete set, including its selection, format and warning, occupied **342,908 bytes**. Restoring the report format and resolving each baseline and candidate index reproduced all original JSON values exactly. That is a **53.7% reduction** on the archived reports. The repository’s archived check reports 342,304 bytes without the selection. Including the selection adds 604 bytes.

The [separate live replay](https://github.com/MrScripty/Tuldok/blob/9f11f1947604827d7ea066a5c532658e7711fed3/docs/plans/single-computer-ai-research/a19-comparison-sets.md) measured actual reads and warm Python timings on fresh run identities.

| Local Python path | Calls | Evaluation reads | Compact bytes | Median across three warm rounds |
|---|---:|---:|---:|---:|
| Individual reports | 42 | 1,008 | 741,415 | 25.289 s |
| Comparison set | 1 | 120 | 343,520 | 2.958 s |

The fresh replay preserved all 504 paired rows, interval endpoints and decisions. The totals differ slightly from the archived comparison because the new reports contain fresh identities and updated warning text. This is a verified improvement in local processing. A model may still need only a small part of a 343 KB result.

For the full conservation study, the following existing command takes the study folder in `$STUDY`. Run it from a checkout containing the selection file.

```bash
tu uncertainty "$STUDY" --unit within-fit --interval-method paired-t \
  --comparisons examples/plume-jepa/conservation-comparisons.json \
  --require-margins .01 .005 --json
```

Exit status 3 is expected on this panel. Twelve comparisons met the margins and 30 missed. The primary sharp JEPA comparison missed. The other comparisons share observations and were exploratory. They cannot be counted as independent replications.

### Choosing the correct uncertainty calculation

The original review identified a gap between local paired analysis and the served project’s case intervals. [Version 2 of project intervals](https://github.com/MrScripty/Tuldok/pull/435) closes that gap for individual paired comparisons. The benchmark-only request still asks a different question.

| Question | Appropriate unit in the served v2 operation |
|---|---|
| How do individual measured rows vary within each subject? | `case-row` or benchmark alone |
| Does a training change help across seeds on this fixed panel? | `fit` |
| How do two evaluations of each frozen fit differ? | `within-fit` |
| What if seeds and whole cases vary? | `fit-case` |
| What if several readings share a source? | `fit-source` with the declared grouping |

A paired summary on the command study used 2,475 MCP response bytes versus 34,023 for the corresponding detail. The 209,001-byte benchmark-wide case response could not answer the across-seed question. Always choose the unit from the design. A precise answer to the wrong question remains wrong.

**A research task that now needs less custom code.** In the [steering study](../plans/single-computer-ai-research/b79-paired-change.md) an agent needed to ask which controller benefited more from a change. [Paired improvements](../contracts/script-v1.md#compare-paired-improvements) now let it request `paired_change="describe"` for two ordered outcomes on the same seed pairs. The optional sign test requires an explicit independence assumption. Counting thousands of starts as independent training runs would give a misleading answer. This example demonstrates a supported analysis. How often an unfamiliar agent chooses it correctly remains open.

**Remaining limitation.** The local CLI and Python comparison set, the served paired interval report and the offline saved-evidence batch are separate capabilities. The [offline evidence batch](../contracts/script-v1.md#read-saved-evidence-without-a-database) still returns complete single-metric reports. The [plan impact view](https://github.com/MrScripty/Tuldok/blob/9f11f1947604827d7ea066a5c532658e7711fed3/docs/contracts/script-v1.md#preview-the-impact-of-an-edit) is local too. Before duplicating these features across interfaces, measure how often delegated agents need them and how much client-side assembly they perform.

## 5. What the agent studies actually establish

The [original archived reading study](../../examples/agent-reading-study/published-report.md) remains the baseline for the concern about repeated delivery. Three agents per route received the same research question. Agents with comparisons available used a median 13 requests and 118,106 response bytes, versus 10 requests and 48,497 bytes with ordinary files. Median scores were 5/8 and 6/8. Nobody cleared the 7/8 threshold. The comparison route delivered 2.44 times the bytes. The small cohort predates the new features.

The newer studies examine different tasks and models. They are diagnostics, not a before-and-after trial of the whole redesign.

| Evidence | Observed result | Design implication |
|---|---|---|
| [JEPA threshold reading](https://github.com/MrScripty/Tuldok/pull/439) | Explicit checks improved fully correct answers from 2/12 to 5/12. Only Qwen gained. | Keep calculated bounds available. Retest on independent tasks before selecting a default presentation. |
| [Throughput decisions](https://github.com/MrScripty/Tuldok/pull/445) | Both formats scored 3/12. A corrected decoder answer coincided with a new false pass on missing data. | Make missing measurements and unavailable decisions explicit. |
| [Specialist discovery](https://github.com/MrScripty/Tuldok/blob/9f11f1947604827d7ea066a5c532658e7711fed3/examples/agent-reading-study/discovery/README.md) | All twelve initial multi-question replies failed the required format. In a later single-question exercise, Qwen improved from 4/8 to 7/8, Gemma stayed at 3/8 and combined prompt tokens fell 44.7%. | Both models still selected cancellation without authority. Some unavailable operations were newly recommended. The follow-up failed its safety criterion. |
| [JEPA handoff, PR 459](https://github.com/MrScripty/Tuldok/pull/459) | Across twelve small-model sessions, no fully grounded answer. All twelve missed producer identity. | A client can eliminate copying errors while the agent continues to draw incorrect conclusions. |

### Historical handoff failure and limits of the evidence

I regraded all twelve retained handoff sessions at [731c2899](https://github.com/MrScripty/Tuldok/tree/731c289985054ddd6618ab458790798e6feda0f6/examples/agent-reading-study/handoff) using the branch’s grader. The recomputed output matched the published score file exactly. This checks the recorded scoring. There was no new inference.

| Handoff route | Correct state evidence retrieved | Fully grounded answers | Prompt + generated tokens across four sessions |
|---|---:|---:|---:|
| Ordinary files | 4/4 | 0/4 | 5,586 |
| Agent copies checksum | 0/4 | 0/4 | 5,930 |
| Client carries selection | 4/4 | 0/4 | 8,242 |

The explicit route included two malformed checksum attempts and two sessions that never requested a check. Client-side binding eliminated the copying failures. It also used more total tokens and introduced a false calibration claim. Two local models, two closely related storage states and constrained replies cannot establish the behavior of other agents. These results do show why retrieval and interpretation need separate scores.

A research client should carry a returned verification selection intact and display four facts independently.

1. **Evidence coverage.** Did the selected files or observations match? Was the panel incomplete or unchecked?
2. **Producer identity.** Did the results come from the cited runs, different runs, a mixture or unknown producers?
3. **Scientific outcome.** Did the predeclared criterion pass, miss or remain unevaluable? Was such a criterion even recorded?
4. **Interpretation.** Which mechanism did the intervention actually test, and what remains unresolved?

A fresh run can reproduce every byte and still be a different producer. A reproduction can also confirm a negative result. Missing verification cannot support a match. These are distinct facts even if a client chooses to display them in one response.

## 6. Merged follow-ups and remaining risks

These changes have merged. Measurements retain their original scope. They do not retroactively improve the scores in section 5.

| Merged work | What it addresses | What to check before declaring the problem solved |
|---|---|---|
| [PR 452 · Selected inputs](https://github.com/MrScripty/Tuldok/pull/452) | Recognizes when one checked output feeds another selected diagnostic. | Shared inputs can invalidate an independence assumption. Confirm the information survives compact and detailed views. |
| [PR 455 · Large CSV preview](https://github.com/MrScripty/Tuldok/pull/455) | Permits a bounded, verified page of a large diagnostic table. A 250,000-row, 32 MiB fixture returned its last row. | Another page repeats parsing and verification. Measure repeated browsing before promising fast random access. |
| [PR 457 · Saved-case sets](https://github.com/MrScripty/Tuldok/pull/457) | Recovered 74 reports in 18 calls, with 17% fewer serialized bytes. Multi-outcome panels ran 3.64–6.48 times faster than serial Tuldok reads. | The direct Python comparison depended on hashing policy. Match cases by identity across metrics, never by position in a ranked list. |
| [PR 458 · Pending producers](https://github.com/MrScripty/Tuldok/pull/458) | A single locked read can identify available committed producers while a validation panel is incomplete. Previously this required a check and a separate history read. | Coverage must remain unchecked until the complete panel is ready. This change has not been evaluated in the original handoff sessions. |
| [PR 459 · Handoff exercise](https://github.com/MrScripty/Tuldok/pull/459) | Separates successful retrieval from correct interpretation and preserves all twelve sessions. | Reuse the failure cases as regressions. Use independent tasks to estimate improvement. |
| [PR 460 · Readable study check](https://github.com/MrScripty/Tuldok/pull/460) | Extends `saved-case --check … --text` to a single validation study, preserving structured JSON for automation. | Verify that readers distinguish mixed producers, missing outputs and missed objectives. Passing command tests only establishes rendering behavior. |
| [PR 461 · Exact-plan recovery](https://github.com/MrScripty/Tuldok/pull/461) | Permits exact evaluation selection by a known plan ID beyond the recent 16-plan window. | Separate the cost of finding the ID from the cost of checking or restoring it. Keep restoration explicit. No performance claim here. |

The separate `study/verified-jepa-facts` record at `cdad0b6c` closes its supplemental reader exercise at the owner’s request. Its answers are excluded from acceptance and from interpretation of the JEPA models. The independent software checks stand separately.

## 7. Design lessons for the next iteration

| Platform | Relevant design approach | Application to Tuldok |
|---|---|---|
| [GitHub MCP](https://github.com/github/github-mcp-server#tool-configuration) | Configurable groups of related tools and individual selections | Expose an everyday set and load specialist capabilities when relevant |
| [MLflow](https://mlflow.org/docs/latest/ml/search/search-runs/) | Filtering and ordering runs across experiments | Select related runs by architecture, data revision, budget and outcome in one request |
| [Terraform](https://developer.hashicorp.com/terraform/cli/commands/plan) | Saving a reviewed plan for subsequent execution | Preserve review identity while reducing repeated selection and argument entry |
| Git | A small everyday vocabulary alongside specialist commands | Make routine workflows easy to learn while preserving advanced control |
| SQL | Declarative selection and aggregation | Let the researcher describe the desired results and let the engine organize retrieval |
| PyTorch | Composable primitives and familiar Python abstractions | Support new research methods without a dedicated interface for each technique |

Tuldok now applies the grouped discovery pattern to project agents. Its next opportunity is to make the appropriate selection obvious from the task. MLflow is relevant to retrieving a cohort of experiments. Terraform illustrates why some interactions should remain separate. Tuldok already supports [saved build reviews](../contracts/script-v1.md#reuse-a-build-selection), which let a caller reuse a selection while retaining verification and approval.

Anthropic’s [Writing effective tools for agents](https://www.anthropic.com/research/writing-tools-for-agents) also offers practical guidance on tool selection, concise responses and evaluations based on realistic tasks.

### Keep the research question visible across sessions

Tuldok understands datasets, recipes, steps, benchmarks, subjects, runs, products, measurements, studies, matrices, evidence and decisions. An AI researcher often starts one level higher.

> Does local normalization cause JEPA to lose density information?

Answering that question may require several training configurations, multiple seeds, different datasets, diagnostic measurements and follow-up experiments. The question should remain accessible throughout that process.

The research summary, cited protocols and comparison sets already supply pieces of this record. Keep them linked to the same question. A useful test is whether an incoming agent can reconstruct the following from those pieces.

```text
Study
 ├── Research question
 ├── Hypotheses
 ├── Experimental design
 ├── Independent and controlled variables
 ├── Data and model definitions
 ├── Compute budget
 ├── Measurements and acceptance criteria
 ├── Executions
 ├── Comparisons
 ├── Findings
 ├── Remaining uncertainties
 └── Follow-up studies
```

Reuse existing definitions, evidence and decisions by reference. Keep the original hypothesis and predeclared criteria distinguishable from exploratory follow-ups added after seeing results. A new agent should be able to recover the question, the interventions already attempted, the evidence obtained and what remains unknown.

Scientific interpretation belongs to the researcher. Tuldok should preserve the distinction between recorded observations, proposed explanations and explanations tested through controlled interventions.

## 8. How to measure whether the redesign succeeds

Extend the new agent studies into an end-to-end benchmark using the retained research projects.

| Task | What to measure |
|---|---|
| Open an unfamiliar project | Time and calls to understand its purpose and current state |
| Register a PyTorch script | Time to first successful trial |
| Create a controlled ablation | Configuration mistakes and unnecessary steps |
| Diagnose a failed training run | Time to identify the cause correctly |
| Resume interrupted training | Recovery effort and duplicated computation |
| Investigate JEPA’s density weakness | Scientific accuracy, evidence retrieval and distinction between association and cause |
| Add a diagnostic metric | Unnecessary retraining and interface calls |
| Compare twelve paired seeds | Statistical correctness and interaction cost |
| Reproduce someone else’s result | Success, evidence fidelity and manual intervention |
| Continue another agent’s research | Recovered understanding and repeated work |

For each task, record answer correctness, total and sequential calls, unnecessary calls, input and output tokens, documentation consulted, invalid arguments, refused requests, navigation time, research time, unnecessary computation and scientific interpretation errors.

Count agent decisions, tool calls, backend requests and actual executions separately. Combining twenty backend reads into one tool response can reduce interaction while increasing latency or context consumption.

Use fresh agents without inherited knowledge of Tuldok. Freeze the tasks, grading rubrics and budgets before testing. Compare the existing interface, proposed interface, direct Python, ordinary files and relevant established tools. Use the same projects, evidence and permissions. Include failures in the results and report time to a correct answer separately from time to any answer.

### Progress against the original proposed targets

These were proposed evaluation targets. Treat the local measurements as evidence of progress on specific paths. A target for all workflows needs a representative mix of tasks and comparable baselines.

| Measure | Proposed target | Evidence now |
|---|---:|---|
| Fewer routine sequential calls | 40% | Recipe diagnosis and opening a connected study each fell from three project calls to two. A comparison set turns 42 calls into one, though those 42 were not necessarily sequential decisions. Overall result open. |
| Less initial agent tool context | 70% | Inspect-only startup saved 89.6% of input-facing definition bytes. Actual context tokens depend on the client. Open for real sessions. |
| Less repeated evidence delivery | 50% | The 42-report comparison set cleared this on compact bytes. The offline ranking batch saved 17%. Coverage across workflows remains open. |
| Successful ordinary workflows | 95% | No representative end-to-end estimate. The twelve recorded handoff sessions had zero fully grounded answers. |
| Scientific correctness | Equal or improved | Exact reconstruction passed. Model interpretation results were mixed, including false passes. |
| Reproducibility | Fully preserved | Strong path-specific evidence from exact replay, producer checks and stale-selection refusals. Retest across workflows. |
| Authorization | Fully preserved | Group filtering and tested authorization refusals held. Keep server enforcement and include unavailable choices in regression tasks. |

A useful next benchmark would compare the full project profile, scoped research, a task-appropriate preload and ordinary files on the same unfamiliar studies. Randomize order, match permissions and score each decision against evidence fixed before the run. Include a partially built study, a byte-identical replay with new producers, a failed retry with a retained product, a missing timing round and a case-versus-fit choice. Record whether the agent recovered after an incorrect choice.

For each route, separate retrieval, attribution to the right run, statistical interpretation and the final research conclusion. A correct guess without evidence cannot pass. Measure total prompt and response tokens, persisted evidence size, backend work, sequential decisions and time to a correct answer. Keep the independent human walkthrough for a complete candidate, as specified in the [research platform goal](../goals/single-computer-ai-research.md).

## 9. A review checklist for future features

Before introducing another public command, operation or parameter, ask the following questions.

1. Can an existing operation express this naturally?
2. Does Tuldok already possess information the agent is being asked to supply?
3. Can the information be derived from the recorded experimental design?
4. Can related reads be performed together without concealing a decision?
5. Can repeated evidence be referenced instead of transmitted again?
6. Does this capability belong in the everyday interface or a specialist group?
7. Does it introduce an ambiguous choice between similar operations?
8. Can a fresh agent discover and use it correctly?
9. Does it reduce the total cost of completing the research task?
10. Is another decision genuinely required for scientific integrity, resource control or authorization?

Preserve meaningful boundaries around approval, changes to experimental design, new compute commitments, exposure of reserved evaluation data and publication. Eliminate mechanical transfers of information between steps when Tuldok can do them reliably.

## 10. Updated development priorities

1. **Grade unfamiliar handoffs.** Keep the recorded sessions for regression evidence. Grade coverage, run attribution, statistical unit and conclusion separately, including refusal and recovery.
2. **Guard discovery as readers change.** Keep signature and argument checks alongside the mandatory typed findings regression. Test whether a fresh client can choose between case, seed and paired improvement reports.
3. **Measure task cost.** Compare full, scoped and named preloads and ordinary files. Count requests, repeated verification, refusals and time to a grounded answer before changing defaults.
4. **Reuse study selections where demonstrated.** Measure demand for bounded multi-outcome views and impact previews on delegated routes before adding operations.
5. **Protect the release candidate.** Repeat the existing interface checks alongside research tasks. Keep human usability open until the independent walkthrough.

The strongest sign of progress is that Tuldok can now answer a repeated research question with far less work while preserving the underlying evidence. The next milestone is an unfamiliar agent that can open a study, establish what ran, explain what the data support and identify the next unresolved question without an avoidable detour or an unsupported claim.
