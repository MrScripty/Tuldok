# Make Tuldok a world-leading AI research platform for one computer

## The goal

Enable an independent researcher with one workstation and one GPU to invent,
train, diagnose, evaluate and reproduce frontier model ideas end to end.
Make it easy to answer four questions before spending another night of GPU time.
What fits? What did the last change improve? Which cases got worse? What is
the cheapest experiment that could settle the question?

Use a 24 GB GPU as the initial reference budget. Judge success by the quality
of experiments a researcher can conduct within that budget. Keep arbitrary
Python and PyTorch architectures, local data ownership, offline operation once
dependencies are available, and the ability to use smaller hardware. Preserve
existing scientific, spatial and dataset workflows and their evidence.

This is a development objective. The starting observations come from the
December 26, 2026 review of `da1b94b2`. Confirm them against the current tree
and keep a regression test for each reproduced defect.

## Outcomes required for completion

### 1. Protect every expensive run

- Let a researcher edit, stage and commit the next idea during a fit. Accept
  valid outputs against the immutable code, environment and inputs actually
  used. Show what is stale for future builds. Reject changed execution inputs
  and preserve the prior result. Cover the [recipe acceptance check](../../tuldok_project/builds.py)
  that failed after an unrelated tracked file changed.
- Support atomic checkpoint publication, discovery, integrity checks,
  compatible selection, retention and explicit continuation. Let trainers own
  serialization. Preserve optimizer, scheduler, precision scaler, RNG, sampler,
  stream position, step and accumulation state as applicable. Keep parentage
  across attempts and distinguish training continuation from evidence replay.
- Test interruption during writing, cancellation, process failure, application
  closure, restart, disk exhaustion, corrupt checkpoints and out-of-memory
  failures. Compare resumed and uninterrupted training on identical inputs,
  checking the next samples, updates and final metrics under declared tolerances.
  Report lost work and recovery time. Never silently restart from scratch.

### 2. Make one GPU a resource researchers can plan around

- Let an ordinary script progress from a CUDA trial to a recorded study in
  the CLI, Python API and workspace. Make device selection, environment
  requirements, limits, queueing, serving contention and cancellation clear.
  Prevent accidental CPU fallback and surprise concurrent GPU workloads.
- Measure peak and available VRAM, utilization, throughput, data waits,
  compute time and progress. Explain memory use by weights, gradients,
  optimizer state, activations and temporary buffers where measurable.
  Label estimates and unavailable measurements. Retain useful OOM diagnostics.
- Offer bounded feasibility runs and batch size, context length and precision
  comparisons. Forecast time, storage and work achievable overnight. Compare
  forecasts to actuals. Support memory-efficient training, budgeted sweeps,
  early stopping and fair comparisons at matched compute.
- Account for a GPU shared with the desktop. Reserve headroom, detect other
  work and driver trouble, and stop escalating probes on instability. Test
  failure handling without intentionally destabilizing the host.

### 3. Diagnose modern models at useful scales

- Compare BF16, FP16 and FP32 weights, including sharded SafeTensors, using
  bounded memory, streaming, layer selection and clearly labeled sampling.
  Report comparison coverage. An unreadable model must never look unchanged.
  Preserve safe handling of untrusted weights and provide inspectable exports.
- Reproduce the review's 20,029,440-parameter comparison. The original reader
  skipped all 77 BF16 tensors and exceeded its [comparison limit](../../tuldok_project/inside_weights.py)
  in FP32. Verify correct numerical deltas against an independent calculation.
  Demonstrate bounded inspection on hundred-million and billion-parameter
  checkpoints, recording time, memory and coverage.
- Connect architecture differences, learning curves, samples, activations,
  attention, gradients, optimizer behavior and per-case regressions to the
  exact checkpoint that produced them. Measure instrumentation overhead.

### 4. Make every comparison scientifically defensible

