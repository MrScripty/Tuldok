# From exploratory files to committed evidence

[Protocol 9685083a](../plan.md#preserve-the-link-from-a-trial-to-its-committed-rebuild) · [Design](../../../decisions/project-trial-citations.md) · [Agent workflow](../../../agent-workflows.md#cite-exploratory-runs)

Both fresh GPT-6.2 Sol Low readers identified all six trial to Git
pairs and three final producers from the three revised deliveries.
The [previous delivery](export-evidence.md) required author logs to
make those connections. Recipients still cannot recheck private trial
bytes or verify the scientific conclusion from the receipt alone.

## What changed

Use Tuldok 2e3c641a and the private test profiles from the
[Digits repeat](frozen-variant.md). Repeat the evidence command in
the agent workflow with baseline first, then neighbors (five in the
third study), citing both validation steps. Keep final separate in
the same receipt. Use handoff with those same options. Run check-trials
with the variant first, baseline as control and --cite-trials --json.
Keep that last response private. No rebuild was needed on any author.

| Original | Copy | Baseline trial → Git | Variant trial → Git | Final Git | Bundle bytes |
| --- | --- | --- | --- | --- | ---: |
| 7db4057 | d4bdb20 | d63b0f78 → 85ac976a | 347d548b → c7f37ead | 87905798 | 7,876 |
| 26f85a2 | d9834f6 | d7ce55c6 → 33ea1811 | a8a6a41b → ab60f37e | ff33b74a | 7,680 |
| ecb33b2 | 83033ae | da1abbc0 → 06f9d994 | 0bb7c036 → e18102af | 898f6702 | 7,972 |

The three JSON receipts grew by 328 bytes each over their original
private copies. Each matched the original after excluding the two
new trial fields. For both validation targets all three routes matched
the retained trial ID, Git ID, producing revision and cases SHA-256.
The Markdown receipt matched JSON exactly. The integrated CLI emitted
the same JSON and Markdown bytes. Only study.json changed in each
delivery copy. The first copy adds that previously missing file.

## Reproduction and user checks

Clone the revised tips in separate profiles with the [offline
harness](../prepare.sh). Each initially needed two validation jobs.
After reviewing the commands, connect the CPU environment and supply
the pinned DATA file. Each matched on two different local Git runs,
left final omitted and planned zero repeat jobs. Trial citations were
identical before and after. No fresh final panel was evaluated.

[Desktop comparison](screens/trial-matches.png) · [Git review](screens/trial-export.png)

The second copy gained a separate validation note in the private
browser exercise. A keyboard check from Overview showed the two
author pairs next to the state of the local reproduction. The first
picker attempt stopped at a binding refusal in a profile already
attached to another checkout of that project. The harness timed out
on the message. Retained the binding and used the first copy in its own
profile. History and snapshot both cloned with the same study bytes.
The inventories agreed with Python on the trial IDs and the included
or omitted Git revisions.

## Reader exercise

Both participants used clones of the three verified local bundles,
the [same brief](../trial-citation-reader.md), the public guide and
no database or author profile. A took 55.51 seconds with 17 tu calls.
B took 64.06 with 20. All 15 full IDs appeared in both responses.
Both reported high confidence in the citations and distinguished the
author's check from independent reproduction. Both compared prose,
Git history and source themselves. Both tried the unavailable jq.
Neither received coaching. These observations do not measure human
preference or an improvement in productivity.

Both looked for a default decision and found none. Both tried ordinary
and final-inclusive resume on each project. All twelve requests stopped
at the database requirement. Neither needed a database to read a
receipt. The next improvement is to show what a named receipt records
at that point while keeping local verification and execution explicit.

## Regression checks

Two initial tests used the wrong build helper. After correcting the
fixture all three failed on missing API arguments, then passed.
Two trial products and two Git products took one inspection and four
file verifications on both capture routes. The wider runs passed
83 trial, service, HTTP and export tests and 66 replay, study and
history tests. After refining validation and the browser display,
20 focused checks passed including HTTP table selection and history.
Ten checks passed again after integration. All 25 recorded objective
outcomes were unchanged with zero differences across 5,808 statistics.
