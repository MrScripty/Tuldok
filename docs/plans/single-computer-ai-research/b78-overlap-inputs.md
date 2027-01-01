# B78 · Can checking the dataset overlap reading the scores?

## Protocol before implementation

[The linked comparison](b76-linked-documents.md) missed the B72
competitive target on all three pilots. Each pilot has one large
dataset file (18, 44 or 64 MB). Reading it after historical discovery
and the evaluation trees leaves a single long read at the end.
Earlier private trials sharing only evaluation reads saved about
2 ms on plume and missed the direct reader.

Try a bounded, optional head start on one large dataset file for a
verified seed comparison. Use only dependencies selected by the
checked inventory. Keep checking the inventory against its pin and
verifying each whole tree after capturing the scores, including any
file changed during comparison. Never use speculative success as a
verification result. Do not read unrelated runs or execute project
code. Keep ordinary descriptive requests on their existing path.

Use [B72](b72-verified-seeds.md) and its trusted B42 pilot exports.
Start each request with an empty digest cache on a warm filesystem.
Compare the combined verified Python request at 50f79054 and on
the candidate, the faster B76 direct method for each study, and
a direct Python control that schedules the dataset concurrently
with historical Git discovery and the other trees. The controls
can assume these fixed layouts, settings and trustworthy paths.
Keep two CPUs (4 and 6), 4 GiB, no swap and CUDA hidden.

Use one warmup per method and all 24 permutations, then repeat with
project and order lists reversed. Record times and answer hashes.
Require unchanged full API reports and matching compact answers.
Check refusal of a corrupted dataset, fit and evaluation in private
copies and recovery on repair. Confirm both retained F8 comparisons
still match exactly. Only time clean copies. Report setup separately.
Require at least 10% lower median than the previous API per pilot
in both series and separately compare to the fastest direct method.
Report misses. This measures software time for one diagnosis and
cannot establish a human time saving.
