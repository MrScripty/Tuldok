# G45 · Can batched storage inspection meet the continuous logging budget?

## Protocol before implementation

G40 exceeded the 2 ms continuous monitoring target on the full GPU
decoder and its reduced CPU rehearsal. Four phase snapshots dominated
logging time. Test whether crossing the Python tensor interface once
per batch rather than once per property can meet the target. The
question is whether to pursue an optional accelerator. No change to
the installed package, dependencies, reader selection or study formats.

Use the G40 packed data and reduced CPU decoder with the current
training scripts at 9b3439de. Use the mapping fix from aca46d93 in
both readers. Check both source archives before and after. Keep the
public Python walk, phase count, optimizer groups and per-sample
validation. In an isolated process replace only the census used by
a separate copy of the logger during the comparison. Preserve storage
priority, overlapping aliases, zero-size storage and fresh identities at
every sample. Retain no tensors or addresses after a successful read.

### Local experiment boundary

Build one temporary C++ extension from the tracked source using the
same CPython 3.12.3 and PyTorch 2.14.0+cpu installation as the
consumer on x86-64 Linux. Use GCC 13 and the installed PyTorch headers,
runtime and libstdc++ ABI. Check interpreter and torch identity, require
a new private build directory and an exact SHA-256 for the explicit
artifact before import. Do not distribute or reuse the binary. PyTorch's
installed license and notices stay with that environment. There is no
stable ABI or other version claim. No project can request a build.
Only trusted experiment code may load the locally built fixture.

Use CPython calls under the GIL, without callbacks or global references
to inputs. Borrow only exact Tensor or Parameter objects checked by the
installed torch Python binding. Return byte counts only. Reject invalid
shapes, over-limit requests, unsupported layouts, devices or subclasses.
Surface build and loader failures. Do not guess the storage of an
unsupported tensor or silently switch implementations. The existing
general logger stays available without any build.

### Checks

Compare alias priority against independent byte ownership, storage
replacement, empty storage, tied views, AdamW, the mapping regression
and malformed arguments. Check lifetimes and refusal after errors.
For an identical decoder after one update, use three fresh processes
each with ten warmup and 100 measured pairs, alternating order. Require
identical four-phase reports and at least 25% lower median elapsed and
thread CPU times in each process. Report build cost separately.

Run paired training in original, batch, batch, original order at
continuous cadence and repeat at every fifth update. Use six warmups
and 50 timed pairs per process. Require exact traces, state, gradients,
optimizer, schedule, RNG and G40 phase reports. Apply the original limits
of 2 ms median paired cost and a 1.15 ratio of medians for continuous
sampling, 5% total for periodic sampling. Report each session and the
logging thread time separately. Use one logical CPU (6), one math
thread, at most 5 GiB RAM without swap and CUDA hidden. Compile under
the same limits. This CPU trial cannot qualify the desktop GPU.
