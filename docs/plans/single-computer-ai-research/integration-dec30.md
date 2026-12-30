# Integration check on 30 December 2026

The 14 pending changes at the revisions below combined cleanly on
2a10bdf334e62c0050622881e24a7943cd7d98de. A local checkout of tree
`757a1385e744c89dac2c4803c1a086f236f5d3b2` passed all 285 tests in
the changed Python test modules, the workspace Node test and the
browser exercise. This covers interactions between these revisions.
The complete repository suite and acceptance on a release candidate
remain separate checks. Later documentation and measurements in the
same pull requests are outside this tree.

## Recreate the checkout

Run in a clone with the listed commits and a configured local Git
identity. Choose an unused directory in TEMP_CHECKOUT. The temporary
commits are local. Each pull request still targets main independently.

```bash
set -eo pipefail
base=2a10bdf334e62c0050622881e24a7943cd7d98de
previous=$base
while read -r number revision; do
    tree=$(git merge-tree --write-tree "$previous" "$revision")
    previous=$(git commit-tree "$tree" -p "$previous" -p "$revision" -m "Test PR $number")
done <<'REVISIONS'
587 20cb75727b7ffd8c140044865303cfaf7b9dee3a
595 dadb13bcc69db2cb589d0fed33ae93db672d15ce
597 56c383af331799ff1ec3f2c978fadc1364e509ee
598 897271dc6d67118c8598b45d269ccc6e4241a5b7
599 fe1988adfce6217a1295e0596615812abede498e
600 09343cf34a6ab2f613bbd5ba6400d6b245d4f06b
601 c536f3fe7a63f7f15ed1687dec17b27d0c546fbd
602 796dd8cca07fd00b0bfc651bbd25a88a40e20dbe
603 6101d921420f48bbf580b4c4186b05df4914f554
604 951c2a7c47680ebc962d02d69569cd33ce337fb7
605 d1afa98a25c58c00e2c2cdceaea796e6ce3fed06
606 fdf7eb7f0ec7a3768acbc8c21e4e215e9a953742
607 f2ded0c01859df7ae764279a6196e16e3a80b6c5
608 435f8b46047fb15b06724dc6199b0c2bc7597cb0
REVISIONS
test "$tree" = 757a1385e744c89dac2c4803c1a086f236f5d3b2
git worktree add --detach "$TEMP_CHECKOUT" "$previous"
cd "$TEMP_CHECKOUT"
```

## Verification

Use the reference CPU environment with Python 3.12.3, torch
2.14.0+cpu, Node 24, Chromium headless shell and a disposable
PostgreSQL 16 cluster. Set TULDOK_DATABASE_URL to a fresh database
and BROWSER to the browser executable. Use the test Python first
on PATH. Keep CUDA hidden. The timed decoder results in the tree
are checked as records. This suite does not rerun the timings.

```bash
export PYTHONPATH="$PWD:$PWD/tests" CUDA_VISIBLE_DEVICES='' PYTHONDONTWRITEBYTECODE=1
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
mapfile -t modules < <(git diff --name-only "$base" HEAD | sed -n 's#^tests/\(test_.*\)\.py$#\1#p')
systemd-run --user --scope -p MemoryMax=4G -p MemorySwapMax=0 \
    taskset -c 10,12 python -m unittest -v "${modules[@]}"
node tests/test_workspace_approval_summary.cjs
```

The first run passed 283 tests and skipped two in
test_tuldok_project_continuation. Both passed separately on CPU 16
in the [private 8 MiB volume](plan.md#r8-linux-verification) against
a second empty database. They cover storage exhaustion during saving,
restaging and outcome publication.

With a third disposable database run the following command.

```sh
systemd-run --user --scope -p MemoryMax=4G -p MemorySwapMax=0 \
    taskset -c 14,16 node tests/browser_project_workspace_generations.cjs
```

All 19 browser checks passed, including navigation between designs,
training inputs, Git branches and analyses, light and dark layouts
at 390 and 1440 pixels and checks for script errors and failed
requests. Private logs and screenshots are in the
decoder-cpu-recovery-2026-12-30 archive.
