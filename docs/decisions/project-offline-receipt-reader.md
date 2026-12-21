# Inspect an existing handoff without the PostgreSQL client

## Decision

Keep one receipt parser and one manifest reader. A recipient using the
existing `tu resume PROJECT RECEIPT --summary [--json]` command or
`v1.read_receipt(PROJECT, RECEIPT)` need not install a database driver to
read recorded evidence. This is inspection only, not replay or assessment.
The source checkout and installed project-format dependencies, including
JSON Schema, remain prerequisites. The full requirements still include the
driver; this change does not split the installation or provide a new package.
This does not make `saved-case`, `v1.read_decision` or every operation that
avoids a database connection independent of the driver.

Previously the summary opened no database, but importing its reader reached
`store` and required `psycopg` before reading a file. The same happened while
importing the public Python interface. Missing-client cold recipients could
not reach the promised offline summary.

## Ownership and compatibility

- `errors.ProjectError` owns the existing error class. `store.ProjectError`
  and `v1.Error` expose that same class, preserving catches and fields.
- `folder.read_project_file` owns the prior manifest-only implementation;
  `store._read_project_file` remains an alias for existing callers.
- `replay.read_handoff` still owns the receipt, marked count-table and trial
  validation. No receipt, Markdown table, schema or decision-note format is
  added or changed. Runtime-only replay imports occur in runtime functions.
- Configured APIs import their existing store and execution dependencies when
  called. There is no fake driver, automatic installation, fallback store,
  network lookup, permission grant or implicit rebuild.

The marked table and embedded receipt must agree. A consistently changed
receipt and table are still unverified declarations. Surrounding prose is
not certified. Final-panel values remain unchecked during inspection;
a summary cannot be combined with execution or `--include-final`.

## Evidence and rollout

The new subprocess regressions make the driver unavailable, positively test
that blocker, then prohibit process launches and network connections. CLI and
Python must agree on the same synthetic existing-format receipt, legacy
receipt and refusals. Tests include a clean Git recipient, final-scope
warnings, malformed/duplicate tables, field-level table tampering, changed
prose and consistently changed unverified counts. The synthetic 29/32 count
is not a reconstruction of historical scientific measurements.

The configured regression retains the error and manifest alias identities.
It is skipped where the PostgreSQL client is not installed; configured replay,
HTTP, study and product-store suites must run on the candidate in a suitable
existing runtime before admission. No new database, training or scientific
campaign is needed to qualify this import boundary.

This is an internal ownership move, not a data migration. Existing projects
need no conversion; rollback is a source revert, leaving project files and
stored records unchanged.
