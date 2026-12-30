"""Read-only profile and interpreter diagnostics. Never opens or binds a project."""
from importlib import metadata
import os
import re
from pathlib import Path
import shutil
import stat

from . import check, local


def _result(name, ok, detail, action=None):
    item = {'check': name, 'ok': ok, 'detail': detail}
    if action:
        item['action'] = action
    return item


def _database():
    try:
        import psycopg
        from metadata import StorageError, connection_info
    except ImportError:
        return _result('database', False, 'PostgreSQL client unavailable.', 'Install the application requirements.')
    try:
        dsn = connection_info()
    except StorageError:
        return _result('database', False, 'Missing or invalid local PostgreSQL configuration.',
                       'Use the installed bin/tu or load the local database environment.')
    try:
        with psycopg.connect(dsn, connect_timeout=4, autocommit=True) as connection:
            version, writable = connection.execute(
                "SELECT current_setting('server_version_num')::integer / 10000, "
                "current_setting('transaction_read_only') = 'off' AND "
                "has_database_privilege(current_database(), 'CREATE')").fetchone()
    except psycopg.Error:
        # Diagnostics must not print the DSN or libpq's connection errors.
        return _result('database', False, 'Cannot query the local PostgreSQL service.',
                       'Check tu profile status and use tu profile start if stopped, or check your manual connection.')
    if not 16 <= version <= 18:
        return _result('database', False, f'PostgreSQL {version}.', 'Use PostgreSQL 16–18.')
    if not writable:
        return _result('database', False, 'The connection cannot create project schemas.',
                       'Check the local database owner and read-only settings.')
    return _result('database', True, f'PostgreSQL {version} accepts local queries.')


def _storage(project):
    try:
        home = Path(local.projects_home()).resolve()
        if project is not None and project.ok:
            folder = Path(project.folder).resolve()
            code = (folder / project.project.get('code_root', '.')).resolve()
            if home.is_relative_to(folder) or home.is_relative_to(code):
                return _result('storage', False, 'Product storage overlaps the project or code directory.',
                               'Choose a private product home outside the checkout.')
        parent = home
        while not parent.exists() and parent.parent != parent:
            parent = parent.parent
        if parent.is_dir() and os.access(parent, os.W_OK | os.X_OK):
            free = shutil.disk_usage(parent).free
            if free:
                return _result('storage', True, f'{free:,} bytes available on the product filesystem.')
    except (local.SettingsError, OSError, ValueError, RuntimeError):
        pass
    return _result('storage', False, 'Cannot find writable space for products.',
                   'Check the settings, permissions and free space with tu home.')


def _location(home, project_id, run_id, directory, run):
    """Stay below the selected home, even when the original copy is still mounted."""
    path = Path(directory)
    if '..' in path.parts or not path.is_relative_to(home / project_id):
        return 'outside'
    if not re.fullmatch('[0-9a-f]{32}', run_id):
        return 'mismatched'
    expected = home / project_id / 'runs' / run_id
    if path != (expected if run else expected / 'output'):
        return 'mismatched'
    current = home
    for part in path.relative_to(home).parts:
        current = current / part
        try:
            mode = current.lstat().st_mode
        except OSError:
            return 'missing'
        if stat.S_ISLNK(mode):
            return 'linked'
        if not stat.S_ISDIR(mode):
            return 'missing'
    return 'present'


def _run_paths(project_id):
    """Check the locations recorded in a restored schema without opening a store."""
    import psycopg
    from metadata import StorageError, connection_info

    counts = dict(present=0, outside=0, missing=0, linked=0, mismatched=0)
    runs = products = 0
    schema = psycopg.sql.Identifier('project_' + project_id)
    query = psycopg.sql.SQL('SELECT true, id, directory FROM {0}.runs '
                            'UNION ALL SELECT false, run_id, directory FROM {0}.products').format(schema)
    try:
        home = Path(local.projects_home())
        with psycopg.connect(connection_info(), connect_timeout=4) as connection:
            connection.read_only = True
            connection.execute("SET LOCAL statement_timeout = '5s'")
            with connection.cursor(name='recorded_locations') as cursor:
                cursor.execute(query)
                for run, run_id, directory in cursor:
                    if run:
                        runs += 1
                    else:
                        products += 1
                    counts[_location(home, project_id, run_id, directory, run)] += 1
    except (psycopg.Error, StorageError, local.SettingsError, ValueError):
        return _result('run_paths', False, 'Cannot read recorded locations.',
                       'Check the database, restored project schema and tu home.')
    if not runs:
        return _result('run_paths', False, 'No recorded runs to check.',
                       'Check the project ID and restore the run database before testing a copy.')
    summary = f'Checked {runs} run and {products} product locations. '
    if counts['present'] != runs + products:
        return _result('run_paths', False, summary +
                       f"{counts['outside']} outside this project home, {counts['missing']} missing or inaccessible, "
                       f"{counts['linked']} linked, {counts['mismatched']} mismatched.",
                       'Compare tu home with the directories in tu runs PROJECT --json and tu products PROJECT --json. '
                       'Keep the original storage. --rebind changes only the checkout binding.')
    return _result('run_paths', True, summary + 'Directories present under this project home. Contents unchecked.')


