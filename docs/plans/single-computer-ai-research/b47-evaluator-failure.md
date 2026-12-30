# B47 · Recover a failed evaluator without repeating training

## Protocol before testing

Use f4daed12 and the B1 CPU workflow generator. Compare local
Metaflow 2.19.41, Tuldok and explicit Python commands. Use the
same study code, CPU PyTorch interpreter, math threads, data,
seed 17, settings and output declarations within a project. Give
the manual control the commands and correct paths in advance.
Give Metaflow a local flow with file products and pass its failed run
ID to resume. No remote service or experiment tracking integration.
Keep the network disabled during all three workflows. Only Tuldok
uses PostgreSQL, over a private socket.

Insert a deliberate failure after writing validation outputs.
Confirm the exact error and preserve the failed files. Remove the
fault and commit the corrected evaluator. Require an initial data
and fit launch once each and two evaluator launches per route.
Require unchanged data and fit files, exact training traces, tensor
values, scores, case rankings and comparable validation artifacts
across routes. Check failed results as well as repaired ones.
Reject publication of a failed Tuldok evaluation. Record how the
other routes isolate failed files. Do not give a failed attempt
credit for a successful result.

Use the three quick CPU profiles and rotate engine order through
three rounds in new repositories after an untimed rehearsal. Record
time from launch to failure and from corrected request to successful
exit, separately. Include interpreter and orchestration startup.
Exclude initial installation, template creation, common verification,
Git edits, and the researcher's time to diagnose the failure. Record
setup and any extra file handling separately. Use warm local caches,
one CPU, 5 GiB, no swap and no CUDA. Run a fresh process per request.
Require no repeated fit, identical evidence and at least 10% less
median recovery time than the fastest other route for a speed win.
With three observations under load report descriptive results only.
These short fits exercise orchestration and cannot measure long-run
training efficiency or human usability.
