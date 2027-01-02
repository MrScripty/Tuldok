"""A model's weights: which files of a run are its weights, their layers, how two of them differ, and an array's tiles.

Owns sections 1 and 3 of docs/plans/definition-first-projects/spec-d2.md
above the readers. A run's weights files are the outputs its product records
with role "weights" (a declared output that is a directory gives the files at
its top with a weights extension), else the files at the top of the product
whose extension is a weights extension and whose name holds "weight" or
"model", not beginning "initial-". Only .npz, .safetensors and SafeTensors indexes are opened; a
PyTorch file is a pickle and is listed by name and size with the reason, never
opened, not even to look at its first bytes. weights, weights_compare and
array_tiles answer the operations of those names. Norms are Euclidean over
64-bit floats (math.sumprod or explicit NumPy per piece, math.fsum over the pieces); a quantity
that includes a non-finite value is None. Bounds: TENSORS tensors listed or
compared per file, separate direct SafeTensors and archive read limits, tiles of at
most TILE_SIDE by TILE_SIDE and at most TILES_MOST of them. Nothing here opens
the project or writes anything; the files are found and confined by
inside_archive.
"""
import collections
import logging
import math
import operator
import os
from array import array
from contextlib import contextmanager, nullcontext
from itertools import groupby

from . import inside, inside_archive, inside_arrays, inside_shards
from .inside_archive import locate
from .errors import ProjectError

EXTENSIONS = ('.npz', '.safetensors', '.pt', '.pth', '.ckpt', '.bin', '.onnx')
READABLE = ('.npz', '.safetensors')
PICKLES = ('.pt', '.pth', '.ckpt', '.bin')
ROLE = 'weights'
INITIAL = 'initial-'
TENSORS = 10_000                 # tensors listed (weights) or compared (weights_compare) per file
COMPARE_VALUES = 32_000_000      # both files together if either needs an archive reader
STREAM_VALUES = 300_000_000      # direct SafeTensors files, both sides together
SCAN_VALUES = 2_000_000_000      # explicit local scan only, both sides together
TILE_SIDE = 64                   # rows and columns of one tile
TILES_MOST = 64                  # tiles in one answer
_PIECE = 1 << 18                 # values compared at a time
_LOG = logging.getLogger(__name__)

Tensor = collections.namedtuple('Tensor', 'name header place')


def _extension(name):
    return os.path.splitext(name.lower())[1]


def unreadable_reason(name):
    """Why a weights file called name is not opened, or None when it is read."""
    extension = _extension(name)
    if extension in READABLE or name.lower().endswith(inside_shards.SUFFIX):
        return None
    if extension in PICKLES:
        return (f'A PyTorch file ({extension}) is a pickle, and Tuldok never opens a pickle; have the training code '
                'write an .npz or .safetensors file beside it.')
    if extension == '.onnx':
        return 'Tuldok does not read ONNX files; have the training code write an .npz or .safetensors file beside it.'
    return 'Tuldok reads weights from .npz and .safetensors files only.'


# ---------------------------------------------------------------- tensors

def tensors(place, most=None, *, root=None, observe=None):
    """([Tensor] in the order of the file, how many it holds) of an .npz or .safetensors Place; at most most listed."""
    lower = place.name.lower()
    if lower.endswith(inside_shards.SUFFIX):
        indexed = inside_shards.resolve(root, place, observe=observe)
        found = [Tensor(name, header, shard) for name, (header, shard) in indexed.items()]
        return found, len(found)
    if lower.endswith('.safetensors'):
        found = [Tensor(name, header, place) for name, header in inside_arrays.safetensors_headers(place)]
        return (found if most is None else found[:most]), len(found)
    if not lower.endswith('.npz'):
        raise ProjectError(f'{place.address}: {unreadable_reason(place.name)}', 'unsupported')
    held, blob = inside_archive.open_archive_place(place)
    names = [name for name in held.members if name.endswith('.npy') and not name.endswith('/')]
    found = []
    for name in names if most is None else names[:most]:
        inner = inside_archive.Place(place.address, 'file', parent=blob, archive_=held, member=held.members[name])
        found.append(Tensor(name[:-4], inside_arrays.read_header(inner), inner))
    return found, len(names)


