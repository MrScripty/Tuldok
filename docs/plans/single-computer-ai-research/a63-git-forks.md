# A63 · Which revisions share a branch point?

At 683d164d the library exposes Git history one study at a time.
The study overview correctly separates code history from research
links. A researcher cannot use that overview to see all the revisions
that diverged from a common commit.

## Checks before implementation

Use a disposable project with two new branches and no saved entry for
the common starting commit. Index the branch tips with `tu refresh-map
--branches`. Include an intervening commit on one side. Find both sides,
the missing ancestor and their distances. Never create a study or infer
a model input for the missing commit. Test an indexed parent, a merge,
an ambiguous revision and an unrelated study. Keep evidence from
different input files separate. Check that opening a branch and
returning to the overview preserves the selected parent.

Independently reconstruct all Git edges and declared research links
in the retained 308-entry collection. Check the overview at desktop
and narrow widths in software Chromium, including focus, return,
reload, sign-out and untrusted text. Use isolated PostgreSQL and CPU
clients on two threads with a 5 GiB limit and swap disabled. Measure
coverage and navigation. Leave human usability open.

## Results on December 30

The first browser assertion failed because the overview control
was absent. With [Git branches](../../research-projects.md#find-experiments-on-other-branches)
the browser could select either path through a merge and return
to the selected occurrence. An ambiguous saved revision stayed
unlinked. Two files naming the same missing ancestor stayed separate.
Markup in a branch label appeared as text.

The desktop test combined the new view with the retained results
reader. It compared the titles, parents, roles and distances against
an independent Python reconstruction from the private map. At both
1440 and 390 pixels all 308 study titles, 147 Git relationships and
185 declared research links agreed. Both views kept the same search
when returning to the list. The test followed physical validity back
to the conservation study, selected a branch by keyboard, verified
all 191 entries with saved outputs, reloaded and signed out.

The new test checkout had two branch tips and no ref left on the
common base. After one refresh the overview showed the base hash
and distances of one and two commits. A second preview was empty
and the checkout was clean. The retained JEPA calibration example
showed four starts at the same unindexed ancestor. No study link
or training relationship was added to the library.

### Repeat the checks

Use a disposable PostgreSQL database in `TULDOK_DATABASE_URL` with
the application Python on PATH and a headless Chromium executable
in `BROWSER`. Run these commands from the application checkout.

```sh
node --check static/project-workspace/library.js
node tests/test_research_library_startup.cjs
node tests/browser_project_workspace_generations.cjs
```

For a fresh checkout, copy the minimal fixture, commit it and create
two local branches. Advance both and leave no branch pointing to the
initial commit. Follow the [branch refresh instructions](../../research-projects.md#find-experiments-on-other-branches)
and open the resulting JSON from the research library. The private
archive holds the checkout script, counts, screenshots and browser logs.
These tests measure navigation and coverage on one workstation.
