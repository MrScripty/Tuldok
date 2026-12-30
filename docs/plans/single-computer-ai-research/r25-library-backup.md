# R25 · Preserve curated research ancestry during private recovery

## Reproduction and protocol

Using a disposable integration tree (ce0f6f1f), restored the W58
analysis to an empty database and fresh storage. The two products
were current, with zero builds. A native Map check passed on a copy
of the retained 130 studies, including 37 without model nodes.

Removed just W58 from that copy and scanned only the restored
repository with local branches. The same study ID, project, commit,
inventory links, analysis digest, branch and Git parent returned.
All 129 other studies were unchanged and the second scan was a no-op.
The desktop check then failed on **Branched from pattern study**.
The human-readable link, edited title and report pointer live only
in the library. The separate Git parent route still worked both
ways at 390 and 1440 pixels. A Git edge cannot establish the nature
of a scientific relationship.

At 08f0a26a add an explicit option to preserve a private library with
the project. Keep original bytes, reject the wrong project or missing
revision before starting a dump, use the same checks and size limit
as the Map reader and never follow report links. Verify offline and
reject changed, missing or undeclared map content. Preserve ordinary
backups and let older readers reject unfamiliar payloads. Exercise the
CLI and Python API. In an isolated checkout incorporating the recovery
command repeat the W58 backup and recovery with CUDA hidden. Reopen
the actual saved map on the signed desktop and require all original
study relationships, exact contents and a current plan. No repairs
to the live library or retraining.
