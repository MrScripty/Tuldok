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