def layers(listed):
    """The layers of tensors in file order: a tensor's layer is its name without its last dotted part."""
    grouped = collections.OrderedDict()
    for tensor in listed:
        layer = _layer(tensor.name)
        last = tensor.name.rpartition('.')[2]
        grouped.setdefault(layer, []).append({'array': tensor.name, 'name': last, 'shape': tensor.header.shape,
                                              'dtype': tensor.header.dtype, 'parameters': tensor.header.count})
    return [{'name': name, 'parameters': sum(item['parameters'] for item in items), 'tensors': items}
            for name, items in grouped.items()]


# ---------------------------------------------------------------- weights

def _top_files(product, place, *, by_name):
    """Addresses of the regular files directly in a directory Place with a weights extension, sorted by name."""
    found, indexes, parts = [], [], set()
    for item in sorted(os.scandir(place.path), key=lambda item: item.name):
        name = item.name
        lower = name.lower()
        indexed = lower.endswith(inside_shards.SUFFIX)
        if lower.startswith(INITIAL) or (not indexed and _extension(name) not in EXTENSIONS):
            continue
        if by_name and not indexed and 'weight' not in lower and 'model' not in lower:
            continue
        address = f'{place.address}/{name}' if place.address else name
        try:
            file = locate(product.root, address)
            if indexed:
                indexes.append(address)
                mapping, _ = inside_shards.manifest(product.root, file)
                parts.update(os.path.join(place.address, path) for path in mapping.values())
            else:
                found.append(address)
        except ProjectError:
            continue   # a link that leaves the product, or not a regular file
    return indexes + [address for address in found if address not in parts]


def weight_files(product):
    """[(address, output name or None)] of a run's weights files (section 1 of spec-d2.md)."""
    declared = [(name, item) for name, item in product.outputs.items()
                if isinstance(item, dict) and item.get('role') == ROLE and isinstance(item.get('path'), str)]
    found = []
    if declared:
        for name, item in declared:
            address = item['path'].strip('/')
            try:
                place = locate(product.root, address, folders=True)
            except ProjectError:
                found.append((address, name))   # listed as missing
                continue
            if place.kind == 'directory':
                found.extend((child, name) for child in _top_files(product, place, by_name=False))
            else:
                found.append((address, name))
    else:
        top = locate(product.root, '', folders=True)
        found = [(address, None) for address in _top_files(product, top, by_name=True)]
    seen = set()
    return [item for item in found if not (item[0] in seen or seen.add(item[0]))]


def _starts_from(product, address):
    """The address of the initial- file beside a weights file, or None."""
    folder, _, name = address.rpartition('/')
    if name.lower().startswith(INITIAL):
        return None
    candidate = f'{folder}/{INITIAL}{name}' if folder else INITIAL + name
    try:
        return candidate if locate(product.root, candidate).kind == 'file' else None
    except ProjectError:
        return None


def _weights_file(product, address, output):
    entry = {'path': address, 'output': output, 'bytes': None, 'readable': False, 'reason': None,
             'starts_from': None}
    try:
        place = locate(product.root, address)
    except ProjectError:
        entry['reason'] = 'The file is not in the product.'
        return entry
    entry['bytes'] = place.size     # os.stat: the file is not opened
    entry['starts_from'] = _starts_from(product, address)
    entry['reason'] = unreadable_reason(place.name)
    if entry['reason'] is not None:
        return entry
    try:
        listed, total = tensors(place, TENSORS, root=product.root)
        if place.name.lower().endswith(inside_shards.SUFFIX):
            shards = {tensor.place for tensor in listed}
            entry.update(shards=len(shards), bytes=place.size + sum(shard.size for shard in shards))
    except ProjectError as error:
        entry['reason'] = f'It could not be read: {error}'
        return entry
    except inside.DAMAGED as error:
        _LOG.warning('A weights file of run %s could not be read.', product.run_id, exc_info=True)
        entry['reason'] = ('It could not be read: it is damaged, or it is not what its name says '
                           f'({type(error).__name__}).')
        return entry
    entry.update(readable=True, parameters=sum(tensor.header.count for tensor in listed), tensors=total,
                 layers=layers(listed))
    return entry


