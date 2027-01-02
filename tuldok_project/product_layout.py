"""Carry verified empty directories alongside a saved product copy through Git."""
import hashlib
import json
import os
from pathlib import Path
import tempfile

from . import documents, folder, integrity, saved_products

FORMAT = 'tuldok_product_layout_v1'
MAX_EMPTY = 50_000
MAX_PARTS = 100_000


def _source(directory):
    root = Path(directory)
    if root.is_symlink():
        raise ValueError('Choose a saved directory directly, without a symbolic link.')
    root = root.resolve(strict=True)
    return root, root.with_name(root.name + '.layout.json')


def _manifest(root, expect=None):
    raw = saved_products._manifest_bytes(root, expect)
    inventory = documents.decode(raw)
    runs = saved_products._check(inventory)
    return raw, inventory, runs


def _scan(root, inventory, raw):
    """Observe only terminal directories during the existing digest walk."""
    empty = []
    parts = size = 0

    def keep(path):
        nonlocal parts, size
        parts += path.count('/') + 1
        size += len(json.dumps(path)) + 2
        if parts > MAX_PARTS or len(empty) >= MAX_EMPTY or size > saved_products.LIMIT:
            raise ValueError('Too many empty directories for a layout. Export fewer runs.')
        empty.append(path)

    def visit(relative, digest):
        nonlocal pending
        path = run + '/' + relative
        # Entries arrive in depth-first order. A child immediately follows a nonempty directory.
        if pending and not path.startswith(pending + '/'):
            keep(pending)
        pending = path if digest is None else None

    for item in inventory['products']:
        run = pending = item['run_id']
        saved_products._verify_run(root, item, on_entry=visit)
        if pending:
            keep(pending)
    return dict(format=FORMAT, inventory_sha256=hashlib.sha256(raw).hexdigest(), empty=sorted(empty))


def create(directory):
    root, side = _source(directory)
    if os.path.lexists(side):
        raise FileExistsError(f'Move the existing {side.name} before creating a new layout.')
    raw, inventory, runs = _manifest(root)
    expected = runs | {saved_products.MANIFEST}
    if set(os.listdir(root)) != expected:
        raise ValueError('Saved run directories do not match the inventory.')
    layout = _scan(root, inventory, raw)
    content = (json.dumps(layout) + '\n').encode()
    if len(content) > saved_products.LIMIT:
        raise ValueError('Layout exceeds 16 MiB. Export fewer runs.')
    with tempfile.NamedTemporaryFile(dir=side.parent) as temp:
        temp.write(content)
        temp.flush()
        if _manifest(root)[0] != raw or set(os.listdir(root)) != expected:
            raise ValueError('The inventory changed during verification.')
        os.link(temp.name, side)
    return inventory, side


def _read_layout(side, raw, runs):
    data = documents.decode(folder.read_relative(side.parent, side.name, saved_products.LIMIT))
    empty = data.get('empty')
    if (set(data) != {'format', 'inventory_sha256', 'empty'} or data['format'] != FORMAT
            or not isinstance(empty, list) or len(empty) > MAX_EMPTY):
        raise ValueError('Expected a saved product layout with up to 50,000 empty directories.')
    if data['inventory_sha256'] != hashlib.sha256(raw).hexdigest():
        raise ValueError('The layout does not match this inventory. Use the original pair.')
    parts = 0
    for path in empty:
        if documents.relative_path_problem(path) or path.partition('/')[0] not in runs:
            raise ValueError('Every layout directory must be inside a saved run.')
        parts += path.count('/') + 1
    if parts > MAX_PARTS or empty != sorted(set(empty)):
        raise ValueError('Use the original sorted layout with at most 100,000 path components.')
    return data


def _transfer(directory, expect=None):
    """Read a partial copy whose inventory still describes the intended runs."""
    root, _ = _source(directory)
    raw, inventory, declared = _manifest(root, expect)
    present = set(os.listdir(root)) - {saved_products.MANIFEST}
    if not present <= declared:
        raise ValueError('Unexpected entries in the transfer. Inspect the copy with verify-products --diagnose.')
    return root, raw, inventory, present


