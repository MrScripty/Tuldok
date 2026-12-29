# A21 · Can a reader distinguish typical throughput from a guarantee?

A18 found that explicit checks helped one local model read plume
comparisons. Test transfer to a different question. Can a reader
correctly distinguish median efficiency from round-by-round behavior,
a strict speed advantage and the first end-to-end result?

Use the original three complete GPU comparisons with direct PyTorch
and DVC (B7, B8, B9). Keep Tuldok as candidate and direct as reference.
Give each task the same three ordered pairs of rates, ratio of median
rates, median pass flag, per-round ratios, below-target indices and
first-result times. Compare the original concise numerical summary with
the same summary plus explicit comparisons and outcomes. Both views
include all numbers, thresholds, ordering and nulls. No new GPU runs.

Add three constructed controls. Test exact equality at 90%, a ratio
of medians below the target despite two passing rounds, and missing
work. The missing case has one observed failure and no complete median.
Do not infer a missing time. Freeze the exact prompts and independent
answer key before inference.

Ask for six fields in strict JSON. Score the inclusive median threshold,
whether every round passed, the strict median speed comparison,
the strict first-result comparison, the count of measured pairs and
the list of observed misses. Treat malformed or truncated answers and
transport failures as failures of the whole item. Retain raw responses.

Use the same CPU Qwen and Gemma weights, server and independent
single-message settings as A18. Run one shuffled pass with seeds 218
and 219 on this new 12-prompt set. No retries. Include actual prompt and
completion tokens and elapsed seconds. Allow 120 seconds per request
and 160 generated tokens. Run a separate unrelated health probe first.

Require more fully correct answers, no newly wrong fields on any
paired item, no decline in either model's exact count, at least one
improvement on a real task and at most 25% more aggregate prompt tokens.
Keep failures visible. Even a pass would only support this particular
scripted evidence format. Neither time to a human decision nor success
on autonomous discovery can be inferred.

## Result

[The exact-answer screen failed](../../../examples/agent-reading-study/rates/README.md).
Both views had three correct answers out of twelve. Checks fixed
a real decoder answer but introduced a false pass on missing data.
Ten fenced responses and two timeouts are retained as failures.
All four grading tests passed. The secondary formatting analysis
preserves the original grading and does not affect the decision.
