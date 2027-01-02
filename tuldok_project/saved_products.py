"""Private, independent copies of selected run outputs. No run-store access here."""
from bisect import bisect_left
from collections import deque
from contextlib import contextmanager
from functools import partial
import errno
import hashlib
import json
import os
from pathlib import Path
import re
import stat

from . import documents, folder, integrity, local

FORMAT = 'tuldok_saved_products_v1'
WITH_INPUTS = 'tuldok_saved_products_v2'
FORMATS = (FORMAT, WITH_INPUTS)
MANIFEST = 'products.json'
_KEY = re.compile('[a-z][a-z0-9_]{0,31}')
LIMIT = 16 * 1024 * 1024
FIELDS = ('reference', 'subject', 'run_id', 'content_sha256', 'commit', 'scratch', 'adopted')


def _hex(value, length):
    return isinstance(value, str) and len(value) == length and re.fullmatch('[a-f0-9]+', value) is not None


def _revision(item):
    if item['adopted']:
        return not item['scratch'] and item['commit'] == ''
    commit = item['commit']
    return (item['scratch'] and commit == '') or _hex(commit, 40) or _hex(commit, 64)


def _check_inputs(products, inputs):
    from graphlib import CycleError, TopologicalSorter

    references = {p['run_id']: p['reference'] for p in products}
    if not isinstance(inputs, dict) or inputs.keys() != references.keys():
        raise ValueError('Expected one input record per saved run.')
    graph = TopologicalSorter()
    for row in products:
        run = row['run_id']
        edges = inputs[run]
        if row['adopted'] or row['scratch']:
            if edges is not None:
                raise ValueError('Working and adopted runs must mark input history unavailable.')
            continue
        if not isinstance(edges, dict) or len(edges) - ('{recipe}' in edges) > 32:
            raise ValueError('Expected recorded inputs for a committed producer.')
        for name, edge in edges.items():
            if not isinstance(edge, dict) or set(edge) != {'run_id', 'reference', 'output'}:
                raise ValueError('Invalid recorded input fields.')
            source, ref, output = edge['run_id'], edge['reference'], edge['output']
            if (not _hex(source, 32) or not documents.parse_reference(ref)
                    or not ref.startswith(('recipes/', 'datasets/', 'steps/'))
                    or references.setdefault(source, ref) != ref):
                raise ValueError('Invalid or inconsistent recorded input identity.')
            if name == '{recipe}':
                if not (row['reference'].startswith('benchmarks/') and row['subject']
                        and ref.startswith('recipes/') and output is None):
                    raise ValueError('Invalid subject recipe input.')
            elif (not _KEY.fullmatch(name)
                  or output is not None and not (isinstance(output, str) and _KEY.fullmatch(output))):
                raise ValueError('Invalid input or output key.')
            graph.add(run, source)
    try:
        graph.prepare()
    except CycleError as exc:
        raise ValueError('Recorded input cycle in the saved inventory.') from exc


def _check(inventory):
    keys = {'format', 'project_id', 'products'}
    linked = inventory.get('format') == WITH_INPUTS
    if linked:
        keys.add('inputs')
    if (set(inventory) != keys or inventory['format'] not in FORMATS
            or not _hex(inventory['project_id'], 32)
            or not isinstance(inventory['products'], list) or not inventory['products']):
        raise ValueError('Expected a saved product inventory with at least one run.')
    runs, subjects = set(), set()
    for item in inventory['products']:
        if (not isinstance(item, dict) or set(item) != set(FIELDS)
                or not _hex(item['run_id'], 32) or not _hex(item['content_sha256'], 64)
                or not documents.parse_reference(item['reference'])
                or not (item['subject'] == '' or documents.is_name(item['subject']))
                or not isinstance(item['scratch'], bool) or not isinstance(item['adopted'], bool)
                or not _revision(item)):
            raise ValueError('Invalid run metadata or missing output digest. Check the original products.')
        runs.add(item['run_id'])
        subjects.add((item['reference'], item['subject']))
    if len(runs) != len(inventory['products']) or len(subjects) != len(runs):
        raise ValueError('Duplicate run or subject in the product inventory.')
    if linked:
        _check_inputs(inventory['products'], inventory['inputs'])
    return runs


