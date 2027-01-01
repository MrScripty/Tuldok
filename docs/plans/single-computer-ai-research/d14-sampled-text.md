# D14 · Did the decoder actually receive the shared validation phrases?

## Before inspecting the scheduled contexts

The [D11 audit](plan.md#d11-verification) compares the entire corpus
to 32 short validation passages. A fit can stop before reaching a
match. A matching phrase can also straddle two unrelated training
samples. Compare three- and five-word matches at distinct stages
of the short and long studies below. Keep validation scores fixed.
This checks exposure only and cannot establish memorization.

* Reconstruct the [R14](r14-checkpoint-lineage.md) CPU full and local
  attention fits from the retained traces, including training before
  both interruptions. Count steps once after checking the repeated
  rows. Require identical offsets and learning rates and agreement
  with the trainer's schedule over all 48 steps. Check both scores
  against the D12 seed 17 summaries before relating those results.
* Reconstruct [L3](l3-results.json) schedules for all four pairs of
  4,096-step fits with longer contexts. Require exact saved schedule
  hashes including learning rates. Regenerate the 512-context
  validation panel from the same pinned training sources. Check
  all published L3 validation regression IDs. Mark the panel as
  reconstructed unless all validation bytes can be verified.
  Also report the short D11 panel on these schedules for comparison.
  Do not score or select against any reserved test cases.

Count benchmark windows and the union of their word positions.
Separate corpus availability from containment within a single
scheduled input block, then include the last supervised target
byte. Require the complete training-side source words in order.
Respect UTF-8, document boundaries and BOS/EOS. Use D11 normalization.
Report counts after 48 and 4,096 long updates, paired by seed.
Check against a second calculation using complete words in each
individual context, with exact agreement on every matching window.
Verify unchanged D11 counts with the Tuldok reader. Reject a modified
trace or schedule. No GPU work or new fits. Use the private CPU
environment with 4 GiB, one math thread and no swap.

## Results on January 1, 2027

**Neither short fit received a complete flagged phrase in a single
training sample.** The available corpus had matched 16 of the 32
validation cases at three words and two at five. All of those hits
fell away when we checked the 96 actual input contexts, even allowing
the last predicted byte. This rules out direct exposure to the
complete normalized sequences under this definition in these two
seed 17 fits. Shorter parts, related patterns and similarities across
separate samples remain possible.

R14 contained 18, 18 and 16 trace rows on the full attention side.
The two repeated updates at each restore matched. The retained 48
offset and learning rate rows agreed across the two arms and with
the trainer. Both arms reproduced [D12](d12-sensitivity.json) seed
17 means on the full, matched and remaining panels within 1e-12.
Local minus full negative log likelihood was −0.024298 on all 32
cases and +0.004777 on the two five-word hits. Exposure to those
complete phrases cannot account for that reversal in R14. Two cases
cannot establish why their ranking changed. We did not recover
the original D12 seed 29 traces.

### How exposure changes with training

The table counts validation word positions covered by a matching
phrase seen together in a training sample. All eight L3 schedule
hashes matched, including learning rates. Full and local attention
shared a schedule at each seed. Each short update used two contexts
of length 128. Each long update used eight of length 512. Equal
update counts here do not imply matched compute or equal data volume.

| Training available | Short panel, three words | Short, five | Long panel, three words | Long, five |
| --- | ---: | ---: | ---: | ---: |
| Entire corpus | 108 | 15 | 513 | 43 |
| R14 step 48, seed 17 | 0 | 0 | 37 | 0 |
| L3 step 48, seed 17 | 32 | 0 | 132 | 5 |
| L3 step 48, seed 29 | 23 | 5 | 152 | 5 |
| L3 step 48, seed 43 | 35 | 0 | 157 | 20 |
| L3 step 48, seed 59 | 35 | 0 | 152 | 10 |
| L3 step 4,096, each seed | 108 | 15 | 510 | 43 |

The short panel has 446 normalized words. The reconstructed long
panel has 1,801. Cross-panel columns ask what each schedule covered,
regardless of which panel was used for scoring. Each long fit reached
all 8,908 complete blocks of the 4,560,914 packed pairs. The trailing
18 pairs were outside the sampler. Including the last target byte
never changed the totals on these panels.

One of the 245 matching three-word starts on the long panel was
absent even after the complete sweep. The phrase at normalized word
16 in email/headerregistry.py@11543 occurred once in the training
corpus. Its packed input range [3126781, 3126792) starts at offset
509 and ends eight bytes into the next block. No sample included
the entire range. This accounts for the difference between 31
flagged cases in the corpus and 30 in the completed schedules.
All 11 matching five-word starts in seven cases were available
within samples. Containment does not establish attention between
all positions, model recall or an effect on validation loss.

### Evidence and limits

Protocol 8d129e8b preceded the exposure calculation. The
[driver](d14_exposure.py) at 7af78bdb checks the R14 checksum
inventory and selected files, the full D11 reports, L3 packed
training hash, validation regression examples and schedule records.
The L3 corpus preparation source matched 98483a68 byte for byte.
Its validation panel was regenerated on the same CPython installation.
The five published regression IDs agreed. We lack a retained whole
L3 validation panel digest here. The long rows describe that
reconstruction. They do not independently verify the GPU traces.

A literal search found all matching training intervals first.
A second computation constructed word windows within each context.
Both used the same Unicode token boundaries and agreed on each
matched key. The [controls](d14_checks.py) found a bug in the second
calculation for a final single-byte word starting exactly on the
boundary. The corrected search uses the end position to include it
when the target is requested. Both subsequent runs reproduced the
first [results](d14-results.json) exactly. Both context lengths,
separate documents, multibyte tokens and rejections of a changed
trace and schedule passed.

Reproduce from the repository root on CPython 3.12.3 with PyTorch
2.14.0+cpu and NumPy 2.3.5. Use the trusted checkpoint-lineage-2026-12-29
archive as R14. Set WORK to a fresh private directory. Compare the
decoded JSON to d14-results.json. Raw runs, controls and validation
products are retained under sampled-text-2027-01-01.

```bash
export PYTHONPATH=.:examples/byte-decoder:examples/byte-decoder/code:examples/byte-decoder/audit
export CUDA_VISIBLE_DEVICES='' OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
plan=docs/plans/single-computer-ai-research
python "$plan/d14_checks.py" "$R14"
systemd-run --user --scope -p MemoryMax=4G -p MemorySwapMax=0 nice -n 10 taskset -c 4 \
  python "$plan/d14_exposure.py" "$R14" "$WORK"
```

For future studies preserve the evaluated panel digest and the
effective training schedule with the fit. A general audit should
distinguish potential corpus matches, observed contexts and
unverified sampling when a trainer cannot provide that evidence.
