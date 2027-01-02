# R62 · Finish the session record before releasing an idle model's directory

[CI run 53197968324](https://github.com/MrScripty/Tuldok/actions/runs/53197968324)
on the steering priority branch failed during temporary directory cleanup
in `Supervisor.test_an_idle_model_stops`. The branch changes no serving
code. Its idle stop had already passed the state and reason checks.

## Before changing the supervisor

On b1d1e357, pause the idle stop after its local backend has stopped
the worker. Close the supervisor, remove the files in the isolated
session directory and release the stop. Three of three attempts left
a new session.json and rmdir failed with errno 39. Separately pause
the final callback after the process exit signal. The logger had
finished and the same file reappeared.

Exercise both orderings with real CPU stand-ins and events. Require
the final recorded reason and diagnostics when close returns, no
recreation after removing the record and no remaining adapter.
Keep the ordinary stop, failure, approval and HTTP tests. Preserve the
existing shutdown time limits. Never target an existing model server.

## Result

The process exit event preceded the supervisor callback, and the
background idle stop wrote session.json again after its backend
returned. Either writer could run after close returned. Both new
tests failed before the change. One found a recreated file. The
other found that the last diagnostic had yet to reach disk.

The supervisor now records the completed exit once under its lock.
Close handles an already signalled exit if its callback has yet to
do so. The idle stop keeps its initial state transition and no longer
writes after its backend returns. This covers completed worker exits.
It does not extend the timeout for a backend that fails to stop.

In a fresh CPU-only worktree with a temporary PostgreSQL database and
isolated loopback, all 29 serving tests passed. The original idle test
also passed 12 consecutive runs. Replaying the initial directory
removal probe three times and the delayed callback probe once left
the directory empty each time. The log reader was already finished.
The regression tests use events to hold each late writer in turn.

With a disposable project database configured, run

```sh
PYTHONPATH=.:tests CUDA_VISIBLE_DEVICES='' python -m unittest test_tuldok_project_serving
```