def copy_file(directory, name, target, size):
    """Copy a bounded regular file below an open directory without following links."""
    with folder.regular_file(directory, name, size) as source, target.open('xb') as out:
        remaining = size
        if size >= integrity.CHUNK and hasattr(os, 'copy_file_range'):
            while remaining:
                try:
                    copied = os.copy_file_range(source, out.fileno(), min(remaining, 8*integrity.CHUNK))
                except OSError as exc:
                    if exc.errno not in {errno.EXDEV, errno.EOPNOTSUPP, errno.ENOSYS, errno.EINVAL}:
                        raise
                    break
                if not copied:
                    break
                remaining -= copied
        # Both descriptors are positioned after any successful kernel transfers.
        while remaining:
            chunk = os.read(source, min(remaining, integrity.CHUNK))
            if not chunk:
                raise OSError(f'Output {name!r} shrank during the copy.')
            out.write(chunk)
            remaining -= len(chunk)
        if os.read(source, 1):
            raise OSError(f'Output {name!r} grew during the copy.')


def _copy_directories(paths, target, transfer):
    """Open one source or an ordered pair without following directory links."""
    opened = []
    try:
        for parent, name in paths:
            opened.append(os.open(name, folder.DIRECTORY_FLAGS, dir_fd=parent))
        if len(opened) == 1:
            _copy(opened[0], target, transfer)
        else:
            first, second = opened
            _copy(first, target, transfer, peer=second)
    finally:
        for fd in reversed(opened):
            os.close(fd)


def _entries(directory, peer):
    if peer is None:
        for name in os.listdir(directory):
            yield name, directory, None
        return
    remaining = set(os.listdir(peer))
    for name in os.listdir(directory):
        shared = name in remaining
        remaining.discard(name)
        yield name, directory, peer if shared else None
    for name in remaining:
        yield name, peer, None


def _copy(directory, target, transfer=None, *, peer=None):
    target.mkdir(mode=0o700)
    for name, source, other in _entries(directory, peer):
        info = os.stat(name, dir_fd=source, follow_symlinks=False)
        if other is not None:
            alternate = os.stat(name, dir_fd=other, follow_symlinks=False)
            if stat.S_IFMT(info.st_mode) != stat.S_IFMT(alternate.st_mode):
                raise OSError(f'Conflicting file types for {name!r}.')
        if stat.S_ISDIR(info.st_mode):
            paths = [(source, name)] if other is None else [(source, name), (other, name)]
            _copy_directories(paths, target / name, transfer)
        elif stat.S_ISREG(info.st_mode):
            (transfer or copy_file)(source, name, target / name, info.st_size)
        else:
            raise OSError(f'Cannot save link or special file {name!r}.')


def _copy_and_hash(directory, name, target, size):
    copy_file(directory, name, target, size)
    # Warm only the destination. The final tree walk still checks file identity.
    integrity.file_digest(target)


@contextmanager
def _transfers():
    """Keep at most three large leaves outstanding, even across directory boundaries."""
    try:
        workers = min(3, len(os.sched_getaffinity(0))-1)
    except OSError:
        workers = 0
    if workers < 1:
        yield copy_file
        return

    from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
    pending = {}

    def collect():
        # A large dataset can take longer than several later checkpoints.
        wait(pending.values(), return_when=FIRST_COMPLETED)
        for fd, job in list(pending.items()):
            if job.done():
                job.result()
                del pending[fd]
                os.close(fd)

    def submit(directory, name, target, size):
        if size < integrity.CHUNK:
            # Use the caller while the workers are busy. The final walk
            # still checks identity and re-reads any changed destination.
            if pending:
                return _copy_and_hash(directory, name, target, size)
            return copy_file(directory, name, target, size)
        if len(pending) == workers:
            collect()
        # The traversal can close its parent before this worker starts.
        fd = os.dup(directory)
        pending[fd] = None
        try:
            pending[fd] = pool.submit(_copy_and_hash, fd, name, target, size)
        except RuntimeError as exc:
            raise OSError('Cannot start an output copy worker.') from exc

    try:
        with ThreadPoolExecutor(workers, thread_name_prefix='tuldok-copy') as pool:
            yield submit
            while pending:
                collect()
    finally:
        # Shutdown joins all workers before releasing even a failed submission's fd.
        for fd in pending:
            os.close(fd)


