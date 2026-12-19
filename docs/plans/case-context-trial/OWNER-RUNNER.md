# Owner runner: synthetic case-context trial

The runner is for one fixed synthetic classification packet. It is not a
general harness, a sandbox, or evidence of model or scientific performance.
It preserves the earlier Lab allocation. Run from a local Tuldok checkout
with an already installed Python environment; nothing is downloaded.

## Freeze the allocation

Keep the scorecard and protocol out of the participant packet. Select full
local commit IDs for fixture and product separately, and the exact original
file relay. Use a fresh private directory path that does not exist yet.

```sh
python docs/plans/case-context-trial/runner.py prepare \
  --repository "$FIXTURE_REPO" --fixture-revision "$FIXTURE_COMMIT" \
  --tuldok "$PRODUCT_REPO" --app-revision "$PRODUCT_COMMIT" \
  --rubric "$PRIVATE_RUBRIC" --protocol "$PRIVATE_PROTOCOL" \
  --relay "$ORIGINAL_RELAY_PY" --seed 45 --out "$OWNER"
```

Record the integer seed in the protocol and do not choose a different seed
after seeing any results. Python's seeded RNG selects which arm goes first
in block 1; the order alternates across three matched blocks. Fresh random
opaque slot IDs are not route descriptors.

Preparation reads the exact committed task and 11 regular source blobs
(3 KiB per file, 16 KiB aggregate), and preflights six actual
`python -m tuldok_project.case_context` invocations from a clean archive
of the pinned product package. It checks authored declarations, Git
source/card IDs and unknown scientific sampling fields, and freezes the
six exact compact stdout responses. The run measures discovery and
interpretation; it does not measure CLI runtime. The frozen allocation
records both full revisions/trees and hashes of the runner, relay, task,
rubric, protocol, source files and responses. The participant does not
receive the allocation, protocol or rubric.

## Run each listed slot once

```sh
python docs/plans/case-context-trial/runner.py session "$SLOT" --out "$OWNER"
```

Start the clock immediately before delivering the common task and menu.
Only the candidate receives the single extra case-context menu line.
Evidence requests must be sent as a single `request PARTICIPANT_TEXT`
line each; never copy newlines as owner controls. For either arm export
responses the same way into that participant's relay file, in a private
owner-created directory:

```sh
python docs/plans/case-context-trial/runner.py export "$SLOT" \
  --out "$OWNER" --target "$PARTICIPANT_RELAY_JSON"
```

Export processes the frozen original relay privately and atomically replaces
the selected participant response file. Wait for the cursor to reflect the
submitted requests before acknowledging. Export refuses after the 300-second
deadline; acknowledge by then or do not count it as delivered. Track last
acknowledged cursor privately when reporting delivered bytes. Request attempts
after the first 20 are counted in the terminal record but receive no evidence.
The answer is recorded first-only via `finish PATH` (the owner supplies the
private file containing the original submitted answer); word count uses
whitespace splitting with no Markdown exemptions. No slot may rerun.

If the session exits without a terminal record, verify exit and use
`reconcile SLOT --confirm-session-exited --out "$OWNER"`; it preserves
logged progress, invents no end time, and cannot recover an unrecorded answer.
Keep that attempt in the denominator.

Once all six slots have terminal records:

```sh
python docs/plans/case-context-trial/runner.py blind \
  --out "$OWNER" --target "$ANONYMOUS_ANSWERS"
```

Give graders only anonymous answers, the task and frozen private rubric.
Keep the key private until both scores lock. A read-only scope is instructed,
not technically enforced, and relay time includes operator overhead.
