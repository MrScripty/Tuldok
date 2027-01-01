# D13 · How much of a flagged validation case appeared in training?

## Protocol before implementation

[D11](plan.md#d11-verification) found two validation cases with shared
five-word phrases and sixteen with three-word phrases. At 071d3992
the audit identifies a training record for each example. Locating
the match or distinguishing a short phrase from a near copy requires
another search. [D12](plan.md#d12-verification) treated flags as
binary. Keep both studies and the original validation panel fixed.

Reconstruct the D11 manifest from R14's packed train and validation
artifacts. Require the recorded input and product digests. Do not
open test cases for scoring. Count each normalized benchmark word
covered by any matching window once, even for overlaps, repeated
training occurrences and matches to multiple records. Keep passages
separate. Report the denominator including short passages. Locate
one matching window per displayed phrase hit in both passages without
emitting text. Keep the existing first lexical training ID. Break
ties by earliest benchmark window then earliest training occurrence,
inline before file. Use zero-based normalized word indices.

On one CPU with CUDA hidden and 4 GiB without swap, check both D11
widths against an independent literal tuple search and sets of word
positions. Require exact agreement for every case and total, unchanged
default reports and the same totals with one displayed example.
Exercise held-out filters, multiple passages, Unicode normalization,
chunk boundaries, repeated occurrences, empty matches, CLI and API
parity and damaged inputs. Compare median elapsed time with the
previous reader using a warmup and all six orders of previous,
current default and detailed reads. Flag a default regression over
10% or a detailed overhead over 25% relative to the original. Retain
all timings. Repeated warm reads do not establish a researcher speed
advantage. No change to the meaning of a match or independence.

## Results on January 1, 2027

At b50cd153 both original reports matched [D11](d11-decoder.json)
exactly. The [new detail](d13-coverage.json) reproduced every literal
match count and example location in the two checks. All 32 cases
contributed words. Narrowing the display to one example preserved
the complete totals.

| Width | Cases hit | Windows hit / searched | Words covered / total | Share |
| ---: | ---: | ---: | ---: | ---: |
| 5 | 2 | 3 / 318 | 15 / 446 | 3.36% |
| 3 | 16 | 51 / 382 | 108 / 446 | 24.22% |

The queue case had two matching five-word windows covering ten of
25 words. The first starts at word 10 of the validation window and
word 78 of the training file queue.py. The email case shared five of
23 words. With three-word phrases the queue case had twelve matching
windows covering 19 words. Adding the lengths of the windows would
give 36, more words than the passage contains.

These are matches to the available corpus. They cannot explain the
small reversal on the two matched cases in [D12](d12-sensitivity.json).
The next check is whether those phrases occurred in contexts actually
presented to each fit. Keep the original panel and all scores.

| Width | Previous ms | Default ms | Detailed ms |
| ---: | ---: | ---: | ---: |
| 5 | 671.5 | 639.9 | 656.1 |
| 3 | 690.0 | 665.3 | 657.2 |

All 42 calls including warmups agreed. Neither timing flag fired.
Each call cleared the process digest cache. Filesystem caches stayed
warm. The raw times include input verification and exclude independent
scoring and command startup. CPU 4, CPython 3.12.3 and one math thread.

A separate boundary check used 100 file passages each containing
10,001 words alternating between two values. All one million bigrams
matched. They covered 1,000,100 words with one example displayed.
Peak RSS was 117,068 KiB on this repeated fixture. One more benchmark
bigram triggered the existing refusal. Distinct phrases can cost more.

## Reproduction

From the repository root use a private scratch directory, the original
CPython installation and the [R14](r14-checkpoint-lineage.md) packed
dataset directory containing train.bin and validation.npz. The
[driver](d13_verify.py) checks both SHA-256 values and the rebuilt
audit tree before comparing. It requires a new records directory.
Each example contains IDs and locations only. Follow the
[contract](../../contracts/project-folder.md#benchmark-contamination)
to inspect the passages locally.

```bash
git show 071d3992:tuldok_project/contamination.py > "$scratch/original.py"
export PYTHONPATH=.:examples/byte-decoder/code:examples/byte-decoder/audit
export CUDA_VISIBLE_DEVICES='' OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
driver=docs/plans/single-computer-ai-research/d13_verify.py
systemd-run --user --scope -p MemoryMax=4G -p MemorySwapMax=0 nice -n 10 taskset -c 4 \
  python "$driver" "$packed" "$scratch/records" "$scratch/original.py"
```

All 113 focused tests passed with private PostgreSQL 16 and headless
Chromium, including the two optional image review checks. The first
test command used an incorrect private socket port. We corrected
the environment before running the full set. The local archive
phrase-evidence-2027-01-01 holds the logs, driver, boundary script
and both reconstructed record trees.
