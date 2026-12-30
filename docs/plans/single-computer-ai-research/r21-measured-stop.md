# R21 · Can a planned stop preserve measured work between periodic saves?

## Protocol before implementation

At 28da58d9 none of the three reference trainers accepts the R14
request. WorkMeter requires a due checkpoint phase. The budget reader
assumes the selected update is on that boundary, including after a
restart. Reproduce both limitations. Keep ordinary checkpoint windows
strict. A request must stop after a complete measured update and
before the final update. Keep the original global save cadence, even
after multiple interruptions. Do not count a requested save as a
periodic measurement. Require the selected step, original warmup,
counts and phase offsets to agree across the chain.

Run isolated CPU tests first. Qualify the changed CPU decoder using
the B36 verification-only procedure on core 4, three GiB, no swap.
Require the eight standard and recomputed fits to match B36 on
data, update traces, weights, ranking, generation, evaluations and
saved activation storage. Expect changed checkpoint hashes because
the trainer source contributes to the compatibility key. Compare the
hashes within mode and across engines. Keep the old references and
refuse unknown inputs. This is a correctness run under contention.

For each CPU reference trainer use the original B33 profiles at seed
17 and one math thread, hidden CUDA and 3 GiB per study. Request a stop
from a second process after observing at least 26 of 48 decoder updates,
900 of 1,600 image updates and 700 of 1,200 plume updates. Record any
missed request. Save the reviewed selection and resume it. Require zero
logged updates to repeat, byte-identical joined traces, identical final
tensors and matching held-out validation outputs against an uninterrupted
control. Compare effective steps, warmup, units and FLOPs. Confirm no
extra fit is planned after completion. Retain the projects, original
logs and failures. Measure request through exit and launch through new
work. These are planned stops. No relative speed, unplanned interruption
or GPU claim follows from this test.
