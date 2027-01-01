# A72 · Select records after the catalog page is ready

## Before implementation

The workflow for PR 697 found a restored sequence at revision 2 but
reached release preview with zero records selected. The exact timing
of the failure is unknown. At b2ddf2f0 the editor can restore before
the collection query returns. The page selection handler reads
page.items, and page initially has no value.

Hold collection responses during a real workspace reload. Let the
exact record through first. Check page selection and pagination before
the response, after a failure and upon recovery. An unavailable page
must never let the user select, navigate or accidentally release records.
Check the exact selected revision, a real nine-frame sequence export,
desktop and narrow layouts and keyboard navigation. Do not reset an
existing selection or change saved release semantics.

## Result

The delayed list exposed a real race on b2ddf2f0. Chromium failed the
new assertion that all three controls were unavailable while the editor
already held revision 2. This reproduces a way to lose the click. The
CI log alone cannot establish whether that happened in PR 697.

Select page, Previous and Next now start disabled. Rendering the first
page enables the available actions. A failed first query leaves all
three disabled, and an empty page cannot be selected. Retrying a query
uses the same Search collection form. No release or selection state
is discarded.

The first retry script tried to use the collapsed search form. After
opening it as a user would, the browser verified an empty selection on
failure, then the exact record ID and revision 2 after retry. Both this
test and the original sequence test passed with the fix. They exercised
keyboard and narrow layouts, all nine frames, exact field bits, and
the saved report after restart. No training was involved.

The saved selection intent, release preview and dataset integration
browser tests also passed. These were local headless Chromium checks
with loopback services, an isolated database, browser sandbox and GPU
disabled. They do not establish the result of the hosted CI retry.
