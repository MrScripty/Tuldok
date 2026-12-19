# Saved-evidence reading trial

**Status: protocol and tooling only. No agent trials, scores, or productivity
results are recorded here.** This compares an agent's evidence work with
flat files versus the same files plus the Tuldok saved-comparison command.
It does not benchmark the physics, measure standalone setup from scratch,
or apply the timing gates from the older author-and-recipient exercises.

## 1. Freeze and preflight

Requirements: Python 3.10+, Git, a clean checkout of Tuldok with
`compare-saved-evidence`, and a Lab checkout containing
`113ad75b13d2742e0b615acfaf82b028fc16c5b8`. Use the same installed Python
for the driver and candidate command. No database, model, network fetch,
training, benchmark run or dependencies beyond the two checkouts and their
already available runtime are needed during the trial. Keep the paths below
private; the participant sees only the brief, route's request menu and
responses.

```sh
PACK=docs/plans/saved-evidence
RUN=/absolute/private/new-saved-evidence-trial
PYTHONDONTWRITEBYTECODE=1 python "$PACK/harness.py" prepare \
  --tuldok /absolute/clean/Tuldok --lab /absolute/Rheon-Surrogate-Lab --out "$RUN"
```

Preparation pins both revisions, captures exact Git bytes for the two CSVs,
benchmark definitions, recipe declarations and project manifest, and hashes
the packet, driver and scoring rubric. It independently parses the CSVs and
checks each available comparison's values, units, selectors, counts and
absence of pairing against the live candidate CLI. Abort on mismatch. The
shared neutral methodology excerpt is available to both arms; the original
interpretive fit-card prose and the walkthrough's answers are not. Never
fabricate case rows or use another benchmark to fill missing evidence.

## 2. Run six independent sessions

Before starting, record the evaluator/harness name, actual model/version and
effort setting if available, operator, host, and any missing observability.
Use the same configuration and each trial's fresh context/identity, with
no crossover, conversation history, external tools or persistent memory.
Using a local model, native agent, or ordinary chat manually is fine. If a
participant cannot be effectively kept packet-only, don't call that run
blind. The owner-operated gateway is the only evidence surface. Do not
give participants the candidate checkout, repo links, scorecard, private
run directory, or earlier answers. Keep the scorecard private for future cohorts too.

Follow the three time blocks and six IDs in private `owner.json`. The
starting route is randomized, then first/second order alternates by block.
Use comparable quiet host conditions; do not change evidence or software
during collection. Start both members of a block under comparable conditions,
preferably sequentially to avoid CPU/tool contention. Record downtime and
operator delays outside the answer.

```sh
PYTHONDONTWRITEBYTECODE=1 python "$PACK/harness.py" session --out "$RUN" TRIAL_ID
```

After pressing Enter, relay the printed task and only the route-specific
request lines headed “Requests” / “Extra request.” For each agent request,
replace line breaks with spaces, then prefix the single physical line with
`request `. Never paste a multiline participant message into the prompt.
Return the response without interpretation.
For example, relay the participant’s `index` as `request index`. Even if the
participant types an owner command, always prefix it with `request `. Only
the operator can enter unprefixed controls; never tell the participant an
answer file’s path.
Both routes get index, files and filtered CSV rows. The treatment adds
`compare`, which runs the pinned candidate CLI over the same case and
metric selections; its interpretation of declared fields is the treatment,
not extra scientific evidence. Use one request per turn; count bad requests.
Do not tell participants who runs on the other route. This tests assisted
evidence interpretation, not autonomous CLI discovery.

When you receive an answer, save its exact text to a private local file,
then enter `finish /absolute/path/to/answer.txt`. The stopwatch includes
message transport and transcription; work promptly, note those costs and do
not subtract estimated delays post hoc. If the time cap has passed, stop the
agent and preserve a late answer separately as unscored. `stop` records an
incomplete trial; `contaminated` records known use of disallowed sources or
a leak. When the request cap is reached, relay no more evidence and accept
a partial answer until the time cap. Keep raw transcripts, not memory-based
reports. A failed operation’s extra diagnostic is owner-only in its event log;
relay only the driver’s participant-facing refusal. On an interrupt, retain the event log and do not restart that assignment.
After verifying the original session has exited, reconcile exactly once:

```sh
PYTHONDONTWRITEBYTECODE=1 python "$PACK/harness.py" reconcile --out "$RUN" TRIAL_ID \
  --confirm-session-exited --reason "Operator relay interrupted"
```

