# A80 · Open the saved library while discovering studies

## Observed delay and checks before implementation

On 1 January the retained launcher scanned all projects before
creating a window. A scan on a private copy with 355 studies took
roughly 100 seconds. A later preview on different code took 17.7.
Cache state and workload varied. The picker must stay usable even
when the next scan is slow.

Offer background discovery only for an explicitly selected local
library and trusted root. Keep the last readable snapshot available
while scanning. The normal desktop without discovery must still
work. Show completion and errors in the picker. Let a local owner
load the new snapshot deliberately without closing the project or
cancelling work. A browser request must never select files, trigger
discovery or make a later file edit visible. Keep authentication,
same-origin, size and redaction checks. A failed read must preserve
the active snapshot. Keep the optional static HTML separate.

Start with CPU only, Xvfb and a private PostgreSQL 16 cluster. Test
the old interface first. Exercise held discovery, completion,
failure, stale or malformed files and explicit reload while signed
in. Verify that database service actions cannot start discovery.
Use a copy of the installed launcher and disposable projects before
touching the retained launcher. Keep its explicit refresh and check
modes. Do not start or stop the user's database.

For elapsed time compare blocking refresh then opening the picker
and project against opening the saved project and refreshing in the
background. Run three alternating pairs with copies of the retained
Map and a shared read-only research root, one project at a time.
Time from picker construction or the preceding scan to the first
usable project with a validated library. Include local server startup.
Report discovery completion separately. Require matching final maps,
same initial study count and at least 10% lower median time to a
usable picker. Record failed attempts. These are software checks.
Browser interaction and researcher time are separate outcomes.
