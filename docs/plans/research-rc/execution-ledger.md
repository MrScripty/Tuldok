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

### P · Reconstructable source

`rc/research-sharing` follows `rc/case-analysis` at `18550763`.
The example copied from the original beta browser run cited two temporary
standalone commits. An isolated checkout at `18550763` and a new Python
environment installed from cached wheels ran all eight jobs. Twelve
statistics matched and 8/9 met the target. Republished its compact summary
through Tuldok so both citations resolve in this repository.

`8a210d29` repairs the example citations. Applying the export review to
the real lab found two missing commits in the beta shear-resolution-v2
summary. Lab `rc/shear-provenance` at `cbb85ea8e` follows `b86dccd17`.
Tuldok republished the representative run at `9763e69f0`. All 99 rows
matched on every field except commit and timestamp. Both named studies
now cite reachable revisions. The older 66 summaries with uncited rows
and 81 historical path warnings remain visible.

The picker created the new study, committed three rounds of saved changes
and exported the reviewed history. Six desktop tests passed under Xvfb.
The cloned 10,163 byte bundle contained 19 files. Both revisions supplied
the classifier. A separate CPU interpreter installed from a cached wheel
reproduced the study against an empty database and product store.
P satisfied. V repeats this with two fresh application installations.

### V · Integration

`rc/release-candidate` follows sharing `cc8dc405`. Installed `719c1fb1`
twice using `venv` and pip with a local wheel directory. Both passed
`pip check`. New NumPy and locked lab CPU runtimes also installed offline.
From lab `8d22ea4a6` a separate installation ran all 13 selected jobs.
594 + 234 statistics matched, median transfer speedup was 7.12×,
all four transfer decisions repeated and the next build ran nothing.
Thirteen lab tests passed. The shipped example ran 2 + 6 jobs with
twelve matching statistics and a zero-job repeat.

Under concurrent testing a browser assertion sampled the plan while
the drawer still said Reading. Another attempt missed a moving control.
Wait for the hash change, visible stable target and actual submit button
before sampling the plan. The corrected workflow passed with a separate
recipient checkout. Repeat both sides at the committed harness revision.

The corrected harness `3f35a292` completed the two-installation run.
The release sweep also exposed V2 and V3 in the issue register. Fix V2
in the Tk test lifecycle, then V3 in the workspace CSS and the curation
browser test. Both are verification follow-ups on private branches.

`rc/desktop-test-lifecycle` at `092159fc` passed combined Tk and HTTP
client tests. The drawer reserved 92vw plus two 20px gutters on phones.
Overlaying the inspector at 500px and below eliminated the 9px overflow.
The tightened curation test passed all 12 wide and narrow browser views
without the earlier exception. Its interpreter fallback now resolves the
absolute Python executable when the checkout lacks its own virtualenv.

`rc/narrow-workspace` at `f3577d87` follows `092159fc`. Both branches
advanced the candidate by fast-forward. A separate suite failure (V4)
used a display title to trigger regeneration. On `rc/generation-retry`
above `f920caa1`, `dbe41202` asserts reuse for the rename and retains
the three attempts for a prompt edit. Local merge `493aa13e` passed
966 tests across all 40 project modules in six isolated groups. No skips.

Two installations of `493aa13e` passed the picker and browser workflow.
The recipient rebuilt eight jobs, matched both subjects, recovered the
saved review and had no pending work. The 19-file bundle at `1a56ac8`
passed Git verification and a further clone recovered the cited inputs,
source and recipes. Lab `8d22ea4a6` on the integrated candidate returned
the same 828 statistics and objective decisions, with no jobs to rerun.
The GUI reached the first observed transfer failure at step 4.

The two Node tests and all six selected browser suites passed on the
integrated revision. All cited commits for the three studies are ancestors
of the reviewed branches. V satisfied. No open blocker for this Linux CPU
candidate. Keep the local branches and worktrees for maintainer review.
See the [acceptance report](reports/acceptance.md) for commands, platform
and historical limitations, independent validation scope and merge order.
