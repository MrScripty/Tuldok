# A74 · Check checkpoint files before requesting continuation

## Before implementation

On ce53caa1 the workspace reads manifests on opening an interrupted
recipe. It offers review before anyone has checked the state files.
A malformed receipt can hide all choices. The CLI already supports
checking individual saved states. Use that same bounded audit on
explicit request from the run drawer. Preserve inspection authority,
the existing unverified review path and the separate approval step.
Keep the original run contract unchanged. Ordinary reads, including
polling and opening the drawer, must never hash payloads.

Offer the check even on a failed listing. Show status, checked steps,
omissions and work at risk. After checking, offer only verified
identities for an explicit choice. A failed request or a new check
must clear any old choice. Discard results if the user leaves or
changes identity. A successful audit cannot establish compatibility
or replace verification during staging.

Exercise a failed two-save trainer with an intact older checkpoint
and same-length damage to the newer one. Check access, version
negotiation, absence of writes, release of project and service locks,
unavailable evidence and restoration of the exact approved step.
Use isolated PostgreSQL and headless Chromium on loopback with
CUDA hidden. Keep this change independent of the pending inventory
race fix and verify their combination.
