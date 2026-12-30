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
