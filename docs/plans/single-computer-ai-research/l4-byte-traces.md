# L4 · Where does the decoder's validation loss come from?

## Before implementation

At d1e4f913 the byte decoder records a mean per case and a seeded
completion. A reader cannot inspect the individual next-byte decisions
in Tuldok. Use the existing prediction trace format for validation.
Report the true and most likely token, running mean negative log
likelihood and per-token loss at every step. Preserve the original
score and completion exactly. Keep the test panel out of exploration.

Train the unchanged quick CPU design first with seeds 17 and 29,
full and local windows, 32 validation cases of 128 predictions. Change
only evaluation and commit a child. Require four new evaluations,
no new fits or dataset, no work after a successful build and original
producer IDs for every reused input. Compare every position with
independent log-sum-exp on the same logits, every mean with saved
evidence, and every terminal value with the case inspector. Require
absolute loss error at most 1e-5, exact IDs and no trace above 4 MiB.
Check 512 positions separately. Verify compatibility by rerunning the
eight standard and recomputation trials on the 50.56M CPU reference
decoder with the B1 runner, one mathematical thread and CPU 4.

On the fixed validation panel compare local minus full loss inside
and beyond the first local window. Does the sign repeat across the
two seeds? Does the largest average regression still lose after
omitting its single worst byte? Select the byte by mean paired
difference across the same seeds, breaking ties by earliest position.
Also report the two seed differences separately. These diagnostics
reuse the selection cases. They cannot identify an effect of access
to distant keys or support inference from thousands of independent bytes.

Use private PostgreSQL 16, Python 3.12 CPU PyTorch and CUDA hidden.
Keep the original and child projects and evidence. Check the inspector,
including the paired control. No training speed claim.

## Follow-up before changing the inference mask

The new traces show that the worst mean validation case was
`asyncio/transports.py@8268`. Both local models lost at position 39.
All four decoders chose token 32 when the recorded answer was 108.
Dropping that position left the direction unchanged on both seeds.
The two seeds disagreed on the mean across all validation cases,
including in the initial segment where both masks allow the same keys.

Can the loss on this case be attributed to blocking distant keys
during inference? For each seed evaluate all four combinations of
weights (trained full or local) and inference masks (full or local).
Keep the same validation windows, batch order, CPU FP32 and position
indices. Use the deployed model in evaluation mode. Require each
original loss to agree with the recorded byte loss within 1e-5.
Require at most 1e-5 absolute change for positions 1–32 with weights
fixed. Report the change from imposing a local mask on each set
of weights and from replacing weights under each mask. Check both
paths sum to the observed difference within 1e-5. Inspect the
selected byte, selected case, tail and full panel. This is exploratory,
on the same two pairs. A trained weight difference can include noise
and optimization effects. Do not interpret it as evidence of why a
particular weight was learned or which mechanism generalizes.

## Results on 1 January 2027

**The worst window was still worse after removing its worst byte.**
Across all windows the two seeds disagreed. In
[the recorded results](l4-results.json), positive values mean higher
loss for local attention. Each seed has 32 validation windows of 128
next-byte decisions. The quick models have three layers of width 96,
two warmup updates and 14 measured updates. They trained in BF16 and
were evaluated in FP32 on CPU.

| Seed | First 32 | Last 96 | Overall | Worst mean window | Same window without step 39 |
|---|---:|---:|---:|---:|---:|
| 17 | +0.001435 | +0.000586 | +0.000798 | +0.002496 | +0.002362 |
| 29 | −0.001124 | −0.001187 | −0.001171 | +0.000192 | +0.000129 |

Average loss rose in 14 windows and fell by 0.000186 nats per byte
across the panel. We selected `asyncio/transports.py@8268` by mean
increase across both seeds, then chose its largest mean byte increase.
The increase at step 39 was 0.013834 nats. Every decoder chose a space
for the lowercase L. The local models assigned less probability to the
correct answer. Removing that loss from the calculation reduced the
window gap from 0.001344 to 0.001246. All later inputs were unchanged.

### Did blocking earlier keys cause that difference?

At step 39, imposing the local mask increased loss on all four sets
of weights. It explained only a small part of the difference. The
last two columns compare local-trained with full-trained weights at
the **same** inference mask. Units are nats at that position.

| Seed | Original gap | Mask change on full weights | Mask change on local weights | Both full | Both local |
|---|---:|---:|---:|---:|---:|
| 17 | 0.019558 | 0.003338 | 0.002824 | 0.016734 | 0.016220 |
| 29 | 0.008109 | 0.000679 | 0.000934 | 0.007175 | 0.007430 |