def _recover(directory, destination, recover_from, expect_inventory, *, selection=None, fill_missing_files=False):
    """Assemble verified runs under the first transfer's pinned inventory."""
    if not saved_products._hex(expect_inventory, 64):
        raise ValueError('Supply the trusted SHA-256 of the original products.json with --expect-inventory.')
    root, raw, inventory, present = _transfer(directory, expect_inventory)
    peer, other_raw, other, available = _transfer(recover_from)
    if peer.is_relative_to(root) or root.is_relative_to(peer):
        raise ValueError('Choose two separate saved directories.')
    if inventory['project_id'] != other['project_id'] or inventory['format'] != other['format']:
        raise ValueError('Both transfers must use the same project and saved product format.')

    replacements = {row['run_id']: row for row in other['products']}
    for row in inventory['products']:
        run = row['run_id']
        if run in replacements and (row != replacements[run] or
                inventory.get('inputs', {}).get(run) != other.get('inputs', {}).get(run)):
            raise ValueError(f'Conflicting records for run {run}.')
    output, content = inventory, raw
    if selection is not None:
        selected, inputs = saved_products._selected_rows(inventory, **selection)
        output, content = saved_products._export_inventory(inventory['project_id'], selected, inputs)
    rows = output['products']
    for row in rows:
        run = row['run_id']
        if run not in present and run not in available:
            raise ValueError(f'Neither transfer contains run {run}.')

    def source(row):
        run = row['run_id']
        if run not in present:
            return peer / run
        if run in available:
            # Decide only between competing copies. Keep the comparison
            # on this thread while the export workers copy other runs.
            try:
                saved_products._verify_run(root, row, ahead=integrity.ReadAhead(()))
            except (OSError, ValueError):
                return peer / run
        return root / run

    def fragments(row):
        run = row['run_id']
        return [base / run for base, names in ((root, present), (peer, available)) if run in names]

    with saved_products._destination(destination, [root, peer], content) as target:
        if fill_missing_files:
            saved_products._copy_verified_sources(target, rows, fragments)
        else:
            saved_products._copy_verified(target, rows, source)
        for path, expected, names in ((root, raw, present), (peer, other_raw, available)):
            if (folder.read_relative(path, saved_products.MANIFEST, saved_products.LIMIT) != expected
                    or set(os.listdir(path)) != names | {saved_products.MANIFEST}):
                raise ValueError('A transfer inventory or directory membership changed during recovery.')
    return output


def restore(directory, destination, *, recover_from=None, expect_inventory=None, fill_missing_files=False):
    saved_products._check_fill(fill_missing_files, recover_from)
    if recover_from is not None:
        return _recover(directory, destination, recover_from, expect_inventory, fill_missing_files=fill_missing_files)
    if expect_inventory is not None:
        raise ValueError('Use --expect-inventory with --recover-from.')
    root, side = _source(directory)
    raw, inventory, runs = _manifest(root)
    if not os.path.lexists(side):
        raise ValueError(f'Missing {side.name}. Use tu verify-products DIRECTORY --layout on the complete '
                         'original and transfer the layout beside the saved directory.')
    layout = _read_layout(side, raw, runs)
    found = set(os.listdir(root)) - {saved_products.MANIFEST}
    described = {path.partition('/')[0] for path in layout['empty']}
    if not found <= runs or not runs - found <= described:
        raise ValueError('Saved run directories do not match the inventory and layout.')
    with saved_products._destination(destination, [root], raw) as target:
        for run in sorted(found):
            fd = os.open(root / run, folder.DIRECTORY_FLAGS)
            try:
                saved_products._copy(fd, target / run)
            finally:
                os.close(fd)
        for path in layout['empty']:
            (target / path).mkdir(parents=True, exist_ok=True)
        if _scan(target, inventory, raw) != layout:
            raise ValueError('The restored directory layout differs from the recorded one.')
        if (_manifest(root)[0] != raw or _read_layout(side, raw, runs) != layout
                or set(os.listdir(root)) != found | {saved_products.MANIFEST}):
            raise ValueError('The inventory or layout changed during restoration.')
    return inventory
