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
