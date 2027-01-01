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
