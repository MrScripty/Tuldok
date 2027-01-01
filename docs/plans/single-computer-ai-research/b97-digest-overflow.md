# B97 · How much time does duplicate indexing cost on a saved study?

## Before implementation

At c1df508a the first 16,384 verified files in a process have two
cache entries each. Misses query a temporary SQLite database.
Successful reads write SQLite even while the path, identity and hash
are held in a dictionary. Check whether the common case can use
the bounded dictionary alone. Open the 64 MiB temporary index only
for overflow. Preserve the complete tree walk, reading and identity
checks, thread safety, reuse on repeated verification and on-demand
verification when the index is full or unavailable.

Repeat the [B71 task](b71-diagnose-exports.md) on disposable copies
of three pinned B42 lineage exports and the 1,016-product Steering
gate project. Remove the second fit and change the first. Match the
complete encoded run diagnosis including blocked inputs. Require
original results after repair. Check new entries, changes to both
cache tiers, unavailable SQLite, capacity exhaustion, parallel reads,
close and reopening. Inspect cache size and repeat reads outside
timing. Keep product identities and output formats unchanged.

Compare the old and new cache on the same API. Also time direct
Python with serial and shared hashing, both using the new cache.
These controls have trusted, known layouts and acyclic graphs. Clear
the process cache for every call, with warm filesystem caches. Include
discovery through encoding, excluding imports, preparation and writing
the readers. One warmup, then all 24 method orders. Reverse project
and permutation order for a second pass. Run on CPUs 2, 4, 6 and 10,
4 GiB RAM without swap, one math thread, CUDA hidden. Keep elapsed
and process CPU times and exact answer digests. Report shared-host
variation. No timing result from a pilot proves release acceptance.

Ship only with identical answers, no SQLite access below capacity
and at least 10% lower median process CPU cost for the large study
in both passes without a pooled CPU regression above 10% on any
pilot. Check elapsed time separately. A competitive win requires
at least 10% less median elapsed time than the faster direct control
on both passes per project. Keep misses and any slower cases.

## Results on 1 January 2027

Keep the change. The 1,016-run project used 16.24% and 13.99%
less process CPU time in the two passes. Median elapsed time fell
16.88% and 17.59%. Pooled CPU savings were 6.92% for the decoder,
3.07% for images and 6.94% for plumes. The reverse image pass took
6.05% longer by elapsed time. **No project met the competitive
target.** In particular, the faster direct control finished the
large study in 421 and 395 ms. These controls know the inventory
layout, assume safe acyclic input graphs and reuse Tuldok's file
hashing. They omit some validation performed by the API.

Median milliseconds, excluding each method's warmup. CPU time
sums work across threads in the current process.

| Order | Project | Prior elapsed | Revised elapsed | Serial elapsed | Shared elapsed | Prior CPU | Revised CPU |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Forward | Decoder | 14.417 | 13.671 | 19.495 | 12.551 | 21.229 | 19.936 |
| Forward | Image | 29.934 | 29.519 | 38.035 | 29.932 | 45.096 | 43.395 |
| Forward | Plume | 46.016 | 41.915 | 56.847 | 41.596 | 71.078 | 64.651 |
| Forward | Steering | 612.969 | 509.497 | 420.857 | 446.678 | 636.319 | 532.954 |
| Reverse | Steering | 596.889 | 491.889 | 415.789 | 395.333 | 691.523 | 594.803 |
| Reverse | Plume | 63.567 | 60.271 | 74.133 | 53.997 | 85.606 | 79.783 |
| Reverse | Image | 36.144 | 38.331 | 48.899 | 37.915 | 57.076 | 55.795 |
| Reverse | Decoder | 10.438 | 10.024 | 15.932 | 9.580 | 18.487 | 17.720 |

All 768 timed answers and 32 warmups agreed. Each pilot identified
two affected evaluations and steering identified 24. All original
reports returned after repair. On the undamaged steering archive the
old reader executed 4,980 lookups and 2,752 inserts. The new one
executed zero of either. Both readers reused every file hash on
a second clean walk in the same process. These checks depend on
[local filesystem identities](../../contracts/project-folder.md).

The three new tests failed on the original implementation. The full
capacity check used 17,920 files. Its first independent calculation
omitted the output format prefix and failed. With the specified
`tuldok-output-v1` prefix and NUL, serial and parallel walks matched
the independent digest. The dictionary held 16,384 paths and the
temporary index 1,536. Editing one file in each tier without changing
size or modification time caused exactly two fresh reads. Repairing
both caused two more. Closing the cache and walking again also
returned the original digest.

## Recheck

Protocol 991df87c preceded the candidate at 5b9f5762. The [driver](b97_replay.py)
loads the old cache class from the baseline. The [observations](b97-times.jsonl)
contain elapsed and process CPU nanoseconds for each call, warmup
first, with digests of the encoded results. Use the trusted B42 archive
parent and Steering gate's complete study export. Run in the Python
3.12 CPU environment with space for a private copy of the largest
export. The local digest-overflow-2027-01-01 archive retains the
test logs and independent overflow check.

```bash
export PYTHONPATH=. CUDA_VISIBLE_DEVICES='' PYTHONHASHSEED=0
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
scratch=$(mktemp -d)
git show c1df508a:tuldok_project/integrity.py > "$scratch/original.py"
systemd-run --user --scope -p MemoryMax=4G -p MemorySwapMax=0 \
  nice -n 10 taskset -c 2,4,6,10 python \
  docs/plans/single-computer-ai-research/b97_replay.py \
  "$scratch/original.py" "$archive" "$steering"
```

All 352 tests across 18 modules passed on four isolated PostgreSQL
databases after timing. Coverage included the cache, saved products,
backups, Map links, snapshot isolation, matrix and offline reports.
