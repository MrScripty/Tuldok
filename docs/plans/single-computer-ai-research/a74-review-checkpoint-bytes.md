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

## Results on 1 January 2027

The service and browser checks first failed at the missing request
argument and missing control. At 2fe9e31a the drawer excluded a
same-length damaged state, recovered the older step even with a broken
newer receipt, cleared the old choice on failure and allowed a retry.
No check launched a job. After separate approval, the staged edit
survived and the restored run linked to the selected parent.

The first browser test treated the deliberate conflict as unexpected.
It now accepts only that specific response and corresponding console
event during the negative case. The training exercise passed on its
own and with main at 1a4ab1bf and the inventory change at b35784a1
combined. Both runs used headless Chromium at 390 and 1440 pixels,
with the browser sandbox disabled in an isolated loopback test.
There were no unexpected request failures or script errors.

The initial HTTP contract test assumed only one run version. It now
checks the original v1 digest against ce53caa1 and checks the v2
input and result extensions. The SHA-256 digests for project.run are

- v1 `b696d027ab69c88da95fb3c3d3749ce03432e490857d0e2d4870303b9ed8701e`
- v2 `550ed42e50f6d924476dc2253f9ec9b58bf9b60da869731515c13093da5a1da5`

The service and workspace group passed 160 tests. HTTP and Python
passed 51. All 27 MCP tests passed with the pinned SDK installed,
including transport tests skipped in the minimal CPU environment.
The combined checkout passed 26 audit, review and lock tests.
These groups overlap. This tests the workflow mechanically. It
leaves human usability and agent interpretation open.
