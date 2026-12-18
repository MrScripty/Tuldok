# Vary a benchmark panel

[Protocol 88cda7f0](../plan.md#reduce-repeated-benchmark-declarations-in-lab) · [Independent exercise 067d80a2](../plan.md#independent-validation-panel-exercise) · [Contract](../../../contracts/script-v1.md#change-a-saved-benchmark)

**Five withheld benchmarks matched.** Fifteen changes to two existing
definitions recreated 500 lines of JSON. Both fresh participants found
the command and committed the right validation benchmark without help.
The saved files remain ordinary complete definitions in Git. We have
no evidence yet that this saves time over a whole study.

## Reconstruct the original studies

The [previous Lab authors](finished-repeat.md) supplied 352 and 354
lines of definitions respectively. Each had one original validation
arm. At 30a27402 both projects refused a benchmark parent in tu vary
because the command accepted only a saved step.

Use [prepare.sh](../prepare.sh) with a new directory per row, the
retained author repository, the listed Git revision and the tuldok
route. In each disposable copy move the equal-*.json files under
projects/surrogate-lab/benchmarks except the one ending in
validation-original.json outside the worktree, commit the omissions
and source its env.sh. Run the [checker](../check-benchmark-variants.py)
from the worktree with the cohort as its only argument. It supplies
explicit edits, previews, saves and then reads the withheld originals
from Git. It checks the parent bytes and zero runs after each save.

| Cohort | Revision | Reconstructed arms | Changes per arm | Original lines |
| --- | --- | --- | --- | --- |
| l1c21 | 30c05a4cd | Validation half, final original, final half | 2, 3, 4 | 264 |
| l3c21 | 305fa17d7 | Validation matched, final | 3, 3 | 236 |

Both development and committed c9b58b73 copies matched, comparing
JSON with number spellings and array positions intact. Differences in
indentation, key order and escaping are immaterial. Only the withheld
files appeared in Git status. No final evaluations ran. The initial
checker expected an object from the CLI runs listing. It received an
array and stopped before writing. Correcting the reader fixed the check.

## Independent use

Each participant used GPT-6.2 Sol Low, a new private profile and an
offline Git snapshot of the assigned implementation. The source archive
excluded all new equal-duration benchmark definitions except the first
validation arm. Prior research remained available. Both had the public
guides at c9b58b73 and no access by instruction to internal plans,
answers or other attempts. The brief requested the validation panel,
review before saving and one committed definition. It named no command.

| Task | Original Lab revision | Starting snapshot | Delivery | Changed fields |
| --- | --- | --- | --- | --- |
| Half step only | 1b67c3b41 | 1e1c642 | 9ecb208 | Title and treatment |
| Both treatments | 67647c1f1 | a77a8e8 | 3fcab99 | Title, panel and count |

Both used the agent quickstart, script contract and command help.
Both inspected the preview and saved from it. The first distinguished
the treatment from the validation panel and retained four cases.
The second selected the paired panel and declared eight cases.
Both explained the matched duration, two fits and discrete reference.
Independent comparison matched every field including the title in
each withheld file. Each clean checkout gained exactly one file.
The run and product listings were empty. Neither participant reported
a failed command. After the exercise the guide was clarified to
distinguish the argument selecting the conditions from the case count.

## Ownership, refusals and limits

The step editor owns exact argument selection for both steps and
benchmarks. The benchmark copier carries the scientific definition
through the [exact JSON reader](exact-settings.md) and removes prior
evidence, cards, labels and earlier-work metadata. The store owns
validation, name reservation and saving. CLI and Python share the
proposal and creation path with inspect and edit tools. Review binds
the parent, environment and proposed edits. A build has its own review.
The descriptive text travels with the protocol and still needs review.

The fixture initially wrote the old benchmark name into its output.
The build correctly refused it. The successful fixture now derives
the name from the panel, as both Lab evaluators do. The negative test
first named a missing benchmark and was refined to name an existing
wrong benchmark. It still fails before accepting the output. The
positive test built both subjects and planned zero jobs on repeat.

Retain the normal build and publication checks. A user with inspect
permission can preview. Staging needs edit permission. The command
refuses attempts to run a benchmark like a trial, ambiguous arguments,
placeholder edits, changed previews, stale parents and target collisions.
The same controls are required when editing through agent tools.
There is no schema migration. Older clients can use the saved JSON.
Resolve pending edits before downgrading and recreate previews on the
version used to save them.

## Regression results

The first four focused tests failed on the unimplemented title option.
The completed runs passed 37 ordinary trial and v1 checks, 66 service
and HTTP checks and 19 variant, retained evidence and table checks.
The agent and source review suite passed 48 checks and skipped four
that require the optional MCP package, absent from this test environment.
Do not infer MCP process coverage from the HTTP checks. The committed
candidate passed 17 focused checks. The earlier 25 objectives and all
5,808 comparisons matched with zero differences at existing tolerances.
This includes 594 shear, 234 transfer, 3,186 wave, 12 text and 1,782
equal-duration comparisons.
