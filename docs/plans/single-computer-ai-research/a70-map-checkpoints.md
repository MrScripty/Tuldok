# A70 · Find published checkpoints from completed fits in the Map

In [R34](r34-retained-checkpoints.md), Small research experiments
had ten published saves and no interrupted saves. Its existing Map
receipt records zero. Rechecking that private archive restored all
ten, but the With checkpoints filter looks at the interrupted count.

Let map-backups --checkpoints use the existing strict offline output
inventory and attach totals by backup digest in the study. Keep legacy
receipt fields unchanged so earlier readers can still open the Map.
Do not equate unknown coverage with zero. Reject inconsistent counts,
malformed entries, damaged saves and missing receipts. Check that
preview and repeat runs preserve prior records and unrelated fields.
Keep the total separate from the interrupted subset and never imply
that a trainer can load a save.

On a private copy of the 337-study Map, check all 95 digests against
independent restored file counts. Exercise a completed fit with no
interruption, old and new receipts, a known zero, alias entries and a
conflict. Check the filter, receipt detail, keyboard selection and
layout in the workspace. Keep original training projects unchanged.
