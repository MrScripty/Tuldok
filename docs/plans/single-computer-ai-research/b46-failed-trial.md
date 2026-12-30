# B46 · Find the failed attempt and its diagnostic in one read

At f4daed12 a failed trial printed the failed ID to stdout, then
sent generic retry advice to stderr. A first test with the exact
run command could see the failure state and log path but missed
the trainer message. Progress has the log tails and lacks the
exit status, GPU report and product. Make a single explicit read
possible. Preserve ordinary run output. Never substitute a new
attempt, relaunch training or imply an unknown run has stopped.

## Protocol before timing

Restore both G31 GPU trials on CPU from the private PostgreSQL
archive and relocated products. Use their original run IDs. The
second trainer exited zero. Require an ownership refusal, two empty
logs, 43 GPU samples and no product. The first trainer succeeded.
Add an actual failed CPU trial with a bounded log tail. Require
exact CLI JSON agreement on ID, state, exit status, strays, problem,
GPU report, product and both logs with sizes. Check the saved run
lists before and after. Test a later successful attempt independently.

Compare fresh CLI reads of run and progress, the revised run with
logs, and one ordinary run followed by a Python read of the returned
directory using the existing safe log reader. Give Python the
import in advance. Use the same executable, checkout and warm local
caches for every request. Include command startup, response decoding
and encoding a common answer. Time one warmup then all six orders
per attempt on CPU 4, 5 GiB host limit and no swap. Require a 25%
median reduction over separate CLI requests and at most 10% overhead
against the Python shortcut. Claim a speed advantage against that
shortcut only at 10% less time. This tests retrieval of a known
attempt, excluding the inference a researcher makes from the result.
