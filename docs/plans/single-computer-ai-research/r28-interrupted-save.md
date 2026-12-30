# R28 · Cancel during serialization in all three reference trainers

## Protocol before testing

At f4daed12 the reference runs cover recovery after a completed save.
Use the actual project launcher, cancellation, checkpoint audit,
review and continuation on CPU. For each trainer, compare with an
uninterrupted direct PyTorch control. Use the same source bytes for
both, including a test hook in the generated copy. Pause only the
second scheduled save of the first managed attempt, after flushing
32 KiB of PyTorch serialization into its private staging directory.
Fail the experiment if the pause expires. Use no special signal handler.

Exercise quick profiles first. Then run the reference CPU decoder,
pilot image generator and pilot world model for 48, 1,600 and 1,200
updates respectively. Halve each original save interval. Require one
published checkpoint at one quarter, a partial save halfway and an
explicit restart from the first checkpoint. Check both review forms.
Require identical prefix, repeated updates, suffix, final weights,
validation cases, ranking and comparable artifacts. Compare the final
scheduled checkpoint at three quarters with the direct control.
Require exactly four managed runs including the cancellation and
no work on the next plan. Record cancellation and recovery times,
including how many logged updates were lost. This is a correctness
test. One observation per profile cannot rank recovery performance.

Use an isolated local PostgreSQL 16 database, CPU PyTorch with CUDA
hidden, at most four CPUs, 6 GiB memory, no swap and at least 8 GiB
free before each study. Keep generated projects, private state and
logs outside the repository. Record failures and rerun fixed checks
in fresh directories.
