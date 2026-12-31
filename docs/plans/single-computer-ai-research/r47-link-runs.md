# R47 · Can a recipient recover recorded input links from an older export?

## Decision before implementation

The [B72 experiment](https://github.com/MrScripty/Tuldok/pull/643)
needed a private script for two historical exports. The original
procedure could accept missing edges in a run log. A recovery command
should validate the named inputs and benchmark subjects against each
producer's own Git definition before writing a new copy.

Use only trusted exports and logs. Match every saved product by exact
ID, reference, subject, successful committed state and revision.
Allow other attempts in the same history. Refuse duplicate IDs, missing
sources, mismatched definitions, changed metadata and altered output
bytes. Publish only the verified trees and links, keeping command lines,
local directories and unrelated records private. Return digests of the
source inventory, history and published inventory. Keep originals intact.

Test in isolation without a database. Repeat on the retained JEPA study
and replay from B72 and compare every output and both inventory digests.
Try swapped logs. Exercise all available older JEPA copies with adjacent
histories and bundles in disposable storage. Count refusals and record
the reason for each. Recheck the originals. This cannot authenticate
the source, infer missing runs, restore omitted state or show what code
actually executed.
