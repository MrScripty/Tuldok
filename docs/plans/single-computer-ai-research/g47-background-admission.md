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
