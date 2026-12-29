"""Carry verified empty directories alongside a saved product copy through Git."""
import hashlib
import json
import os
from pathlib import Path
import tempfile

from . import documents, folder, saved_products

FORMAT = 'tuldok_product_layout_v1'
MAX_EMPTY = 50_000
MAX_PARTS = 100_000


def _source(directory):
    root = Path(directory)
    if root.is_symlink():
        raise ValueError('Choose a saved directory directly, without a symbolic link.')
    root = root.resolve(strict=True)
    return root, root.with_name(root.name + '.layout.json')


def _manifest(root):
    raw = folder.read_relative(root, saved_products.MANIFEST, saved_products.LIMIT)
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


def restore(directory, destination):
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
