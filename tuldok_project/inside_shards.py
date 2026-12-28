"""Resolve one SafeTensors index inside a local product, without opening unrelated files."""
from collections import defaultdict
import os

from . import inside_archive, inside_arrays
from .errors import ProjectError

SUFFIX = '.safetensors.index.json'
INDEX_BYTES = 4 * 1024 * 1024
HEADER_BYTES = 16 * 1024 * 1024
SHARDS = 1024
TENSORS = 10_000


def _check_local(root, place):
    if place.path is None or root is None:
        raise ProjectError('An indexed model needs direct files in the product.', 'unsupported')
    if place.path != os.path.join(root, place.address):
        raise ProjectError(f'An indexed model cannot use a link at {place.address}.', 'unsupported')


def manifest(root, index):
    """Return the ordered weight map and optional declared payload byte count."""
    _check_local(root, index)
    if index.size > INDEX_BYTES:
        raise ProjectError(f'{index.address} exceeds the {INDEX_BYTES} byte index limit.', 'too-large')
    doc = inside_arrays.tensor_json(index.head(INDEX_BYTES), 'SafeTensors index')
    mapping = doc.get('weight_map') if isinstance(doc, dict) else None
    if not isinstance(mapping, dict) or not mapping:
        raise ProjectError(f'{index.address} needs a nonempty weight_map object.', 'unsupported')
    if len(mapping) > TENSORS or len({path for path in mapping.values() if isinstance(path, str)}) > SHARDS:
        raise ProjectError(f'An index can name at most {TENSORS} tensors and {SHARDS} shards.', 'too-large')
    for name, path in mapping.items():
        if not name or name == '__metadata__' or not name.isprintable():
            raise ProjectError(f'{index.address} contains an invalid tensor name.', 'unsupported')
        if (not isinstance(path, str) or not path.lower().endswith('.safetensors') or not path.isprintable()
                or any(c in path for c in '/\\!:')):
            raise ProjectError(f'{name!r} must name a sibling .safetensors file.', 'unsupported')
    metadata = doc.get('metadata', {})
    if not isinstance(metadata, dict):
        raise ProjectError(f'{index.address} needs an object for metadata.', 'unsupported')
    size = metadata.get('total_size')
    if 'total_size' in metadata and (type(size) is not int or size < 0):
        raise ProjectError(f'{index.address} needs a nonnegative integer for total_size.', 'unsupported')
    return mapping, size


def resolve(root, index, *, observe=None):
    """Map names to (header, place) in index order after validating every referenced file."""
    mapping, expected = manifest(root, index)
    shards = defaultdict(set)
    for name, path in mapping.items():
        shards[path].add(name)
    remaining = HEADER_BYTES
    payload = 0
    found = {}
    for path, wanted in shards.items():
        address = os.path.join(os.path.dirname(index.address), path)
        place = inside_archive.locate(root, address)
        _check_local(root, place)
        if observe is not None:
            observe(place)
        entries = inside_arrays.safetensors_headers(place, remaining_bytes=remaining)
        actual = {name for name, _ in entries}
        if actual != wanted:
            detail = (f'missing {min(wanted - actual)!r}' if wanted - actual
                      else f'unexpected {min(actual - wanted)!r}')
            raise ProjectError(f'{address} disagrees with {index.address}, {detail}.', 'unsupported')
        # The header reader checks contiguous extents starting at the end of the JSON.
        start = min(header.offset for _, header in entries)
        remaining -= start - 8
        payload += place.size - start
        for name, header in entries:
            found[name] = (header, place)
    if expected is not None and expected != payload:
        raise ProjectError(f'{index.address} declares total_size {expected} but its tensors span {payload} bytes.',
                           'unsupported')
    return {name: found[name] for name in mapping}
