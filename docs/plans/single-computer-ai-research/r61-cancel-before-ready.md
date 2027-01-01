# R61 · Preserve a cancellation that arrives before READY

A [CI run](https://github.com/MrScripty/Tuldok/actions/runs/53191256705/job/164716924337)
observed an interrupted, prepared attempt while waiting for cancellation.
Its generic supervisor error did not identify the exception. The original
three-attempt test passed locally on c2c97950. Its simulated device claims
require no GPU.

## Reproduction and change

Use a real helper. Request cancellation immediately and let the helper
send READY and the terminal notification, write a valid cancellation
receipt and exit. Resume a poll that previously saw an empty socket.
The next read still needs to compare the READY identity to the child's
process record. On the old code the first poll collected the child,
removing that record. The next poll failed with FileNotFoundError.

The [regression](../../../tests/test_recipe_process.py) waits for
exit without collecting the child and simulates one empty read.
The initial failure took 0.187 seconds. The identity matched and
the receipt showed cancellation when just the premature collection
was suppressed. An additional run through a private PostgreSQL catalog
reproduced the interrupted, prepared state and generic error seen in
CI. This establishes a cause of the symptom. The original CI exception
was unavailable.

Defer process collection until READY has been verified or the channel
is lost. Keep the live identity comparison, deadlines, GO barrier and
receipt checks. The existing close path still waits for the helper.

## Verification

The original regression, the catalog reproduction and the concurrent
dispatch test passed together after the change. The first two checked
for cancelled and drained. The focused test also required no GO and no
output. Repeat on Linux with local PostgreSQL set up for the catalog
tests, from the root of the checkout.

```sh
PYTHONPATH=.:tests python -m unittest test_recipe_process test_run_concurrency
```

Private evidence is in launch-cancel-2027-01-01 under Tuldok Research.

The 41 process and concurrency tests passed in 86.8 seconds on
CPUs 8 and 12 with a 4 GiB memory limit, no swap and CUDA hidden.
An initial 2 GiB limit left the two real CPU attempts queued.
The default reservations require 1 GiB per job plus 1 GiB spare.
Only the test scope's memory limit changed for the rerun.
