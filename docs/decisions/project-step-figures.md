# Inspect a drawing from a named step output

The vote study had a table in Train and a drawing in a local product
directory. Readers had to find the right copy themselves. A separate
file endpoint would also need a way to identify the selected producer
and check the exact bytes from that run.

## Who owns a read

Previously output_tables chose declared CSV files, resolved runs,
verified the product and constructed producer metadata. Replay and
case notes called those CSV helpers. Now step_outputs owns eligibility,
selection and capture for both tables and figures. Discovery uses file
declarations only. The project service checks inspect access and resolves
the selection under the project lock. One verification per producer
captures the selected bytes and their digests. A table checked during
replay reuses that inspection. The CSV decoder still owns rows, pairing
and filtering.

Train requests a drawing only on demand. It sends the checked local
run, name and file hash from a matched validation study. That later
request verifies the product afresh, checks the pin and decodes the
captured bytes without reopening a path. A run drawer can inspect
its own output without a study. Reopening a hidden picture reuses the
same view. An explicit recheck replaces it. Switching projects discards
the old display, including late replies.

The project script chooses what to draw. The figures module reconstructs
a [bounded subset](../contracts/script-v1.md#static-step-figures) for
an image element. No project XML goes into the page as markup. The
catalog and existing media routes keep their own file addressing and
access rules. They cannot establish which receipt a drawing belongs
to. Their accepted media types are unchanged.

## Returning to evidence

Train already retained one checked file panel. A study opened through
Experiment notes had a completed comparison but no file panel, so
choosing another study lost the first result. The same previous
selection now accepts a completed study read or a completed inline
file check. Both use the original check time. The selection owns the
page and comparison, and the checked file object owns its figure view.
Changing pages and checking again create new reads. Failed and pending
reads are ineligible. The existing session reset clears both selections.
Returning grants no authority to build or skip approval.

## Compatibility and rollback

No dependencies, definition changes, database migration or new receipt
fields. Discovery adds figure_outputs and replay adds a figure flag to
local file details. Earlier projects can already declare SVG files.
An unsupported drawing leaves the original and its checks intact.
Older clients can continue reading tables. Revert the workspace and
service together to withdraw previews. Project files, original hashes
and ordinary script execution need no changes.

The [browser exercise](../plans/finding/vote_evidence_check.py) compares
the rebuilt image to a known original, checks the paired table navigation
and changes sessions during a request. The project figure tests cover
Python, CLI, single capture, malformed content, access and integrity.
The HTTP tests exercise an inspect-only client.
