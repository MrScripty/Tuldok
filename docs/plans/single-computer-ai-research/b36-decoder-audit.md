# B36 · Qualify the decoder after adding checkpoint inspection

The R13 reader changed the checkpoint module at 129b02ca and hence the
source fingerprint that pins the CPU decoder benchmark. Reproduce the
refusal on 53d870ca before changing anything. Keep the original records.

Repeat the eight L2 fits on one CPU under a 3 GiB memory limit. This
is a correctness comparison on a busy host. For this mode record actual
initial pressure without waiting for a quiet machine and omit timing
comparisons. Keep the original gate for performance studies. Require
all four standard and all four recomputed fits to match B19 exactly
including the respective checkpoint payloads, training trajectories,
data, weights, scores, artifacts and ranking. Verify storage counts
and losses. Only register a new source after qualification. Repeat
the full interrupted decoder recovery check with the new record.
Keep evidence for prior revisions and refuse other source trees.