@inside.reading
def weights(product):
    """{files}: each weights file of the run with its layers when it is read."""
    return {'files': [_weights_file(product, address, output) for address, output in weight_files(product)]}


# ---------------------------------------------------------------- compare

def _weights_place(product, path):
    place = locate(product.root, path)
    reason = unreadable_reason(place.name)
    if reason is not None:
        raise ProjectError(f'{path}: {reason}', 'unsupported')
    return place


class _Inputs:
    """Pin file identities before parsing headers and detect replacement during a streamed comparison."""

    def __init__(self):
        self.stamps = {}

    def observe(self, place, descriptor=None):
        if not place.path:
            return
        info = os.stat(place.path, follow_symlinks=False) if descriptor is None else os.fstat(descriptor)
        stamp = info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns
        if self.stamps.setdefault(place, stamp) != stamp:
            raise ProjectError(f'{place.address} changed during comparison. Read the model again.', 'stale')

    @contextmanager
    def stream(self, place):
        def open_file(path, flags):
            return os.open(path, flags | os.O_NOFOLLOW | os.O_NONBLOCK)
        with open(place.path, 'rb', opener=open_file) as handle:
            self.observe(place, handle.fileno())
            yield handle

    def verify(self):
        for place in self.stamps:
            self.observe(place)


def _all_tensors(product, place, path, inputs):
    inputs.observe(place)
    listed, total = tensors(place, root=product.root, observe=inputs.observe)
    if total > TENSORS:
        raise ProjectError(f'{path} holds {total} tensors; at most {TENSORS} are compared.', 'too-large')
    return listed


def _reader(tensor, label, logical, stream, np=None):
    """Read doubles in comparison order, or the original bytes for direct NumPy scans."""
    header = tensor.header
    if stream is None:
        blob = tensor.place.blob()
        inside_arrays.check_length(blob, header, label)
    size = header.itemsize

    def piece(first, count):
        offset = header.offset + first * size
        if stream is None:
            raw = inside_arrays.gather(blob.view, offset, size, count, size)
        else:
            stream.seek(offset)
            raw = stream.read(count * size)
            if len(raw) != count * size:
                raise ProjectError(f'{label} is shorter than its shape says.', 'unsupported')
        return raw if np is not None else array('d', inside_arrays.decode(raw, header))
    if not logical or not header.fortran or len(header.shape) < 2:
        return piece
    reordered = inside_arrays.to_c_order(piece(0, header.count), header.shape)
    return lambda first, count: reordered[first:first + count]


class _NumpyPieces:
    """Read full pieces but reuse smaller float64 buffers for reductions."""

    def __init__(self, np, size):
        self.np = np
        self.block = min(size, 65536)
        self.work = np.empty(self.block, dtype=np.float64)
        self.buffers = np.empty((2, self.block), dtype=np.float64)

    def _values(self, raw, descr, scratch):
        if descr != 'BF16':
            return raw
        np = self.np
        words = scratch.view(np.uint32)[:len(raw)]
        np.left_shift(raw, 16, out=words, dtype=np.uint32)
        return words.view(np.float32)

    def partial(self, *args):
        # NumPy error handling is local to the helper thread.
        with self.np.errstate(all='ignore'):
            result = _Sums()
            self.add(result, *args)
            return result

    def add(self, sums, left, right, descr, other_descr, count):
        np = self.np
        same = descr == other_descr and left == right
        a = np.frombuffer(left, dtype='<u2' if descr == 'BF16' else descr)
        b = np.frombuffer(right, dtype='<u2' if other_descr == 'BF16' else other_descr)
        for start in range(0, count, self.block):
            stop = min(start+self.block, count)
            size = stop - start
            here, there = self.buffers[:, :size]
            work = self.work[:size]
            x = self._values(a[start:stop], descr, work)
            if same:
                square = float(np.sum(np.square(x, out=here, dtype=np.float64)))
                if math.isfinite(square):
                    sums.record(size, (square, square, 0.0), square, 0, 0.0)
                    continue
            here[:] = x
            there[:] = self._values(b[start:stop], other_descr, work)
            # Direct contractions avoid writing out four arrays of products
            # or dispatching a second pool of BLAS threads.
            xx = float(np.einsum('i,i->', here, here))
            yy = float(np.einsum('i,i->', there, there))
            xy = float(np.einsum('i,i->', here, there))
            bad = sum(int(np.count_nonzero(~np.isfinite(v))) for v, square in ((here, xx), (there, yy))
                      if not math.isfinite(square))
            np.subtract(here, there, out=work)
            dd = float(np.einsum('i,i->', work, work))
            peak = float(np.max(np.abs(work, out=work))) if not bad else 0.0
            sums.record(size, (xx, yy, dd), xy, bad, peak)


