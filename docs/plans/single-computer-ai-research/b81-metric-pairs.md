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

## Result on 1 January 2027

Both exports cleared the 40% target on an Intel Core Ultra 9 275HX
with Python 3.12.3. The [raw times](b81-times.jsonl) include the
warmups in round zero. The initial study baseline at `febee984`
took 4.729 s. Its report matched the separate requests on `0ebdf71e`
byte for byte.

| Export | Five calls, median | Combined, median | Reduction |
| --- | ---: | ---: | ---: |
| Original | 4.011 s | 0.814 s | 79.7% |
| Rebuilt | 4.113 s | 0.942 s | 77.1% |

Each combined request made 64 evaluation reads, down from 320.
The CLI and Python returned the same JSON content on both exports.
All rankings, fit identities, paired changes and raw tests matched
the five-call path. Each of the 128 differences per export matched
the independent calculation within 1e-12. Testing every subset by
Bonferroni reproduced all four Holm adjustments exactly.

| Before | After | Raw two-sided p | Holm p |
| --- | --- | ---: | ---: |
| zero | once | 0.00003588 | 0.00014353 |
| frozen | once | 0.00661075 | 0.01983225 |
| frozen | zero | 0.00661075 | 0.01983225 |
| delay1 | once | 0.02265584 | 0.02265584 |

These are secondary checks on the same 32 training seed pairs.
The results address the directions of changes under the stated
assumptions. They cannot explain why one controller skips thrust
more often or estimate an effect on new training runs.

### Repeat

Use the [replay script](b81_replay.py) from the repository root.
Set FEEDBACK to the retained study folder containing repeat.json
and the study and replay directories. Each directory contains its
own workspace/project checkout and outputs export. Set WORK to a
fresh, empty results directory. Keep CPU and thread limits as above.

```sh
export PYTHONPATH=. CUDA_VISIBLE_DEVICES='' PYTHONDONTWRITEBYTECODE=1
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
systemd-run --user --quiet --scope -p MemoryMax=4G -p MemorySwapMax=0 \
  nice -n 10 taskset -c 4,6 python docs/plans/single-computer-ai-research/b81_replay.py \
  "$FEEDBACK" "$WORK" > "$WORK/times.jsonl"
```

See the [CLI](../../contracts/project-folder.md#check-several-changes-on-the-same-seeds)
and [Python](../../contracts/script-v1.md#check-several-paired-improvements-at-once)
examples. The local paired-changes-2027-01-01 archive holds the complete
reports and verification logs. The F10 analysis retains its original
decision procedure.

### Replay from the retained project alone

A fresh clone of the project bundle at `b6bafba4` and the smaller
128-product scores export reproduced the complete original report.
Only the inventory digest differed from the 384-product export. Run
these commands from the retained Steering feedback folder with the
new CLI in PATH. Use an empty directory for the checkout. The test
mode assumes independent training pairs conditional on this panel.

```bash
git clone -b study/steering-feedback project.bundle feedback-copy
tu compare-saved-seeds feedback-copy/project scores feedback \
  --metrics zero once delay1 delay3 frozen --arms signal constant clock \
  --expect-inventory 276c5689c2cfd655f46f84a6102d3d19dc68c2ba56c662d03f12fcb324056d51 \
  --limit 1 --paired-change independent-seeds --pair zero once \
  --pair frozen once --pair frozen zero --pair delay1 once --json
```

The saved conditions, switches, offline evidence, saved cases, saved
products and product selection suites passed all 140 tests with a
private PostgreSQL 16 cluster. Four CLI guide and offline tests passed
separately. Ruff passed on the changed Python files.
