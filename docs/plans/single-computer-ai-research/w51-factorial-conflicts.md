# W51 · Explain an ambiguous factorial comparison

At 916018d1 the first-update plume study had three experimental
settings for each of two initialization seeds and two window streams.
The existing factorial comparison refused the second stream with
"Duplicate cell for seed 227. Check both settings." This correctly
avoids pooling the streams as independent seeds but gives no way to
identify the two conflicting subjects among 32. There are three
selected settings. None is a duplicate setting name.

Keep the refusal. Identify the seed, both subjects and whether the
recorded design outside the selected factors also differs. Reuse
already verified evidence. Do not print arbitrary settings, environment,
inputs or internal digests. Do not select a winner or manufacture seed
IDs. Test both two and three factors and unchanged valid estimates.
Repeat through Python and the CLI on the same study, keeping its run
inventory intact. Require agreement on the two subjects, verify
their difference against the committed recipe definitions and retain
both responses. This is a diagnostic test, without a usability score.

## Verification on December 29, 2026

The CLI on the CPU plume project at 9aa329a0 returned the original
refusal for this selection.

```sh
tu factorial project test sharp --factor weights 227 233 --factor moments 227 233 --factor head 227 233 --json
```

The new checks failed first on the original generic response.
With the fix, Python and the CLI both identified subjects
`b227-s227-w227-m227-h227` and `b227-s233-w227-m227-h227` for seed
227. The other recorded design differed. The committed recipe settings
differed only in the sampling stream. The CLI exited with status 1
and no JSON on stdout. All 65 run records were unchanged. The error
does not infer a specific cause from the digest. A separate benchmark
per stream would hold the other setting fixed. The study used direct
descriptive contrasts within each seed and stream.

All 11 two-factor and three-factor tests passed with CPU Python and
a private PostgreSQL database, including valid interactions, duplicate
subjects with equal or differing designs, missing cells and shared
fits. Run `python -m unittest test_tuldok_factorial test_tuldok_three_factors`
with the repository and tests on PYTHONPATH. The private
jepa-first-update-2026-12-29 collection retains the refusal and replay.