def _verify_run(root, item, *, record=None, on_entry=None, ahead=None):
    run = item['run_id']
    note = partial(record, run) if record is not None else None
    if integrity.tree_digest(root / run, on_file=note, on_entry=on_entry, ahead=ahead) != item['content_sha256']:
        raise ValueError(f'Output content differs from run {run} ({item["reference"]}).')


def _checkout(directory):
    root = Path(directory).resolve()
    return next((p for p in (root, *root.parents) if (p / '.git').exists()), root)


def save(destination, project, project_id, code_root, rows, inputs=None):
    """The caller supplies one selection made under the project lock."""
    if not rows:
        raise ValueError('No current products selected. Check the reference and build status.')
    return _publish(destination, project_id, rows, [_checkout(project), _checkout(code_root)], inputs=inputs)


def _inventory_bytes(inventory):
    return (json.dumps(inventory, indent=2) + '\n').encode()


def _export_inventory(project_id, rows, inputs):
    inventory = dict(format=FORMAT, project_id=project_id,
                     products=[product_identity(row) for row in rows])
    if inputs is not None:
        inventory.update(format=WITH_INPUTS, inputs=inputs)
    _check(inventory)
    raw = _inventory_bytes(inventory)
    if len(raw) > LIMIT:
        raise ValueError('Inventory exceeds 16 MiB. Select one reference at a time.')
    return inventory, raw


def _publish(destination, project_id, rows, protected, *, inputs=None, before_publish=None):
    inventory, raw = _export_inventory(project_id, rows, inputs)
    protected.extend(Path(row['directory']).resolve() for row in rows)
    with _destination(destination, protected, raw) as target:
        _copy_verified(target, rows, lambda row: row['directory'])
        if before_publish is not None:
            before_publish()
    return inventory


def _copy_verified(target, rows, source):
    _copy_verified_sources(target, rows, lambda row: (source(row),))


def _copy_verified_sources(target, rows, sources):
    """Copy from each resolved output directory and check against the requested run."""
    # Start shared data early without changing the requested inventory order.
    ordered = sorted(rows, key=lambda r: not r['reference'].startswith('datasets/'))
    # Check bounded groups so one corrupt run cannot waste a whole large export.
    for start in range(0, len(ordered), 16):
        batch = ordered[start:start+16]
        with _transfers() as transfer:
            for row in batch:
                paths = [(None, path) for path in sources(row)]
                _copy_directories(paths, target / row['run_id'], transfer)
        if start + len(batch) < len(ordered):
            for row in batch:
                _verify_run(target, row)

    # An earlier batch can change while the remaining outputs are copied.
    # Reuse cached file hashes only when the final walk sees the same identity.
    for row in ordered:
        _verify_run(target, row)
    if set(os.listdir(target)) != {row['run_id'] for row in ordered}:
        raise ValueError('Output directories changed during the copy.')


@contextmanager
def _destination(destination, protected, raw):
    """Reserve a fresh private output tree and install its inventory only after verification."""
    target = Path(destination)
    resolved = target.parent.resolve(strict=True) / target.name
    protected.append(Path(local.projects_home()).resolve())
    if any(resolved.is_relative_to(root) for root in protected):
        raise ValueError('Choose a new directory outside the checkout and local product storage.')
    target.mkdir(mode=0o700)
    try:
        yield target
        # Readers only recognize a complete inventory. Never merge a retry into an interrupted copy.
        pending = target / '.partial'
        with pending.open('xb') as stream:
            stream.write(raw)
        os.link(pending, target / MANIFEST)
        pending.unlink()
    except (OSError, RecursionError, ValueError, folder.Unsafe) as exc:
        raise OSError(f'{exc} Incomplete copy at {target}. Inspect it and retry in a new directory.') from exc


def _manifest_bytes(root, expect):
    raw = folder.read_relative(root, MANIFEST, LIMIT)
    if expect is not None and (not _hex(expect, 64) or hashlib.sha256(raw).hexdigest() != expect):
        raise ValueError('Saved inventory digest differs from the expected SHA-256 of products.json.')
    return raw


def _read_inventory(root, *, checked=None, expect=None):
    """A trace may reuse validation only for identical bytes within that request."""
    raw = _manifest_bytes(root, expect)
    if checked is not None and raw in checked:
        inventory, names = checked[raw]
    else:
        inventory = documents.decode(raw)
        names = _check(inventory) | {MANIFEST}
        if checked is not None:
            checked[raw] = inventory, names
    if set(os.listdir(root)) != names:
        raise ValueError('Saved run directories do not match the inventory.')
    return inventory, raw


