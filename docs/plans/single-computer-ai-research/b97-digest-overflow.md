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
