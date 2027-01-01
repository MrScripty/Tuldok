# B81 · Can we check several paired changes with one evidence read?

## Protocol before implementation

At 2a988865 the [feedback verifier](https://github.com/MrScripty/Tuldok/pull/673)
requests five metric rankings, then repeats historical lookup and input
verification for four changes. Each comparison covers the same 64
evaluations. Use both retained exports from that study as regression
fixtures. Keep its fixed sequence decision separate from this replay.

Compare the existing five calls with one request specifying the four
before and after pairs in order. Require the same inventory digest,
fit checks, metric rankings, run IDs and every paired result including
raw exact p-values. Check all 32 differences per pair against the
independent study calculation within 1e-12. Require one measurement
read per evaluation. Exercise grouped data, unrelated outcomes with
different units, duplicate and reversed requests, all ties, shared
fit trees, damaged inputs, invalid options, discovery and CLI parity.
Keep the two-metric call unchanged.

For explicit lists with independent seed pairs, also report Holm
adjustments over the entire request. Count all-tie tests conservatively
in the family size and leave their values null. Check against a
separate direct calculation. This is an additional analysis of
known outcomes. It cannot replace the study's original ordered test
or account for unrequested hypotheses.

Run offline on CPUs 4 and 6 with one numerical thread under 4 GiB
and no swap. Take one baseline before implementation. Then warm both
paths once and time four matched rounds per export in alternating
order, reversing the first order on the replay. Time calls with
input checks and exclude JSON serialization. Require at least a
40% reduction in median elapsed time on each export and identical
prior responses. Retain the reports and raw times. This measures
iteration within Tuldok, leaving comparisons with other tools open.