This preserves the exact complete request/refusal counts and last observed
elapsed bound. Supply `--observed-elapsed SECONDS` only with an actual
stopwatch reading; otherwise exact elapsed is unavailable unless the log
has a terminal timestamp. If that reading or the log establishes the cap
was reached, the result is a timeout, otherwise an incomplete. Do not
estimate the unknown time; include that attempt in the full-cap charged
time. A malformed final fragment is reported and not counted as a complete
request.

## 3. Score blind, then summarize

```sh
PYTHONDONTWRITEBYTECODE=1 python "$PACK/harness.py" blind --out "$RUN" \
  --target /absolute/private/new-anonymous-answers
```

Give a fresh independent scorer only anonymous answers and
[`scorecard.md`](scorecard.md). Check the text first for accidental route
disclosure; report if it cannot be masked. Have the scorer return four
integer criterion scores (each 0–2), fatal flags, and short reasons, without
seeing route assignments, timings or unredacted tool logs. If possible use a second
independent scorer, preserve both ratings and resolve disagreement before
unmasking. Then unmask with the private `owner-blind-key.json` and join to
`owner.json` / `result-*.json`. Retain both original answers and scorecards.

Publish attempt/pass/fatal/contamination counts per arm; don't remove
stopped, timed-out or contaminated trials from attempts. Also report elapsed
seconds and evidence requests (including refusals), median and full range,
any comparator calls from the event logs, and all six trial outcomes.
Report passing-only time separately from all-attempt time, charging failed
attempts the full time cap for the latter. Keep scores primary, then time;
a quick wrong result is not a win. This small one-task cohort can reveal
errors and indicate usability, not establish generality, causal scientific
claims, human preference or a robust productivity improvement.

## Optional transcript relay for the operator

When copying JSON responses through chat becomes the bottleneck, export the
existing event log instead of rerunning requests. This helper is independent
of the frozen driver and does not change its start, request, or end events:

```sh
python docs/plans/saved-evidence/relay.py "$RUN/events-TRIAL_ID.jsonl" \
  --out /absolute/private/new-participant-responses-1.json --limit 10
```

Give that participant only the new response file. It contains complete
logged request/response strings in request order, with request numbers.
Do not give them the original event log: it contains owner-only diagnostics.
Do not use a relay containing another participant's evidence.

The report's `next_request` is a cursor, not a success count. Export later
responses with `--after NEXT_REQUEST` and a new destination. Requests whose
response the driver withheld at the time cap are counted in
`withheld_requests`, never exposed. An in-progress final event line waits
for the next export. Use a smaller `--limit` if the bounded output refuses.

The helper neither executes requests nor grants filesystem access. Its
input path is selected by the operator, not the participant. If native
agents read the output file directly, record that access change for both
routes, its delivery latency, and any deviation from the frozen protocol.
Do not call such an in-progress adaptation a clean confirmatory trial.
Keep the same relay procedure across routes in a new matched cohort.
The output contains evidence text, not a scoring rubric or other owner data;
it still needs private handling. Existing destinations are never replaced.

## Optional multi-metric cohort

For a **new** cohort, add `--batch-metrics` to `prepare` to freeze an
additional treatment request:
`compare-many BASE_K BASE_SUBJECT CAND_K CAND_SUBJECT METRIC [METRIC ...]`.
The default remains the single-metric protocol. Both routes retain the
identical frozen packet and ordinary operations; flat sessions never get
this operation. Up to sixteen distinct explicit available metrics return
ordered v1 reports, or the entire operation refuses. Each returned report
is checked against the original CSV and metric declaration. Preflight also
compares the batches with individual reads across every panel pairing.

Use the same response-delivery method on both routes from the start. Do not
enable batches on an old allocation or compare its result as a preregistered
replication of the earlier single-metric cohort. A batch counts as one
evidence request, but its larger output and repeated internal Git checks
still cost context and computation; request savings alone are not a
scientific-quality or productivity advantage. Record response bytes as
well as requests, elapsed time, scores, and failures.

New allocations also hash the relay implementation when it is installed.
Keep the chosen relay procedure fixed across both routes; older allocations
retain their original frozen file list and must not be relabeled as new cohorts.


For newly frozen cohorts, subject arguments accept either `learned` / `f64`
or the corresponding exact ID emitted by `index`, for that K panel only.
For example, `rows K1 b1-fixed-viscosity` equals `rows K1 learned`.
The same rule applies to both comparator operations. No fuzzy title matching
or cross-panel substitution is performed. Do not update an active allocation.
