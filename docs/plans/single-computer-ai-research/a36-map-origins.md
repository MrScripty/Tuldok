# A36 · Trace frozen JEPA features between projects

On December 29, 2026 the retained transfer study had 30 recipes.
Twelve frozen feature recipes were imported from the objective
study. A local input edge led to a frozen recipe, where the Map
stopped. Reading the original adoption JSON by hand recovered the
supplier. Matching names or seeds would have been unsafe.

At e8a0ecc1 a regression test for the imported recipe failed with
a missing saved_origin. At c3862e04 a new saved-product adoption
retains the inventory identity on the product. It is visible on the
Map while current and in run details after replacement. The test also
covers moving the export and replacing the product using the same
note without a verified inventory.

## Evidence

The private map-origins-2026-12-29 collection preserves the checks.
Use a fresh clone of the transfer project bundle, a private PostgreSQL
database and project home, and the objective study's saved outputs.
The replay driver applies the original take.json selection to the clone.

* The Map went from zero to twelve source records across the same
  30 definitions. All twelve matched the archived source identities
  and file digests. Each copy received a fresh local run ID. All twelve
  run details agreed with the Map. No training was run.
* 159 tests passed across saved products, adoption, workspace and service.
  The Chromium weights checks passed for NPZ and sharded safetensors
  after the saved export was removed.
* A separate compatibility check combined this change with the Map
  drawer at d20c35d4. At 1440 and 390 pixels the source details fit.
  Desktop search found twelve matches by project and one by source
  run, reference or local import ID. Following the frozen input to its
  consumer cleared the import details.

The inventory describes one hop. An adopted source may itself have
been imported. Earlier products remain unchanged. The project Map
does not open other projects or recover old history from prose.
