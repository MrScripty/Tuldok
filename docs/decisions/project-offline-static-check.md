# Static project checks do not require a PostgreSQL client

## Decision and observed obstacle

`tu check PROJECT --json` checks ordinary project files. It must not need
PostgreSQL's Python driver merely to reach the declared checks. A fresh
manifest and an existing mapped project previously failed while importing
runtime sweep machinery. Dataset archive-view syntax checking separately
reached the store solely to import its error class.

Keep all existing validation. In particular a project without a map can
still contain sweeps; absence of a map is not grounds to skip sweep checks.
This change neither runs a sweep nor introduces a fallback store.

## Shared ownership

- `sweep_definition` owns the existing pure setting-path helpers, declaration
  checks, rounding, grid-point selection and deterministic schedules. The
  checker calls that owner; configured `sweeps` re-exports and uses those
  same functions and limits for its existing callers. No scheduler, trial
  execution or database behavior is reimplemented.
- `documents.canonical_value` owns the prior comparison helper's exact JSON
  setting-value semantics. Numbers compare by value, booleans remain
  separate, and structured values retain their sorted-JSON representation.
  `comparing._canon` remains an alias and sweep grid deduplication uses the
  same implementation. The existing rounding and random-seed rules remain.
- Archive-view parsing retains the existing address rules and uses the
  already shared error class, without importing the project store.

There is no project-format migration. Rollback is a source revert; neither
working project files nor stored records are changed. The extracted limits
are shared implementation constants, not a new configuration interface.

## Evidence and limits

Subprocess tests first demonstrate a deliberately unavailable driver, then
forbid process launches and service connections. Existing Python folder
checks and the ordinary CLI must return the same report and status without
importing the store or runtime sweep module. Cases include a fresh project,
a mapped fixture, invalid no-map sweeps, an integer range with collapsed
points, and valid and invalid archive-view addresses. Fixtures contain an
inert script that fails if executed; inventories must remain unchanged.

The original folder-check regressions still apply. Configured runtime
re-export identity is tested only when its real installed client is present;
it is explicitly skipped otherwise. Full configured sweep, comparison and
archive/product suites remain acceptance gates in an appropriate installed
runtime. No model, training, simulation, live database or scheduler was
used to validate this import boundary. Other project-format dependencies,
including JSON Schema, remain; packaging requirements are not split here.
