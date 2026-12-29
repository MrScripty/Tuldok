"""Selection, capture and producer identity for bounded views of named step outputs."""
from . import builds, integrity
from .errors import ProjectError

BYTES = 2 * 1024 * 1024


def formats(reference, product):
    """Only named step files are eligible. No product reads during listing or discovery."""
    if not reference.startswith('steps/') or not product:
        return {}
    return {name: suffix for name, spec in product['outputs'].items()
            if spec['role'] == 'file' and '.' in spec['path']
            and (suffix := spec['path'].rsplit('.', 1)[1].lower()) in ('csv', 'svg')}


def choices(reference, product):
    available = formats(reference, product)
    return dict(csv_outputs=[name for name, kind in available.items() if kind == 'csv'],
                figure_outputs=[name for name, kind in available.items() if kind == 'svg'])


def sources(project, args, kind):
    """Resolve the selected outputs under one project lock, without reading their files."""
    runs = {}
    selected = []
    for spec in (args, args.get('compare')):
        if not spec:
            continue
        key = spec['run']
        if key not in runs:
            runs[key] = builds.step_product(project, key)
        selected.append(source(runs[key], spec['output'], kind))
    return selected


def source(run, name, kind):
    if formats(run['reference'], run).get(name) != kind:
        raise ProjectError(f'Choose a named {kind.upper()} file from a completed step run.', 'not-found')
    return run, name, run['outputs'][name]['path']


def read(selected, decode, *, captured=None, limit=None):
    """Verify and decode each chosen file once, preserving the caller's selection order."""
    limit = BYTES if limit is None else limit
    products = {}
    for run, _, _ in selected:
        key = run['id']
        if key in products:
            continue
        names_by_path = {path: name for other, name, path in selected if other['id'] == key}
        if captured is not None:
            # Replay verified both bytes and file hashes in the same walk.
            files, digests = {}, {}
            for path, name in names_by_path.items():
                output = captured.output(key, name)
                if output.data is None:
                    raise ProjectError('The selected output was not captured. Review the current products again.', 'stale')
                files[path], digests[path] = output.data, output.sha256
        else:
            digests = dict.fromkeys(names_by_path)
            try:
                files = integrity.verified_files(run['directory'], run['content_sha256'], names_by_path,
                                                  limit=limit, digests=digests)
            except ValueError:
                bound = f'{limit // 2**20} MiB' if limit % 2**20 == 0 else f'{limit} bytes'
                raise ProjectError(f'Choose an output no larger than {bound}.', 'unsupported') from None
            except OSError:
                raise ProjectError(f'Cannot verify the product of run {key}. Check the files or review a rebuild.',
                                   'stale') from None
        products[key] = {path: (decode(raw), digests[path]) for path, raw in files.items()}
    for run, name, path in selected:
        value, file_sha256 = products[run['id']][path]
        meta = dict(run=run['id'], output=name, reference=run['reference'],
                    current=run['current'], scratch=run['scratch'], adopted=run['adopted'],
                    commit=run['commit'], content_sha256=run['content_sha256'], file_sha256=file_sha256)
        yield meta, value
