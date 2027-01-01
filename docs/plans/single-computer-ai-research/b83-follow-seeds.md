# B83 · Which seeds drove this regression?

## Protocol before implementation

On 2a988865, the [seed reader](b58-seed-metrics.md) counts losses
across training seeds, but obtaining the two scores and difference
for each seed on a particular case requires another comparison per
pair. Reuse the checked readings within one request. Preserve all
ordinary results. Never cache a selection across calls.

Support a list of named cases or follow each candidate's displayed
primary mean losses in the same order across all requested outcomes.
Keep victories and ties visible. Return absolute arm means and the
paired change for each seed, mean change and position among all
mean regressions on that outcome, even outside the displayed list.
Keep signs in candidate minus baseline order. Preserve within-reading
subtraction, equal case weighting, metric-specific grouping and
matching by case identity. Reject missing or repeated cases and
conflicting requests. Check Python, CLI, discovery, inventory changes,
damaged inputs and compatibility with the pending paired comparison
work. Require one capture per evaluation. Retain descriptive labels.

Use B42's three pilots and the W19 JEPA replication. Check every
case and directed outcome against a separate Python calculation on
the exported readings. Rotate the primary and check truncation.
Check the 32 steering seed pairs on both F10 exports. Require exact
agreement on identities, ranks and signs and absolute error at most
1e-12 on scores and differences. Check original archive digests
before and after. Work offline with CUDA hidden.

For timing use all directed metrics in definition order on each
B42 pilot. Follow the first five primary mean losses. For plume
request the first five case IDs in sorted order because no case
lost on average. The previous API requires the seed report and
one multi-outcome case report per seed. Compare it with the new
API and a direct reader using trusted labels and directions. Check
the same four evaluation trees and encode the same case and run
identities, ranks and scores. Use descriptive calls. Time checks
of upstream integrity separately if needed. Exclude setup, imports
and direct label preparation. On CPUs 4 and 6 with one math thread,
4 GiB and no swap, clear file digests each time. Warm each method
once and run all six method orders twice. Repeat with method and
pilot order reversed. Require a 20% median reduction against the
previous API on each pilot in both series. Report the separate
10% competitive target against direct Python and every miss.

## Findings on 1 January 2027

The [new selection](../../contracts/project-folder.md#follow-a-case-across-seeds-and-metrics)
exposed two different patterns on the decoder. Window 32 increased
loss on `asyncio/transports.py@8268` for seeds 17 and 29. For the
second largest mean loss, `email/utils.py@10746`, it hurt seed 17
(+0.00261023) and helped seed 29 (−0.000195799). The mean alone
(+0.00120722) hides that reversal.

In the JEPA replication, `scene-8000032` had the largest mean sharp
error increase against direct prediction (+0.0545789, worse on 9 of
12 seeds). The same scene ranked second on ordinary error, 49th on
sharp change and 25th on ordinary change. Looking at separate top
five lists would hide the last two comparisons. Selecting on an
observed loss cannot explain what caused it.

### Evidence and cost

The [replay](b83_replay.py) matched the independently computed
encoded answers exactly for all cases and each choice of primary
outcome. Counts below give outcomes × cases × seed pairs.

* Decoder 1 × 32 × 2, character flow 6 × 10 × 2, plume 6 × 12 × 2.
* JEPA 4 × 64 × 12 and steering feedback 5 × 512 × 32 in each of
  the original and rebuilt steering studies. The rebuild checks
  reproducibility and contributes no additional independent pairs.

[Median milliseconds](b83-times.jsonl) exclude the first observation
of each method. The two series agreed on answer hashes. All 234
calls including warmups returned the expected answers.

| Pilot and order | Previous | Combined | Prepared Python | Reduction vs previous |
| --- | ---: | ---: | ---: | ---: |
| Decoder forward | 31.903 | 11.976 | 1.315 | 62% |
| Image forward | 40.643 | 19.660 | 7.675 | 52% |
| Plume forward | 68.778 | 45.281 | 31.816 | 34% |
| Plume reverse | 66.420 | 42.532 | 31.155 | 36% |
| Image reverse | 37.727 | 17.586 | 6.908 | 53% |
| Decoder reverse | 29.750 | 11.190 | 1.246 | 62% |

All six cleared the internal 20% target. Prepared Python won all
six, so the competitive target remains open. The control used
Tuldok's file integrity reader with trusted assignments and directions
and skipped historical lookup and schema validation. Timings omit
upstream verification and do not measure end-to-end researcher time.
The decoder CLI also passed separately with input verification.

### Reproduction

Use Python 3.12 with the project dependencies and an empty scratch
directory. Set B42, W19 and F10 to the trusted local evidence roots
for case-regressions-2026-12-29, jepa-replication-2026-12-28 and
steering-feedback-2026-12-31 respectively. F10 supplies the study
and replay workspaces and exports. Run from the repository root.

```sh
work=$(mktemp -d)
mkdir "$work/before"
git archive 2a988865 tuldok_project | tar xf - -C "$work/before"
for key in byte-decoder character-flow plume-world; do
  git clone "$B42/$key/study.bundle" "$work/$key"
  cp -r "$B42/$key/lineage" "$work/$key-saved"
done
git clone "$W19/study/project.bundle" "$work/jepa"
cp -r "$W19/study/outputs" "$work/jepa-saved"
export PYTHONPATH=. PYTHONHASHSEED=0 CUDA_VISIBLE_DEVICES=''
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
systemd-run --user --scope -p MemoryMax=4G -p MemorySwapMax=0 \
  nice -n 10 taskset -c 4,6 python docs/plans/single-computer-ai-research/b83_replay.py \
  "$work" "$F10" "$work/times.jsonl"
```

All three source manifests verified before and after (865, 474 and
10,305 files). The CPU run used Python 3.12.3 on a Core Ultra 9 275HX.
The six focused comparison and export suites passed 140 tests with
a private PostgreSQL 16 instance. After clarifying arm labels we
reran the three case tests and four CLI checks. In a separate trial
combining this branch with [#674](https://github.com/MrScripty/Tuldok/pull/674),
13 tests passed after reconciling two signatures. Adding details for
`pair-0` preserved all four steering comparisons exactly. Its five
loss ranks ranged from 130 to 411.
