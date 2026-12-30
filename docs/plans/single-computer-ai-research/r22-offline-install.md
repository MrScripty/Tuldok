# R22 · Can a new offline installation recover four studies?

## Protocol before installation

Use the private planned-stop backups for byte decoder, character flow
and plume transport and the new W58 study at d73b2468dd. At 93407b9f
integrate the pending recovery command at a5c1a5fa and the branch fix
at 7f24436f locally. Keep this separate from release acceptance.

Start in a new home and Linux network namespace. Hide all existing
profiles, original project paths, source stores and working checkouts.
Use a clean application checkout, Python 3.12, Git, PostgreSQL 16 tools,
local wheels and an offline package cache. Create a new private profile
and a separate study environment inside the isolation boundary. Limit
to two CPU cores, one math thread, 4 GiB memory and no GPU. Record
installation and recovery times separately. Do not use the timings to
claim an advantage.

Require each original receipt, project and selected revision to match.
Check branch selection, counts of runs, products and checkpoints, and
the existing validation or analysis targets. Inspect the plans before
connecting a new interpreter and again afterwards. No existing fit
should run. Export all products, check the archived bytes independently
and restart the private service. Check that plans still require zero
work. For W58, edit only the scorer on a new branch. Require exactly
one new analysis and the original prediction run. Rebuild the changed
analysis and verify the numerical files against the original export.

Record any failures, including changes needed to reproduce the setup.
Keep original stores unchanged. This is an automated local recipient
check on the same disk, with dependencies available, and no human
usability outcome.

## What happened on 29 December 2026

The first profile installed and passed all four doctor checks. Its
recovery command refused the decoder archive with a generic instruction
to check files and checkpoints. Direct inspection found the same
incompatibility at steps 27, 932 and 739. These newer saves record a
planned stop between scheduled saves. The reader at 93407b9f with the
recovery changes could not decode that measurement. An archive can
pass its byte checks while its checkpoint format remains unreadable.