def _total(parts):
    """math.fsum of non-negative or signed partial sums, or None when one is not finite or the sum overflows."""
    if not all(map(math.isfinite, parts)):
        return None
    try:
        total = math.fsum(parts)
    except (OverflowError, ValueError):
        return None
    return total if math.isfinite(total) else None


def _nonfinite(values, squares):
    return 0 if math.isfinite(squares) else sum(1 for value in values if not math.isfinite(value))


class _Sums:
    """Sums of squares of this, the other and their difference, their dot product, the largest change."""

    def __init__(self):
        self.here, self.there, self.difference, self.dot = [], [], [], []
        self.parameters = self.nonfinite = 0
        self.largest = 0.0
        self.largest_known = True

    def add(self, here, there):
        difference = array('d', map(operator.sub, here, there))
        squares = math.sumprod(here, here), math.sumprod(there, there), math.sumprod(difference, difference)
        bad = _nonfinite(here, squares[0]) + _nonfinite(there, squares[1])
        peak = max(max(difference), -min(difference)) if difference and not bad else 0.0
        self.record(len(here), squares, math.sumprod(here, there), bad, peak)

    def record(self, count, squares, dot, bad, peak):
        self.here.append(squares[0])
        self.there.append(squares[1])
        self.difference.append(squares[2])
        self.dot.append(dot)
        self.parameters += count
        self.nonfinite += bad
        if bad or not math.isfinite(squares[2]):
            self.largest_known = False
        else:
            self.largest = max(self.largest, peak)

    def merge(self, other):
        for name in ('here', 'there', 'difference', 'dot'):
            getattr(self, name).extend(getattr(other, name))
        self.parameters += other.parameters
        self.nonfinite += other.nonfinite
        self.largest = max(self.largest, other.largest)
        self.largest_known = self.largest_known and other.largest_known

    def result(self):
        here, there, difference, dot = (_total(self.here), _total(self.there), _total(self.difference),
                                        _total(self.dot))
        if not self.parameters:
            here = there = difference = dot = None
        norm, other_norm, difference_norm = (None if value is None else math.sqrt(value)
                                             for value in (here, there, difference))
        relative = difference_norm / other_norm if difference_norm is not None and other_norm else None
        cosine = None
        if dot is not None and here and there:
            scale = math.sqrt(here * there)
            if not math.isfinite(scale) or scale == 0:
                scale = norm * other_norm
            cosine = max(-1.0, min(1.0, dot / scale)) if scale else None
        largest = self.largest if self.largest_known and self.parameters else None
        return {'parameters': self.parameters, 'norm': norm, 'other_norm': other_norm,
                'difference_norm': difference_norm, 'relative_change': relative, 'cosine': cosine,
                'largest_change': largest, 'nonfinite': self.nonfinite}


def _layer(name):
    prefix, dot, _ = name.rpartition('.')
    return prefix if dot else name


def _selection(here, there, select_layers):
    if select_layers is None:
        return here, there
    if (not isinstance(select_layers, list) or not 1 <= len(select_layers) <= 1024
            or not all(isinstance(name, str) and 1 <= len(name) <= 1024 for name in select_layers)
            or len(set(select_layers)) != len(select_layers)):
        _refuse('Select 1 to 1024 distinct layer names.')
    selected = set(select_layers)
    missing = selected - {_layer(t.name) for t in here + there}
    if missing:
        _refuse(f'No layer named {min(missing)!r} in either weights file.')
    return [t for t in here if _layer(t.name) in selected], [t for t in there if _layer(t.name) in selected]


