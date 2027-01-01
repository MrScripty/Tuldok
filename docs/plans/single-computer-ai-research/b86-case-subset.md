# B86 · Separate fresh cases from a historical panel

## Protocol before implementation

At `6c3a5ddc`, the steering lottery study's 1,024 cases yield one
combined result in the saved seed reader. Ranking fewer regressions
leaves the level and paired means unchanged. The protocol requires
a decision on the 512 fresh starts alone. The study verifier does
this with additional direct reads and custom code.

Support a literal case ID prefix with an expected positive count in
both saved seed readers and the CLI. Make the restricted population
visible in every selected response. Preserve ordinary outputs, producer
and full panel checks, including group agreement for paired changes,
and the original input limits. Fail on stale sizes and missing cases.
Compute statistics and rankings on the selected cases only. Keep
inference conditional on the chosen cases and declared independent
training seeds.

Check the original reader on the first export. On both independently
restored exports require agreement to 1e-12 with every per-seed
difference from the study verifier for fresh and historical panels.
Confirm the combined answer stays unchanged, including run identities.
Neither filtering nor repeating the request adds independent seeds.
