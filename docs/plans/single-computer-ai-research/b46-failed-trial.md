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

## Results on 30 December 2026

All 63 requests including warmups agreed within each attempt. Both
project histories were unchanged. The refused trainer had an exit
status of zero, 43 samples, an ownership stop, empty logs and no
product. The published trainer also exited zero with empty logs.
The CPU failure showed the validation error and the last 8,192 of
9,001 stdout bytes. A separate regression test verified the failed
attempt after a successful retry.

| Attempt | Two CLI calls (ms) | One CLI call (ms) | CLI plus Python (ms) | Time saved vs two calls |
| --- | ---: | ---: | ---: | ---: |
| GPU refused | 453.3 | 222.1 | 226.5 | 51.0% |
| GPU published | 553.1 | 284.3 | 289.5 | 48.6% |
| CPU failed | 483.4 | 220.3 | 226.8 | 54.4% |

All three passed both retrieval targets. The combined command took
1.8–2.9% less time than the Python shortcut. That falls below the
10% threshold for claiming an advantage. These medians cover six
local reads per route after warmup. They do not measure how long
it takes a researcher to understand or fix the failure.

## Repeat the comparison

Use Linux with CPython 3.12.3, PostgreSQL 16 and the project settings
for an isolated restore. Restore the private G31 trial records and
products, review the run relocation, apply it to the copy and rebind
the project. No GPU is needed. For the CPU case, write a fit.py that
prints `'x' * 9000` then raises `SystemExit('validation split is empty')`.
Create a fresh project beside the script and record the failed run ID.

```bash
export CUDA_VISIBLE_DEVICES='' PYTHONPATH="$PWD:$PWD/tests"
python -m tuldok_project trial --yes --cpu "$(command -v python)" --stdlib \
  --output cost=cost.json "$cpu_project" failed -- python fit.py '{output}'
# The preceding command should exit 1. Use the ID it printed below.
systemd-run --user --scope -p MemoryMax=5G -p MemorySwapMax=0 \
  taskset -c 4 python docs/plans/single-computer-ai-research/b46_replay.py \
  "$gpu_project" "$published_id" "$refused_id" "$cpu_project" "$failed_id"
```

The [measurements](b46-timing.csv) contain attempt, round, method
and elapsed nanoseconds in execution order. Exclude round zero and
take the median per attempt and method. The [replay](b46_replay.py)
checks the answers and run lists. The local CLI, trial, CUDA trial,
trial checks and decline suites passed all 100 tests with CUDA hidden.
