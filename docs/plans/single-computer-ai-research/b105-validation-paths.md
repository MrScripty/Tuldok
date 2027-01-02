# B105 · Reading another case from the same historical experiment

## Decision before implementation

On db77199b a second saved matrix question still launches Git five
times on each [B42](b42-saved-inputs.md) validation panel. A project
using a separate settings file can require seven calls. The reader
has to find the repository, confirm the exact commit, read the
design and then learn which templates supply the experiment.

Test remembering a bounded set of template and settings paths for
subsequent reads in the same process. Scope them to the repository,
project prefix, revision and design path. Keep the first read
unchanged. On a repeat, read the committed design, manifest and
definitions in one batch if possible. Check regular file modes,
path identities, sizes, blob contents, project ID, historical
expansion, recipe assignments and every requested input and result
tree again. Never retain scores, settings values, document bodies,
trust decisions or a live Git process. No reads of current edits,
new dependencies, public options or durable cache.

Require exact results and no increase in Git calls for the first
read. Aim for three calls on repeats for each B42 panel. Cover
inline and external settings, damaged and missing objects, redirected
paths, different designs at one commit, eviction, simultaneous reads
and changed inputs. Test the historical recipe format and current
Map format. Cap remembered entries at 64 and keep existing Git
request limits. Keep the optimization only with fewer Git calls
on all three and exact results in both orders.

## Timing

Use the same question and controls as [B95](b95-design-lookup.md)
and measure an additional first read with no remembered paths.
Keep the filesystem warm. Clear both file digest caches for each
timed answer. Compare previous Tuldok, first and repeated candidate
reads, and direct Python with discovery and with supplied settings.
All methods verify saved tree contents. The direct readers assume
the archive layout and omit the full design reconstruction.
Include the encoded answer. Run a warm-up and 20 balanced orders
in both directions on CPUs 2, 4, 6 and 10, Python 3.12, 4 GiB
without swap, one math thread, CUDA hidden and no database.
Require identical full Tuldok results, run and fit IDs, per-seed
changes, direction, mean change, number of losses and top five
cases against direct reading. Report a competitive speed win only
for median elapsed time 10% below both Python controls and the
earlier reader on both passes per project. Report slowdowns over
10%. This measures scripted calls on small retained studies.
