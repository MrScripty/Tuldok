# Keep a preview only as long as it is useful

A Lab plan for an unrelated 18-byte edit retained 30,204,327 bytes
of source. The recipient had three additional trees after three
plan probes with no new runs. The same snapshot writer served two
lifetimes. The review reader needed files only while the project
was locked. Executing and serving code can outlive that lock.

The existing builds.Inspection selects the short lifetime for
current source inspection, including the committed replay path.
This is the same [inspection](project-comparison-reads.md) that
shares one archive across status and replay. Snapshot owns both
lifetimes. It first looks for a durable copy. Otherwise it installs
a verified preview under code-previews using the same revision,
root, path selection, Git attributes, extraction and content checks.
It retires prior recognized preview entries only after installing
the new copy. Warm reads still verify integrity. Returning to an
evicted revision can require another extraction.

Build and estimate share a reservation under the existing project
lock. This can move the matching preview and its receipt into the
durable store. Only the directory root is briefly writable to move
between parents. The usual verification and any necessary repair
take place outside the lock. A move interrupted before publishing
its receipt leaves an unverified copy subject to the same checks.
The snapshot can be retained even when the subsequent prompt is
declined. Approval, input and launch checks are unchanged.

Serving and historical citation reads keep their durable paths.
Scratch runs keep using working files. No catalog, DB schema or
Git definition changes. Old archives are never swept. A previous
client ignores code-previews and can reuse the execution snapshots.
Interrupted writes, unknown markers and damaged entries may leave
extra files. This bounds normal preview retention only. Keep local
homes private to the matching project and database.
