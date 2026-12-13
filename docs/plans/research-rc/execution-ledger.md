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