def _runtime(project, name, interpreter):
    definitions = {key: value.document for key, value in project.definitions.items()
                   if key.startswith('environments/')}
    if interpreter is None:
        if not definitions:
            return _result('runtime', None, 'No declared environments.')
        return _result('runtime', None, 'Interpreter unchecked. Declared environments: ' + ', '.join(sorted(definitions)),
                       'Use tu doctor PROJECT --environment NAME --interpreter /absolute/path/to/python.')
    if name is None and len(definitions) == 1:
        name = next(iter(definitions))
    reference = 'environments/' + (name or '').removeprefix('environments/')
    if reference not in definitions:
        choices = ', '.join(sorted(definitions))
        return _result('runtime', False, 'No unique matching environment.',
                       'Choose --environment from ' + choices + '.' if choices else 'Declare an environment first.')
    if not os.path.isabs(interpreter) or not os.path.isfile(interpreter) or not os.access(interpreter, os.X_OK):
        return _result('runtime', False, 'Cannot run this interpreter.', 'Supply an absolute trusted Python executable.')
    try:
        from . import environments
    except ImportError:
        return _result('runtime', False, 'Package checker unavailable.', 'Install the application requirements.')

    definition = definitions[reference]
    # Never request CUDA from probe(), even for a CUDA declaration. Checking
    # device availability belongs to the explicit connection under the GPU lock.
    request = dict(definition, device='cpu')
    found, _ = environments.probe(interpreter, request)
    if found is None:
        return _result('runtime', False, 'Interpreter metadata check failed.',
                       'Check that the selected Python starts in isolation and has package metadata.')
    ok, problems = environments.compare(request, found)
    device = definition['device']
    if not ok:
        return _result('runtime', False, reference + ' · ' + ' '.join(problems),
                       'Use an isolated interpreter with the declared versions, then repeat this check.')
    count = len(found['packages'])
    return _result('runtime', True, f'{reference} · Python {found["python"]} matches. '
                   f'Matching package pins: {count}. Device {device} unchecked.',
                   f'After review use tu connect PROJECT {reference} /absolute/path/to/python to check and bind it.')


def _publication(project, benchmark):
    name = benchmark.removeprefix('benchmarks/')
    definition = project.definitions.get('benchmarks/' + name)
    if definition is None:
        return _result('publication', False, 'Unknown benchmark.', 'Choose a name from the benchmarks directory.')
    try:
        from . import assessment
    except ImportError:
        return _result('publication', False, 'Assessment unavailable.', 'Install the application requirements.')
    revision, count, problem = assessment.check_publication(project.folder, name, definition.document)
    if problem or not count:
        return _result('publication', False, problem or 'No published rows.',
                       'Check the committed CSV and benchmark. Obtain the original Git history for missing citations.')
    return _result('publication', True, f'{count} published rows at {revision} are compatible with {name}. '
                   'Local measurements have not been compared.')


def diagnose(directory=None, *, environment=None, interpreter=None, benchmark=None, check_run_paths=False):
    """Return independent checks, including package mismatches when storage is offline."""
    rows = []
    missing = []
    for name in ('jsonschema', 'Pillow', 'psycopg'):
        try:
            metadata.version(name)
        except metadata.PackageNotFoundError:
            missing.append(name)
    if missing:
        rows.append(_result('application', False, 'Missing ' + ', '.join(missing) + '.',
                            'Install the application requirements in the Tuldok environment.'))
    else:
        rows.append(_result('application', True, 'Application package metadata found.'))
    if shutil.which('git'):
        rows.append(_result('git', True, 'Git found on PATH.'))
    else:
        rows.append(_result('git', False, 'Git unavailable.', 'Install Git and put it on PATH.'))
    database = _database()
    rows.append(database)
    project = None
    if directory is not None:
        if 'jsonschema' not in missing:
            project = check.check_folder(directory)
        if project is None or not project.ok:
            rows.append(_result('project', False, 'Cannot validate this project.',
                                'Check the application requirements and run tu check PROJECT for details.'))
        else:
            rows.append(_result('project', True, f'{len(project.definitions)} definitions, '
                                f'{project.count("warning")} warnings.'))
            rows.append(_runtime(project, environment, interpreter))
            if benchmark is not None:
                rows.append(_publication(project, benchmark))
    rows.append(_storage(project))
    if check_run_paths:
        if database['ok'] and project is not None and project.ok:
            rows.append(_run_paths(project.project['id']))
        else:
            rows.append(_result('run_paths', False, 'A valid project and local database are required.',
                                'Resolve the project or database check and repeat.'))
    return {'ok': all(row['ok'] is not False for row in rows), 'checks': rows}