def _inventory(root, *, checked=None, expect=None):
    return _read_inventory(root, checked=checked, expect=expect)[0]


def evaluation_metadata(root, benchmark, subjects=None):
    """Locate committed evaluations. The caller must verify each tree while capturing its values."""
    return _evaluation_rows(_inventory(root), benchmark, subjects)


def _evaluation_rows(inventory, benchmark, subjects=None):
    index = {row['subject']: row for row in inventory['products'] if row['reference'] == benchmark}
    if subjects is None:
        if not index:
            raise ValueError(f'No saved evaluations for {benchmark}.')
        subjects = sorted(index)
    rows = []
    for subject in subjects:
        row = index.get(subject)
        if not row:
            raise ValueError(f'No saved evaluation for {benchmark} and {subject}. Check products.json.')
        if row['scratch'] or row['adopted']:
            raise ValueError(f'Choose committed evaluation outputs for {subject}.')
        if 'inputs' in inventory:
            row = dict(row, inputs=inventory['inputs'][row['run_id']])
        rows.append(row)
    return inventory['project_id'], rows


@contextmanager
def comparison_inputs(root, reference, *, verify_inputs, expect_inventory):
    """The comparison captures each evaluated tree. Verify the remaining dependencies once."""
    if type(verify_inputs) is not bool:
        raise ValueError('Choose True or False for verify_inputs.')
    if not verify_inputs and expect_inventory is None:
        project, rows = evaluation_metadata(root, reference)
        yield project, rows, None
        if evaluation_metadata(root, reference) != (project, rows):
            raise ValueError('Saved evaluation identities changed during comparison.')
        return

    checked = {}
    inventory = _inventory(root, checked=checked, expect=expect_inventory)
    # The per-request inventory cache is keyed by the exact bytes we parsed.
    raw, = checked
    digest = hashlib.sha256(raw).hexdigest()
    project, rows = _evaluation_rows(inventory, reference)
    roots = [row['run_id'] for row in inventory['products'] if row['reference'] == reference]
    products = _input_chain(inventory, roots)
    linked = [dict(row, inputs=inventory['inputs'][row['run_id']]) for row in products]
    trace = _input_report(project, roots, linked)
    trace['inventory_sha256'] = digest
    yield project, rows, trace
    # The scores have already been captured under their recorded digests.
    # Start the pinned verification at their direct dependencies. Traversal
    # deduplicates shared datasets and rechecks the inventory after hashing.
    sources = dict.fromkeys(edge['run_id'] for row in rows for edge in row['inputs'].values())
    _verified_inputs(root, list(sources), expect=digest)


def product_identity(row):
    """Keep the stable product fields in reports, excluding unverified input IDs."""
    return {key: row[key] for key in FIELDS}


def _resolve(root, selectors):
    yield from _matches(_inventory(root), selectors)


def _matches(inventory, selectors):
    by_id, by_reference = {}, {}
    for row in inventory['products']:
        by_id[row['run_id']] = row
        by_reference.setdefault(row['reference'], []).append(row)
    ordered = None
    for selector in selectors:
        if documents.parse_reference(selector):
            matches = by_reference.get(selector, ())
        elif isinstance(selector, str) and re.fullmatch('[a-f0-9]{6,32}', selector):
            if len(selector) == 32:
                matches = [by_id[selector]] if selector in by_id else []
            else:
                # All matching IDs are adjacent. Two suffice to reject ambiguity.
                if ordered is None:
                    ordered = sorted(by_id)
                start = bisect_left(ordered, selector)
                matches = [by_id[key] for key in ordered[start:start + 2] if key.startswith(selector)]
        else:
            raise ValueError('Choose a full reference or at least six leading characters of a saved run ID.')
        if not matches:
            raise ValueError(f'No saved run matches {selector}. Check products.json.')
        if len(matches) > 1:
            raise ValueError(f'Ambiguous saved run {selector}. Use the full run ID from products.json.')
        row, = matches
        yield dict(row, project_id=inventory['project_id'])


