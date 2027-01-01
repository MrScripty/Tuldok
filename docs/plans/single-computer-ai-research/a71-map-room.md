# A71 · Keep compact research Maps compact

The [A68 writer](a68-map-capacity.md) tries a fully indented copy on
every save. Once a study collection has crossed the formatting limit,
that first copy usually gets discarded.

## Check before shipping

* Keep the current first-write and multiline behavior. On a one-line
  Map ending in a newline, use compact JSON directly. Check preview,
  apply, exact tokens and refusal without replacement on the next update.
* Starting from the 341-study desktop copy, add independently rebuilt
  steering runs. Compare against the old writer on the same inputs.
  Measure how much of a verified update is spent formatting.
* Verify links in the workspace and check compatibility with the local
  launcher. Keep experimental inventories out of the installed library.

## Results on 1 January 2027

The copy began at 7,922,155 bytes. For each steering replay below,
read the digest from its retained checksum list. Pass the score
directory and digest to `v1.map_results` with `include_runs=True`.
Preview, apply, then repeat. Each inventory matched 128 runs across
two revisions. The previews and repeats left the file intact. Removing
only the new graph and receipt at those revisions recovered the old
JSON. Every applied file matched the output at `2e3a3654` byte for byte.

| Replay | Indented bytes | Saved bytes |
| --- | ---: | ---: |
| Online | 8,068,257 | 8,068,257 |
| Scale | 8,214,231 | 8,214,231 |
| Cues | 8,360,077 | 8,360,077 |
| Schedule | 8,506,435 | 5,449,457 |
| Lottery | 8,652,665 | 5,543,873 |
| Veto | 8,798,511 | 5,637,905 |
| Swap | 8,944,357 | 5,731,937 |

### Cost of previewing lottery after schedule

In one Python 3.12 process, alternate which writer goes first. Switch
only `research_collection._save` between the original and changed
implementations. Time each complete preview with `perf_counter_ns`
and record time inside `render_copy` separately. Verify equal answers,
an unchanged input and two renders on main versus one on the branch.
Discard two warmup pairs. The eight measured pairs ran on a shared
CPU with affinity to cores 4, 6, 8 and 10, 4 GiB memory and no swap.

| Median over eight rounds | Original | Keep compact |
| --- | ---: | ---: |
| Rendering | 678.8 ms | 272.9 ms |
| Full preview | 887.3 ms | 465.2 ms |

Full preview milliseconds in round order, starting with the original
writer first and reversing order each round.

* Main took 889.9, 884.8, 924.1, 1018.1, 880.2, 912.4, 819.5, 867.1 ms.
* Candidate took 468.9, 412.8, 461.5, 435.4, 458.2, 501.1, 490.4, 516.4 ms.

This measures one warm preview on the same machine. The first
transition to compact JSON still needs two renders. Repeated inventories
still consume space. The 8 MiB bound applies even in compact form.

### Compatibility

The installed launcher originally refused both preview and write of
the expanded collection. Applying just the merged A68 writer changes
to its three existing modules let it save the exact same bytes as main.
The local installation received that fix after staging and backup.
Refreshing a private copy preserved the desktop index and offline page
byte for byte across 121 repositories. The live library stayed unchanged.

The final test collection opened in a private desktop workspace with
PostgreSQL 16 and headless Chromium on loopback. At 1440 and 390 pixels
all 64 rebuilt online scores led to the expected training run, commit
and recipe. Reload and sign-out passed. This automated check used an
isolated profile with GPU and browser sandbox disabled, a 32 GiB shared
memory mount and a 230-second timeout. Human usability remains open.

The new test failed with the original writer. All 97 checks passed on
the branch across Map updates, backup, recovery, preparation and review.
The private map-room-2027-01-01 archive retains the scripts, logs,
screenshots, raw timing pairs and original launcher modules.
