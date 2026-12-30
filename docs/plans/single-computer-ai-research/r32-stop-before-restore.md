# R32 · Does cancelling a restart prevent the copy and trainer launch?

## Protocol before implementation

At 2de61efd, ask to cancel through the project at the start event of a
reviewed CPU continuation. Count attempts to copy a checkpoint or start
a command. Repeat with cancellation arriving as the copy finishes,
during the last input check and at the custodian. Require no subsequent
command launch after an observed cancellation. A copy already running
can finish. Preserve the existing digest, selection and runtime checks
for all continuations that start. Keep checkpoint stop requests separate.

Require a cancelled attempt without an invented exit status, product
or confirmation. Leave the selected parent intact and resume it again
with the original receipt. Test both ordinary and faster polling, GPU
waits without hardware and interrupted staging. Use an isolated PostgreSQL
16 cluster, CPU only, 5 GiB without swap. Also exercise a retained
decoder checkpoint over 500 MB and verify both copies outside timing
where staging occurred. Compare bytes written as the primary outcome.
This cancellation check cannot demonstrate faster successful recovery.
