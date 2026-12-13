# Release candidate ledger

## 2026-12-13 · Handoff and failing controls

Both beta checkouts were clean. Only the named local branches contained their
respective tips. Cached origin/main and local main were behind in both repos.
No remote queries. Tuldok `feat/reproducible-research` at
`d39f5143ad9021c96054aa6c04dc55905c91b703` includes the acceptance report.
Lab `feat/reproducible-studies` at `9763e69f07e3e8770b8c76d3957f5ec14fadfafc`
includes replay instructions and the final concurrency setting.
Separate worktrees on `rc/research-integrity` and lab `rc/shear-study` start
at those commits. Review each beta before its corresponding candidate.

On unmodified Tuldok production code the three new assessment regressions
reported seven failing assertions. Restoring mtime after flipping one byte
in weights, data or measurements left a matched assessment. Git failure or
loss of repository also matched. An unknown commit lacked an explicit unknown
freshness diagnostic. Renaming labels scheduled three steps.

### I · Local identity

* `a825542e` passed 10 assessment and 36 build tests on disposable PostgreSQL.
  Unknown comparison, changed code, scientific criteria and title-only changes
  reached the expected distinct states.
* Three additional beta failures covered a renamed directory member, a hard-linked
  adoption edited in place, and alteration after planning. With tree digests,
  84 tests across assessment, builds, adoption and steps passed, plus two focused
  integrity tests. Old products require a rebuild. A single 256 MiB synthetic
  file in the local page cache took 89 ms to hash and 0.052 ms to recheck in
  the same process (one cache hit). This single observation measures reuse,
  without a disk throughput or cross-process performance claim.
* Next verify external inputs that an import embeds as lines or copies from a
  different filesystem. Their source bytes can change independently of products.
* `01daa33b` binds local products. The subsequent external line import test
  failed on that revision with a same-length edit. After checking the approved
  source selection, all 34 steps, assessment and integrity tests passed. Changes
  to excluded files scheduled no work. Gate I satisfied for the named regressions.
  Static checks of the affected files also found an existing unused import in
  the steps tests and an unnecessary f-string in adoption tests.

### R · Managed CPU studies

Lab work proceeded independently once the integrity prerequisite passed. From
isolated clones of Tuldok `f920caa1` and lab `9763e69f0`, the lab check
reported zero errors and 81 historical source warnings. Python 3.12.3,
NumPy 2.3.5, CPU Torch 2.8.0 and the locked Cargo cache were available.
A private PostgreSQL service, empty project home and
`build --env CARGO_NET_OFFLINE=true --env CARGO_BUILD_JOBS=4` produced ten
successful jobs for `benchmarks/shear-resolution-v2`. Assessment matched
594 statistics. The corrected fits passed 32/32 each and the control 24/32.

Lab `rc/shear-study` registered the new protocol in `d269215ac` and committed
source, tests and definitions in `46328a324`. Six numerical tests passed.
Tuldok reused three products and ran just three new subjects. Lab `b86dccd17`
contains the reported results. Its 234 error statistics agree with the
originating runs and the combined plan has zero work. An independent replay
remains part of V. Transfer missed five of twelve accuracy targets despite
a 7.51× median speedup over a NumPy stencil. See lab
`docs/shear-transfer-results.md`. The first miss required manual inspection
of local prediction traces. Address that friction in A.

### W · Authoring

On `rc/research-workspace` above `f920caa1`, the original text harness
completed one clean pass. A targeted out-of-order response test reproduced
an earlier error replacing a newly opened form. This is one concrete race,
without proof that every intermittent failure has that cause.
The regression passed with a request identity on each opening. Chromium
created two consecutive charts using the declared metric, saved both, built
4 + 2 jobs, published, then opened both charts in a new installation. Six
peer jobs reproduced both arms and the human review with no pending work.

Chart fix `01363fea` is the base for focused testing and curation.
From empty Git the extended browser workflow built two jobs for an
independent class probability check, three for training and evaluation,
then three for the new variant and accepted review split. A 9,491 byte
bundle replayed in eight jobs from an empty catalog. Both variants matched,
one curated record carried the review, and a repeat plan scheduled zero.
The first automation attempt missed focus on a name field. Requiring the
intended control to receive focus before typing gave a clean pass.

`rc/execution` above workspace `bfd002f9` adds runtime and storage
preflight, live product disk space and recovery planning. All 74 plan,
service and request tests passed. Four desktop tests passed under Xvfb,
including picker and authenticated loopback session. Chromium saw a
running check at 1/2 and cancelled its request. After a deliberate
off-by-one change, the next check failed with an assertion visible in
standard error. Both left no check product. Each replan reused the import.
An external source correction and commit led to one successful check job,
followed by the normal study and eight clean recipient jobs. W satisfied.

### A · Trace a plotted case

`rc/case-analysis` follows `rc/execution` at `e44df01f`. The new
read-only operation checks the producing measurement link, ranks a page
of cases and follows recorded input runs. The workspace asset also needs
the static allowlist entry in app.py. The service and case suite passed
32 tests, HTTP and assessment passed 30 and all four case tests passed
after adding an unassessed scratch guard. On the real transfer plot
Chromium selected the fit, showed the worst case n16-m2-a12, 0.0833 error
at checkpoint 4, all eight norm pairs and four source runs. Switching
cases worked. On the text plot both installations showed delivery vs access
on message 6, loss 7.45, smoothing 0.1, code and both imports. The recipient
was offered a plan before local measurements existed. A satisfied.
