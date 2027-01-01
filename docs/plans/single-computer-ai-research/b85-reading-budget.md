# B85 · Detect an oversized saved comparison before parsing scores

The steering veto study crossed histories, late vetoes and responders.
Its eight outcomes for 64 evaluations on 512 starts required at least
262,144 readings. On `5e80ccf9`, the Python reader parsed results from
49 evaluations before reporting a 200,000-reading limit. The message
left unclear how much to reduce the request. Asking for one ranked
regression did not help.

Use the complete historical roster and declared case count to check
the minimum. For the same verified export the revised reader called
the score parser zero times. Both returned `invalid`. The new message
gives the factors, total, cap and next action. It distinguishes a
benchmark too large for even one metric. Manifest and lineage checks
can still read and hash files. This measures calls to the parser,
not total disk reads or a speed guarantee.

## Replay

In the retained CPU environment with repository and tests on PYTHONPATH,
run the following checks.

```sh
python -m unittest test_tuldok_saved_conditions test_tuldok_project_offline_evidence_v1
```

All 62 passed. The new test first failed against the generic message.
It also covers a lower bound exactly at the cap where repeated group
measurements push the true total over it. Existing exact-limit and
alignment tests remain in place.

To reproduce on the full steering veto export, request
`v1.compare_saved_seed_metrics` with benchmark `veto`, eight metrics
(`cc`, `ck`, `kc`, `kk` each followed by `_deliver` and `_omit`),
arms `signal constant clock`, verification on, display limit 1 and
four descriptive pairs in that order. Wrap `saved_cases.measurements`
with a counting mock. The local `reading-budget-2027-01-01` archive
contains the probe and both runs. Separate four-metric requests on
the same inventory let the researchers study each history. No
cross-request inference or automatic partitioning is implied.