def _ranges(size, cap):
    """Half-open ranges of flat values. Spread at most sixteen blocks over the entire tensor."""
    if cap is None or size <= cap:
        return [[0, size]]
    if cap == 1:
        return [[size // 2, size // 2 + 1]]
    blocks = min(16, cap)
    ranges = []
    for i in range(blocks):
        gap = i * (size - cap) // (blocks - 1)
        ranges.append([i * cap // blocks + gap, (i + 1) * cap // blocks + gap])
    return ranges


@inside.reading
def weights_compare(product, *, path, other, other_path, select_layers=None, sample_per_tensor=None):
    """Compare a pair of files or indexed models with explicit, reproducible coverage."""
    return _compare(product, path, other, other_path, select_layers, sample_per_tensor, STREAM_VALUES)


@inside.reading
def scan_weights(product, *, path, other, other_path, select_layers=None, engine='python'):
    """Explicit local scan of all matched values. Never available through the served operation."""
    if engine not in ('python', 'numpy', 'exact'):
        _refuse('Choose python, numpy or exact for the weight scan.')
    for address in (path, other_path):
        inside_archive.address_parts(address)
        if '!' in address or not address.lower().endswith(('.safetensors', inside_shards.SUFFIX)):
            raise ProjectError('A weight scan requires direct SafeTensors files or indexes.', 'unsupported')
    if engine == 'exact':
        result = _compare(product, path, other, other_path, select_layers, None, SCAN_VALUES, exact=True)
        return dict(format='tuldok_weight_identity_v1', engine=engine, **result)
    np = None
    if engine == 'numpy':
        try:
            import numpy as np
        except ImportError as error:
            raise ProjectError('The numpy engine needs NumPy in the Tuldok interpreter.', 'not-ready') from error
    with np.errstate(all='ignore') if np is not None else nullcontext():
        result = _compare(product, path, other, other_path, select_layers, None, SCAN_VALUES, np)
    return dict(format='tuldok_weight_scan_v1', engine=engine, **result)


def _compare(product, path, other, other_path, select_layers, sample_per_tensor, stream_limit, np=None, *, exact=False):
    left, right = _weights_place(product, path), _weights_place(other, other_path)
    direct = all(place.path and place.name.lower().endswith(('.safetensors', inside_shards.SUFFIX))
                 for place in (left, right))
    if sample_per_tensor is not None:
        if type(sample_per_tensor) is not int or not 1 <= sample_per_tensor <= 150_000_000:
            _refuse('sample_per_tensor must be an integer from 1 to 150000000.')
        if not direct:
            raise ProjectError('Sampling needs direct SafeTensors files or indexes on both sides.', 'unsupported')
    inputs = _Inputs()
    all_here = _all_tensors(product, left, path, inputs)
    all_there = _all_tensors(other, right, other_path, inputs)
    here, selected_there = _selection(all_here, all_there, select_layers)
    there = {tensor.name: tensor for tensor in selected_there}
    names_here = {tensor.name for tensor in here}
    compared, reshaped, unread = [], [], []
    for tensor in here:
        match = there.get(tensor.name)
        if match is None:
            continue
        if tensor.header.shape != match.header.shape:
            reshaped.append({'array': tensor.name, 'shape': tensor.header.shape, 'other_shape': match.header.shape})
        elif (tensor.header.kind is None or match.header.kind is None
              or (exact and tensor.header.descr != match.header.descr)):
            unread.append({'array': tensor.name, 'dtype': tensor.header.dtype, 'other_dtype': match.header.dtype})
        else:
            compared.append((tensor, match))
    counts = [tensor.header.count for tensor, _ in compared]
    values = 2 * sum(min(n, sample_per_tensor) if sample_per_tensor else n for n in counts)
    limit = stream_limit if direct else COMPARE_VALUES
    if values > limit:
        remedy = ' Select layers or request a sample.' if direct and not exact else ' Select fewer layers.'
        raise ProjectError(f'Comparing {path} with {other_path} reads {values} values; at most {limit} '
                           f'are read.{remedy}', 'too-large')
    if exact:
        rows, total = _exact_tensors(compared, inputs)
    else:
        rows, total = _compare_tensors(compared, path, other_path, inputs if direct else None, sample_per_tensor, np)
    inputs.verify()
    sampled = sum(n > sample_per_tensor for n in counts) if sample_per_tensor else 0
    covered = bool(total['parameters']) and not sampled and len(rows) == len(here) == len(there)
    coverage = {'here_parameters': sum(t.header.count for t in all_here),
                'other_parameters': sum(t.header.count for t in all_there),
                'selected_here_parameters': sum(t.header.count for t in here),
                'selected_other_parameters': sum(t.header.count for t in selected_there),
                'compared_parameters': total['parameters'], 'here_tensors': len(all_here),
                'other_tensors': len(all_there), 'compared_tensors': len(rows),
                'select_layers': select_layers, 'sample_per_tensor': sample_per_tensor,
                'sampled_tensors': sampled, 'selection_complete': covered,
                'complete': covered and len(rows) == len(all_here) == len(all_there)}
    if exact:
        total['identical'] = total['changed_tensors'] == 0 if covered else None
    # Both numerical engines compare in float64. Adjacent 64-bit integers can round to the same value.
    elif any(t.header.kind in ('i', 'u') and t.header.itemsize == 8 for pair in compared for t in pair):
        coverage['wide_integers'] = True
    source = {'run': product.run_id, 'path': path, 'other_run': other.run_id, 'other_path': other_path}
    return {'tensors': rows, 'total': total, 'coverage': coverage, 'source': source,
            'only_here': [tensor.name for tensor in here if tensor.name not in there],
            'only_there': [name for name in there if name not in names_here],
            'reshaped': reshaped, 'unread': unread}


def _identical_bytes(here, there, size):
    identical = True
    while size:
        take = min(size, _PIECE)
        a, b = here.read(take), there.read(take)
        if len(a) != take or len(b) != take:
            raise ProjectError('Short read during exact weight comparison.', 'stale')
        if a != b:
            identical = False
        size -= take
    return identical


def _exact_tensors(compared, inputs):
    """Compare storage bytes by name. Keep at most two files open even across many shards."""
    rows = []
    for (left, right), group in groupby(compared, key=lambda pair: (pair[0].place, pair[1].place)):
        with inputs.stream(left) as a, inputs.stream(right) as b:
            for tensor, other in group:
                a.seek(tensor.header.offset)
                b.seek(other.header.offset)
                count = tensor.header.count
                equal = _identical_bytes(a, b, count * tensor.header.itemsize)
                rows.append(dict(array=tensor.name, parameters=count, identical=equal))
    return rows, dict(parameters=sum(row['parameters'] for row in rows),
                      changed_tensors=sum(not row['identical'] for row in rows))


def _parallel_pieces(compared):
    if sum(t.header.count for t, _ in compared if t.header.count >= 2 * _PIECE) < 8_000_000:
        return False
    try:
        return len(os.sched_getaffinity(0)) >= 2
    except (AttributeError, OSError):
        return False


def _halves(work):
    """Split one full scan on an existing piece boundary, including a single large tensor."""
    remaining = sum(t.header.count for t, _, _ in work) // 2
    for i, (tensor, match, ranges) in enumerate(work):
        count = tensor.header.count
        if remaining >= count:
            remaining -= count
            continue
        cut = (remaining + _PIECE // 2) // _PIECE * _PIECE
        if cut == 0:
            return work[:i], work[i:]
        if cut >= count:
            return work[:i+1], work[i+1:]
        return (work[:i] + [(tensor, match, [[0, cut]])],
                [(tensor, match, [[cut, count]])] + work[i+1:])
    return work, []


def _compare_tensors(compared, path, other_path, inputs, cap, np):
    work = [(t, m, _ranges(t.header.count, cap)) for t, m in compared]
    args = path, other_path, inputs, np
    if np is not None and cap is None and _parallel_pieces(compared):
        from concurrent.futures import ThreadPoolExecutor
        before, after = _halves(work)
        with ThreadPoolExecutor(1, thread_name_prefix='tuldok-weights') as pool:
            try:
                pending = pool.submit(_measure_tensors, before, *args, worker=True)
            except RuntimeError:
                totals = _measure_tensors(work, *args)
            else:
                tail = _measure_tensors(after, *args)
                totals = pending.result()
                if len(before) + len(after) > len(work):
                    # Only the crossing tensor can have two partial sums.
                    totals[-1].merge(tail.pop(0))
                totals.extend(tail)
    else:
        totals = _measure_tensors(work, *args)
    rows, everything = [], _Sums()
    for (tensor, _, ranges), sums in zip(work, totals, strict=True):
        row = {'array': tensor.name, **sums.result()}
        if sums.parameters < tensor.header.count:
            row.update(ranges=ranges, full_parameters=tensor.header.count)
        rows.append(row)
        everything.merge(sums)
    return rows, everything.result()


def _measure_tensors(work, path, other_path, inputs, np, *, worker=False):
    totals = []
    if np is not None:
        largest = max((t.header.count for t, _, _ in work), default=0)
        pieces = _NumpyPieces(np, min(_PIECE, largest))
    for tensor, match, ranges in work:
        logical = tensor.header.fortran != match.header.fortran
        sums = _Sums()
        with (inputs.stream(tensor.place) if inputs else nullcontext()) as a, (
                inputs.stream(match.place) if inputs else nullcontext()) as b:
            read_here = _reader(tensor, f'{path} {tensor.name}', logical, a, np)
            read_there = _reader(match, f'{other_path} {match.name}', logical, b, np)
            for begin, end in ranges:
                for first in range(begin, end, _PIECE):
                    taken = min(_PIECE, end - first)
                    left, right = read_here(first, taken), read_there(first, taken)
                    if np is None:
                        sums.add(left, right)
                        continue
                    args = left, right, tensor.header.descr, match.header.descr, taken
                    if worker:
                        sums.merge(pieces.partial(*args))
                    else:
                        pieces.add(sums, *args)
        totals.append(sums)
    return totals


# ------------------------------------------------------------------ tiles

def _refuse(message):
    raise ProjectError(message, 'invalid')


@inside.reading
def array_tiles(product, *, path, array=None, across=None, axes=None, index=None, first=0, most=16):
    """Tiles of two axes of an array, one per position along the axis across, from first, at most most of them."""
    blob, header, label = inside.array_at(product, path, array)
    inside_arrays.check_length(blob, header, label)
    shape, ndim = header.shape, len(header.shape)
    if ndim < 3:
        _refuse(f'{label} has {ndim} axes; tiles need three or more (read it with array_slice).')
    if axes is None:
        axes = [axis for axis in range(ndim) if axis != across][-2:]
    if len(axes) != 2 or axes[0] == axes[1] or not all(0 <= axis < ndim for axis in axes):
        _refuse(f'axes must be two different axes of the {ndim} of {label}.')
    if across is None:
        across = next(axis for axis in range(ndim) if axis not in axes)
    if not 0 <= across < ndim or across in axes:
        _refuse(f'across must be an axis of {label} that is not drawn.')
    if index is None:
        index = [size // 2 for size in shape]
    if len(index) != ndim:
        _refuse(f'index must give one position for each of the {ndim} axes of {label}.')
    index = list(index)
    size = shape[across]
    if size and not 0 <= first < size:
        _refuse(f'first ({first}) is outside axis {across} of {label}, which has {size}.')
    count = max(0, min(most, TILES_MOST, size - first))
    index[across] = first if size else 0
    rows = columns = stride = 0
    values = []
    for tile in range(count):
        index[across] = first + tile
        _, _, rows, columns, stride, drawn = inside_arrays.slice_values(blob, header, label, axes=list(axes),
                                                                        index=index, most=TILE_SIDE)
        values.extend(drawn)
    index[across] = first if size else 0
    if not count:
        stride = max(1, math.ceil(shape[axes[0]] / TILE_SIDE), math.ceil(shape[axes[1]] / TILE_SIDE))
        rows, columns = math.ceil(shape[axes[0]] / stride), math.ceil(shape[axes[1]] / stride)
    low, high, nonfinite = inside_arrays.finite_range(values)
    return {'shape': shape, 'dtype': header.dtype, 'across': across, 'axes': list(axes), 'index': index,
            'first': first, 'tiles': count, 'rows': rows, 'columns': columns, 'stride': stride,
            'values_f32': inside_arrays.float32_base64(values), 'min': low, 'max': high, 'nonfinite': nonfinite}