def _selected_rows(inventory, *, runs, recipes, with_inputs, benchmark):
    if type(with_inputs) is not bool:
        raise ValueError('with_inputs must be a boolean.')
    if type(recipes) is not bool or sum((recipes, runs is not None, benchmark is not None)) != 1:
        raise ValueError('Choose one benchmark, all recipes or explicit saved runs.')
    if benchmark is not None:
        benchmark = documents.bare_name(benchmark, 'benchmarks')
        if not documents.is_name(benchmark):
            raise ValueError('Choose one benchmark name or reference.')
    if recipes:
        selected_rows = [row for row in inventory['products'] if row['reference'].startswith('recipes/')]
    elif benchmark is not None:
        selected_rows = [row for row in inventory['products'] if row['reference'] == f'benchmarks/{benchmark}']
        if not selected_rows:
            raise ValueError(f'No saved evaluations for benchmarks/{benchmark}.')
    else:
        if not isinstance(runs, (list, tuple)):
            raise ValueError('Choose a list of saved references or run IDs.')
        selected_rows = list(_matches(inventory, runs))
    if not selected_rows:
        raise ValueError('No saved products selected. Check products.json.')
    if with_inputs:
        selected_rows = _input_chain(inventory, [row['run_id'] for row in selected_rows])
    inputs = None
    if 'inputs' in inventory:
        inputs = {row['run_id']: inventory['inputs'][row['run_id']] for row in selected_rows}
    return selected_rows, inputs


def _check_fill(fill_missing_files, recover_from):
    if type(fill_missing_files) is not bool:
        raise ValueError('fill_missing_files must be a boolean.')
    if fill_missing_files and recover_from is None:
        raise ValueError('Use --fill-missing-files only with --recover-from and --expect-inventory.')


def select(directory, destination, *, runs=None, recipes=False, with_inputs=False, benchmark=None,
           recover_from=None, expect_inventory=None, fill_missing_files=False):
    """Copy whole runs from a stable offline export. Only selected output trees are read."""
    _check_fill(fill_missing_files, recover_from)
    options = dict(runs=runs, recipes=recipes, with_inputs=with_inputs, benchmark=benchmark)
    if recover_from is not None or expect_inventory is not None:
        from . import product_layout
        if recover_from is None:
            raise ValueError('Use --expect-inventory with --recover-from.')
        return product_layout._recover(directory, destination, recover_from, expect_inventory, selection=options,
                                       fill_missing_files=fill_missing_files)
    root = Path(directory)
    inventory = _inventory(root)
    selected, inputs = _selected_rows(inventory, **options)
    rows = [dict(row, directory=root / row['run_id']) for row in selected]

    def recheck():
        if _inventory(root) != inventory:
            raise ValueError('Saved run metadata changed during the copy.')

    return _publish(destination, inventory['project_id'], rows, [root.resolve()], inputs=inputs, before_publish=recheck)


def _read_ahead(roots):
    if any(not stat.S_ISDIR(os.lstat(root).st_mode) for root in roots):
        raise ValueError('Expected saved run directories without links.')
    return integrity.ReadAhead(roots)


def comparison_pins(first, second, *, separate):
    """When a caller pins a comparison, require a digest for every supplied directory."""
    for side, digest in (('first', first), ('second', second)):
        if digest is not None and not _hex(digest, 64):
            raise ValueError(f'Expected a lowercase SHA-256 inventory digest for the {side} directory.')
    if not separate:
        if second is not None:
            raise ValueError('A second inventory digest requires a second directory.')
        return first, first
    if (first is None) != (second is None):
        raise ValueError('Supply the expected inventory digests for both directories or neither.')
    return first, second


def selected_pair(left, run, right, other_run, *, pins=(None, None)):
    """Verify both selections together, even across copies of the same run."""
    if left == right:
        if pins[0] != pins[1]:
            raise ValueError('The same directory needs the same inventory digest.')
        first, second = _matches(_inventory(left, expect=pins[0]), (run, other_run))
    else:
        first, = _matches(_inventory(left, expect=pins[0]), (run,))
        second, = _matches(_inventory(right, expect=pins[1]), (other_run,))
    pair = [(left, first)]
    if left != right or first['run_id'] != second['run_id']:
        pair.append((right, second))
    ahead = _read_ahead([root / row['run_id'] for root, row in pair])
    for root, row in pair:
        _verify_run(root, row, ahead=ahead)
    # Hashing the trees may take much longer than the scan itself.
    if pins[0] is not None:
        _manifest_bytes(left, pins[0])
        if left != right:
            _manifest_bytes(right, pins[1])
    return [first, second]


