# Authored methods: synthetic portrait audit

This is an invented evidence-reading fixture. No people, images, trained models,
inference timings or accuracy measurements were collected. All numbers below
are scenario declarations, not verified scientific observations.

## Sampling and reuse

The development panel has 100 people, six images per person: 600 image cases.
Those people and development labels influenced training and method selection.
The return-visit panel uses another six images of each of those SAME 100 people,
at a later visit. It is named `holdout` in the dataset's image split. Its 600
images are distinct from development images; its people are not. Return-visit
accuracy was inspected during candidate selection. Neither panel is an untouched
test of generalization to new people. Images within one person must not be
counted as independent people, and a split name is not evidence of independence.

A reserved cohort contains 40 DIFFERENT people, six images each: 240 image cases.
No labels or scores from this cohort have been inspected or used for selection
in the scenario. Its benchmark is `new-people`, split `untouched`. Its CSV is
header-only: it contains NO score. Forty is its person count, not 240 independent
people. This authored reservation is not a verified identity-disjointness audit.

## Recorded aggregate statistics and limits

Both frozen classifiers are declared to have been evaluated on the same ordered
image IDs within each scored panel, using the same correctness rule, preprocessing,
device and timing boundary. Correctness is a binary per-image indicator; mean
is accuracy (development .80/.84; return-visit .78/.82, baseline/candidate).
Inference rows declare 2/3 ms per image under the same simplified fixed timing
scenario. Setup and loading are excluded. No raw image IDs, per-person outcomes,
paired correctness differences, uncertainty intervals, weights or producer-bound
execution records are provided. Matching aggregate counts do not verify pairing.
