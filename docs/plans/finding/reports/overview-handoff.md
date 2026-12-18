# Open the author's report from Git

[Protocol ae2c6855](../plan.md#read-the-delivered-finding-on-overview) · [Original deliveries](handoff-discovery.md) · [Selection and rollback](../../../decisions/project-display-reads.md#which-finding-opens-with-a-project)

All three Lab authors wrote a report. Opening the original deliveries
previously gave no saved validation decision in all three cases. The
owner now sees the finding and can read the comparison without a build.
These are the original claims. None of these reads verifies the claim.

| Git tip | Report | Declared by an embedded receipt |
| --- | --- | --- |
| c6c5569f5c | Directional gains, separate JSON | No embedded receipt |
| 180a8caf47 | Directional gains, commands and run IDs | No embedded receipt |
| 483f39f8c6 | Directional gains, CSV comparison | Two validation steps and one frozen final step |

[Overview at 1366 pixels](screens/handoff-1366.png) · [Expanded at 480 pixels](screens/handoff-480.png)

## Repeat the check

Use separate Git copies of the three author tips, with the installed
runtime. From each repository root with no database configured run

```bash
tu saved-case projects/surrogate-lab --summary
git show HEAD:HANDOFF.md
```

Compare the printed revision and first 1,200 characters with the
document and the complete text with the Python result.

```python
from tuldok_project import v1

folder = "projects/surrogate-lab"
report = v1.read_decision(folder, include_handoff=True)["handoff"]
assert report["state"] == "unchecked"
assert v1.read_decision(folder) == {"decision": None, "path": "validation-case.md"}
```

The disconnected checks agreed for each delivery. Open each copy with
a private desktop profile and sign in as the owner. Use the [browser
check](../handoff_check.py) with the Playwright page at 1366 × 768,
project folder and an empty screenshot directory. Each opening showed
the same revision and the narrowing claim. Enter expanded a real table
and Space collapsed it. The card fit at 480 pixels. Each reload through
collapse made one saved_case request and no resume or build request.
Synthetic markup in the renderer created no executable elements,
active links or image requests.

The first observer was installed after the page opened and missed
the initial request. A later test tried changing a network response
that lacked the handoff field. The final check observes a fresh reload,
then passes synthetic text directly to the same component after the
real delivery has passed. All three passed. The check covers the
report card. The narrow navigation bar still scrolls horizontally.

## Refusals and limits

The first three regression tests failed before implementation. They
now cover uncommitted edits, mismatched identity, nested code roots,
absent Git, missing documents, symlinks, controls, size, malformed
receipts and saved study priority. The owner read succeeded with the
workspace lock held and database opening disabled. Delegated access
was refused. A missing root handoff opened no Git blobs.

Development runs covered 54 snapshot and export tests, 65 case note
and replay tests and 78 service, HTTP and Python interface tests. An
interrupted service run was retried. A later change to the operation
help broke the registry's single sentence rule. We corrected the help
and repeated all 78 interface checks. These checks use isolated copies.
No trial was rescored. We have yet to measure whether an unfamiliar
reader chooses the required scope or whether researchers prefer the view.
