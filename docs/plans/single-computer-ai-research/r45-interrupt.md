# R45 · Keeping optimizer updates on Ctrl+C

## Protocol before implementation

At 9406ae09 a foreground interrupt stops even a trainer registered
for checkpoint requests. Compare the ordinary interrupt with an explicit
opt-in on the CPU plume pilot, seed 17, 1,200 updates including warmup,
periodic save at 600. Use separate committed projects, private stores
and an isolated database. Hide CUDA. Use one CPU thread and a 4 GiB
client limit. Stop a build if it takes more than 600 seconds.

Send one SIGINT to the foreground builder after observing at least 750
complete trace rows. Require both builds to stop before completion
without publishing a fit. The ordinary stop should lose at least 150
logged updates relative to step 600. Require the opt-in stop to verify
a save at the last logged step and lose zero logged updates. Repeat
the opt-in after 250 rows to exercise a stop before any periodic save.
Reject a run that missed its intended interval.

Review each selected save, continue explicitly, and compare the entire
joined trace, including every repeated row, final weights and validation
scores with uninterrupted direct PyTorch. Require exact agreement and
zero builds when replanning. Retain and verify a backup of each project.
Report the observed step at signal, last complete step, saved step and
time to return. Timing is descriptive. This tests cooperative stops,
without claiming an advantage over other frameworks or protection
from sudden power loss.
