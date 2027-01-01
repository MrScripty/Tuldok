"""Private launcher entry point. Invoked by bin/tu with the profile's isolated Python."""
import argparse
import os
from pathlib import Path
import subprocess
import sys


ROOT = Path(__file__).resolve().parents[1]


def control(directory, args):
    parser = argparse.ArgumentParser(prog='tu profile', description='Manage just this private research profile.')
    parser.add_argument('action', choices=('start', 'stop', 'status', 'desktop'),
                        help='start, stop or inspect the local database, or open the desktop picker')
    parser.add_argument('--research-map', type=Path, metavar='FILE',
                        help='desktop only, show a shortcut to a trusted local HTML research map')
    parser.add_argument('--research-library', type=Path, metavar='JSON',
                        help='show a trusted saved collection on Map in the signed-in desktop')
    parser.add_argument('--refresh-from', type=Path, metavar='ROOT',
                        help='refresh the selected research library from local branches under this trusted root')
    options = parser.parse_args(args)
    if options.refresh_from is not None and (options.action != 'desktop' or options.research_library is None):
        parser.error('--refresh-from requires desktop and --research-library')
    if options.action != 'desktop':
        if options.research_map is not None or options.research_library is not None:
            parser.error('Saved maps require desktop')
        return service(directory, options.action)
    try:
        import tkinter
    except ImportError:
        print('Install the Tk package for this Python, then run tu profile desktop.', file=sys.stderr)
        return 1
    from tuldok_project import desktop
    try:
        discovery = {} if options.refresh_from is None else dict(refresh_from=options.refresh_from)
        desktop.main(research_map=options.research_map, research_library=options.research_library, **discovery)
    except tkinter.TclError:
        print('Cannot open Tk. Check your graphical session and display settings.', file=sys.stderr)
        return 1
    return 0


def service(directory, action):
    return subprocess.run([sys.executable, '-I', '-B', str(ROOT / 'scripts/local_postgres.py'),
                           action, '--directory', str(directory / 'pg')], cwd=directory).returncode


def main(args):
    runtime = Path(sys.prefix)
    if (not sys.flags.isolated or runtime == Path(sys.base_prefix) or runtime.name != 'runtime'
            or not (runtime.parent / 'bin/tu').is_file()):
        print('Run the installed bin/tu launcher.', file=sys.stderr)
        return 2
    directory = runtime.parent
    # Never add the caller's working directory to the launcher's import path.
    sys.path[:0] = [str(ROOT), str(ROOT / 'scripts')]
    from local_postgres import configuration
    from tuldok_project import local

    os.environ.pop(local.HOME_VARIABLE, None)
    os.environ[local.SETTINGS_VARIABLE] = str(directory / 'settings.json')
    os.environ['TULDOK_DATABASE_URL'] = configuration(directory / 'pg')
    if args == ['profile', 'initialize']:
        if os.path.lexists(local.settings_path()) or os.path.lexists(directory / 'pg'):
            print('Profile already exists. Check tu profile status.', file=sys.stderr)
            return 1
        local.set_project_home(str(directory / 'products'))
        return service(directory, 'init')
    if args[:1] == ['profile'] and args[1:2] != ['desktop']:
        return control(directory, args[1:])
    if not Path(local.settings_path()).is_file():
        print('Missing profile settings.json. Restore the profile before continuing.', file=sys.stderr)
        return 1
    if args[:1] == ['profile']:
        return control(directory, args[1:])
    if args in (['-h'], ['--help']):
        print('Private installation. Use tu profile --help for storage and desktop controls.')
    from tuldok_project.__main__ import main as project
    return project(args)


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
