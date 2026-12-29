# A24 · Find the right way into a research project

At 05779315 the project operation is named `project.summary`. Trying
`tu summary` failed during the plume handoff. The local route for a
saved study is `tu saved-case PROJECT --summary`. The top-level help
mentions it after a list of every command. The same list is repeated
above the individual descriptions.

Before changing help, keep all command names and subcommand behavior.
Put a script, a saved study, a build preview and a failed recipe
within the first screen of help. Require every example to parse and
the top-level text to shrink at 80 columns. Show the different entry
points for CLI, Python and MCP together at the beginning of the
quickstart. Keep explicit checking of an author's account.

Check both motion projects and their Git bundle clones. Read the
summary offline. Compare the five author fields to the Python project
operation. Follow its selection to check the files. Verify the
cited runs and the build plan are unchanged. This checks the routes
with the task known. It cannot measure discovery by an unfamiliar user.

## Results

On Python 3.12.3 with 80 columns the top-level help went from
11,183 to 9,623 UTF-8 bytes at 4ea79a21. The seven examples parsed,
including all four routes within ten lines. All command descriptions
remain. Run the CLI entry, offline and decision proposal surface checks
with the repository and tests on PYTHONPATH.

```sh
python -m unittest test_tuldok_project_cli.EntryGuide test_tuldok_project_cli.WithoutDatabase test_decision_proposal_surface
```

All 28 checks passed. Both [motion projects](https://github.com/MrScripty/Tuldok/pull/446)
provided 2,024 bytes through `tu saved-case project --summary` from
their project roots with the database URL unset. Each Git bundle
clone produced identical text using the same relative path. Absolute
paths change the suggested check and preview commands. For each
connected project, the [Python research read](../../contracts/script-v1.md#open-a-project-with-its-research-question)
returned the same five author fields. Following its verification
selection matched both files and the same two cited run IDs. Run
history and the transfer plan were byte-identical before and after.
Neither scheduled a build.

## Decision for the research workflow

Keep the [single-computer goal](../../goals/single-computer-ai-research.md)
active. Prioritize discovery and evidence interpretation inside its
workflow requirement. Use real studies to test changes. Hold off on
changing default profiles or introducing another layer of study
commands until independent tasks show a benefit.

* **Discovery has a cost in both directions.** The [research profile](a14-project-tool-discovery.md)
  reduced the initial inspect-only list from 126 tools to 14. Loading
  specialists on demand added two requests to both scripted tasks.
  Preloading saved those requests when the task was known. An agent
  encountering a new problem must still find the right group.
* **Preserve decisions that matter.** [Diagnosing a failed fit](a13-recipe-review.md)
  took two calls instead of three while retaining the successful
  producer. [Opening a study](a16-research-summary.md) and
  [checking its evidence](a17-study-check.md) remain distinct.
  An author can report a failed hypothesis in a perfectly reproduced
  experiment. Showing only a green check would mislead the reader.
* **Repeated evidence is a real cost.** The [comparison set test](https://github.com/MrScripty/Tuldok/pull/440)
  recovered all 42 results with 120 evaluation reads instead of 1,008.
  This measures a local Python path. The [selected file test](https://github.com/MrScripty/Tuldok/pull/447)
  also reduced mechanical work while narrowing the verification scope.
* **Smaller or clearer responses do not ensure sound conclusions.**
  [Explicit checks on JEPA](a18-reading-decisions.md) raised exact
  answers from 2/12 to 5/12. The [throughput follow-up](https://github.com/MrScripty/Tuldok/pull/445)
  stayed at 3/12 and introduced a false pass on missing data. These
  are repeated tasks on two local models. Neither measures successful
  end-to-end use by an unfamiliar agent.

For the next evaluation, freeze tasks and grading before testing
unfamiliar agents. Include choosing the right entry, keeping a failed
attempt separate from an older product, distinguishing case variation
from independent fits, deciding when a rebuild is needed, and handing
off an unresolved mechanism. Compare against the full profile and
ordinary files on matched evidence and permissions. Record incorrect
conclusions, unnecessary executions, sequential calls, model tokens and
time to a correct answer separately. Treat proposed percentage targets
as hypotheses until a baseline exists. Reserve the human walkthrough
for a complete candidate.
