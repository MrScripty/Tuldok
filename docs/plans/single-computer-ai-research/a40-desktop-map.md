# A40 · Open the saved family tree from the desktop

## Protocol before implementation

In the retained launcher, opening Small research experiments shows one
project. The complete research map has to be found and selected separately
after reopening the workspace. Check a shortcut to a trusted local HTML
collection configured by the person launching the desktop. Keep it outside
the project, server and login flow. The desktop must work as before when
no collection is configured.

Use Xvfb and a fresh copy of the retained project with a disposable home
and PostgreSQL cluster. Compare f1864f41 with the change. Count the picker
actions and file choices to reach the saved collection twice, before and
after restarting the picker. Follow both adapter children of a vision
model, a four-way checkpoint fork and a verified import in Chromium.
Check launch with no project, with a project and after closing the project.
Verify no change to project files, sign-in state or active selection.
Exercise special characters, missing files, incorrect types and browser
refusal. Keep all GPU devices hidden. This is a software journey check.
Human discovery and navigation time remain open.

## Results · 29 December 2026

At f1864f41 the picker had eight actions. None opened the saved map.
The CLI rejected the new option and the picker rejected a map argument.
At ad43255d the optional shortcut opened the configured page in one
activation with zero file choices. This held before opening a project,
during the session and after closing it, twice. The active workspace,
project selection, empty login code and clean project checkout remained
unchanged. Omitting the option left the original controls intact.

Use Python 3.12 with Tk, Xvfb, PostgreSQL 16, an isolated home, settings
and database, and the offline application wheels plus NumPy 2.3.5.

```sh
export PYTHONPATH=.:tests TULDOK_TEST_DESKTOP=1 CUDA_VISIBLE_DEVICES=""
export TULDOK_TEST_WHEELS="$WHEELS"
xvfb-run -a python -m unittest test_tuldok_project_desktop
xvfb-run -a python -m unittest test_tuldok_research_profile
tu profile desktop --research-map "$HOME/Documents/Tuldok Research/Research map.html"
```

All 29 desktop tests and 8 profile tests passed, including a fresh offline
installation and study replay. The desktop tests include a local path
with spaces, Unicode, percent, question and hash characters. Missing
files, a final symlink and a JSON selection produced errors. Browser
refusal showed the path for manual opening.

A fresh offline profile in a copy of the retained installation opened
Small research experiments at 3ac9d286. Under Xvfb, one pointer click in
each of two independent launcher sessions and one profile session gave
the same escaped local file URL to the browser. Headless Chromium opened
that URL with GPU acceleration disabled. The page had 94 study entries.
Both adapter links returned to the seed 17 vision model, the JEPA fork
had four branches and all 12 recorded transfers navigated to the supplier
and back. The retained launcher and two application files matched the
tested copies after installation. Logs, drivers, screenshots, map and
previous files are in the private desktop-map-2026-12-29 archive.

The desktop shortcut opens a trusted, separately maintained HTML page.
It does not import saved entries into a signed-in project or automatically
refresh its snapshot. The pointer check captured the browser handoff and
then tested the page separately. Default browser behavior on the user's
desktop and human task performance remain unmeasured.
