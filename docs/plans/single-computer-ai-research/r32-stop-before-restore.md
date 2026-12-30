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

## Results on 30 December 2026

The old builder copied the checkpoint despite a request at the start
event. It called the launcher after cancellation at the end of copying
and after the last input check. In a separate custodian test with a
pre-existing cancel file, both polling modes returned signal 15. The
child process had been started in each case.

At 5e79ff6f all five cases passed. The builder checks immediately
before staging, after checking a retained copy, as launch begins and
after verifying inputs. The custodian also checks for a pending signal
or cancellation before opening command logs. A request observed there
results in zero command seconds, zero strays and a null exit status.
An already running copy can finish. A stop racing the final check can
still reach a running child. Cooperative checkpoint stops remain
separate. See the [cancellation contract](../../contracts/project-folder.md).

### Real decoder payload

Use the [B48](b48-restore-overlap.md) private output containing step
24. For each stage call select the receipt by its original digest,
set a 2 GiB disk budget and use a fresh directory. Touch the attempt's
cancel file only in requested cases. Check the original payload and
each copied file independently against the receipt before accepting
the observation. Require separate inodes. Use CPU affinity 8 and 10.

[Raw observations](r32-results.json) include three calls per condition
per implementation. All three cancelled calls previously staged
606,915,037 bytes each. **All three now staged zero bytes** and
recorded not-staged. All six ordinary calls staged the full payload.
Median cancelled staging time went from 420.438 ms to 0.078 ms.

The initial ordinary medians went from 424.459 to 605.878 ms, with
one call near two seconds. For a second check, flag more than 5%
additional median time. Use a fresh interpreter per copy, one warmup
per version and six alternating pairs. Median ordinary staging took
609.052 ms before and 614.448 ms after, 0.89% longer. The rotation
records include both warmups in round zero and the ten-second CPU
pressure reading before each call. Keep the initial slowdown and
the follow-up separate. Neither comparison measures time to resume.

In a separate managed integration fixture, republish the verified
payload under a fresh interrupted run ID, keeping its compatibility
key, and review a continuation. Request immediate cancellation through
the project in the start callback. Check for no child log, staged
directory or product. Review the same parent again and use its
original decoder, packed stream and settings. This second attempt
confirmed restoration. The next three updates matched the original
[B48 trace](b48-starts.json) exactly, including offsets, loss, gradient
norm and learning rate. The original and republished payload digests
still matched. This check stopped at step 27.

### Tests

Use the CPU PyTorch environment and a disposable database with the
test setup in [the plan](plan.md). Run the following from the root.

```sh
export PYTHONPATH="$PWD:$PWD/tests" CUDA_VISIBLE_DEVICES=''
python -m unittest test_tuldok_project_continuation test_tuldok_project_launcher \
  test_tuldok_project_builds.Ownership test_tuldok_project_cuda_trial \
  test_tuldok_project_steps.Built.test_a_step_is_cancelled_like_any_run \
  test_tuldok_checkpoint_stop test_tuldok_project_sweeps.Halving \
  test_tuldok_project_build_requests.Worker.test_cancelling_in_each_state \
  test_tuldok_project_build_requests.Worker.test_a_changed_code_selection_cancels_the_queue_before_launch
```

The launcher and ownership group passed 92 tests. The continuation
group passed 48 with two private-volume skips. An additional 38 checks
passed, including new tests for retained copies, pending signals and
invalid outcomes. The groups overlap. Rerun the two private-volume tests
with TULDOK_TEST_PRIVATE_TMPFS=1 and TMPDIR on an isolated 8 MiB tmpfs.
Our first sandbox left no writable temporary directory for PyTorch
and failed before saving. Giving the trainer a separate writable /tmp
while preserving the project limit allowed both tests to pass, including
the full-volume staging and outcome publication paths.
