"""Measure time to a usable local project on a private, up-to-date library copy."""
import json
from pathlib import Path
import subprocess
import sys
import time
import tkinter

from tuldok_project import desktop


def measure(project, library, mode, command):
    initial = library.read_bytes()
    count = len(json.loads(initial)['studies'])
    if not count or mode not in ('blocking', 'background'):
        raise ValueError('Choose a nonempty library and blocking or background mode.')

    def scan():
        report = json.loads(subprocess.check_output(command))
        if report['studies'] != count:
            raise ValueError('Refresh the test collection before measuring.')
        return report

    start = time.monotonic()
    if mode == 'blocking':
        scan()
        finished = time.monotonic()
    window = tkinter.Tk()
    picker = desktop.Picker(window, research_library=library)
    try:
        picker.start(project)
        if mode == 'background':
            picker.discover(scan)
        window.update()
        if (picker.workspace.library_count != count or not window.winfo_ismapped()
                or not all(picker.buttons[x].instate(['!disabled']) for x in ('browser', 'login'))):
            raise ValueError('Project unavailable.')
        ready = time.monotonic()
        if mode == 'background':
            while picker.discovering:
                window.update()
                time.sleep(.02)
            finished = time.monotonic()
            if 'Scan complete' not in picker.discovery.get():
                raise ValueError(picker.discovery.get())
        if library.read_bytes() != initial:
            raise ValueError('The measured library changed.')
        return dict(mode=mode, ready=ready-start, finished=finished-start, studies=count)
    finally:
        if picker.workspace:
            picker.workspace.close()
        window.destroy()


if __name__ == '__main__':
    if len(sys.argv) < 5:
        raise SystemExit('Supply a disposable project, private Map JSON, mode and refresh command with arguments.')
    print(json.dumps(measure(sys.argv[1], Path(sys.argv[2]), sys.argv[3], sys.argv[4:])))
