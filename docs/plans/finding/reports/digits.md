# Digits before product changes

[Scoring rules](../brief.md) fixed at f6ce19d9. All six authors started
with only 3c37ebb and a local digits archive. All six recipients started
with the corresponding Git checkout and same installed tools. Standalone
(s) and starting Tuldok (t, 35644ddc) each completed 3/3. Each recipient
(p) explained the finding before running and committed a new validation
comparison or diagnostic. No follow-up used final to select a method.

| Median seconds [range] | Standalone | Tuldok |
| --- | --- | --- |
| First valid baseline | 52.34 [47.56–55.34] | 80.77 [69.08–100.06] |
| Second validation | 65.83 [65.35–69.49] | 103.55 [79.00–105.34] |
| Active from baseline through handoff | 191.99 [176.78–199.93] | 217.15 [195.10–237.29] |

Candidate ceilings are 62.81 and 143.996 seconds for first result and
active effort respectively, at equal completion. No candidate trial yet.
Author and peer pairs took 191.99, 199.93, 176.78 active seconds standalone
and 195.10, 237.29, 217.15 with Tuldok. No unattended deductions.
This elapsed proxy includes reading, editing, verification, agent and
tool delays. Agent inference time and token counters were unavailable.

## How to read the observations

One Linux workstation, Intel Core Ultra 9 275HX, 24 logical CPUs, 62 GiB.
Fresh agents with inherited model settings, no shared conversation,
same installed tools per task. One numerical thread. Authors launched
in interleaved batches. Recipients as slots opened, partly overlapping
Lab compilations. Shared host contention, tool latency, cache order,
self-reported boundaries and small samples limit attribution. No user
interventions. All used local engineering guidance. Several corrected
tool pagination mistakes. Tuldok authors also read CLI help, public
contracts and examples. One tried a missing example path.

Separate offline installs using fresh environments included creation
and dependency checks. Application 5.16 s, 61 MiB from local wheels.
Digit stack 0.96 s, 204 MiB with cached uv and cross-device copy after
a hardlink warning. Lab CPU lock 22.63 s, 918 MiB from wheels. These
are single setup probes. Exclude OS, Git, PostgreSQL server binaries,
Rust and agent provisioning already present. Setup below includes local
clone and a private database for Tuldok. Each database used about 49 MB.
All times in seconds, marks cumulative since start excluding setup.
Timed sums wrapped commands including tests, builds, training, evaluation
and retries. CPU sums their user and system seconds. KiB is largest
command RSS. Unwrapped commands and database server CPU are excluded.
Python and JSON count added non-test Python lines and project definition
lines respectively, including blanks. The JSON is extra infrastructure.
Python mixes science and orchestration. Work and Products are apparent
bytes in checkout excluding Git and managed stores respectively. Zero
products means no managed store. Total private directory sizes excluding
Git and PostgreSQL were about 36–80 kB including logs and predictions.
| Trial | Tip | Setup | Baseline | Second | Diagnose | Recover | Finish | Timed | CPU | KiB | Python | JSON | Work B | Products B | Failed |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| d1s | 156c0f983f | 0.02 | 55.34 | 65.35 | 65.35 | 73.00 | 157.95 | 1.93 | 1.84 | 39808 | 111 | 0 | 11106 | 0 | – |
| d2s | a4ac4397e0 | 0.02 | 47.56 | 65.83 | 69.55 | 77.55 | 152.29 | 1.93 | 1.84 | 39952 | 100 | 0 | 10280 | 0 | – |
| d3s | 2c06f3b4dc | 0.02 | 52.34 | 69.49 | 69.50 | 79.07 | 140.03 | 1.33 | 1.26 | 38668 | 113 | 0 | 10530 | 0 | – |
| d1t | 17ccd62117 | 1.38 | 100.06 | 105.34 | 112.05 | 112.18 | 169.39 | 9.22 | 7.23 | 46804 | 114 | 63 | 12507 | 19833 | – |
| d2t | 90b5f36425 | 1.50 | 80.77 | 103.55 | 103.56 | 109.46 | 186.23 | 6.34 | 5.45 | 46952 | 108 | 60 | 12917 | 25111 | – |
| d3t | dab7922346 | 1.32 | 69.08 | 79.00 | 84.69 | 90.79 | 186.60 | 8.48 | 7.45 | 46852 | 120 | 63 | 12204 | 20005 | – |

| Trial | Tip | Setup | Explain | Replay | Finish | Timed | CPU | KiB | Python | JSON | Work B | Products B | Failed |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| pd1s | c2cfc7d838 | 0.02 | 11.69 | 45.94 | 89.38 | 3.43 | 2.12 | 40392 | 33 | 0 | 14231 | 0 | – |
| pd2s | 698e07e0aa | 0.02 | 10.75 | 33.16 | 95.19 | 2.07 | 1.40 | 40260 | 36 | 0 | 12917 | 0 | – |
| pd3s | c3fb500cec | 0.02 | 9.44 | 42.34 | 89.09 | 2.52 | 2.48 | 38828 | 37 | 0 | 13539 | 0 | – |
| pd1t | b7b9c1e668 | 1.41 | 11.28 | 57.81 | 125.77 | 12.44 | 7.03 | 47308 | 8 | 16 | 14929 | 30737 | – |
| pd2t | 92101a0148 | 1.35 | 15.30 | 57.92 | 131.83 | 12.43 | 7.98 | 46812 | 44 | 14 | 17220 | 25149 | gaps |
| pd3t | 4c617e5e6a | 1.41 | 12.25 | 42.52 | 99.64 | 9.58 | 8.32 | 46764 | 36 | 16 | 15244 | 20409 | margins |

## Integrity and obstacles

All 18 prediction tables matched the independent matrix-product and
ordered-neighbor calculation in the digit project at b3cd443. Every
peer reproduced the three author CSV hashes, including validation.
Majority, centroid and five neighbors scored 34, 333, 349 of 360 on
validation and 37, 300, 339 of 357 on final. Five fixed 39 centroid
misses without losses on final, meeting the protocol. Validation lost
two eights to ones. No writer IDs, so new-writer performance is unknown.
The first standalone implementation at 156c0f9 was selected by trial
order for adoption. Its three unchanged commands replayed byte for byte.

All Tuldok authors used three managed steps with local reports. Each
wrote 60–63 definition lines. The first build including Python took
0.80–0.88 s versus 0.14–0.16 s for a direct baseline. The setup and
authoring effort before that command dominates the baseline difference.
All scripts check the archive themselves. DATA supplied at execution
needs explicit provenance for safe reuse.

Recipients investigated one versus five neighbors, nearest-match
overturns, first-two agreement, three votes, squared distance gaps
and vote margins respectively in table order. The first standalone
handoff omitted original validation hashes, reconstructed here from
retained outputs. The last managed recipient reconstructed majority
pair counts. Two managed recipients hit a missing Git path while adding
a new source. The second committed then retried. The third reran as
scratch. After commit both that recipient and author d3t observed reuse
of draft outputs. CLI plan lacked --recover. These steps were exploratory.
All managed finals came from committed methods and passed fresh replay.
