# A69 · Follow a committed benchmark source back to saved evaluations

## Protocol before implementation

In [F11](https://github.com/MrScripty/Tuldok/pull/677) each evaluation
uses one trained policy. A file committed with the evaluator supplies
histories derived from two earlier evaluations. The Map traces the fit.
It cannot take the reader to either history. Preserve the original
recorded inputs, exports, scores and research commits.

Extend the opt-in run graph in map-results. Check the declared file
at the exact consumer commit and both endpoints against separately
pinned, verified exports and historical benchmark definitions. Distinguish
a researcher declaration from a recorded input, checkpoint or proof
of transformation. Save no paths or commands. Require a dry run, an
atomic update and byte-identical repeat. Reject stale digests, unknown
or conflicting identities, invalid declarations and cycles.

Use the two retained F10 and F11 score exports for each copy separately.
Check all 128 links in each against the independent episode replay.
Test forward and reverse navigation, fit links, narrow screens, reload
and invalid graphs. Before changing the desktop, verify the proposed
Map on a private copy with all earlier data preserved. Keep a backup.

## Results on 1 January 2027

At 071d3992 the installed Map held both studies, with their fits and
scores. We added [declared sources](../../contracts/script-v1.md#trace-a-benchmark-file-to-prior-evaluations)
in b128b867 and two-way navigation in 95598b97. A declaration identifies
the consuming run, a committed file digest and the source evaluations.
Tuldok checks the Git definitions, file, exports and IDs. Only the
experiment can check how a program transformed its inputs. A mistaken
claim about two otherwise valid runs could still pass these checks.

For example, search **controller benefits** and choose the clock
responder at seed 201. Its recorded input is the clock fit. Its two
declared sources are the constant and clock feedback evaluations for
201. Both supplied histories for the same responder. Either source
leads back to both swap responders. There is no new training dependency.

### Reproduce from the verified steering exports

Run the F11 verifier on its complete outputs, then use its report.
Set `ROOT` to that study checkout, `EARLIER` and `LATER` to the
respective F10 and F11 score exports with input history, and `MAP`
to a private library containing the study revisions. Use the separately
recorded products.json digests. Run from Tuldok's checkout.

```sh
python docs/plans/single-computer-ai-research/a69_source_links.py \
  "$REPORT" "$ROOT/code/scenarios.json" "$LATER/products.json" > links.json
tu map-results "$MAP" --products "$EARLIER" "$EARLIER_SHA256" \
  --products "$LATER" "$LATER_SHA256" --include-runs \
  --source-links "$ROOT/project" links.json --check --json
```

Review the preview, apply without `--check`, then repeat the preview.
Do this separately for the independently rebuilt exports and Map copy.
The [generator](a69_source_links.py) uses F11 verification records.
Each link uses a full evaluation ID. It never infers an edge from
matching names or scores alone.

* Each copy checked 256 product records across two inventories.
  Both previews found 128 links for 64 consumers. Both matched their
  updates. Both final previews had no changes. The original declaration
  grew the private library from 6,582,392 to 6,601,111 bytes. Removing
  just the new links recovered the entire original decoded library.
* Replayed both independent F11 verification reports from the full
  exports. Both matched byte for byte. For every consumer, both source
  IDs matched the parent's recorded evaluations for that seed. Using
  the replay declaration with the original F10 inventory failed and
  left the Map unchanged. Both study archives passed their checksums
  before and after.
* In isolated browsers at 1440 and 390 pixels, followed all 128 original
  links to the exact earlier IDs and back. The 64 subject buttons
  still opened the right fit, revision and recipe. Reload, sign-out,
  focus and width checks passed. Repeated on a staged copy of the
  retained reader. The browser regression also caught an existing
  repeated constant declaration preventing the startup tests from
  loading. Renaming the second fixture restored the suite.
* Updated the desktop viewer, library and offline page after backing
  up all three. The installed refresh scanned 121 repositories, 167
  projects and 335 studies with no changes. The separate replay stayed
  in the evidence folder. Creating links requires the updated CLI or
  Python package. The retained Python installation was left intact.

All 109 focused Python tests passed using a private PostgreSQL 16
cluster. The library startup and workspace browser suites passed.

Local evidence and backups are under episode-links-2027-01-01 in
the Tuldok Research archive.
