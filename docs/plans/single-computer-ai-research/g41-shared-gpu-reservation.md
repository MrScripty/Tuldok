# G41 · Can two desktop profiles start work on the same GPU?

## Protocol before implementation

At 94c2bb62 a process holding the GPU slot launched a second Python
interpreter with a different TULDOK_PROJECT_HOME. That interpreter
acquired the slot both during the reservation and after release. This
reproduces a gap in G1 on a single Linux account. The probe used no
GPU, a private network namespace and two disposable project homes.

Require the second interpreter to report busy while the first holds
the slot, then succeed on release. Preserve the local file lock for
older clients. Exercise a queued build, cancellation before command
start, recovery after builder death, descriptor isolation from the
trainer, CPU progress and refusal when reservation setup fails.
Keep monitoring independent. Use CPU stand-ins and a disposable
database. A successful check says nothing about device health,
external workloads or cooperation between different accounts.

## Results on 30 December 2026

The two-interpreter probe returned busy during the reservation and
acquired after release. A build in the other profile showed its wait
through follow and progress. Cancellation removed the marker and
started no command. After builder death, both profiles stayed busy
until the custodian finished stopping its worker. The worker saw
neither lock descriptor. The waiter also acquired after a normal
release. A forced bind denial prevented entry and left the next
reservation free.

The two new retry and setup tests failed before the change. After
the change, 185 of 186 tests passed in application Python. The one
skip required CPU PyTorch and passed separately there. Run from the
checkout with a disposable PostgreSQL database, CUDA hidden and an
isolated network namespace with access to the database Unix socket.
Keep other reservation tests in the namespace sequential.

```sh
export PYTHONPATH="$PWD:$PWD/tests" CUDA_VISIBLE_DEVICES=''
python -m unittest test_tuldok_project_builds.Ownership \
  test_tuldok_project_gpu_guard test_tuldok_project_cuda_trial \
  test_tuldok_project_cpu_runtime test_tuldok_project_serving \
  test_tuldok_project_launcher
```

The [scope of the reservation](../../contracts/project-folder.md#the-gpu-lock)
depends on the Linux account and network namespace. The private
probe and logs are in plume-guarded-stop-2026-12-30. This check
launched no CUDA workloads.
