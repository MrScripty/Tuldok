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

## Results on 1 January 2027

[Six launches](a80-times.jsonl) on the retained collection gave the
following times in seconds. The picker had to be visible under Xvfb,
show 355 studies and enable both workspace and sign-in controls. The
clock included starting the local workspace with PostgreSQL already
running. Each run used a fresh Python 3.12 process, a private project
copy, a four-CPU limit and 4 GiB without swap. The background scan
ran the same private refresh command as the blocking control.

| Order | Blocking ready | Background ready | Background scan complete since launch |
| --- | ---: | ---: | ---: |
| Blocking first | 44.04 | 0.464 | 18.44 |
| Background first | 25.74 | 0.368 | 26.03 |
| Blocking first | 23.02 | 0.401 | 22.96 |

Median readiness fell from 25.74 to 0.401 seconds. All 122
repositories were still scanned. The JSON and HTML remained byte
identical. The result is about when a saved snapshot can be used.
Disk caching, scheduling and concurrent tests varied, so the scan
times do not establish faster discovery. No browser login time or
human task time is included.

The private launcher test used a copy of the installed application
with the desktop changes from 3f78525e and a separately generated
launcher. The original launcher refreshed before constructing the
picker. The revised one starts the same refresh after opening the
saved project. The measured control used the same picker as the
candidate. A later change at 09cc528b clarified completion messages.

## Verification and reproduction

At c07d3b32 the held-scan test failed because the picker lacked
discovery and the profile rejected the new option. In the new test
the same authenticated owner can read the old Map while a scan is
held. Publishing the file leaves that response unchanged. The picker
can load the second study without restarting the workspace. A
malformed replacement or failed scan preserves the loaded snapshot.
The existing access checks still reject signed-out requests, bearer
access, other origins and path parameters.

The isolated launcher passed explicit refresh, project check and
discovery of a new branch in both JSON and HTML. An initial test
shared the timing fixture's launcher lock and correctly refused.
A second installation isolated those tests. The profile command
also discovered three local tips through its own background scan.
On a copy of the real library Chromium still saw 354 studies after
a file replacement and browser reload. After the local reload it
saw 355. At 1440 and 390 pixels it reached Steering priority from
the new analysis, followed all 24 evaluation links to their fits
and checked sign-out. Browser GPU use and sandbox were disabled
on loopback.

Use a disposable database and project home. Run the desktop tests
under Xvfb with TULDOK_TEST_DESKTOP=1 and TULDOK_DATABASE_URL set.
The [portable timing probe](a80_start.py) uses the public JSON
command instead of the private launcher that also renders HTML.
Set PYTHONPATH to the checkout. Use an up-to-date private Map copy,
a trusted root and a disposable project. Alternate the order across
pairs. The portable probe was checked separately with three studies.

```sh
python -m unittest discover -s tests -p 'test_research_discovery.py'
for mode in blocking background
do
    xvfb-run -a python docs/plans/single-computer-ai-research/a80_start.py \
        "$PROJECT" "$MAP" "$mode" python -m tuldok_project refresh-map \
        "$MAP" "$ROOT" --branches --json
done
```

The combined discovery, desktop, profile and Map suites passed
69 tests. The offline installation check required a separate wheel
directory. It passed with the 20 retained wheel checksums verified.
The local deployment kept byte copies of all four original files
in the private library-start-2027-01-01 archive. The installed
reader opened the existing 355-study file. The user's database
and running sessions were left alone.
