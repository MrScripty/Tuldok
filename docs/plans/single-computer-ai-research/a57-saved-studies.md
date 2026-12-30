# A57 · Find saved study history from an open project

## Protocol

Recover the R27 curves project in fresh offline storage. At 1440 and
390 pixels start from the open project in Research library. Require a
direct path to the saved analysis, the correct branch and revision,
navigation to its density source and a way back without finding either
entry in the full list. Repeat after reload and verify sign-out.

In the browser fixture, use a project with recipes, two snapshots of
the same project, a changed title, a matching title in another project
and a record with no project ID. Require explicit selection between
matching entries. Check that model inputs, study links and Git history
stay distinct, that switching back preserves the live selection and
that clearing files removes the choices. This is a navigation check.
It cannot prove that a person would discover the route unassisted.

## Results on 30 December 2026

At `18e0cc23` the open analysis had zero direct routes to its saved
entry. The recipe fixture had no visible saved studies switch. With
the change, both routes passed. Run
`node tests/browser_project_workspace_generations.cjs` with a disposable
PostgreSQL database. It includes the session startup checks. The new
checks cover the working recipe, ambiguous titles, saved study and Git
navigation, the analysis-only path and clearing manually opened files.

- In the recovered 137-study collection the picker opened the live
  `curves` project. Research library showed one saved entry at
  `735c9dd479`. Selecting it revealed the density source `d73b2468dd`.
  Following it and returning to the live project worked without a title
  search. Both products were built and the plan scheduled zero builds.
- A separate copy of the retained desktop application and its 144-entry
  collection exposed a second failure. Small research experiments had
  both a follow-up and a Git parent. Opening the parent from the details
  silently switched from history to the first model. The regression test
  lost the follow-up. Preserving the requested history view fixed both
  cases. The tested path ran from `fix/model-ancestry` at `3ac9d28621` to
  `main` at `6b7266344e`, back to the live project, then through library
  search to the JEPA action study and back again.

Both desktop checks passed at 1440 and 390 pixels including session
reload and sign-out. They used private storage, PostgreSQL 16, an
isolated network namespace, Xvfb without GLX and headless Chromium
with software rendering and its sandbox disabled inside the isolated
test environment. The scope had two CPU threads, a 5 GiB memory limit,
private shared memory and a 110 second browser timeout. The real
desktop session and the original projects were outside the test.
The library can show only the revisions and relationships recorded
in its files. Human navigation time remains unmeasured.
