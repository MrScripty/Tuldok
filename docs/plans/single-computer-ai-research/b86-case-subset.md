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

## Result on 1 January 2027

The two preserved CPU exports gave the same three differences in
improvement between training arms at all 32 seeds on each panel.
All 384 values matched independent arithmetic within 1e-12. For
learned versus random skips the countdown advantage over constant
was 0.001557917 on fresh starts and 0.001431989 on old ones. Before
selection the pooled answer was 0.001494953. The original study's
unfiltered JSON still matched the baseline byte for byte after
sorting keys. Every selected report retained the same runs and
verified inputs. The reader still reads all 196,608 measurements.

Run the [case selection example](../../contracts/script-v1.md#separate-fresh-and-historical-cases)
on the retained steering lottery export. Request lottery, selected
and learned together with the three descriptive pairs from lottery
to learned, lottery to selected and selected to learned. Repeat
with `old-`. The private `case-subset-2027-01-01` folder contains
the comparison script, fixture results and logs.

All 63 tests in `test_tuldok_saved_conditions` and
`test_tuldok_project_offline_evidence_v1` passed. A temporary
combination with follow-up case details at `154f489b` and reading
budget checks at `3f215718` passed 67 tests after reconciling
the shared reader signatures and selecting readings before storing
case details. A request for `fresh-17` returned both outcomes.
A request for `old-17` in the fresh subset failed. This integration
check does not merge the separate branches.
