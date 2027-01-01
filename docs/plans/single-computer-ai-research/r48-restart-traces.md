# R48 · At which training update did a restart diverge?

## Decision before implementation

At 03526335 the three reference trainers write step, loss, gradient
norm, learning rate and batch identities or offsets to trace.jsonl.
The recovery benchmark notices a changed prefix or suffix. It cannot
locate the first difference or attribute it to a particular attempt
in a long chain. A successful restoration receipt alone cannot show
that the next samples or updates agreed.

Add one CLI and Python check starting from a completed run, an
uninterrupted control trace and an explicit final step. Follow the
recorded checkpoint selections and compare every row including work
discarded after the last good save. Report the first difference by
step and field, separate replayed work from the retained trajectory,
and preserve source digests. Check the complete input before reporting
a result. Reject gaps, partial lines, non-finite values, invalid chains,
unconfirmed restores, file replacement and missing evidence. Allow only
explicit field-specific numerical tolerances. Keep step numbers, sample
IDs, integer offsets and arrays exact. Never deserialize model state,
run a trainer or infer why the first differing observation changed.

Use two levels of verification. Test controlled faults including a
three-attempt chain and interrupted work already superseded by a
different attempt. Then recover the three trusted R21 CPU projects
into clean local storage and the ordinary R45 interruption with
repeated work. Recheck their receipts and compare against the original
direct PyTorch controls. Require agreement on every step, exact
attempt and checkpoint identities, no new fits, and detection of
separate first-resumed sample, schedule and loss changes. Change
disposable copies only. Cross-check with a separate direct reader.
Bound each client to 4 GiB on two CPUs with CUDA hidden and no swap.
Treat these as correctness checks. Timing a known trace would exclude
finding the control and cannot establish a researcher speed advantage.

## Additional scale check before measurement

Stream a synthetic log for 100,000 updates with a restore at 50,000,
a parent ending at 60,000 and a single changed offset at 99,999.
Use a separate CPU process and prebuilt traces totaling over 24 MiB.
Require 10,000 repeated updates, the exact changed field, step and
attempt, and less than 16 MiB additional Linux peak RSS over the
process high water mark immediately before comparison. Record the
absolute peak as well. This exercises the streaming reader in isolation.

## Results on December 30, 2026

At 6868ca53 all four restored histories matched the uninterrupted
controls exactly. The separate reader compared each parent with the
corresponding control prefix and each continuation with the suffix
after its confirmed checkpoint. We checked the run IDs, commits, selected
checkpoint identities, row counts and SHA-256 digests. The CLI and API
agreed on 4,048 retained and 150 discarded observations. The run lists
were unchanged. No models ran during this check.

| CPU study | Restore | Parent ended | Final step | Changed sample / learning rate / loss detected at |
| --- | ---: | ---: | ---: | --- |
| Byte decoder | 27 | 27 | 48 | 28 / 29 / 30 |
| Character flow | 932 | 932 | 1,600 | 933 / 934 / 935 |
| Plume transport | 739 | 739 | 1,200 | 740 / 741 / 742 |
| Plume after ordinary interrupt | 600 | 750 | 1,200 | 601 / 602 / 603 |

Each column of changes represents a separate fault in a disposable
resumed log. The report identified the step, field and retained attempt
in all twelve cases. In the last study, the matching parent observations
at 601–603 did not hide these changes. Restoring the bytes restored the
exact reports. This tests recorded fields and cannot certify unlogged
training state or authenticate a control.

### Repeat

Use trusted [R21](r21-measured-stop.md) backups and the ordinary
[R45 interrupt](https://github.com/MrScripty/Tuldok/pull/638) backup
with their original direct PyTorch controls. Use a separate empty
PostgreSQL 16 database, private project home and unused destination.
Use the SHA-256 from each original receipt and the final step above.

```sh
tu verify-backup "$archive" --expect "$digest" --json
tu recover-project "$archive" "$destination" --expect "$digest" --json
tu runs "$destination/project" --json
# Select the successful fit, then use direct/products/fit/trace.jsonl as the control.
tu run "$destination/project" "$fit" --check-trace "$control" "$through" --json
```

For an independent check, read each file with Python json.loads per
line. Check consecutive control steps starting at 1. Require
`parent == control[:len(parent)]` and `child == control[restored_step:]`.
On a disposable copy only, increment every offset or replace the batch
digest with 64 zeros in the first child row. In separate copies add
1.0 to lr in the second row or loss in the third. Require exit 3 with
one mismatched row and no other changed fields.

The [scale check](r48_scale.py) used 38,468,138 bytes across three logs.
It located the one changed offset at 99,999 and counted 10,000 repeated
updates. Peak RSS before and after was 25,064 KiB on the first check
and 25,224 KiB with the published driver at 0bbf01f7. An unchanged
high water mark still allows allocations below the previous peak.

```sh
export CUDA_VISIBLE_DEVICES='' PYTHONDONTWRITEBYTECODE=1 PYTHONPATH="$PWD:$PWD/tests"
plan=docs/plans/single-computer-ai-research
for mode in create check
do
  systemd-run --user --scope -p MemoryMax=4G -p MemorySwapMax=0 taskset -c 10,12 \
    python "$plan/r48_scale.py" "$new_directory" "$mode"
done
```

### Regression checks

On Python 3.12.3 with CPU PyTorch 2.14.0, PostgreSQL 16 and private
settings, 140 of 142 tests passed in the following command at 6868ca53.

```sh
python -m unittest -v test_restart_trace test_tuldok_project_continuation \
  test_tuldok_project_v1 test_tuldok_project_cli test_tuldok_restarts test_tuldok_decoder_benchmark
```

The two skipped disk tests passed separately on the same test cases
during development in a [private 8 MiB volume](plan.md#r8-linux-verification).
The first sandbox failed before reaching the intended storage fault.
A separate writable temporary area for the runtime fixed that setup.

After moving the CLI flags and documentation to avoid a conflict with
PR 637, all 34 reader, CLI and three-attempt checks passed at 0bbf01f7.
We also combined 03526335 with PRs 631–633 and 636–645 in ascending
order and this change. On tree 1f6cab4858d42f0cf9ebca1db68cc659d7bf5f6a
all four recovered studies and twelve fault checks gave identical reports.
All 28 selected checkpoint and trace tests passed. Mixing the trace
check with logs, lineage, checkpoint verification or restore verification
returned usage errors without emitting a verdict.

Private receipts, original and combined reports, scripts, test logs
and revision lists are in restart-divergence-2026-12-30. These are
targeted CPU integration checks. Candidate GPU performance and
comparisons with alternative workflows remain open.
