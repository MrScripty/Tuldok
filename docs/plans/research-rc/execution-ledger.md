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
