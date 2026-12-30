# R26 · Can I tell whether to change readers or replace my copy?

While recovering the W58 parent for the W59 JEPA study, the reader at
1f1da191 refused a backup that carried its active Git branch. The reader
at dc6c9c31 recovered the same bytes and reused the original prediction.
The first reader's generic error left the researcher guessing whether
to replace the copy, change the reader or recheck the expected identity.

## Checks before implementation

Use the W58 branch receipt, the private W58 library backup and the
plain W59 study backup. Reproduce the old refusal at 2da94634. Keep
originals read-only. With a matching independent digest, distinguish
an unsupported receipt from a changed receipt, a different expected
identity, a damaged payload and an incomplete folder. Never print
untrusted fields, file names or digests. Do not infer the writer version
from a field or assume a matching receipt makes an archive safe.

Keep the accepted schema unchanged. Retain error code stale and the
CLI exit status. Compare Python verification, CLI verification and
recovery. Check that refusals precede database access, Git and target
creation. Use disposable copies for mixed and damaged cases. Exercise
both the main reader and an integration with branch and library support.
Recover the original projects in isolated storage with matching readers.
Check branch, revision, run and product IDs, selected plans and library
bytes. Rerun project backup and recovery regression tests.
