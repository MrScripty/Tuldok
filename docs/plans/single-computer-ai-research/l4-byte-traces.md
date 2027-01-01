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
