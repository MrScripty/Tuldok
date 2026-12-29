# A14 · Discover project tools in a fresh MCP session

The live project review and A13 measured about 200 kB per tools/list,
including unavailable operations. Test an optional project agent mode
on the pinned MCP stdio bridge. Keep the existing full list by default.
Reuse the negotiated schema and server authority for every project call.
Avoid opaque dispatch. Support specialist groups at startup and during
a session through the MCP tool list change notification.

## Checks chosen before implementation

Use two new sessions with the same inspect credential, same project,
same source, same versions and same protocol. Compare all definitions
to a research starting set and then add specialists. Measure separately

* serialized UTF-8 bytes for names, descriptions and input schemas
* complete tools/list JSON-RPC line bytes
* request count and cumulative responses including any list refresh.

Require at least 70% less initial input definition data and 60% fewer
initial list bytes. Verify both on the actual bridge. This is a transport
test. Token use, time to a correct decision and independent agent outcomes
need separate measurement.

Use a successful recipe followed by a failed retry. Recover its failed ID,
exception and earlier producer, then look up its definition through an
added group. Require equal answers on both paths and less total traffic
including the group request and relist. Replay a real JEPA project for
research discovery and benchmark evidence. Keep permissions, history
and products unchanged. Use isolated PostgreSQL and CPU only.

Check all installed project operations are classified. Every loaded
operation must match the negotiated definition exactly. Test scope
filtering, unlisted calls, malformed group inputs, repeated loads,
older versions, session isolation, static startup selection and ordinary
full-profile behavior. A specialist request must never invoke project
code. Unavailable approvals stay unavailable. Keep current owner and
catalog clients separate. Do not count a listed operation as authority
for restricted arguments or proof of scientific validity.
