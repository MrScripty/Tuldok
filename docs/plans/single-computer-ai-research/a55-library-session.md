# A55 · Restore the research library on a signed-in reload

On a desktop configured with a research map the owner could open the
library, then reload and see only the current project. The button read
“Research library” without a study count. Increasing the browser test
wait to 30 seconds still reproduced the failure. The session request
completed before the deferred library script registered its listener.
The browser never requested the desktop collection on that reload.

Read the current identity at startup as well as listening for later
session changes. Only an owner with a configured map requests the
collection. A reply arriving after sign-out must still be discarded.

The deterministic test starts the library with a session already in
place. It saw zero requests before the change and exactly one after.
It also checks signed-out and agent sessions, an unconfigured owner
and sign-out during the request. The generations browser test runs
this check before opening its fixture.

On 30 December the installed desktop snapshot with A54 and A55 passed
both ordinary reloads and reloads delaying the library script by 550 ms.
From Small research experiments, Map showed 140 entries, 85 matching
JEPA. At widths 1440 and 390 the exchange analysis opened both teacher
studies and linked back. All 39 analysis entries without models were
checked. Sign-out removed the library. This was an automated check on
the local collection using a disposable session and project copy.

Run from the repository root with a disposable PostgreSQL database
selected by TULDOK_DATABASE_URL and a headless browser available.

```sh
node tests/test_research_library_startup.cjs
node tests/browser_project_workspace_generations.cjs
PYTHONPATH="$PWD:$PWD/tests" TULDOK_TEST_DESKTOP=1 xvfb-run -a python -m unittest \
  test_tuldok_project_desktop test_tuldok_refresh_map test_research_map
```
