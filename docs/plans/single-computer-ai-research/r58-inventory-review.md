# R58 · Does the newest checkpoint stay newest during review?

## Protocol before implementation

At ce53caa1 the recent, latest and discovery readers hold a shared
lock and check that the same checkpoint directory is still present.
A trainer publishing through Tuldok honors this lock. A separate
transfer or manual restore can add a published step inside the
existing directory while the reader hashes a large state.

Reproduce that interleaving on copies of the R43 decoder and plume
saves. Move step 26 or 739 out of the directory. Put it back during
the first payload read of step 25 or 600. Check both the latest
plan selection and the recent audit. A changed listing must stop the
review without returning a stale selection. On a new stable review
require both verified steps and the exact latest identity. Corrupt
the latest save, require refusal without fallback, then repair and
verify. Check changes to omitted slots, private writes, new roots,
discovery and limits. Verify source archive hashes before and after.

Keep the existing lock and bounds. Do not load trainers during review
or hash payloads again. Preserve identity rechecks after long reads.
Exercise real continuation, interrupted writes, CLI and checkpoint
tests in isolated storage with PostgreSQL 16. If the bundled reader
changes, repeat the R43 direct and managed decoder training checks on
CPU 8 with hidden CUDA, one math thread and a 4 GiB limit without swap.
Require matching scientific fingerprints in both activation modes.
This is a correctness test under concurrent file transfer. It cannot
establish an end-to-end recovery time advantage.

## Findings on 1 January 2027

Run [r58_race.py](r58_race.py) with a verified R43 input folder and
`before` on ce53caa1 or `after` on b35784a1. Each reader saw the
same directory throughout. Only the membership changed.

| State arriving during review | Old latest and audit | New latest and audit | Fresh review |
| --- | --- | --- | --- |
| Decoder step 26 | Returned 25 | Both refused | Verified 26 and 25 |
| Plume step 739 | Returned 600 | Both refused | Verified 739 and 600 |

In both projects a damaged latest save remained unusable until
repaired. A second bounded directory scan compares all published
step numbers and the count of private writes. It reuses the lock
and reads no additional state bytes. This catches differences
between the two scans, including a previously missing root. It
cannot detect every transient change or prevent later changes.
Staging still has to check the approved identity.

The five new regression cases first failed on the old reader.
The focused group passed 57 tests. A broader exercise including
cancellation and interrupted writes passed 180 with two skips.
Both skipped tests passed separately on a private 8 MiB volume.
The R43 source checksums matched before and after. With the new
reader, [restoring decoder step 26](r43_decoder.py) reproduced the
recorded B48 update 27 including offsets, loss, gradient and rate.
In the [B68 plume trial](b68_trials.py) a damaged step 602 was
rejected. The script explicitly approved step 600 and verified
all 600 remaining updates and the final state against the control.
Only disposable copies were damaged.

## Loss of the benchmark process

The outer measurement process exited with status 143 during the
fourth fit. The cause is unknown. The managed trainer completed
successfully. Its project already contained the accepted dataset
and fit. A new review requested validation alone. Building that
review and verifying the exported inputs reproduced the expected
recompute fingerprint and ranking. The next plan required zero
builds. This is one observed recovery after losing the caller.
It does not exercise power loss or an interrupted trainer.

The retained fit lacked a complete measurement record. The
qualification kept the first three rows verbatim, checked their
source, settings, rank and fingerprints, and ran the other five
profiles with the original harness, including a fresh fourth fit.
The recovered fit is excluded from the eight rows. The private
archive checkpoint-membership-2027-01-01 retains its repository
bundle, accepted products, validation review and provenance.

## Decoder qualification

Only the bundled checkpoint reader changed in the
[source inventory](r58-sources.json) relative to R43. The
[eight complete profiles](r58-decoder.json) matched the earlier
fingerprints and rankings in both standard and recomputed training.
Each fit had 50,563,072 parameters, 48 updates and a save at step 24.
Four rows have CPU pressure flags. Use this as correctness evidence
only. For a fresh run in the reference CPU environment use

```sh
CUDA_VISIBLE_DEVICES='' python -m scripts.benchmark_decoder_recompute \
  /path/to/new-output --core 8 --verify-only
```

The final decoder, restart, CLI and checkpoint group passed all
92 tests. The bundled helper check also passed separately in the
lightweight environment. The January agent review suite passed
all 66 tests on main at 1a4ab1bf and again with b35784a1 and the
A74 drawer at 2fe9e31a applied together.