Depending on seed and mask, 83–92% of the original gap remained.
Each path adds up. For example, at seed 17, changing the mask on
the full weights added 0.003338 and changing weights under the local
mask added 0.016220. The two mask effects need not agree.

Across **all** validation bytes, the local mask slightly reduced
loss on every set of fixed weights. The two local-trained models
behaved differently. Seed 17 lost enough under either shared mask
to outweigh this benefit. Seed 29 gained under both. We observed
zero change from switching masks for positions 1–32 at fixed weights.
This separates an immediate effect of restricting attention from
differences acquired during fitting. It leaves the training mechanism
open. One follow-up would repeat the intervention at earlier saved
updates to see when the directions separate. The selected cases and
positions add no training replicates. The longer [L3 study](l3-results.json)
used different weights, context length and training duration.

### What Tuldok had to rebuild

The parent was `a4fcc8a4ee2f132fc8bc2ed517d7b3e0ced00245`.
An initial experiment at `999c8906` changed the validation command
and declared outputs. It ran, but the resulting benchmark no longer
matched the original matrix. We retained it separately and returned
to the parent. The accepted child
`af4efa115d2083e8a38d4f212660793521180876` changed only the evaluator.
The existing optional predictions file preserves the matrix definition.
The evaluator, evaluation commits, run IDs and product hashes changed.
The dataset and four training run IDs stayed fixed. Window scores,
rankings and completions were identical.

We recovered the parent backup into a separate checkout, product home
and PostgreSQL database. The plan changed from zero builds to one
benchmark with four subjects after switching branches. The four new
evaluations produced 12 byte-identical files compared with the first
child. The next plan had no builds. Both exports gave identical loss
and mask reports after excluding the inventory digest. The first
child backup also retains the earlier discarded evaluations.

The inspector reproduced both traces for all 64 paired cases. The
offline [report](../../../examples/byte-decoder/byte_report.py)
refused the old means, a stale inventory digest and a modified
prediction file. The independent FP64 log-sum-exp calculation checked
all 16,384 original byte losses and predictions. All four tail mask
changes matched the live context probe within 1e-5. Desktop checks at
390 and 1440 pixels followed the Git parent and each shared training
run to both evaluations in a library of 354 studies and analyses.

### Repeat the checks

Follow the [quick study](../../../examples/byte-decoder/README.md#train-and-compare)
and [export instructions](../../../examples/byte-decoder/README.md#which-prediction-changed).
Use a trusted checkout and export. Keep the byte targets private.
Run the following from the Tuldok checkout with CUDA hidden and the
Python environment used for evaluation.

```bash
python docs/plans/single-computer-ai-research/l4_masks.py "$root/project" "$saved" "$pin"
python examples/byte-decoder/context_probe.py "$root"
```

The first command reads files and Git history. The second uses the
connected project. Private backups, bundles, exports, captures of
the Map and replay logs are in decoder-traces-2027-01-01 under
Tuldok Research. The desktop copy is in Decoder validation.
The replay inventory digest was
`cc8c0d778e407e06a4e181cd0ab43d04cb403edefb1bc01a17aa4a764eba8636`.

### Separate reference compatibility check

The [new source inventory](l4-sources.json) differs from
[G44](g44-sources.json) only in the evaluator. The first harness
attempt exposed a dependency on the evaluator importing sys. We
restored that import and reran all eight [CPU trials](l4-decoder.json)
with Python 3.12.3, PyTorch 2.14.0+cpu, NumPy 2.3.5 and SafeTensors
0.8.0 on CPU 4, one math thread and a 5 GiB memory limit.

```bash
python scripts/benchmark_decoder_recompute.py "$destination" --core 4 --verify-only
```

Use a new destination outside Git and a private PostgreSQL database.
Direct and managed executions in both orders, with standard and
recomputed activations, gave the same validation trace digest.
Both checkpoint fingerprints, rankings and training results matched
the prior reference. This comparison uses the 50,563,072 parameter
CPU model for 48 measured updates. Host contention flags rule out
using these timings to claim an efficiency advantage.

All 56 decoder, trace, audit, diagnostics, sensitivity and pilot tests
passed, including the managed control, recomputation and interrupted
recovery studies. The 39 CPU and GPU benchmark tests also passed with
CUDA hidden. The GPU benchmark tests check the harness on CPU. No GPU
was used for this follow-up. The example Python inspector command
returned all 128 positions in its selected validation window.
