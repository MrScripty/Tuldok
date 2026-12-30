# R33 · How much work preceded this benchmark score?

## Before implementation

On 2a10bdf3 a researcher can follow the recorded parents of a scored
fit. To see how much work each stop put at risk and when the child
first logged a later step, the researcher has to open each run in
Train or look it up separately. Retrieve that evidence with the
existing comparison and lineage reads. Use the child's confirmed
restoration report for each selection. Add no per-run queries, log
reads, checkpoint reads, writes or recalculation of timings.

Check a two-stop comparison against the original run details.
Distinguish a logged step gap from actual repeated work and a first
observed log from the exact moment a trainer advanced. Do not invent
times for missing, contradictory or unconfirmed measurements. Keep
zero observations, earlier reports, missing payloads, truncation,
separate baseline lineage and the original identities. Test CLI, Python
and workspace views. Compare with the retained B48 decoder recovery.
Use an isolated PostgreSQL 16 cluster and CPU-only readers.