Adding the [planned-stop reader](https://github.com/MrScripty/Tuldok/pull/524)
at ac84fc2c in a fresh installation resolved all three refusals.
The [diagnostic change](../../../tuldok_project/relocate.py) was tested
separately against the older reader. It reported the correct step and
run in each archive, suggested checking the writer's Tuldok version
and left no target checkout or project storage. It uses the validated
directory slot and omits arbitrary manifest content. A damaged save
and an incompatible measurement can both fail verification. Never
discard a save on the strength of this message.

### Four private recoveries

| Project | Checkout | Runs | Products | Export files | Interrupted saves | Recovery seconds |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Byte decoder | 0e016b53e9 | 4 | 3 | 12 | 1 | 1.690 |
| Character flow | 0fba14b4c5 | 4 | 3 | 18 | 2 | 1.343 |
| Plume transport | 3b7f455ba0 | 4 | 3 | 64 | 2 | 0.720 |
| JEPA density signals | d73b2468dd | 2 | 2 | 4 | 0 | 0.903 |

Times cover one CLI invocation through reading its JSON output. The
first and second application installations took 8.012 and 9.410 s
through private PostgreSQL initialization. They used separate
profiles. File caches were warm. There was no timing control.

Checked SHA-256 of every regular file by relative path in all 14 run
directories against the archived copies. Separately checked 98 exported
files against the corresponding output directories. Each command's
counts, backup digest, project, branch and revision matched the
original receipt. Git confirmed each active branch and revision. All
four plans were current before and after connecting the fresh CPU
interpreter and after restarting the private service.

On a new branch, reversing the order of JEPA summary rows rebuilt
only steps/signals. The forecast run remained 2f565401b4. Scoring
changed from 7cfaeaa08d to 330cd40f18. Fit rows and all error arrays
were byte identical. All twelve summary rows matched in reverse order.
The next plan scheduled zero steps.

These archives cover three planned CPU stops and one frozen model
analysis. This exercise did not rerun training, demonstrate stand-alone
recovery of the original full GPU trials or measure independent users.

### Reproduction notes

Use Linux, Python 3.12.3, PostgreSQL 16 and an offline wheel directory
for the application. For the first tree merge a5c1a5fa into 93407b9f
and cherry-pick 7f24436f. For the second merge ac84fc2c into that tree.
The Git tree IDs were 2409d4271e8a343202ff53861ae86313fc86190d and
ca4460d6389390e66d074afd6c04ce2e3e636134. These are local integrations
of changes under review. Use one new checkout and private installation
per tree. Point PATH at the matching PostgreSQL tools.

The isolated runs used Bubblewrap, a private network namespace, no
existing home and a new /work directory. Neither the application nor
the restored studies could access the original projects. Interpreter
setup used an offline uv cache. The first two attempts failed on
filelock 4.6.1. Copying the index to another root left the cache's
absolute wheel links pointing outside it. Mounting the cached archives
read-only under the original cache root and matching that root for
the private index worked with the same packages. The 20 pins matched
and uv pip check passed. This does not establish cache portability.
The study used PyTorch 2.14.0+cpu, NumPy 2.3.5 and SafeTensors 0.8.0.
Use a complete wheel directory for transfer between machines.

With an unused checkout path, a trusted archive and its independently
saved receipt, repeat for each project. Use the environment name from
the project and the targets above. The three reference projects use
benchmarks/validation. JEPA uses steps/signals.

```sh
python3 app/scripts/install_research.py --directory "$PROFILE" --wheels "$WHEELS"
export PATH="$PROFILE/bin:$PATH"
tu doctor
tu recover-project "$ARCHIVE" "$ROOT" --expect "$DIGEST" --json
tu plan "$ROOT/project" "$TARGET" --json
tu connect "$ROOT/project" "$ENVIRONMENT" "$CPU"
tu plan "$ROOT/project" "$TARGET" --json
tu products "$ROOT/project" --save-to "$EXPORT"
tu profile stop
tu profile start
tu plan "$ROOT/project" "$TARGET" --json
```

### Second installation with no package cache

As a follow-up, add the diagnostic at 7edb7322 to the second reader.
Use the code changes only. The tested tree was
e27aa3d078d7fef703dbdfc633f57c9f9d0ca59c. Change the installation
root to /transfer and the home directory to /transfer/home. Leave out
the original cache, prior workspace, source tree and network.

Prepared 20 compatible wheels on the sender. Nineteen came from local
archives. Downloaded filelock 4.6.1 on the sender. Compared unpacked
files against the working environment, excluding RECORD entries. The
SymPy manual installed outside site-packages and matched there. Both
the application and study installed from this wheel directory.
The application installation took 8.927 s. Pip reported no broken
requirements. A separate hash-locked dry run selected all 20 pins.

```sh
python3 -m venv study
study/bin/python -I -m pip install --disable-pip-version-check --no-index \
  --no-cache-dir --only-binary=:all: --find-links /transfer/wheels -r pinned.txt
study/bin/python -I -m pip check
python3 app/scripts/install_research.py --directory /transfer/profile --wheels /transfer/wheels
```

All four recoveries, checks on archived runs and exports, service
restart and scorer-only branch change passed again. The analysis run
was 66c8db8229 and the same forecast was reused. Recovery took 10.623,
1.425, 1.816 and 1.023 s in table order. The decoder's longer time on
this pass warrants repeat measurements before making a speed claim.
Keep the private wheel directory with its checksums and retain the
original application checkout and study archives. The new installation
still used the host OS, Git, Python and PostgreSQL tools.

### Regression checks

At 5c604c6c the CLI test failed on both an unknown format and an
invalid measurement. With the diagnostic, 91 checks passed on the
standalone branch and 107 with the integrated features. In each tree
two additional disk checks passed separately on a private 8 MiB tmpfs.
The first fixture lacked a working /dev/null. The second read-only
sandbox failed before the expected training interruption. Repeated
with the [R8 procedure](plan.md#r8-linux-verification) and a disposable
database. Never run these disk checks against a shared volume.

```sh
export PYTHONPATH="$PWD:$PWD/tests" CUDA_VISIBLE_DEVICES=''
python -m unittest -v test_tuldok_relocate_runs test_tuldok_checkpoints \
  test_tuldok_project_backup test_tuldok_project_continuation
# On the integrated checkout also run
python -m unittest -v test_tuldok_recover_project
```

The private offline-install-2026-12-29 archive holds both setups,
receipts, commands, logs and the wheel set. The larger study archives
remain in measured-stop-2026-12-29 and jepa-signals-2026-12-29.
