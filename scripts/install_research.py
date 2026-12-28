"""Install a new private Tuldok CLI profile and start its local PostgreSQL service."""
import argparse
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import sys
import venv


ROOT = Path(__file__).resolve().parents[1]


def preflight(directory, wheels):
    sys.path.insert(0, str(ROOT / 'scripts'))
    import local_postgres

    if sys.version_info < (3, 10):
        raise RuntimeError('Use Python 3.10 or later with venv and pip.')
    if os.geteuid() == 0:
        raise RuntimeError('Use your own account. PostgreSQL cannot initialize as root.')
    if not shutil.which('git'):
        raise RuntimeError('Install Git and put it on PATH.')
    local_postgres.checked_pg_ctl()
    for name in ('initdb', 'psql'):
        local_postgres.postgres_program(name)
    if os.path.lexists(directory):
        raise RuntimeError('Choose a new profile directory. Existing paths are never replaced.')
    if directory.is_relative_to(ROOT) or any(os.path.lexists(parent / '.git') for parent in directory.parents):
        raise RuntimeError('Keep the private profile outside Git checkouts.')
    if len(os.fsencode(directory / 'pg/socket')) > 90 or any(c in str(directory) for c in '\n\r,:'):
        raise RuntimeError('Choose a shorter profile path without commas, colons or line breaks.')
    if wheels is not None and not wheels.is_dir():
        raise RuntimeError('Choose an existing directory of local wheels.')


def private_cache(python, directory):
    cache = directory / 'bytecode'
    option = ['-X', f'pycache_prefix={cache}']
    try:
        subprocess.run([str(python), '-I', *option, str(ROOT / 'scripts/prepare_research_cache.py')],
                       cwd=directory, check=True)
    except (OSError, subprocess.CalledProcessError):
        print('Could not prepare private bytecode. Continuing with ordinary imports.', file=sys.stderr)
        if cache.is_dir():
            shutil.rmtree(cache)
        return []
    return option


def install(directory, wheels):
    preflight(directory, wheels)
    directory.mkdir(mode=0o700, parents=True)
    runtime = directory / 'runtime'
    python = runtime / 'bin/python'
    launcher = directory / 'bin/tu'
    try:
        venv.EnvBuilder(with_pip=True, symlinks=True).create(runtime)
        pip = [str(python), '-I', '-m', 'pip', '--disable-pip-version-check', '--no-input']
        source = [] if wheels is None else ['--no-index', '--find-links', str(wheels)]
        env = {k: v for k, v in os.environ.items() if not k.startswith('PIP_')}
        env['PIP_CONFIG_FILE'] = os.devnull
        subprocess.run([*pip, 'install', '--only-binary=:all:', *source, '-r', str(ROOT / 'requirements.txt')],
                       cwd=directory, env=env, check=True)
        subprocess.run([*pip, 'check'], cwd=directory, env=env, check=True)
    except (OSError, subprocess.CalledProcessError) as exc:
        # Only this installer-created runtime exists. Storage has not started.
        if runtime.is_dir():
            shutil.rmtree(runtime)
        directory.rmdir()
        raise RuntimeError('Check Python venv support and compatible wheels for requirements.txt, then retry. '
                           'No database was created.') from exc

    cache_options = private_cache(python, directory)
    launcher.parent.mkdir()
    with launcher.open('x') as script:
        command = shlex.join([str(python), '-I', '-B', *cache_options, str(ROOT / 'scripts/research_profile.py')])
        script.write('#!/bin/sh\nexec ' + command + ' "$@"\n')
    launcher.chmod(0o700)
    subprocess.run([str(launcher), 'profile', 'initialize'], cwd=directory, check=True)
    print('Private profile installed. Keep this Tuldok checkout in place.')
    print('Run the following in your shell to use it from any directory.')
    print('export PATH=' + shlex.quote(str(launcher.parent)) + ':"$PATH"')
    print('tu doctor')
    print('Run tu profile --help for desktop and storage controls.')


def main():
    sys.dont_write_bytecode = True
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--directory', type=Path, required=True, help='new permanent directory outside Git')
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument('--wheels', type=Path, help='offline directory containing all required wheels')
    source.add_argument('--online', action='store_true', help='allow pip to download application wheels')
    args = parser.parse_args()
    os.umask(0o077)
    try:
        directory = args.directory.expanduser().absolute()
        if directory.is_symlink():
            raise RuntimeError('Choose a new directory, not a symbolic link.')
        install(directory.resolve(), args.wheels.expanduser().resolve() if args.wheels else None)
    except subprocess.CalledProcessError:
        print('Profile initialization failed. Check bin/tu profile status in the new directory. '
              'If running, use bin/tu profile stop before inspecting the service log.', file=sys.stderr)
        return 1
    except (RuntimeError, OSError, ValueError) as exc:
        print(f'Cannot install Tuldok. {exc}', file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
