# B71 · Which results can I still trace after a damaged transfer?

## Protocol before implementation

At d726b8e3 the offline product and input checks stop on the first
failure. Determine every run that needs restoring and which downstream
results still have fully verified chains. Check every declared tree
once even when a different tree is absent. Separate output condition
from input history. Show direct impediments by exact run ID, including
references outside a partial copy. Never infer a replacement from
a name. Keep strict verification unchanged. Fail without a report on
invalid metadata or changes to the inventory or top-level membership
during inspection. Report gaps with a separate unsuccessful exit code.
Use trusted stationary copies. This is neither authentication nor a
repair operation.

On disposable copies of the B42 decoder, images and plume exports,
verify a clean transfer, then remove the second fit and flip one byte
in the first fit without changing size. Expect two damaged fits, two
intact evaluations with incomplete chains and five fully traceable
runs. Damage the shared dataset separately and expect zero complete
chains. Restore the original files and require clean verification.
Also test external inputs, unavailable history, special files, links,
changing membership and metadata, a cycle and CLI discovery.

For the two-fit fault compare a warm Python API call with direct Python
using the same digest and a graph walk, checking inventory and directory
membership twice. Use sequential and shared parallel hashing controls.
Include discovery through encoding sorted answers for every run.
Exclude creating the copies, interpreter startup and writing the readers.
Require identical answers, one warmup and all six orders four times per
project. Clear process digest caches before each call. Keep filesystem
caches warm. Use CPython 3.12 on Linux CPUs 4,6,8,10 with 4 GiB RAM,
no swap and hidden CUDA. A competitive win requires at least 10% lower
median time than the faster direct control. Report misses. This is an
automated diagnosis task on small CPU exports, not human usability.