def selected_files(root, requests):
    """Return per-selector origins and leaf digests from one verified walk per run."""
    return _selected_files(root, requests, _inventory(root))


def _selected_files(root, requests, inventory):
    rows = dict(zip(requests, _matches(inventory, requests), strict=True))
    leaves = {}
    for selector, row in rows.items():
        leaves.setdefault(row['run_id'], {}).update(dict.fromkeys(requests[selector]))
    for run, row in {r['run_id']: r for r in rows.values()}.items():
        hashes = leaves[run]
        integrity.verified_files(root / run, row['content_sha256'], (), limit=0, digests=hashes)
        for name, digest in hashes.items():
            if digest is None:
                raise ValueError(f'No regular file {name!r} in saved run {run}.')
    return {key: (row, leaves[row['run_id']]) for key, row in rows.items()}


def _input_chain(inventory, roots):
    """Resolve the union before opening any selected tree, preserving root order."""
    if 'inputs' not in inventory:
        raise ValueError('Save products with --with-lineage to verify recorded inputs.')
    seen = set(roots)
    if len(seen) != len(roots):
        raise ValueError('Choose each saved run only once.')
    pending = deque(roots)
    by_id = {row['run_id']: row for row in inventory['products']}
    products = []
    while pending:
        key = pending.popleft()
        row = by_id[key]
        edges = inventory['inputs'][key]
        if edges is None:
            raise ValueError(f'Input history unavailable for {key} ({row["reference"]}). '
                             'Scratch and adopted products have no recorded input graph.')
        products.append(row)
        for edge in edges.values():
            source = edge['run_id']
            if source not in by_id:
                raise ValueError(f'Run {key} needs {source} ({edge["reference"]}) outside this copy. '
                                 'Locate a complete export containing that exact run.')
            if source not in seen:
                pending.append(source)
                seen.add(source)
    return products


def _verified_inputs(directory, runs, *, benchmark=None, expect=None):
    root = Path(directory)
    checked = {}
    inventory = _inventory(root, checked=checked, expect=expect)
    if benchmark is None:
        roots = [row['run_id'] for row in _matches(inventory, runs)]
    else:
        roots = _benchmark_roots(inventory, benchmark)
    products = _input_chain(inventory, roots)
    _verify_chain_trees(root, products)
    if _inventory(root, checked=checked, expect=expect) != inventory:
        raise ValueError('Saved run metadata changed during verification.')
    return inventory['project_id'], roots, [dict(row, inputs=inventory['inputs'][row['run_id']]) for row in products]


def _benchmark_roots(inventory, benchmark):
    roots = [row['run_id'] for row in inventory['products'] if row['reference'] == f'benchmarks/{benchmark}']
    if not roots:
        raise ValueError(f'No saved evaluations for benchmarks/{benchmark}.')
    if len(roots) > 256:
        raise ValueError('Choose at most 256 evaluation runs per trace. Select a subset by run ID.')
    return roots


def _verify_chain_trees(root, products, *, record_entry=None):
    # Allow large shared datasets to overlap more small evaluations.
    for start in range(0, len(products), 64):
        batch = products[start:start + 64]
        paths = []
        try:
            for row in batch:
                path = root / row['run_id']
                if not stat.S_ISDIR(os.lstat(path).st_mode):
                    raise ValueError(f'Expected a directory without links for saved run {row["run_id"]}.')
                paths.append(path)
            ahead = integrity.ReadAhead(paths, max_pending=1024)
            for row in batch:
                note = partial(record_entry, row['run_id']) if record_entry else None
                _verify_run(root, row, ahead=ahead, on_entry=note)
        except OSError as exc:
            raise OSError(f'Cannot check {row["run_id"]} ({row["reference"]}). {exc}') from exc


