# B91 · Keep all eight veto outcomes in one analysis

## Protocol before implementation

[B85](b85-reading-budget.md) rejected the full steering comparison.
The [Steering veto verifier](../../../examples/model-families/veto/verify.py)
used two descriptive requests and manually joined four comparisons.
That preserved the predeclared seed-level contrasts but changed the
primary outcome for case overlap halfway through. Separate calls
cannot provide one Holm correction across the four contrasts.

Give the offline multi-outcome seed reader an explicit total reading
budget of 1 to 1,000,000, retaining 200,000 by default. Keep the
64 MiB aggregate results limit and a ceiling of 200,000 readings for
any one matched seed across all its arms. Bound both declared minima
before score parsing. Charge actual groups before filtering. Keep
only compact numeric arrays of case means and gaps across seeds
when expanding the budget. Preserve the existing response, CLI,
discovery, directions, history checks and defaults. No partial result.

Use isolated CPU Python 3.12 with 4 GiB, no swap, CPUs 4,6,8,10 and
CUDA hidden. Before editing record full verified reports on the
three B42 pilots and the split baseline and refusal on both F12
exports. Require exact pilot parity and the original F12 run IDs,
inputs, levels, rankings and per-seed changes. Independently check all
primary overlaps, including outcomes previously analyzed separately.
Check all four adjusted tests together against a separate calculation.
Use sign tests only to check the software under a hypothetical
independence assumption. F12 remains descriptive.

Compare one expanded verified call with the two verified descriptive
calls on each F12 export. Clear process digest caches before each
method. Include verification and report construction, exclude cloning,
imports and serialization. Require one warmup, three rounds in each
order, report median times and all observations. Count score captures.
No competitive claim against other tools from this internal comparison.

Test tight and exceeded bounds, grouped rows, a late mismatch, invalid
arguments, case follow-up and the CLI. Exercise an exact million rows
in a disposable synthetic study below 64 MiB under the same ceiling,
including peak RSS and checks against known values. Require full
verified F12 replay on both copies with no training.

## Results on 1 January 2027

At 3d85416c the [joint comparison](../../contracts/project-folder.md#compare-mean-losses-with-losses-on-every-seed)
read 64 score files per copy. The previous workflow read 128.
All eight outcomes now refer to the 344 cases with higher mean cost
for the countdown responder on cc_deliver. Among these, on cc_omit
the same responder cost more on 317, tied on three and cost less
on 24. All seven overlaps matched an independent calculation on
the original readings. The old second request used kc_deliver as
its reference, so its overlap fields answer a different question.

| Export | Split median | Joint median | Time saved |
| --- | ---: | ---: | ---: |
| Study | 1,560 ms | 996 ms | 36.1% |
| Replay | 1,598 ms | 1,215 ms | 24.0% |

The [raw timings](b91-times.json) include a warmup at index zero.
The shared host had substantial variation. These medians measure
the software calls on this machine. The split time omits the old
client's manual join and neither time includes the physical replay.
The split and joint reports agreed on all origins, levels, rankings,
seed values and changes. The complete three B42 pilot reports matched
the unmodified reader at cbf131b8 exactly. Their SHA-256 values cover
the compact JSON with sorted keys. The F12 digests cover each new
joint report. Both original exports stayed in place.

A separate calculation enumerated both tails of the fair sign
distribution and checked Holm adjustment over all four comparisons.
This is a software check. In particular these four changes compare
**responders** at fixed history and veto. The scientific question in
F12 compared **vetoes** at fixed history and responder. The updated
[verifier](../../../examples/model-families/veto/verify.py) reproduced
both complete F12 reports and the cross-copy summary byte for byte.
No new training, selection or significance claim.

The CLI JSON matched the joint Python report. A temporary integration
with the by-arm reader at 536ba7b5 also preserved this report with
the full case prefix selected. All 256 within-arm seed values matched
the independent F12 cells to 1e-12. The 135 tests covering saved
conditions, switches, offline discovery, saved cases, steering veto
and saved products passed. The three budget and CLI checks passed
again after the refusal wording changed.

The [synthetic ceiling check](b91_million.py) ran 25 pairs × 2 arms
× 2,500 cases × 8 outcomes. The results occupied 46,062,325 bytes.
Reading all one million rows with named case details and four paired
changes took 4.87 seconds. Peak resident memory for the process,
including fixture generation, was 74,844 KiB on Linux. These are short,
ungrouped case IDs and integer scores. Memory depends on the individual
results files, labels, group structure and requested detail. Neither
the reading count nor this measurement guarantees a fixed RAM bound.

## Reproduction

Use the private B42 archive as ARCHIVE and the steering-veto-2027-01-01
archive as VETO. Both contain trusted local studies. Set OLD to an
export of cbf131b8 and WORK to a fresh directory. Use the CPU study
environment from the current repository. No database is needed.

```sh
plan=docs/plans/single-computer-ai-research
export CUDA_VISIBLE_DEVICES='' PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
bounded_reader() {
  systemd-run --user --scope --quiet -p MemoryMax=4G -p MemorySwapMax=0 \\
    nice -n 10 taskset -c 4,6,8,10 python "$@"
}
export PYTHONPATH="$OLD"
bounded_reader "$plan/b91_replay.py" "$ARCHIVE" "$VETO" "$WORK/before.json"
export PYTHONPATH="$PWD"
bounded_reader "$plan/b91_replay.py" "$ARCHIVE" "$VETO" "$WORK/before.json" "$WORK/after.json"
bounded_reader "$plan/b91_million.py" "$VETO/study/project.bundle"
```

The [driver](b91_replay.py) uses both full F12 exports. The private
joint-outcomes-2027-01-01 archive retains the two physical replays,
baseline reports, CLI output, test logs and individual measurements.
