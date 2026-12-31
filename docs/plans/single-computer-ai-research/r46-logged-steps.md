# R46 · Which update actually appeared first in the resumed log?

## Protocol before implementation

In [R45](https://github.com/MrScripty/Tuldok/pull/638) the launcher
observed steps 609, 758 and 265 on its first qualifying polls. The
resumed traces began at 601, 753 and 255. Polling is useful for
elapsed time since staging but can skip the first logged step.

Keep the sampled observations unchanged. Record the first complete
metric strictly beyond the selected checkpoint and, separately, beyond
the parent's last known logged step. Preserve the trainer clock for
each. Never use it to date an update relative to staging. A sparse
metric cannot establish the first optimizer update. Only record
evidence from a bounded, ordered log prefix. A missing, ambiguous or
unsafe prefix must leave the unsupported answer unknown without
invalidating a confirmed restoration.

Check six retained continuations, the three R45 projects and the three
[R21](r21-measured-stop.md) reference models. Independently parse the
complete child logs and update traces. Require the same first step on
both thresholds for each dense log and identical trainer timestamps
to the original metrics. Check the older stored reports separately
without rewriting them. Repeat one CPU plume stop and continuation
through the CLI on a new project and require exact trace, weights,
validation and reuse against direct execution. Verify the JSON,
human-readable run report and workspace. Use one CPU thread per fit,
CUDA hidden, a private database and at most 4 GiB for the study.
