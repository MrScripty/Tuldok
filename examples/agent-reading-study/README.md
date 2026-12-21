# Research the research workflow with an ordinary script

This is an adopted Tuldok project, not another agent harness or another trial.
It recomputes arithmetic from the **six public rows** of the first batch-enabled
reading cohort. It keeps the negative result visible so another agent can
understand why the original hypothesis did not earn support before proposing
a new test. No models, participants, network, database or private transcripts
are needed. Python 3.12 standard library suffices for the standalone script.
Tuldok's existing installed project-format dependencies are needed for `check`.

## Start outside Tuldok

From the repository root (or copy this entire directory and adjust the path):

```sh
python examples/agent-reading-study/aggregate.py
python examples/agent-reading-study/aggregate.py --check examples/agent-reading-study/evidence/aggregate.json
python examples/agent-reading-study/test_example.py
```

No-output mode prints JSON. `--output NEW_FILE` creates, never overwrites.
`--check` compares the committed aggregate byte-for-byte with a new computation.
This is **published-row aggregate consistency**, not scientific verification,
raw-log custody, agent replay or regrading. The underlying response payloads,
answers and private allocation records are intentionally absent.

## The same code in Tuldok

```sh
python -m tuldok_project check examples/agent-reading-study/project --json
```

`project/tuldok.json` uses the ordinary code in its parent directory.
`steps/recompute` declares the same command, three exact source inputs, one
summary output and a ten-second requested wall limit. Its CPU environment
declares Python 3.12 and no third-party packages. No installation is requested.
The declared command receives an existing output directory as `{output}`; it writes
`aggregate.json` inside that directory, matching the named output. This binding
was executed in a fresh local directory without a database.
The declaration and static check are usable offline. A managed build still
needs Tuldok's usual configured database, owner approval, product store,
installed compatible interpreter and committed source. No managed execution,
resource-limit enforcement or product receipt is claimed by this example.

The optional inert preview requires the separate script-preview change in
[draft #188](https://github.com/MrScripty/Tuldok/pull/188), which is not an
ancestor of this example branch:

```sh
python -m tuldok_project script --preview --stdlib --seconds 10 --title "Recompute published six-row diagnostic" \
  --source aggregate.py --source published-report.md --source provenance.json \
  --output summary=aggregate.json examples/agent-reading-study/project recompute \
  -- python aggregate.py --output-dir '{output}'
```

This does not save or run anything. It is neither an approval nor a plan.
Review the static result before using normal configured execution. The
standalone command remains usable independently of Tuldok.

## Handoff, evidence and portability

Read [the question, result, limitations and next test](project/notes/finding.md).
The copied `published-report.md` is byte-identical to public report blob
`799e47b361b0c71c14cb8632e608e52a2edefe06` at commit
`d6584249143d2fd1a562c35b0c6c3a5259e809b1`.
[Open the original report](https://github.com/MrScripty/Tuldok/blob/d6584249143d2fd1a562c35b0c6c3a5259e809b1/docs/plans/saved-evidence/reports/2026-12-19-reading-trial.md)
for its correctly resolved relative protocol/task/methods links. Relative links
inside the immutable local copy are not relocated; this README supplies the
canonical origin. `provenance.json` pins its public source and SHA-256; the
script hardpins the frozen report hash, commit and blob and refuses changed report bytes rather than silently updating the cohort.

Copy or Git-clone this entire example including the report, code, provenance,
project definitions, handoff and `evidence/aggregate.json`. There are no local
credentials, database binaries, model weights, private transcripts or external
data prerequisites. Recompute in a fresh recipient using the first commands.
This example need not contain the original report's Git ancestry: it carries
the exact public bytes with source attribution. A matching aggregate does not
prove that the original source report was correct.

Do not amend old observations to make a proposed tool win. A new investigation
needs its own protocol and records. The methods note explains the rejected
approach and the distinction between useful arithmetic and scientific claims.
