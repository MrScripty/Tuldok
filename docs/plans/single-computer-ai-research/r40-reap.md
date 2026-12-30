# R40 · Confirm worker exit when a process disappears during observation

On the decoder recovery branch, [CI job 163528348662](https://github.com/MrScripty/Tuldok/actions/runs/52827455971/job/163528348662)
received unknown instead of ceased at the second status check in
test_actual_supervisor_death_drains_audio_child_and_requires_restart.
The same audio test passed once locally on 0b225aa2. The test and runs.py
match the decoder branch. CI did not record the underlying exception.

On Linux the local process reader returned ceased, unknown, ceased in
three of three trials when the parent waited for the exited child after
opening its stat file but before reading it. Reading that open file
raised ProcessLookupError (ESRCH). Waiting before opening it produced
FileNotFoundError. Waiting after reading it yielded a full zombie record.
A catalog reopening at the middle observation would block new training
as unconfirmed even though the child was gone.

Require one fresh observation on ESRCH. Never approve a restart based
on an unconfirmed read, inaccessible boot ID or a zombie leader with
other threads. Exercise the kernel race with an isolated child, include
failures of the second read, and repeat the real CPU audio supervisor
exit, catalog recovery and explicit training retry. Keep the existing
audio assertions. No new timeouts or signal behavior.
