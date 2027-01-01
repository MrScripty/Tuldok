# R59 · Identify an unreachable database before recovery

While recovering F18 for F19 the isolated PostgreSQL server used
port 55563 and the client requested 55562. The CLI suggested checking
the profile and free space. Correcting the port recovered 896 products
and reused the lookahead study without rebuilding it.

Reproduce with a missing Unix socket. Tell the researcher which
connection settings to check without disclosing any credentials,
host or driver message. Preserve the unavailable error code, separate
later database failures, busy refusals and source-only recovery.
Check that no partial checkout or schema is left and a corrected retry
succeeds. Use private PostgreSQL 16 and CPU tests with CUDA hidden.

## Verification on 1 January 2027

The new missing-socket test reproduced the old message. After the fix
all 47 tests across recovery, backup guidance, source-only recovery,
project backups and Map receipts passed. Python kept the unavailable
code. Both CLI and Python messages omitted the socket path, database,
port number and user. A simulated database failure after taking the
project lock kept the later-stage guidance.

The F18 backup pinned at
`10f250a0a621b3630b5fdf442becaa354966345a772bc8bae4e90d211c4054e1`
reproduced the wrong-port failure without creating the checkout or
project home. A corrected retry at the same destination recovered 896
runs and products at db771a97. The lookahead plan had zero builds,
blocked steps and GPU steps. The client cannot infer which connection
setting is wrong from this refusal.
