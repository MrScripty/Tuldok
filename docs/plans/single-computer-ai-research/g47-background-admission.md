# G47 · Why is GPU admission refused with 22 GiB free?

## Observed before implementation

On 1 January 2027 a read-only check on c1df508a reported
23,376,560,128 bytes free and a 10,752 MiB requirement. Admission
failed because current compute clients held 723,632,128 bytes
together, above a 128 MiB allowance. Utilization was 91%. A
separate device query showed one 44 MiB context and another at
646 MiB. A researcher seeing only the total cannot distinguish a
single large occupant from several small ones. The largest client
alone was enough to block sharing. Memory does not identify the
source of utilization.

For a background refusal, give the count, largest allocation and
excess over the combined allowance from the reading that failed.
Explain whether a single client alone exceeds the allowance.
Retain the existing policy, statuses, samples, exits, observation
window, interruption behavior and privacy of client identities.
Do not attribute utilization to a particular client. Keep other
refusals and trainer records unchanged. Check a one-byte excess,
a later increase, multiple small clients and the existing new-client
and unreadable-client refusals. Use isolated CPU tests and a
read-only admission check. Start no trainer or GPU workload.

## Checks on 1 January 2027

Protocol 423873b2 preceded implementation at 7d3a0203. Both new
tests reproduced missing detail before the change. All 16 status
tests passed afterwards. At a 128 MiB limit, the exact boundary
passed in the quiet two-client fixture. Increasing one client by
one byte stopped observation on the second check. Neither client
alone exceeded the allowance. An unverified identity produced no
attribution. See the [status contract](../../contracts/project-folder.md)
for the response fields.

The [offline comparison](g47_check.py) used two simulated client
slots, nine allocation sizes, five free memory levels, seven
utilization readings (including unavailable), before and during
a command. All 5,670 decisions and monitor records matched c1df508a.
All 1,785 pre-launch background refusals also matched independent
counts and sizes. This checks fixed identities. Tests of observation
changes and failed identity checks use the separate guard fixtures.

A live admission check used the Tuldok interpreter with the optional
NVML binding. The retained CPU-only interpreter correctly returned
`missing`. The [two JSON readings](g47-readings.json) were collected
at different times on a shared desktop. They document actual
refusals. The comparison of policy behavior uses identical simulated
inputs. On the new revision four clients together used 1,045,626,880
bytes. The largest alone held 400 MiB. The combined excess was
911,409,152 bytes. A separate text check agreed on the allocation
and reported 96% utilization compared with 8% in the JSON reading.
Both exited with code 3 on the first sample, with no observation
interval completed. No training, stress test or device change ran.

### Repeat

Use the repository Python environment with the optional NVIDIA
management binding for a read-only check. Actual client activity
will vary. Select an isolated project home. The command briefly
takes the account's Tuldok GPU slot if available.

```bash
TULDOK_GPU_RESERVE_MIB=6144 TULDOK_GPU_LIMIT_MIB=4608 \
  TULDOK_GPU_BACKGROUND_MIB=128 python -m tuldok_project gpu-status --observe 3 --json
```

To compare offline, with CPU-only Python and the repository on
`PYTHONPATH`, run

```bash
scratch=$(mktemp -d)
git show c1df508a:tuldok_project/gpu_guard.py > "$scratch/previous.py"
python docs/plans/single-computer-ai-research/g47_check.py "$scratch/previous.py"
```

The ownership, GPU guard, CUDA trial, CPU runtime, serving and
launcher suites passed all 198 tests sequentially with the CPU
environment, CUDA hidden, an isolated network namespace and private
PostgreSQL 16. Logs are in the local digest-overflow-2027-01-01
archive alongside the B97 checks.
