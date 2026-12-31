# R40 · Locate a changed launch setting before continuation

## Reproduction

At 48b9a5f0 a trusted decoder handoff produced a valid build review.
Building from that file failed with a generic message naming five
possible causes before a new attempt started. The interpreter,
settings, recipe, inputs and dependency record matched. The original
local training process had a private HOME and inherited no LC_ALL,
LOGNAME or USER. The receiving process inherited all four with a
different HOME. Changing only that environment allowed launch.

## Scope before the fix

Identify changed inherited settings by name in review notes and
the final refusal. Distinguish an added setting, a removed one and
a changed value. Keep values private. Limit names to the existing
list of inherited variables. Exclude variables set by the recipe
from the prediction. Recheck the real runtime at launch without
changing the approval digest or weakening any requirement. A local
review may occur in a different process from the worker.

Exercise all three differences with the interrupted command fixture,
a recipe override, a changed setting after review and the restored
decoder. Require the check to leave run counts unchanged and the
remaining refusal cases intact. Use isolated PostgreSQL and CPU.

## Results on December 30

The first regression test failed because the review omitted the
changed inherited settings. At db34907e the plan and build refusal
both reported changed HOME and added USER, LOGNAME and LC_ALL for
the recovered decoder. No values were printed in the diagnostic.
The approval file was identical to the earlier review. All five
recorded runs stayed unchanged. This check used the original
--continue-at selector with step 24 and the original commit. The
same warning and approval file were verified with the new one-request
selector in an isolated combined checkout.

Five targeted tests passed on the branch. The new tests exercise
added, removed and changed settings, the refusal after review and
a successful recipe override. A temporary tree including the
other 14 branches passed 18 tests, including the first-trial guide
and actual interrupted-command restarts. Tests used Python 3.12.3,
a disposable PostgreSQL 16 database and hidden CUDA. The private
latest-checkpoint-2026-12-30 archive contains the reproduction under
runtime and the revision list. Keep recorded environments private.

```sh
export PYTHONPATH="$PWD:$PWD/tests" CUDA_VISIBLE_DEVICES=''
python -m unittest test_tuldok_project_continuation.Continuation.test_review_identifies_inherited_changes_without_exposing_values \
  test_tuldok_project_continuation.Continuation.test_recipe_override_is_independent_of_inherited_value \
  test_tuldok_project_continuation.Continuation.test_runtime_change_is_refused_before_launch \
  test_tuldok_project_continuation.Continuation.test_parent_commit_can_repeat_without_replacing_a_compatible_product \
  test_tuldok_project_continuation.Continuation.test_parent_commit_saved_review_from_dirty_checkout
```
