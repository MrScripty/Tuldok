# A68 · Keep complete run histories in a growing research Map

On 31 December 2026, [benchmark selection](b80-select-benchmark.md)
had kept the desktop library at 6,145,941 bytes. A researcher retaining
the original and rebuilt inventories together can run out of room
sooner. We checked this on a private copy with all 333 studies.

Starting with the 7,737,612-byte B80 copy, use `map-results` with
`--include-runs` on each steering replay in order. Pin each
`products.json` by SHA-256. Preview with `--check`, confirm the file
stays unchanged, apply, then repeat and require zero updates and
identical bytes. Counts below are matches per inventory.

| Replay added | Matches | Formatted bytes | File size in bytes |
| --- | ---: | ---: | ---: |
| Horizons | 384 | 8,209,926 | 8,209,926 |
| Sources | 256 | 8,357,892 | 8,357,892 |
| Time | 64 | 8,394,096 | 5,333,562 |
| Regret | 8 | 8,399,582 | 5,337,065 |

At `6675b8f7` the time preview refused the update. At `4ce0343d`
it fit after dropping indentation, line breaks and separator spaces.
The 8,388,608-byte ceiling still applies to both paths. The new
regression checks the exact boundary and refusal one byte below it,
including UTF-8, spaces in quoted text and original number tokens.

For an independent size check we applied time and regret with the
old writer in an isolated process, temporarily relaxing only its
limit. Reading the compact result with the old reader and restoring
the original formatting reproduced every byte. The 68 graph entries
contain 8,555 run records and 3,983 distinct project and run ID pairs.
Overlapping exports still repeat information. Large updates can
require two serializations. Keep using focused selections when the
other results are irrelevant.

The desktop workspace loaded the private copy in headless Chromium.
At both 1440 and 390 pixels, all 64 original coasting evaluations
and 32 newly added clock evaluations led to the expected fit, commit
and recipe. Reload and sign-out passed. This tests navigation with
saved data. Researcher usability remains open.

On CPU with private PostgreSQL 16, 191 checks passed across the Map,
preparation, workspace, desktop, study and comparison suites. The
three deferred picker checks passed separately on a software-only
virtual display with GLX disabled after the default virtual display
failed to start in isolation. Another 24 checks passed for exact
settings, result identity and saved comparisons.

## Check with concurrent changes

Before this fix, we combined `f0cf0aa4` with PRs 648 and 659 through
669 in order. The temporary tree `c8586689` passed 357 checks and
both private disk-full tests. Selecting coasting with inputs on
the original and rebuilt exports reproduced both 128-product
selections byte for byte. The paired reader reproduced all four
sets of 32 seed differences and all four sign test probabilities
exactly on each copy.

Adding the Map change gave tree `83052d28`. All 45 focused Map
tests passed and the four replay additions produced the same
compact bytes. These were local integration checks at specific
revisions. The branches can change before release.

Private scripts, logs, data, screenshots and revision lists are in
`map-compact-2026-12-31` and `research-integration-2026-12-31` under
Tuldok Research. The desktop Map was left unchanged.
