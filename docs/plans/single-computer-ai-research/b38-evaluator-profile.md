# B38 · What makes evaluation-only edits expensive?

## Protocol before profiling

At ebb29268 prepare one fresh B1 seed-17 CPU project for each of the
decoder, character flow and plume trainers. Use a disposable PostgreSQL
database with the retained Python 3.12 CPU environment. Hide CUDA, limit
math to one thread and pin the study to CPU 8 with a 4 GiB memory limit
and no swap. Keep the fits, Git projects and run history.

Change only the number of ranked validation cases. Profile the foreground
build separately from the later products lookup. Separate waiting on the
evaluator from validation, staging and publication where observable.
Check what is actually repeated before optimizing. Inspect the three
profiles separately. Profile times include instrumentation. Use fresh
unprofiled runs for any speed comparison. Never skip an input check based
on a path, size or modification time alone.

For any change compare the old and new implementation interleaved on
the same three studies. Both must execute only the evaluator, retain the
same upstream producers and bytes and match every score, ranking and
artifact. Keep failures visible. Require 10% lower median launch through
verified results on a project before claiming a meaningful win. Include
direct Python with the correct input directories already supplied.

## Follow-up fixed before changing evaluator threads

The first three builds kept the original dataset and fit and matched
direct evaluation on 32, 70 and 72 measurements. The decoder evaluator
took most of the profiled command time. Its definition and evaluator
both explicitly choose **four** threads despite CPU affinity of one.
This overrides the one-thread environment in the protocol above.
Training did run with one thread. Preserve the original observations.

Warn before a pending command asks for more threads than this process
can run simultaneously. Cover benchmark subjects, sweep trials, blocked
and reused commands, unavailable affinity and unchanged review identity.
Keep the declaration advisory. Do not silently rewrite a project.

Test the response to the warning on the decoder only. The two other
evaluators already request one thread. Compare counts 4, 8, 6 and 2
on the same CPU, alternating which thread setting runs first. For each
count use the original four-thread evaluator and an edit selecting one
thread in PyTorch, the declaration, OMP and MKL. Alternate direct and
managed order. Time each through independent ranking verification.
Use the same checkout for both. Inspect plan advice outside timing.
Keep edits and commits outside timing. Preserve original fingerprints.
Report any numerical drift separately even if the ranking is unchanged.
Measure three further evaluator edits each on the two unaffected
projects as controls for reuse and warning specificity. Do not infer
a cross-engine speed advantage from changing thread counts.
