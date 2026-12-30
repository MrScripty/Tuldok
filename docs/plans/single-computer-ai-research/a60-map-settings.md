# A60 · Find training seeds stored outside the recipe

At 38bb8a35 scanning the three B60 CPU replays under the original
169-entry library added three snapshots. All 12 fitted variants
lacked a seed even though each committed settings file declared it.
The default scanner also deduplicates by recipe bytes alone.

Keep settings from regular committed files under the project's declared
code root. Match the inline integer seed rule for JSON. Preserve other
formats without interpreting them. Keep settings content and paths out
of the map. Support shared files and look up inactive branches without
checking them out. Test missing, linked, outside, oversized, malformed,
non-JSON and edited inputs. Use bounded reads. Keep the recipe hash
unchanged, include a separate settings digest when available, and
distinguish two snapshots when only the file bytes change.

Retain saved IDs, titles, reports and links for an existing revision
on refresh. Do not attach settings to different recipe bytes. Verify
the preview, write and second preview. Reopen the three projects in
a copy of the desktop library and follow the parent links. Require
12 matching seeds and hashes, matching Git parents, all existing
entries preserved and no changes on a subsequent refresh. Keep the
new JEPA layout benchmark outside the results collection because it
did not train a model.