def benchmark_origins(benchmark, copies, *, record_entry=None):
    """Check each selected tree, then recheck all inventory bytes and directory memberships."""
    if not documents.is_name(benchmark):
        raise ValueError('Choose a benchmark name, for example test.')
    checked, products, evaluations, pins = {}, {}, [], []
    project = None
    for directory, expected in copies:
        root = Path(directory)
        inv, raw = _read_inventory(root, checked=checked, expect=expected)
        pins.append(hashlib.sha256(raw).hexdigest())
        if project is not None and inv['project_id'] != project:
            raise ValueError('Choose exports from the same project.')
        project = inv['project_id']
        roots = _benchmark_roots(inv, benchmark)
        rows = _input_chain(inv, roots)
        for row in rows:
            run = row['run_id']
            linked = dict(row, inputs=inv['inputs'][run])
            if products.setdefault(run, linked) != linked:
                raise ValueError(f'Conflicting records for run {run}.')
        evaluations.append(roots)
        _verify_chain_trees(root, rows, record_entry=record_entry)
    for (directory, _), pin in zip(copies, pins):
        _inventory(Path(directory), checked=checked, expect=pin)
    return project, pins, evaluations, products


def verify_inputs(directory, run):
    """Follow exact recorded IDs, even if a newer product has the same reference."""
    project, roots, products = _verified_inputs(directory, [run])
    return dict(format='tuldok_saved_inputs_v1', project_id=project, root=roots[0],
                scope='Verified output trees of this run and its recorded inputs only. '
                      'The inventory and its links are unauthenticated.', products=products)


def verify_inputs_many(directory, runs):
    """Verify the union of the recorded inputs for distinct saved results."""
    if not isinstance(runs, (list, tuple)) or not 1 <= len(runs) <= 256:
        raise ValueError('Choose a list of 1 to 256 saved references or run IDs.')
    return _input_report(*_verified_inputs(directory, runs))


def verify_benchmark_inputs(directory, benchmark, *, expect=None):
    """Trace every saved subject of one named benchmark under the same inventory check."""
    if not documents.is_name(benchmark):
        raise ValueError('Choose a benchmark name, for example test.')
    return _input_report(*_verified_inputs(directory, None, benchmark=benchmark, expect=expect))


def _input_report(project, roots, products):
    return dict(format='tuldok_saved_input_set_v1', project_id=project, roots=roots,
                scope='Verified output trees of these runs and their recorded inputs only. '
                      'The inventory and its links are unauthenticated.', products=products)


def verify_files(directory, files):
    """Verify complete selected runs and report the requested leaf hashes once per run."""
    if not isinstance(files, (list, tuple)) or not 1 <= len(files) <= 256:
        raise ValueError('Choose 1 to 256 saved run and file pairs.')
    requests = {}
    for pair in files:
        if not isinstance(pair, (list, tuple)) or len(pair) != 2 or not isinstance(pair[0], str):
            raise ValueError('Choose pairs of saved run selectors and relative file paths.')
        selector, path = pair
        if documents.relative_path_problem(path) or not path.isprintable() or len(path.encode()) > 4096:
            raise ValueError('Choose printable relative paths up to 4096 bytes inside saved runs.')
        requests.setdefault(selector, []).append(path)
    root = Path(directory)
    inventory = _inventory(root)
    checked = _selected_files(root, requests, inventory)
    if _inventory(root) != inventory:
        raise ValueError('Saved run metadata changed during verification.')
    products = {}
    for row, hashes in checked.values():
        if row['run_id'] not in products:
            products[row['run_id']] = {key: row[key] for key in FIELDS}
            products[row['run_id']]['files'] = hashes
    return dict(format='tuldok_saved_files_v1', project_id=inventory['project_id'],
                scope='Verified complete output trees of selected runs only. Metadata and authorship unauthenticated.',
                products=list(products.values()))


def verify(directory, *, record=None, on_entry=None):
    """Check a relocated copy offline. Discard any recorded file metadata on failure."""
    root = Path(directory)
    inventory = _inventory(root)
    for item in inventory['products']:
        observe = partial(on_entry, inventory['project_id'], item) if on_entry is not None else None
        _verify_run(root, item, record=record, on_entry=observe)
    return inventory


