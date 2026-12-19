# Offline cold-handoff regression tests

`tests/test_cold_handoff_fixture.py` must work in the depth-one source checkout
used by ordinary CI. It never downloads history or changes the public packet,
its report pin, participant handoffs, frozen trials or their outcomes.

The tests create a separate temporary Git repository with a local base, an
evidence commit and a report commit. The nine source files come from the source
checkout's committed packet, not dirty working files. The public CLI generates a
new report against that temporary evidence commit. A regression assertion checks
that **every report value except the new revision is identical** to the public
report, including all seven evidence blob identities, statistics and limitations.
This is reconstructed mechanical evidence, not the original participant history.

The reconstructed history provides real positive API/CLI rechecks, a fresh clone
with dirty working data, tampered-report refusal, and a two-commit Git bundle.
The bundle is refused before its local base prerequisite is supplied. A separate
real depth-one clone must refuse its missing evidence revision with
`unknown-commit`; no report is altered to make it pass.

The original public report is also checked separately. When its exact pinned
revision exists locally, its complete recheck must pass. When it is absent in an explicitly shallow source checkout, the
test requires an explicit `unknown-commit` refusal instead. A full checkout missing the public pin fails rather than accepting that refusal.
The shallow refusal is **not verification of the original pinned history**. Obtain an authorized checkout
containing that history to verify it; the test never fetches or substitutes it.
These checks establish neither scientific validity nor agent productivity.

With already-installed dependencies, run:

```sh
python -B -m unittest discover -s tests -p test_cold_handoff_fixture.py -v
python -B -m unittest discover -s tests -p test_tuldok_project_saved_comparison.py -v
python -B -m unittest discover -s tests -p test_tuldok_project_saved_evidence_cli.py -v
```

To exercise the actual depth-one *source* condition offline, commit the test
change, clone the source locally with `git clone --depth=1 file:///ABSOLUTE/SOURCE
/DESTINATION`, confirm `git rev-parse --is-shallow-repository` prints `true`, and
run those same commands from the destination. Use an adequately sized local
`TMPDIR`. A passing source-shallow run includes reconstructed positive tests and
asserted original-pin refusal; it does not turn unavailable history into success.
