# W36 · Reuse selected saved outputs offline

W35 needs 60 frozen networks. The existing three saved projects contain
220 products per build, including unrelated evaluation arrays and
training datasets. Measure full copies against extracting just those
60 recipe outputs from the same verified exports. Keep every selected
byte, tree digest, run identity and origin flag. The resulting folder
must pass ordinary offline verification and reproduce the same W35
observations and weights with no project database or retraining.

Offer explicit reference or run selectors and an all-recipes shortcut
through the CLI and v1. Reuse the current manifest and copying rules.
Reject empty or ambiguous requests, overwrites, writes into the source,
changed metadata during copy and corrupt selected outputs. Avoid reading
unselected payloads and clearly limit verification claims to copied
products. Verify failures leave no newly usable manifest. Test hidden
files, empty directories, links, clean and partial copies. Compare bytes
and elapsed time locally. No time threshold or cold-cache claim.