def paired_trees(left, right, *, pins=(None, None)):
    """Yield one fully verified pair at a time. Discard all results if iteration fails."""
    first, second = _inventory(left, expect=pins[0]), _inventory(right, expect=pins[1])
    if first['project_id'] != second['project_id']:
        raise ValueError('Choose exports from the same project.')
    runs = {row['run_id']: row for row in first['products']}
    for row in second['products']:
        if runs.get(row['run_id'], row) != row:
            raise ValueError(f"Conflicting inventory entries for run {row['run_id']}.")

    def tree(root, item, ahead):
        entries = {}
        size = 0

        def record(path, digest):
            nonlocal size
            size += len(os.fsencode(path))
            if len(entries) >= 50_000 or size > 8 << 20:
                raise ValueError('Comparison supports 50,000 paths and 8 MiB of names per product.')
            entries[path] = 'directory' if digest is None else digest.hex()

        if item:
            _verify_run(root, item, on_entry=record, ahead=ahead)
        return item, entries

    a, b = ({(r['reference'], r['subject']): r for r in inv['products']} for inv in (first, second))
    keys = sorted(a.keys() | b.keys())
    # Share hashing workers across a small group, including many single-file products.
    for start in range(0, len(keys), 8):
        batch = keys[start:start + 8]
        roots = [base / rows[key]['run_id'] for base, rows in ((left, a), (right, b)) for key in batch if key in rows]
        ahead = _read_ahead(roots)
        for key in batch:
            yield first['project_id'], tree(left, a.get(key), ahead), tree(right, b.get(key), ahead)
    if first != _inventory(left, expect=pins[0]) or second != _inventory(right, expect=pins[1]):
        raise ValueError('Saved run metadata changed during the comparison.')


def _tree_conditions(root, products, names):
    """Missing or unreadable trees must not suppress the other observations."""
    states = {}
    for start in range(0, len(products), 16):
        paths = {}
        for row in products[start:start + 16]:
            run = row['run_id']
            if run not in names:
                states[run] = 'missing'
                continue
            path = root / run
            try:
                if stat.S_ISDIR(os.lstat(path).st_mode):
                    paths[path] = row
                else:
                    states[run] = 'unreadable'
            except OSError:
                states[run] = 'unreadable'
        ahead = integrity.ReadAhead(paths)
        for path, row in paths.items():
            try:
                digest = integrity.tree_digest(path, ahead=ahead)
            except OSError:
                states[row['run_id']] = 'unreadable'
            else:
                states[row['run_id']] = 'verified' if digest == row['content_sha256'] else 'changed'
    return states


def diagnose(directory, *, expect=None):
    """Assess every declared tree and its recorded chain without authorizing use or repair."""
    from graphlib import TopologicalSorter

    root = Path(directory)
    raw = _manifest_bytes(root, expect)
    inventory = documents.decode(raw)
    expected = _check(inventory)
    names = set(os.listdir(root))
    products = inventory['products']
    states = _tree_conditions(root, products, names)
    if folder.read_relative(root, MANIFEST, LIMIT) != raw or set(os.listdir(root)) != names:
        raise ValueError('Saved inventory or directory membership changed during diagnosis.')

    # Propagate one bit per run. Recording just the direct impediments keeps
    # shared inputs and long chains linear in the size of the recorded graph.
    inputs = inventory.get('inputs', {})
    sources = {run: {e['run_id'] for e in (inputs.get(run) or {}).values()} for run in expected}
    complete = set()
    results = {r['run_id']: dict(run_id=r['run_id'], reference=r['reference'], subject=r['subject'],
                                 tree=states[r['run_id']]) for r in products}
    for run in TopologicalSorter(sources).static_order():
        if run not in expected:
            continue  # External source. Its exact ID remains in the consumer's blocked_by.
        blocked = sorted(sources[run] - complete)
        history = 'verified' if not blocked else 'incomplete'
        if inputs.get(run) is None:
            history = 'unavailable'
        if states[run] == 'verified' and history == 'verified':
            complete.add(run)
        results[run].update(inputs=history, blocked_by=blocked)
    extra = len(names - expected - {MANIFEST})
    scope = ('Checks declared outputs and recorded inputs against an unauthenticated inventory.'
             if expect is None else 'Checked the inventory against the supplied SHA-256 before diagnosis.')
    report = dict(format='tuldok_saved_diagnosis_v1', project_id=inventory['project_id'],
                  scope=scope+' A verified output can still have incomplete input history.',
                  complete=not extra and complete == expected, unexpected_entries=extra,
                  products=list(results.values()))
    if expect is not None:
        report['inventory_sha256'] = expect
    return report