- Unify leakage safeguards across [project freezes](../../tuldok_project/steps.py)
  and [catalog releases](../../dataset_releases.py). Keep identical content
  and connected source groups together. Support near-duplicate review,
  temporal exclusions, source documents, speakers, videos, trajectories,
  simulation families and benchmark contamination checks. Surface impossible
  split requests and unknown independence. Test two identical accepted
  documents with distinct IDs and equal train/test shares.
- Represent independent fits, seeds, paired cases, nested source groups and
  hardware repetitions explicitly. Compute uncertainty at the correct level.
  Fix the [wave benchmark](../../examples/tiny-project/code/bench.py) so one
  aggregate timing copied across 400 cases cannot imply 400 independent
  measurements. Verify intervals with known data and missing observations.
- Automate multi-seed studies, ablation matrices and comparisons at fixed
  resource budgets. Keep final evaluation separate from model selection.
  Preserve negative findings, shared-fit warnings, per-case traces, dependency
  reuse and the distinction between reproduction and scientific success.

### 5. Give researchers one coherent workflow

Use Git research projects as the primary path from exploration to publication.
Make initial setup, ordinary script adoption, running, diagnosing, branching,
comparing, continuing and handing off a study discoverable. Capture dependencies
and settings automatically where reliable. Expose uncertainty and let researchers
formalize exploratory work without retyping it. Reconcile conflicting limits
and device support across built-ins, external recipes, trials and extensions.
Provide migration and compatibility guidance for existing users.

Prove the workflow with fresh installations, CLI and browser journeys and
independent recipients. Include concise quickstarts, actionable errors and
examples. Preserve the ability to change only an evaluator and reuse the fit,
or edit a note and schedule zero computation.

### 6. Prove breadth through real research

Deliver three maintained, runnable studies that fit on the reference machine.
Each needs a quick check and a substantive training and evaluation run.

| Study | Research capabilities to demonstrate |
| --- | --- |
| 50–150M parameter decoder-only language model | Tokenization, streaming and packing, mixed precision, context and attention experiments, generation, held-out loss and throughput |
| Compact diffusion transformer or flow-matching image generator | Licensed data, conditioning, EMA, sampling trajectories, fixed-seed visual comparisons, quality and cost |
| Spatiotemporal world model | Sequence splits, rollout stability, compounding error, physical consistency and synchronized spatial comparison |

For each, start with obtainable data and a baseline, change the architecture,
run a controlled ablation, interrupt and recover training, evaluate unseen
cases, inspect failures, run inference and reproduce the finding from a clean
checkout and fresh local storage. Report failures as well as improvements.

Exercise the same interfaces with smaller representative experiments for
novel attention or state-space layers, efficient vision, audio generation,
multimodal inputs, LoRA and quantized fine-tuning, reinforcement learning
rollouts and custom optimizers. Demonstrate how a researcher can add a new
model family without modifying Tuldok's core.

## How to judge leadership and completion

See [the studies and comparison guide](../research/studies.md) for
the questions, observed results and limits of each comparison.

Before optimizing, establish reproducible baselines using the current Tuldok
workflow, direct PyTorch and relevant established research tools. Predeclare
comparison tasks, numerical tolerances, resource ceilings and success thresholds.
Use matched hardware, workloads, seeds and budgets. Track setup effort, time to
first result, iteration time, sustained throughput, peak memory, recovery cost,
unnecessary recomputation, failure diagnosis and independent replay success.

Demonstrate a measurable researcher advantage over the strongest applicable
baseline in iteration, recovery or diagnosis for each reference project while
meeting the agreed efficiency, correctness and reproducibility thresholds.
Document tradeoffs and limit leadership claims to the comparisons supported by
evidence. Run the independent researcher walkthrough once a complete
Tuldok candidate is ready. Until then, prepare the tasks and test the
software. Keep human outcomes open. Automated replay and agent studies
cannot establish researcher usability.

Track each outcome from reproduction through implementation, tests, documentation
and acceptance. Record commands, revisions, hardware, measured results, remaining
risks and the next action. Complete the goal only when all outcomes have direct
evidence, the three studies pass end to end, and prior supported workflows pass
regression checks. Keep unverified hardware claims open.
