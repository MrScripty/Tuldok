"""A model's weights, layer by layer (docs/plans/definition-first-projects/spec-d2.md, slice D2a).

The readers are tested on files the tests write with the standard library
(NPY and safetensors with struct and json, NPZ with zipfile) and need no
database: a Product is given the outputs its products row would record. The
operations need one and run only when TULDOK_DATABASE_URL names a disposable
cluster: they adopt products for recipes/fit-a (as test_tuldok_project_inside
does for datasets/numbers) and write their fixture files into the output
directory. No GPU is used.
"""
import builtins
import hashlib
from importlib import metadata
import importlib.util
import json
import math
import os
from pathlib import Path
import shutil
import struct
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import agent_api  # noqa: E402
from tuldok_project import adoption, inside, inside_archive, inside_weights, local, operations, store  # noqa: E402
from tuldok_project.service import Service  # noqa: E402
import test_tuldok_project_builds as builds_base  # noqa: E402
from test_tuldok_project_inside import OWNER, f32, floats, npy, zip_bytes  # noqa: E402

WEIGHTS = ('weights', 'weights_compare', 'array_tiles')
# safetensors type -> (struct code, NPY descr)
TYPES = {'F16': ('e', '<f2'), 'F32': ('f', '<f4'), 'F64': ('d', '<f8'), 'I8': ('b', '|i1'), 'I16': ('h', '<i2'),
         'I32': ('i', '<i4'), 'I64': ('q', '<i8'), 'U8': ('B', '|u1'), 'U16': ('H', '<u2'), 'U32': ('I', '<u4'),
         'U64': ('Q', '<u8'), 'BOOL': ('?', '|b1')}


def _flat(shape, value):
    """The values of value(index) over shape, in C order."""
    indexes = [()]
    for size in shape:
        indexes = [index + (position,) for index in indexes for position in range(size)]
    return [value(index) for index in indexes]


def safetensors(tensors, *, metadata=None):
    """The bytes of a safetensors file of [(name, dtype, shape, raw bytes)], in that order."""
    header, data = {}, b''
    if metadata is not None:
        header['__metadata__'] = metadata
    for name, dtype, shape, raw in tensors:
        header[name] = {'dtype': dtype, 'shape': list(shape), 'data_offsets': [len(data), len(data) + len(raw)]}
        data += raw
    text = json.dumps(header).encode()
    text += b' ' * ((-len(text)) % 8)
    return struct.pack('<Q', len(text)) + text + data


def packed(dtype, values):
    return struct.pack('<' + TYPES[dtype][0] * len(values), *values)


def f4(shape, value):
    """(raw little-endian float32 bytes, the values as float32) of value over shape."""
    values = [f32(item) for item in _flat(shape, value)]
    return packed('F32', values), values


def npz(arrays):
    """An .npz of {name: (shape, value)} in float32, members in the order given."""
    return zip_bytes({name + '.npy': npy(shape, '<f4', value) for name, (shape, value) in arrays.items()})


def norm(values):
    return math.sqrt(math.fsum(value * value for value in values))


class ReaderCase(unittest.TestCase):

    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = os.path.realpath(directory.name)
        inside_archive.forget_members()
        inside.forget_indexes()
        self.product = inside.Product('run-1', self.root)

    def write(self, address, data):
        path = Path(self.root, address)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        return path

    def refused(self, code, call, *arguments, **options):
        with self.assertRaises(store.ProjectError) as caught:
            call(*arguments, **options)
        self.assertEqual(caught.exception.code, code, str(caught.exception))
        return caught.exception


# ------------------------------------------------------------------ safetensors

class SafeTensors(ReaderCase):

    def test_every_type_reads_as_the_same_values_in_an_npz(self):
        tensors, arrays = [], {}
        for dtype, (code, descr) in TYPES.items():
            if dtype == 'BOOL':
                value = lambda index: (index[0] + index[1]) % 2 == 0  # noqa: E731
            elif dtype[0] == 'F':
                value = lambda index: index[0] * 1.5 - index[1]  # noqa: E731
            elif dtype[0] == 'I':
                value = lambda index: index[0] * 7 - index[1] * 9  # noqa: E731
            else:
                value = lambda index: index[0] * 7 + index[1]  # noqa: E731
            tensors.append((f'layer.{dtype.lower()}', dtype, (3, 4), packed(dtype, _flat((3, 4), value))))
            arrays[f'layer.{dtype.lower()}.npy'] = npy((3, 4), descr, value)
        tensors.append(('layer.bf16', 'BF16', (2, 2), b'\x00' * 8))
        self.write('model.safetensors', safetensors(tensors, metadata={'format': 'pt'}))
        self.write('model.npz', zip_bytes(arrays))
        listed = inside.inside(self.product, path='model.safetensors')
        by_name = {entry['array']: (entry['shape'], entry['dtype'], entry['type']) for entry in listed['entries']}
        self.assertEqual(by_name['layer.bf16'], ([2, 2], 'BF16', 'array'))
        reference = {entry['array']: (entry['shape'], entry['dtype'], entry['type'])
                     for entry in inside.inside(self.product, path='model.npz')['entries']}
        self.assertEqual({name: item for name, item in by_name.items() if name != 'layer.bf16'}, reference)
        for dtype in TYPES:
            name = f'layer.{dtype.lower()}'
            with self.subTest(dtype):
                for call, options in ((inside.array_slice, {}), (inside.array_slice, {'axes': [1, 0], 'index': [0, 0]}),
                                      (inside.array_summary, {'bins': 8})):
                    self.assertEqual(call(self.product, path='model.safetensors', array=name, **options),
                                     call(self.product, path='model.npz', array=name, **options))
        self.assertEqual(inside.array_slice(self.product, path='model.safetensors',
                                            array='layer.bf16')['max'], 0.0)
        self.refused('not-found', inside.array_slice, self.product, path='model.safetensors', array='nothing')
        self.refused('invalid', inside.array_slice, self.product, path='model.safetensors')
        root = {entry['name']: (entry['type'], entry['kind']) for entry in inside.inside(self.product)['entries']}
        self.assertEqual(root['model.safetensors'], ('archive', 'array'))
        record = inside.record(self.product, 'model.safetensors')
        self.assertEqual(record['content']['arrays'][0]['array'], 'layer.f16')   # the order of the header

    def test_damaged_headers_are_refused(self):
        raw, _ = f4((2, 2), lambda index: 1.0)
        good = safetensors([('w', 'F32', (2, 2), raw)])
        length = struct.unpack('<Q', good[:8])[0]
        header = json.loads(good[8:8 + length])

        def with_header(changed):
            text = json.dumps(changed).encode()
            text += b' ' * ((-len(text)) % 8)
            return struct.pack('<Q', len(text)) + text + raw
        cases = {
            'long.safetensors': struct.pack('<Q', len(good) * 10) + good[8:],
            'huge.safetensors': struct.pack('<Q', 1 << 40) + good[8:],
            'outside.safetensors': with_header({'w': {**header['w'], 'data_offsets': [0, 4000]}}),
            'overlap.safetensors': with_header({'w': {**header['w'], 'data_offsets': [-8, 8]}}),
            'reversed.safetensors': with_header({'w': {**header['w'], 'data_offsets': [16, 0]}}),
            'mismatch.safetensors': with_header({'w': {**header['w'], 'shape': [3, 3]}}),
            'notjson.safetensors': struct.pack('<Q', 8) + b'{"w": [1' + raw,
            'short.safetensors': b'\x01\x02',
        }
        for name, data in cases.items():
            self.write(name, data)
            with self.subTest(name):
                self.refused('unsupported', inside.inside, self.product, path=name)
                self.refused('unsupported', inside.array_slice, self.product, path=name, array='w')
                files = inside_weights.weights(inside.Product('run-1', self.root, outputs={
                    'weights': {'path': name, 'role': 'weights', 'bytes': len(data)}}))['files']
                self.assertEqual([(item['readable'], item['reason'][:20]) for item in files],
                                 [(False, 'It could not be read')])
        self.write('fine.safetensors', good)
        self.assertEqual(inside.array_summary(self.product, path='fine.safetensors', array='w')['mean'], 1.0)


# ------------------------------------------------------------------ weights

class Weights(ReaderCase):

    def product_with(self, outputs):
        return inside.Product('run-1', self.root, outputs=outputs)

    def test_layers_grouped_in_file_order_with_parameter_counts(self):
        arrays = {'encoder.1.weight': ((4, 3), lambda index: 1.0), 'encoder.1.bias': ((4,), lambda index: 0.0),
                  'head.weight': ((2, 4), lambda index: 2.0), 'scale': ((1,), lambda index: 1.0),
                  'encoder.0.weight': ((3, 3, 3), lambda index: 1.0)}
        self.write('weights.npz', npz(arrays))
        self.write('notes.txt', b'not weights')
        self.write('model-final.safetensors', safetensors([('b.weight', 'F32', (2,), f4((2,), lambda i: 1.0)[0]),
                                                           ('a.weight', 'F32', (3,), f4((3,), lambda i: 1.0)[0]),
                                                           ('b.bias', 'BF16', (5,), b'\x00' * 10)]))
        self.write('other.npz', npz({'x': ((2,), lambda index: 1.0)}))   # no weight or model in its name
        self.write('initial-weights.npz', npz({'scale': ((1,), lambda index: 0.0)}))
        files = inside_weights.weights(self.product)['files']
        self.assertEqual([(item['path'], item['output'], item['readable'], item['starts_from']) for item in files],
                         [('model-final.safetensors', None, True, None),
                          ('weights.npz', None, True, 'initial-weights.npz')])
        found = files[1]
        self.assertEqual(found['parameters'], 12 + 4 + 8 + 1 + 27)
        self.assertEqual((found['tensors'], found['reason'], found['bytes']),
                         (5, None, os.path.getsize(Path(self.root, 'weights.npz'))))
        self.assertEqual([(layer['name'], layer['parameters'], [tensor['name'] for tensor in layer['tensors']])
                          for layer in found['layers']],
                         [('encoder.1', 16, ['weight', 'bias']), ('head', 8, ['weight']), ('scale', 1, ['scale']),
                          ('encoder.0', 27, ['weight'])])
        self.assertEqual(found['layers'][0]['tensors'][0],
                         {'array': 'encoder.1.weight', 'name': 'weight', 'shape': [4, 3], 'dtype': 'float32',
                          'parameters': 12})
        safe = files[0]
        self.assertEqual([(layer['name'], [tensor['dtype'] for tensor in layer['tensors']])
                          for layer in safe['layers']],
                         [('b', ['float32', 'BF16']), ('a', ['float32'])])
        self.assertEqual(safe['parameters'], 10)
        with mock.patch.object(inside_weights, 'TENSORS', 2):
            limited = inside_weights.weights(self.product)['files'][1]
        self.assertEqual((limited['tensors'], sum(len(layer['tensors']) for layer in limited['layers'])), (5, 2))

    def test_a_declared_output_comes_first_and_a_directory_gives_its_files(self):
        self.write('weights.npz', npz({'w': ((2,), lambda index: 1.0)}))   # found by name only without outputs
        self.write('checkpoints/last.safetensors', safetensors([('w', 'F32', (2,), f4((2,), lambda i: 1.0)[0])]))
        self.write('checkpoints/initial-last.safetensors',
                   safetensors([('w', 'F32', (2,), f4((2,), lambda i: 0.0)[0])]))
        self.write('checkpoints/readme.txt', b'x')
        self.write('fit.npz', npz({'w': ((3,), lambda index: 1.0)}))
        outputs = {'model': {'path': 'fit.npz', 'role': 'weights', 'bytes': 1},
                   'history': {'path': 'checkpoints', 'role': 'weights', 'bytes': 1},
                   'results': {'path': 'weights.npz', 'role': 'results', 'bytes': 1},
                   'gone': {'path': 'missing.npz', 'role': 'weights', 'bytes': 1}}
        files = inside_weights.weights(self.product_with(outputs))['files']
        self.assertEqual([(item['path'], item['output'], item['readable'], item['starts_from']) for item in files],
                         [('fit.npz', 'model', True, None),
                          ('checkpoints/last.safetensors', 'history', True, 'checkpoints/initial-last.safetensors'),
                          ('missing.npz', 'gone', False, None)])
        self.assertEqual((files[0]['parameters'], files[2]['bytes'], files[2]['reason']),
                         (3, None, 'The file is not in the product.'))
        declared_json = self.product_with({'weights': {'path': 'weights.json', 'role': 'weights', 'bytes': 2}})
        self.write('weights.json', b'{}')
        [item] = inside_weights.weights(declared_json)['files']
        self.assertEqual((item['readable'], item['bytes']), (False, 2))
        self.assertIn('.npz and .safetensors', item['reason'])

    def test_a_pytorch_file_is_listed_and_never_opened(self):
        pickle = b'\x80\x04 a pickle that must not be read'
        self.write('model.pt', pickle)
        self.write('model.onnx', b'onnx')
        os.chmod(Path(self.root, 'model.pt'), 0)
        self.addCleanup(os.chmod, Path(self.root, 'model.pt'), 0o644)
        opened = []
        real_open, real_os_open = builtins.open, os.open

        def watch_open(file, *arguments, **options):
            opened.append(os.fspath(file) if not isinstance(file, int) else file)
            return real_open(file, *arguments, **options)

        def watch_os_open(path, *arguments, **options):
            opened.append(os.fspath(path))
            return real_os_open(path, *arguments, **options)
        with mock.patch('builtins.open', watch_open), mock.patch('os.open', watch_os_open):
            files = inside_weights.weights(self.product)['files']
        self.assertFalse([path for path in opened if str(path).endswith('model.pt')])
        self.assertEqual([(item['path'], item['readable'], item['bytes']) for item in files],
                         [('model.onnx', False, 4), ('model.pt', False, len(pickle))])
        self.assertIn('pickle', files[1]['reason'])
        self.assertIn('ONNX', files[0]['reason'])
        self.assertNotIn('layers', files[1])
        error = self.refused('unsupported', inside_weights.weights_compare, self.product, path='model.pt',
                             other=self.product, other_path='model.pt')
        self.assertIn('pickle', str(error))


# ------------------------------------------------------------------ compare

class Sharded(ReaderCase):
    index = 'model.safetensors.index.json'

    def setUp(self):
        super().setUp()
        self.a, self.b = 'model-00001-of-00002.safetensors', 'model-00002-of-00002.safetensors'
        self.mapping = {'block.1.weight': self.a, 'block.2.weight': self.b}
        self.manifest()
        self.write(self.a, safetensors([('block.1.weight', 'F32', [1], packed('F32', [0]))]))
        self.write(self.b, safetensors([('block.2.weight', 'F32', [1], packed('F32', [1]))]))
        self.initial = 'initial-' + self.index
        self.write(self.initial, json.dumps({'weight_map': dict.fromkeys(reversed(self.mapping),
                                                                        'initial-both.safetensors')}).encode())
        self.write('initial-both.safetensors', safetensors([(name, 'F16', [1], packed('F16', [0]))
                                                            for name in self.mapping]))

    def manifest(self, size=8):
        self.write(self.index, json.dumps(dict(metadata=dict(total_size=size), weight_map=self.mapping)).encode())

    def compare(self):
        return inside_weights.weights_compare(self.product, path=self.index, other=self.product, other_path=self.initial)

    def scan(self, **kwargs):
        return inside_weights.scan_weights(self.product, path=self.index, other=self.product,
                                           other_path=self.initial, **kwargs)

    def test_exact_scan_keeps_identity_separate_from_numeric_equality(self):
        mixed = self.scan(engine='exact')
        self.assertIsNone(mixed['total']['identical'])
        self.assertFalse(mixed['coverage']['complete'])
        self.assertEqual(len(mixed['unread']), 2)
        self.write('initial-both.safetensors', safetensors([
            (name, 'F32', [1], packed('F32', [0])) for name in reversed(self.mapping)]))
        result = self.scan(engine='exact')
        self.assertEqual(result['format'], 'tuldok_weight_identity_v1')
        self.assertTrue(result['coverage']['complete'])
        self.assertEqual(result['total'], dict(parameters=2, changed_tensors=1, identical=False))
        self.assertEqual([(r['array'], r['identical']) for r in result['tensors']],
                         [('block.1.weight', True), ('block.2.weight', False)])
        with mock.patch.object(inside_weights, 'SCAN_VALUES', 2):
            self.refused('too-large', self.scan, engine='exact')
            first = self.scan(engine='exact', select_layers=['block.1'])
            self.assertTrue(first['total']['identical'])
            self.assertTrue(first['coverage']['selection_complete'])
            self.assertFalse(first['coverage']['complete'])

        original = inside_weights._exact_tensors

        def replace(*args):
            value = original(*args)
            p = Path(self.root, self.b)
            self.write('changed', p.read_bytes()).replace(p)
            return value

        with mock.patch.object(inside_weights, '_exact_tensors', replace):
            self.refused('stale', self.scan, engine='exact')

    def test_explicit_local_scan_has_a_separate_bounded_read_budget(self):
        with mock.patch.object(inside_weights, 'STREAM_VALUES', 2):
            self.refused('too-large', self.compare)
            scan = self.scan()
        self.assertEqual(scan['engine'], 'python')
        self.assertEqual(scan['format'], 'tuldok_weight_scan_v1')
        self.assertTrue(scan['coverage']['complete'])
        self.assertEqual(scan['total']['difference_norm'], 1)
        with mock.patch.object(inside_weights, 'SCAN_VALUES', 2):
            with mock.patch.object(inside_weights, '_reader', side_effect=AssertionError):
                self.refused('too-large', self.scan)
            result = self.scan(select_layers=['block.2'])
            self.assertEqual(result['total']['parameters'], 1)
            self.assertTrue(result['coverage']['selection_complete'])
            self.assertFalse(result['coverage']['complete'])
        self.refused('invalid', self.scan, engine='auto')
        with mock.patch.dict(sys.modules, {'numpy': None}):
            self.refused('not-ready', self.scan, engine='numpy')
            self.assertEqual(self.scan()['total'], scan['total'])
        for path in ['x.npz', 'model.pt', 'data.zip!a.safetensors']:
            self.write(path.split('!')[0], b'not a model')
            self.refused('unsupported', inside_weights.scan_weights, self.product, path=path,
                         other=self.product, other_path=self.index)

    @unittest.skipUnless(importlib.util.find_spec('numpy'), 'Optional NumPy engine')
    def test_numpy_scan_checks_mixed_shards_and_replacement(self):
        result = self.scan(engine='numpy')
        self.assertEqual(result['total'], self.compare()['total'])
        self.assertEqual(result['engine'], 'numpy')
        original = inside_weights._compare_tensors

        def replace(*args, **kwargs):
            value = original(*args, **kwargs)
            p = Path(self.root, self.b)
            self.write('new', p.read_bytes()).replace(p)
            return value

        with mock.patch.object(inside_weights, '_compare_tensors', replace):
            self.refused('stale', self.scan, engine='numpy')

    @unittest.skipUnless(importlib.util.find_spec('numpy'), 'Optional NumPy engine')
    def test_numpy_scratch_is_bounded_across_mixed_blocks_and_partial_tail(self):
        import numpy as np

        block = 65536
        n = 3 * block + 3
        # Extend the two sides independently. A change at the last value of
        # a block must survive a later unchanged block and a short tail.
        left = np.ones(n, dtype='<f4')
        right = np.ones(n, dtype='<f2')
        right[block-1] = -4
        right[block] = 3
        right[-1] = 2
        encoded = (left.view('<u4') >> 16).astype('<u2').tobytes()
        worker = inside_weights._NumpyPieces(np, 262144)
        arrays = [a for a in vars(worker).values() if isinstance(a, np.ndarray)]
        self.assertLessEqual(sum(a.nbytes for a in arrays), 2 << 20)
        report = worker.partial(encoded, right.tobytes(), 'BF16', '<f2', n).result()
        self.assertEqual(report['parameters'], n)
        self.assertEqual(report['norm'], math.sqrt(n))
        self.assertEqual(report['other_norm'], math.sqrt(n+26))
        self.assertEqual(report['largest_change'], 5)
        self.assertEqual(report['difference_norm'], math.sqrt(30))
        self.assertAlmostEqual(report['cosine'], (n-2) / math.sqrt(n*(n+26)))
        right[block+2] = np.nan
        right[-1] = np.inf
        report = worker.partial(encoded, right.tobytes(), 'BF16', '<f2', n).result()
        self.assertEqual(report['nonfinite'], 2)
        self.assertEqual(report['norm'], math.sqrt(n))
        for key in ('difference_norm', 'other_norm', 'largest_change', 'cosine'):
            self.assertIsNone(report[key])

    @unittest.skipUnless(importlib.util.find_spec('numpy'), 'Optional NumPy engine')
    def test_numpy_scan_reuses_only_identical_finite_pieces(self):
        import numpy as np

        def compare(dtype, left, right, other_type=None):
            for filename, kind, values in [('a', dtype, left), ('b', other_type or dtype, right)]:
                self.write(filename + '.safetensors',
                           safetensors([('w', kind, [len(values)], packed(kind, values))]))
            with mock.patch.object(inside_weights, '_PIECE', 3):
                return inside_weights.scan_weights(self.product, path='a.safetensors', other=self.product,
                                                   other_path='b.safetensors', engine='numpy')['total']

        with mock.patch.object(np, 'sum', wraps=np.sum) as reduce:
            same = compare('F32', [1, 2, 3], [1, 2, 3])
            self.assertEqual(reduce.call_count, 1)
        self.assertEqual(same['norm'], math.sqrt(14))
        self.assertEqual(same['cosine'], 1)
        self.assertEqual(same['difference_norm'], 0)
        moved = compare('F16', [1, 2, 3, 4, 5, 6, 7], [1, 2, 3, 4, 6, 6, 9])
        self.assertEqual(moved['difference_norm'], math.sqrt(5))
        self.assertEqual(moved['largest_change'], 2)
        # Equal bytes across different types need independent decoding.
        mixed = compare('I32', [1065353216], [1], 'F32')
        self.assertEqual(mixed['difference_norm'], 1065353215)
        for value in (math.inf, -math.inf, math.nan):
            bad = compare('F32', [value], [value])
            self.assertEqual(bad['nonfinite'], 2)
            self.assertIsNone(bad['difference_norm'])
            self.assertIsNone(bad['largest_change'])
        huge = compare('F64', [1e200], [1e200])
        self.assertIsNone(huge['norm'])
        self.assertEqual(huge['nonfinite'], 0)
        self.assertEqual(huge['difference_norm'], 0)

    @unittest.skipUnless(importlib.util.find_spec('numpy'), 'Optional NumPy engine')
    def test_equal_piece_norms_use_float64_across_storage_types(self):
        items = []
        for kind in TYPES:
            # Squaring 100 in a byte or 1024 in half precision would overflow.
            values = [0, 1] if kind == 'BOOL' else [100, 1024 if kind.startswith('F') else 100]
            items.append((kind, kind, [2], packed(kind, values)))
        items.append(('brain', 'BF16', [2], struct.pack('<2H', 0x4000, 0xc000)))
        items.append(('tail', 'BF16', [1], struct.pack('<H', 0x4080)))
        self.write('all.safetensors', safetensors(items))
        args = dict(path='all.safetensors', other=self.product, other_path='all.safetensors')
        expected = inside_weights.scan_weights(self.product, **args)
        got = inside_weights.scan_weights(self.product, engine='numpy', **args)
        self.assertEqual(got, dict(expected, engine='numpy'))
        self.assertTrue(got['coverage']['complete'])

    def test_change_only_in_last_shard_across_different_partitions(self):
        result = self.compare()
        self.assertTrue(result['coverage']['complete'])
        self.assertEqual(result['total']['parameters'], 2)
        self.assertEqual(result['total']['difference_norm'], 1)
        self.assertEqual([(r['array'], r['difference_norm']) for r in result['tensors']],
                         [('block.1.weight', 0), ('block.2.weight', 1)])
        single = inside_weights.weights_compare(self.product, path='initial-both.safetensors',
                                                other=self.product, other_path=self.index)
        self.assertEqual(single['total']['difference_norm'], 1)
        listed = inside_weights.weights(self.product)['files']
        self.assertEqual([entry['path'] for entry in listed], [self.index])
        item = listed[0]
        self.assertEqual((item['parameters'], item['shards'], item['starts_from']), (2, 2, self.initial))
        self.assertEqual(item['bytes'], sum(Path(self.root, f).stat().st_size for f in [self.a, self.b, self.index]))
        self.assertEqual(inside.array_summary(self.product, path=self.index, array='block.2.weight')['mean'], 1)
        self.refused('not-found', inside.array_summary, self.product, path=self.index, array='unknown')
        from tuldok_project import inside_graph
        self.assertEqual(inside_graph._readable_weights(self.product, None), self.index)

    def test_no_fallback_to_first_piece_of_a_broken_index(self):
        Path(self.root, self.b).unlink()
        from tuldok_project import inside_graph
        error = self.refused('not-found', self.compare)
        self.assertIn(self.b, str(error))
        self.assertFalse(inside_weights.weights(self.product)['files'][0]['readable'])
        self.refused('unsupported', inside_graph._readable_weights, self.product, None)
        self.refused('not-found', inside.array_summary, self.product, path=self.index, array='block.1.weight')

    def test_replaced_shard_or_index_cannot_publish_a_mixed_comparison(self):
        compare = inside_weights._compare_tensors
        for path in (self.a, self.b, self.index):
            def replace_after_read(*args):
                result = compare(*args)
                self.write('replacement', Path(self.root, path).read_bytes()).replace(Path(self.root, path))
                return result
            with self.subTest(path=path), mock.patch.object(inside_weights, '_compare_tensors', replace_after_read):
                self.assertIn(path, str(self.refused('stale', self.compare)))

    def test_inconsistent_inventory(self):
        self.manifest(4)
        self.assertIn('total_size', str(self.refused('unsupported', self.compare)))
        self.mapping['block.2.weight'] = self.a
        self.manifest()
        self.assertIn(self.a, str(self.refused('unsupported', self.compare)))
        self.mapping['block.2.weight'] = self.b
        self.manifest()
        self.write(self.b, safetensors([('block.2.weight', 'F32', [1], packed('F32', [1])),
                                        ('spare', 'F32', [1], packed('F32', [0]))]))
        self.assertIn('spare', str(self.refused('unsupported', self.compare)))

    def test_index_never_follows_indirect_or_non_tensor_paths(self):
        for path in ('../else.safetensors', '/else.safetensors', 'missing.pt', 'archive!a.safetensors',
                     'nested/one.safetensors', r'nested\one.safetensors', 'C:a.safetensors', None):
            with self.subTest(path=path):
                self.mapping['block.2.weight'] = path
                self.manifest()
                self.assertIn('sibling', str(self.refused('unsupported', self.compare)))
        self.mapping['block.2.weight'] = 'alias.safetensors'
        self.manifest()
        Path(self.root, 'alias.safetensors').symlink_to(self.b)
        self.assertIn('link', str(self.refused('unsupported', self.compare)))

    def test_duplicate_keys_and_intersecting_extents(self):
        manifest = Path(self.root, self.index).read_bytes()
        self.write(self.index, b'{"weight_map":{},' + manifest[1:])
        self.assertIn('duplicate', str(self.refused('unsupported', self.compare)))
        self.manifest()
        entry = b'{"dtype":"F32","shape":[1],"data_offsets":[0,4]}'
        for key, diagnostic in [(b'block.2.weight', 'duplicate'), (b'collision', 'overlap')]:
            header = b'{"block.2.weight":' + entry + b',"' + key + b'":' + entry + b'}'
            self.write(self.b, struct.pack('<Q', len(header)) + header + bytes(4))
            self.assertIn(diagnostic, str(self.refused('unsupported', self.compare)))

    def test_shard_limits_are_aggregate(self):
        from tuldok_project import inside_shards
        for key in ('INDEX_BYTES', 'SHARDS', 'HEADER_BYTES', 'TENSORS'):
            with self.subTest(limit=key), mock.patch.object(inside_shards, key, 1):
                self.refused('too-large', self.compare)
        with mock.patch.object(inside_weights, 'STREAM_VALUES', 3):
            self.refused('too-large', self.compare)

    def test_only_selected_layers_charge_the_read_budget(self):
        args = dict(path=self.index, other=self.product, other_path=self.initial, select_layers=['block.2'])
        with mock.patch.object(inside_weights, 'STREAM_VALUES', 2):
            result = inside_weights.weights_compare(self.product, **args)
        self.assertEqual([row['array'] for row in result['tensors']], ['block.2.weight'])
        self.assertEqual(result['total']['difference_norm'], 1)
        self.assertEqual(result['coverage']['here_parameters'], 2)
        self.assertEqual(result['coverage']['selected_here_parameters'], 1)
        self.assertFalse(result['coverage']['complete'])
        self.assertTrue(result['coverage']['selection_complete'])
        self.assertEqual(result['coverage']['select_layers'], ['block.2'])
        self.assertEqual(result['only_there'], [])
        self.assertEqual(result['source']['other_path'], self.initial)
        for choice in (['block'], [], ['block.2'] * 2, 'block.2'):
            self.refused('invalid', inside_weights.weights_compare, self.product, **dict(args, select_layers=choice))

    def test_sample_exposes_positions_and_can_miss_a_difference(self):
        path = 'dense.safetensors'
        before = 'initial-' + path
        self.write(path, safetensors([('w', 'F32', [10], packed('F32', range(10)))]))
        values = list(range(10))
        values[5] = 100
        self.write(before, safetensors([('w', 'F16', [10], packed('F16', values))]))
        args = dict(path=path, other=self.product, other_path=before)
        full = inside_weights.weights_compare(self.product, **args)
        self.assertEqual(full['total']['difference_norm'], 95)
        with mock.patch.object(inside_weights, 'STREAM_VALUES', 8):
            short = inside_weights.weights_compare(self.product, **args, sample_per_tensor=4)
            self.refused('too-large', inside_weights.weights_compare, self.product, **args, sample_per_tensor=5)
        self.assertEqual(short['coverage']['sample_per_tensor'], 4)
        self.assertEqual(short['coverage']['sampled_tensors'], 1)
        self.assertFalse(short['coverage']['complete'])
        self.assertFalse(short['coverage']['selection_complete'])
        self.assertEqual(short['tensors'][0]['ranges'], [[0, 1], [3, 4], [6, 7], [9, 10]])
        self.assertEqual(short['total']['norm'], math.sqrt(126))
        self.assertEqual(short['total']['difference_norm'], 0)
        self.assertEqual(short, inside_weights.weights_compare(self.product, **args, sample_per_tensor=4))
        for cap in (-1, 0, 1.5, True):
            self.refused('invalid', inside_weights.weights_compare, self.product, **args, sample_per_tensor=cap)
        self.write('other.npz', npz({'w': ((10,), lambda i: i[0])}))
        self.refused('unsupported', inside_weights.weights_compare, self.product,
                     **dict(args, other_path='other.npz'), sample_per_tensor=4)

    def test_reported_sample_ranges_reproduce_the_statistic(self):
        values = list(range(143))
        self.write('values.safetensors', safetensors([('a', 'F32', [11, 13], packed('F32', values))]))
        self.write('offset.safetensors', safetensors([('a', 'F32', [11, 13], packed('F32', [1] * len(values)))]))
        for cap in [1, 2, 15, 16, 17, 63, 142, 143, 144]:
            got = inside_weights.weights_compare(self.product, path='values.safetensors', other=self.product,
                                                 other_path='offset.safetensors', sample_per_tensor=cap)
            row = got['tensors'][0]
            self.assertEqual(got['coverage']['complete'], cap >= len(values))
            positions = [i for start, end in row.get('ranges', [[0, len(values)]]) for i in range(start, end)]
            self.assertEqual(positions, sorted(set(positions)))
            self.assertEqual(len(positions), min(cap, len(values)))
            self.assertEqual(row['difference_norm'], math.sqrt(sum((values[i] - 1)**2 for i in positions)))


@unittest.skipUnless(importlib.util.find_spec('numpy'), 'Optional NumPy engine')
class ParallelScan(ReaderCase):
    def setUp(self):
        super().setUp()
        self.piece = mock.patch.object(inside_weights, '_PIECE', 2)
        self.piece.start()
        self.addCleanup(self.piece.stop)
        self.write('a.safetensors', safetensors([
            ('changed', 'BF16', [7], struct.pack('<7H', 0x4080, 0xc000, 0, 0, 0x4100, 0xc000, 0x4000)),
            ('nan', 'F32', [9], packed('F32', [math.nan, 0, 3, 4, 1, 2, 0, 0, 9])),
            ('short', 'F16', [1], packed('F16', [1]))]))
        self.right = self.write('b.safetensors', safetensors([
            ('changed', 'F16', [7], packed('F16', [2, 8, 0, 5, 1, 2, 3])),
            ('nan', 'F32', [9], packed('F32', [math.nan, 0, 3, 4, 8, 0, 0, 0, 9])),
            ('short', 'F16', [1], packed('F16', [2]))]))

    def scan(self):
        return inside_weights.scan_weights(self.product, path='a.safetensors', other=self.product,
                                           other_path='b.safetensors', engine='numpy')

    def test_same_order_tail_and_nonfinite_counts(self):
        import threading
        main = threading.get_ident()
        threads = []
        original = inside_weights._NumpyPieces.partial

        def trace(worker, *args):
            threads.append(threading.get_ident())
            return original(worker, *args)

        expected = self.scan()
        with mock.patch.object(inside_weights, '_parallel_pieces', return_value=True), \
                mock.patch.object(inside_weights._NumpyPieces, 'partial', trace):
            report = self.scan()
        self.assertEqual(report, expected)
        self.assertEqual(report['total']['nonfinite'], 2)
        self.assertEqual(report['total']['parameters'], 17)
        self.assertEqual(len(threads), 5)  # Seven values then two across the split.
        self.assertEqual(len(set(threads)), 1)
        self.assertNotIn(main, threads)

    def test_one_submission_splits_a_large_tensor_with_a_tail(self):
        from concurrent.futures import ThreadPoolExecutor
        import threading
        values = list(range(21))
        for name in ('a', 'b'):
            self.write(name+'.safetensors', safetensors([('x', 'F32', [21], packed('F32', values))]))
            values[9:12] = [-5, -6, -7]
        expected = self.scan()
        submit = ThreadPoolExecutor.submit
        submitted = []
        caller = threading.get_ident()
        readers = {}
        add = inside_weights._NumpyPieces.add

        def count(pool, *args, **kwargs):
            submitted.append(pool)
            return submit(pool, *args, **kwargs)

        def trace(worker, sums, left, *args):
            readers.setdefault(threading.get_ident(), []).extend(struct.iter_unpack('<f', left))
            return add(worker, sums, left, *args)

        with mock.patch.object(inside_weights, '_parallel_pieces', return_value=True), \
                mock.patch.object(ThreadPoolExecutor, 'submit', count), \
                mock.patch.object(inside_weights._NumpyPieces, 'add', trace):
            self.assertEqual(self.scan(), expected)
        self.assertEqual(len(submitted), 1)
        self.assertEqual(readers.pop(caller), [(i,) for i in range(10, 21)])
        self.assertEqual(list(readers.values()), [[(i,) for i in range(10)]])

    def test_short_read_in_either_half_refuses_the_comparison(self):
        import threading
        caller = threading.get_ident()
        read = inside_weights._reader
        for fail_caller in (True, False):
            def checked(tensor, label, logical, stream, np):
                if (threading.get_ident() == caller) == fail_caller:
                    stream = mock.Mock(wraps=stream)
                    stream.read.return_value = b''
                return read(tensor, label, logical, stream, np)

            with self.subTest(caller=fail_caller), mock.patch.object(inside_weights, '_reader', checked), \
                    mock.patch.object(inside_weights, '_parallel_pieces', return_value=True):
                self.refused('unsupported', self.scan)

    def test_all_split_boundaries_agree_with_serial_scan(self):
        for sizes in [(4, 4), (5, 5), (2, 9, 3), (1, 8, 2), (5, 1, 6), (9,), (13, 1), (1, 13)]:
            for side, dtype in [('a', 'F32'), ('b', 'F16')]:
                rows = []
                for index, n in enumerate(sizes):
                    values = [(-1)**i * (index + i + (side == 'b')) for i in range(n)]
                    rows.append((str(index), dtype, [n], packed(dtype, values)))
                self.write(side+'.safetensors', safetensors(rows))
            for piece in (1, 2, 3, 4):
                with self.subTest(sizes=sizes, piece=piece), mock.patch.object(inside_weights, '_PIECE', piece):
                    expected = self.scan()
                    with mock.patch.object(inside_weights, '_parallel_pieces', return_value=True):
                        self.assertEqual(self.scan(), expected)

    def test_worker_unavailable_and_worker_failure(self):
        expected = self.scan()
        with mock.patch.object(inside_weights, '_parallel_pieces', return_value=True):
            with mock.patch('concurrent.futures.ThreadPoolExecutor.submit', side_effect=RuntimeError) as submit:
                self.assertEqual(self.scan(), expected)
                self.assertEqual(submit.call_count, 1)
            with mock.patch.object(inside_weights._NumpyPieces, 'partial', side_effect=RuntimeError('reduction')):
                with self.assertRaisesRegex(RuntimeError, 'reduction'):
                    self.scan()

    def test_replacement_during_worker_read_fails(self):
        original = inside_weights._NumpyPieces.partial

        def replace(worker, *args):
            self.write('replacement', self.right.read_bytes()).replace(self.right)
            return original(worker, *args)

        with mock.patch.object(inside_weights, '_parallel_pieces', return_value=True), \
                mock.patch.object(inside_weights._NumpyPieces, 'partial', replace):
            self.refused('stale', self.scan)

    def test_no_helper_for_small_or_one_cpu(self):
        tensor = mock.Mock()
        tensor.header.count = 10_000_000
        with mock.patch('concurrent.futures.ThreadPoolExecutor', side_effect=AssertionError):
            self.scan()
        with mock.patch.object(os, 'sched_getaffinity', return_value={0}, create=True):
            self.assertFalse(inside_weights._parallel_pieces([(tensor, tensor)]))
        with mock.patch.object(os, 'sched_getaffinity', return_value={0, 1}, create=True):
            self.assertTrue(inside_weights._parallel_pieces([(tensor, tensor)]))


class Compare(ReaderCase):
    def test_scans_match_independent_mixed_precision_pytorch_reduction(self):
        try:
            if not metadata.version('torch').endswith('+cpu'):
                self.skipTest('Use the CPU-only PyTorch reference environment.')
            metadata.version('numpy')
            metadata.version('safetensors')
        except metadata.PackageNotFoundError:
            self.skipTest('Optional CPU reference packages')
        import torch
        from safetensors.torch import save_file

        generator = torch.Generator(device='cpu').manual_seed(173)

        def side(label, dtype, shards):
            tensors = {f'layer.{i}.weight': torch.randn(513, 517, generator=generator, device='cpu').to(dtype)
                       for i in range(13)}
            mapping = {key: f'{label}-{i % shards}.safetensors' for i, key in enumerate(tensors)}
            for shard in set(mapping.values()):
                save_file({key: t for key, t in tensors.items() if mapping[key] == shard},
                          Path(self.root, shard))
            index = label + '.safetensors.index.json'
            self.write(index, json.dumps(dict(weight_map=mapping)).encode())
            return index, torch.cat([t.flatten().double() for t in tensors.values()])

        a, x = side('a', torch.bfloat16, 3)
        b, y = side('b', torch.float32, 5)
        left, right, diff = (torch.linalg.vector_norm(t).item() for t in (x, y, x - y))
        expected = dict(norm=left, other_norm=right, difference_norm=diff,
                        largest_change=(x - y).abs().max().item(), relative_change=diff / right,
                        cosine=torch.dot(x, y).item() / (left * right))
        for engine in ('python', 'numpy'):
            result = inside_weights.scan_weights(self.product, path=a, other=self.product, other_path=b,
                                                  engine=engine)
            self.assertTrue(result['coverage']['complete'])
            self.assertEqual(result['total']['parameters'], x.numel())
            for key, value in expected.items():
                with self.subTest(engine=engine, key=key):
                    self.assertTrue(math.isclose(result['total'][key], value, rel_tol=1e-10, abs_tol=1e-14))

    def test_exact_scan_never_rounds_or_normalizes_values(self):
        n = inside_weights._PIECE + 1
        for side in (0, 1):
            self.write(f'{side}.safetensors', safetensors([
                ('large', 'I64', [1], struct.pack('<q', 2**60 + side)),
                ('zero', 'BF16', [1], struct.pack('<H', side << 15)),
                ('late', 'F16', [n], bytes(2*n-1) + bytes([side])),
                ('same', 'F32', [1], struct.pack('<I', 0x7fc00000)),
                ('nan', 'F32', [1], struct.pack('<I', 0x7fc00000 + side)),
            ], metadata={'note': str(side)}))
        args = dict(path='0.safetensors', other=self.product, other_path='1.safetensors')
        numeric = inside_weights.scan_weights(self.product, **args, select_layers=['large', 'zero'])
        self.assertEqual(numeric['total']['difference_norm'], 0)
        result = inside_weights.scan_weights(self.product, **args, engine='exact')
        self.assertEqual([r['array'] for r in result['tensors'] if not r['identical']],
                         ['large', 'zero', 'late', 'nan'])
        self.assertFalse(result['total']['identical'])
        self.assertNotIn('wide_integers', result['coverage'])
        self.assertNotIn('nonfinite', result['total'])
        json.dumps(result, allow_nan=False)

    def test_incomplete_or_empty_exact_scan_never_reports_a_match(self):
        args = dict(path='a.safetensors', other=self.product, other_path='b.safetensors', engine='exact')
        self.write(args['path'], safetensors([('w', 'F32', [1], bytes(4)), ('x', 'unknown', [1], bytes(1)),
                                              ('left', 'I8', [1], bytes(1))]))
        self.write(args['other_path'], safetensors([('w', 'F32', [1, 1], bytes(4)),
                                                    ('x', 'unknown', [1], bytes(1))]))
        result = inside_weights.scan_weights(self.product, **args)
        self.assertIsNone(result['total']['identical'])
        self.assertEqual(result['only_here'], ['left'])
        self.assertEqual(result['reshaped'][0]['array'], 'w')
        self.assertEqual(result['unread'][0]['array'], 'x')
        for key in ('path', 'other_path'):
            self.write(args[key], safetensors([('empty', 'F16', [0], b'')]))
        self.assertIsNone(inside_weights.scan_weights(self.product, **args)['total']['identical'])
        self.write(args['path'], safetensors([('truncated', 'F16', [1], bytes(2))])[:-1])
        self.refused('unsupported', inside_weights.scan_weights, self.product, **args)

    @unittest.skipUnless(importlib.util.find_spec('numpy'), 'Optional NumPy engine')
    def test_scan_compares_every_piece_in_float64_and_reports_unreadable_data(self):
        import numpy as np

        def scan(engine):
            return inside_weights.scan_weights(self.product, path='a.safetensors', other=self.product,
                                               other_path='b.safetensors', engine=engine)

        # One difference after the first piece and a BF16 subnormal.
        n = inside_weights._PIECE + 1
        self.write('a.safetensors', safetensors([
            ('w', 'BF16', (n,), b'\x00\x40' * (n - 1) + b'\x80\xbf'),
            ('tiny', 'BF16', (1,), b'\x01\x00'),
            ('max', 'F32', (1,), packed('F32', [3e38])),
            ('bad', 'BF16', (2,), struct.pack('<2H', 0x7f80, 0x7fc0)),
            ('unknown', 'F8_E4M3', (1,), b'\x01'),
            ('left', 'I32', (1,), packed('I32', [1])),
        ]))
        self.write('b.safetensors', safetensors([
            ('w', 'F16', (n,), struct.pack('<e', 2) * n),
            ('tiny', 'F16', (1,), b'\x00\x00'),
            ('max', 'F32', (1,), packed('F32', [-3e38])),
            ('bad', 'F32', (2,), packed('F32', [float('-inf'), 0])),
            ('unknown', 'F32', (1,), packed('F32', [0])),
        ]))
        with np.errstate(all='raise'):
            result = scan('numpy')
            self.assertEqual(np.geterr()['invalid'], 'raise')
        self.assertEqual(result, dict(scan('python'), engine='numpy'))
        self.assertFalse(result['coverage']['selection_complete'])
        self.assertEqual(result['only_here'], ['left'])
        self.assertEqual(result['unread'][0]['array'], 'unknown')
        self.assertEqual(result['total']['nonfinite'], 3)
        self.assertIsNone(result['total']['difference_norm'])
        w, tiny, large, bad = result['tensors']
        self.assertEqual(w['difference_norm'], 3)
        self.assertEqual(tiny['difference_norm'], 2 ** -133)
        self.assertGreater(large['difference_norm'], 5.9e38)
        self.assertIsNone(bad['largest_change'])
        json.dumps(result, allow_nan=False)

    def compare(self, path, other_path, other=None):
        result = inside_weights.weights_compare(self.product, path=path, other=other or self.product,
                                                other_path=other_path)
        json.dumps(result, allow_nan=False)   # the reader itself gives no NaN or infinity
        return result

    def test_bfloat16_values_and_mixed_precision_deltas(self):
        words = (0x3f80, 0xc020, 0x0001, 0x8000, 0x3f81, 0x4040)
        values = [1.0, -2.5, 2 ** -133, -0.0, 1 + 2 ** -7, 3.0]
        self.write('b.safetensors', safetensors([('w', 'BF16', (2, 3), struct.pack('<6H', *words))]))
        result = inside.array_slice(self.product, path='b.safetensors', array='w')
        self.assertEqual(floats(result['values_f32']), values)
        summary = inside.array_summary(self.product, path='b.safetensors', array='w')
        self.assertEqual((summary['min'], summary['max']), (-2.5, 3.0))
        for dtype in ('F16', 'F32'):
            other = [0.5, -2, 0, 1, 2, 3]
            self.write('f.safetensors', safetensors([('w', dtype, (2, 3), packed(dtype, other))]))
            with mock.patch.object(inside_weights, '_PIECE', 2), mock.patch.object(
                    inside_archive.Place, 'blob', side_effect=AssertionError('mapped whole file')):
                got = self.compare('b.safetensors', 'f.safetensors')
            self.assertEqual(got['unread'], [])
            self.assertTrue(got['coverage']['complete'])
            self.assertEqual(got['coverage']['compared_parameters'], 6)
            expected = norm([a - b for a, b in zip(values, other)])
            self.assertAlmostEqual(got['total']['difference_norm'], expected)
            self.assertAlmostEqual(got['total']['relative_change'], expected / norm(other))

    def test_bfloat16_nonfinite_and_truncated_data(self):
        raw = struct.pack('<3H', 0x7f80, 0xff80, 0x7fc1)
        self.write('bad.safetensors', safetensors([('w', 'BF16', (3,), raw)]))
        got = self.compare('bad.safetensors', 'bad.safetensors')
        self.assertEqual(got['total']['nonfinite'], 6)
        self.assertIsNone(got['total']['difference_norm'])
        self.write('short.safetensors', safetensors([('w', 'BF16', (4,), raw)]))
        self.refused('unsupported', inside_weights.weights_compare, self.product, path='short.safetensors',
                     other=self.product, other_path='bad.safetensors')

    def test_larger_read_budget_only_applies_to_direct_safetensors(self):
        data = safetensors([('weight', 'BF16', (3,), struct.pack('<3H', 0x3f80, 0x4000, 0x4040))])
        path = 'model.safetensors'
        self.write(path, data)
        self.write('model.zip', zip_bytes({path: data}))
        with mock.patch.object(inside_weights, 'COMPARE_VALUES', 5):
            self.assertTrue(self.compare(path, path)['coverage']['complete'])
            self.refused('too-large', inside_weights.weights_compare, self.product, path=path,
                         other=self.product, other_path='model.zip!' + path)
        with mock.patch.object(inside_weights, 'STREAM_VALUES', 5):
            self.refused('too-large', inside_weights.weights_compare, self.product, path=path,
                         other=self.product, other_path=path)

    def test_identical_files(self):
        data = npz({'a.weight': ((3, 5), lambda index: index[0] - index[1] * 0.25),
                    'a.bias': ((5,), lambda index: index[0] + 1.0)})
        self.write('weights.npz', data)
        self.write('initial-weights.npz', data)
        got = self.compare('weights.npz', 'initial-weights.npz')
        for row in got['tensors'] + [got['total']]:
            self.assertEqual((row['difference_norm'], row['relative_change'], row['cosine'], row['largest_change'],
                              row['nonfinite']), (0.0, 0.0, 1.0, 0.0, 0))
            self.assertEqual(row['norm'], row['other_norm'])
        self.assertEqual([row['array'] for row in got['tensors']], ['a.weight', 'a.bias'])
        self.assertEqual((got['total']['parameters'], got['only_here'], got['only_there'], got['reshaped']),
                         (20, [], [], []))

    def test_a_known_difference_missing_reshaped_and_zero_tensors(self):
        def here_value(index):
            return index[0] * 0.5 - index[1]

        def there_value(index):
            return here_value(index) + (0.125 if (index[0] + index[1]) % 3 == 0 else -0.25)
        self.write('weights.npz', npz({'w': ((4, 6), here_value), 'zero': ((3,), lambda index: 2.0),
                                       'grown': ((2, 2), lambda index: 1.0), 'new': ((2,), lambda index: 1.0)}))
        # The other side as safetensors: a file of each format compares like any other.
        raw_w, there = f4((4, 6), there_value)
        self.write('initial-weights.safetensors', safetensors([
            ('w', 'F32', (4, 6), raw_w), ('zero', 'F32', (3,), f4((3,), lambda index: 0.0)[0]),
            ('grown', 'F32', (2, 3), f4((2, 3), lambda index: 1.0)[0]),
            ('dropped', 'F32', (1,), f4((1,), lambda index: 1.0)[0])]))
        got = self.compare('weights.npz', 'initial-weights.safetensors')
        here = [f32(value) for value in _flat((4, 6), here_value)]
        difference = [a - b for a, b in zip(here, there)]
        rows = {row['array']: row for row in got['tensors']}
        w = rows['w']
        self.assertAlmostEqual(w['norm'], norm(here), places=12)
        self.assertAlmostEqual(w['other_norm'], norm(there), places=12)
        self.assertAlmostEqual(w['difference_norm'], norm(difference), places=12)
        self.assertAlmostEqual(w['relative_change'], norm(difference) / norm(there), places=12)
        self.assertAlmostEqual(w['cosine'], math.fsum(a * b for a, b in zip(here, there)) / (norm(here) * norm(there)),
                               places=12)
        self.assertEqual(w['largest_change'], max(abs(value) for value in difference))
        zero = rows['zero']
        self.assertEqual((zero['norm'], zero['other_norm'], zero['relative_change'], zero['cosine'],
                          zero['largest_change']), (math.sqrt(12), 0.0, None, None, 2.0))
        self.assertEqual((got['only_here'], got['only_there']), (['new'], ['dropped']))
        self.assertEqual(got['reshaped'], [{'array': 'grown', 'shape': [2, 2], 'other_shape': [2, 3]}])
        total = got['total']
        self.assertEqual(total['parameters'], 27)
        self.assertFalse(got['coverage']['complete'])
        self.assertEqual(got['coverage']['compared_parameters'], 27)
        self.assertAlmostEqual(total['difference_norm'], norm(difference + [2.0] * 3), places=12)
        self.assertAlmostEqual(total['relative_change'], norm(difference + [2.0] * 3) / norm(there), places=12)
        self.assertEqual(total['largest_change'], 2.0)
        self.assertEqual(self.compare('weights.npz', 'weights.npz')['total']['relative_change'], 0.0)

    def test_non_finite_values_make_their_quantities_null(self):
        self.write('weights.npz', npz({'bad': ((2, 2), lambda index: math.nan if index == (1, 1) else 1.0),
                                       'good': ((2,), lambda index: 3.0)}))
        self.write('initial-weights.npz', npz({'bad': ((2, 2), lambda index: math.inf if index == (0, 0) else 1.0),
                                               'good': ((2,), lambda index: 4.0)}))
        got = self.compare('weights.npz', 'initial-weights.npz')
        bad, good = got['tensors']
        self.assertEqual((bad['norm'], bad['other_norm'], bad['difference_norm'], bad['relative_change'],
                          bad['cosine'], bad['largest_change'], bad['nonfinite']),
                         (None, None, None, None, None, None, 2))
        self.assertEqual((good['norm'], good['other_norm'], good['largest_change'], good['nonfinite']),
                         (math.sqrt(18), math.sqrt(32), 1.0, 0))
        self.assertEqual((got['total']['norm'], got['total']['nonfinite'], got['total']['parameters']), (None, 2, 6))
        self.write('one-side.npz', npz({'bad': ((2, 2), lambda index: 1.0), 'good': ((2,), lambda index: 3.0)}))
        one = self.compare('one-side.npz', 'initial-weights.npz')['tensors'][0]
        self.assertEqual((one['norm'], one['other_norm'], one['nonfinite']), (2.0, None, 1))

    def test_fortran_against_c_order_and_the_bound(self):
        def value(index):
            return index[0] * 10.0 + index[1] + index[2] * 0.5
        self.write('weights.npz', zip_bytes({'k.npy': npy((2, 3, 4), '<f4', value)}))
        self.write('fortran.npz', zip_bytes({'k.npy': npy((2, 3, 4), '<f4', value, fortran=True)}))
        got = self.compare('weights.npz', 'fortran.npz')
        self.assertEqual((got['total']['difference_norm'], got['total']['cosine']), (0.0, 1.0))
        with mock.patch.object(inside_weights, 'COMPARE_VALUES', 47):
            error = self.refused('too-large', inside_weights.weights_compare, self.product, path='weights.npz',
                                 other=self.product, other_path='fortran.npz')
        self.assertIn('48 values', str(error))
        with mock.patch.object(inside_weights, 'COMPARE_VALUES', 48):
            self.compare('weights.npz', 'fortran.npz')
        with mock.patch.object(inside_weights, '_PIECE', 5):   # pieces add up to the whole
            pieced = self.compare('weights.npz', 'fortran.npz')
        self.assertEqual(pieced['total']['norm'], got['total']['norm'])

    def test_an_unread_type_and_a_damaged_file(self):
        self.write('a.safetensors', safetensors([('w', 'F8_E5M2', (2,), b'\x00' * 2)]))
        got = self.compare('a.safetensors', 'a.safetensors')
        self.assertEqual((got['tensors'], got['unread']),
                         ([], [{'array': 'w', 'dtype': 'F8_E5M2', 'other_dtype': 'F8_E5M2'}]))
        self.assertFalse(got['coverage']['complete'])
        self.assertEqual(got['coverage']['here_parameters'], 2)
        self.assertEqual(got['coverage']['compared_parameters'], 0)
        self.assertIsNone(got['total']['difference_norm'])
        self.assertIsNone(got['total']['norm'])
        self.write('broken.npz', b'PK\x05\x06' + b'\xff' * 18)
        self.refused('unsupported', inside_weights.weights_compare, self.product, path='broken.npz',
                     other=self.product, other_path='a.safetensors')
        self.refused('not-found', inside_weights.weights_compare, self.product, path='missing.npz',
                     other=self.product, other_path='a.safetensors')


# ------------------------------------------------------------------ tiles

class Tiles(ReaderCase):

    def setUp(self):
        super().setUp()
        self.shape = (2, 3, 4, 5, 6)
        self.value = lambda index: float(sum(position * 10 ** axis for axis, position in enumerate(index)))
        self.write('kernel.npz', zip_bytes({'conv.weight.npy': npy(self.shape, '<f4', self.value)}))

    def tiles(self, **options):
        return inside_weights.array_tiles(self.product, path='kernel.npz', array='conv.weight', **options)

    def tile_values(self, got):
        values = floats(got['values_f32'])
        size = got['rows'] * got['columns']
        return [values[at:at + size] for at in range(0, len(values), size)]

    def test_each_tile_equals_its_slice(self):
        index = [1, 0, 2, 0, 0]
        got = self.tiles(across=1, axes=[3, 4], index=index)
        self.assertEqual((got['tiles'], got['rows'], got['columns'], got['stride'], got['across'], got['first']),
                         (3, 5, 6, 1, 1, 0))
        for tile, values in enumerate(self.tile_values(got)):
            position = list(index)
            position[1] = tile
            want = inside.array_slice(self.product, path='kernel.npz', array='conv.weight', axes=[3, 4],
                                      index=position)
            self.assertEqual(values, floats(want['values_f32']))
        across_axes = self.tiles(across=3, axes=[0, 2], index=[0, 1, 0, 0, 5])
        for tile, values in enumerate(self.tile_values(across_axes)):
            want = inside.array_slice(self.product, path='kernel.npz', array='conv.weight', axes=[0, 2],
                                      index=[0, 1, 0, tile, 5])
            self.assertEqual(values, floats(want['values_f32']))
        default = self.tiles()
        self.assertEqual((default['across'], default['axes'], default['index'], default['tiles']),
                         (0, [3, 4], [0, 1, 2, 2, 3], 2))
        self.assertEqual((default['min'], default['max'], default['nonfinite']),
                         (min(min(tile) for tile in self.tile_values(default)),
                          max(max(tile) for tile in self.tile_values(default)), 0))

    def test_paging_and_subsampling(self):
        page = self.tiles(across=2, first=1, most=2)
        self.assertEqual((page['tiles'], page['first'], page['index'][2]), (2, 1, 1))
        whole = self.tile_values(self.tiles(across=2))
        self.assertEqual(self.tile_values(page), whole[1:3])
        self.assertEqual(self.tiles(across=2, first=3, most=10)['tiles'], 1)
        self.write('wide.npy', npy((3, 100, 130), '<f4', lambda index: index[1] * 1000.0 + index[2]))
        wide = inside_weights.array_tiles(self.product, path='wide.npy', most=64)
        self.assertEqual((wide['tiles'], wide['stride'], wide['rows'], wide['columns']), (3, 3, 34, 44))
        for tile, values in enumerate(self.tile_values(wide)):
            want = inside.array_slice(self.product, path='wide.npy', index=[tile, 0, 0], most=64)
            self.assertEqual(values, floats(want['values_f32']))
        with mock.patch.object(inside_weights, 'TILES_MOST', 2):
            self.assertEqual(inside_weights.array_tiles(self.product, path='wide.npy', most=64)['tiles'], 2)

    def test_refusals(self):
        self.write('flat.npy', npy((3, 4), '<f4', lambda index: 1.0))
        self.refused('invalid', inside_weights.array_tiles, self.product, path='flat.npy')
        self.refused('invalid', self.tiles, across=3, axes=[3, 4])
        self.refused('invalid', self.tiles, axes=[4, 4])
        self.refused('invalid', self.tiles, across=0, first=2)
        self.refused('invalid', self.tiles, index=[0, 0])
        self.refused('invalid', self.tiles, across=0, index=[0, 9, 0, 0, 0])
        self.refused('not-found', inside_weights.array_tiles, self.product, path='kernel.npz', array='nothing')


# ------------------------------------------------------------ through the service

class WeightsProducts(builds_base.BuildCase):
    """BuildCase with recipes/fit-a declaring weights.npz, adopted twice (two finished runs)."""

    def setUp(self):
        super().setUp()
        patcher = mock.patch.dict(os.environ, {local.SETTINGS_VARIABLE: str(self.temporary / 'settings.json')})
        patcher.start()
        self.addCleanup(patcher.stop)
        inside_archive.forget_members()
        inside.forget_indexes()

        def declare(document):
            document['run']['outputs'] = {'model': {'path': 'weights.npz', 'role': 'weights'}}
        self.edit('recipes/fit-a', declare)
        self.runs_made = []
        for scale in (1.0, 2.0):
            source = self.temporary / f'weights-{scale}.npz'
            source.write_bytes(npz({'layer.weight': ((2, 3), lambda index, scale=scale: scale * (index[1] + 1)),
                                    'layer.bias': ((3,), lambda index: 0.5)}))
            manifest = {'format': 'tuldok_adoption_v1',
                        'products': [{'reference': 'recipes/fit-a', 'files': {'weights.npz': str(source)}}]}
            with self.opened() as project:
                done = adoption.adopt(project, adoption.make_plan(project, manifest, copy=True, replace=True))
            self.runs_made.append((done['entries'][0]['run_id'], Path(done['entries'][0]['directory'])))
        self.service = Service(self.folder)
        self.addCleanup(self.service.close)

    def call(self, name, **arguments):
        result = self.service.call(name, arguments, OWNER)
        json.dumps(result, allow_nan=False)
        return result


@unittest.skipUnless(builds_base.DATABASE, 'TULDOK_DATABASE_URL is not set; database tests need a disposable cluster.')
class Operations(WeightsProducts):

    def test_full_scan_finds_one_change_outside_the_interactive_sample(self):
        from scripts.check_weight_comparison import model
        from test_tuldok_project_cli import run

        def declare(document):
            document['run']['outputs'] = {'model': {'path': 'weights', 'role': 'weights'}}

        self.edit('recipes/fit-a', declare)
        large = os.environ.get('TULDOK_LARGE_WEIGHT_TEST') == '1'
        n = 1_000_000_000 if large else 77 * 8192
        if large:
            self.assertGreater(shutil.disk_usage(self.temporary).free, 9 << 30)
        each = n // 77 // 4 * 4
        sizes = [each] * 76 + [n - 76 * each]
        runs = []
        for shards in (8, 9):
            root = self.temporary / f'model-{shards}'
            root.mkdir()
            model(root, 'model', shards, 'BF16', sizes, (1, 1, 1, 1))
            if shards == 9:
                with (root / 'model-00009-of-00009.safetensors').open('r+b') as handle:
                    handle.seek(-2 * (sizes[-1] - 512), os.SEEK_END)
                    handle.write(struct.pack('<H', 0x4000))
            files = {'weights/' + p.name: str(p) for p in root.iterdir()}
            manifest = dict(format='tuldok_adoption_v1', products=[dict(reference='recipes/fit-a', files=files)])
            with self.opened() as project:
                done = adoption.adopt(project, adoption.make_plan(project, manifest, replace=True))
            runs.append(done['entries'][0]['run_id'])
        path = 'weights/model.safetensors.index.json'
        args = dict(run=runs[1], path=path, other_run=runs[0], other_path=path, sample_per_tensor=4096)
        sample = self.service.call('weights_compare', args, OWNER, contract_version=3)
        self.assertEqual(sample['total']['parameters'], 77 * 4096)
        self.assertFalse(sample['coverage']['complete'])
        self.assertEqual(sample['total']['difference_norm'], 0)
        if large:
            with self.assertRaises(store.ProjectError) as refused:
                self.call('weights_compare', **{k: v for k, v in args.items() if k != 'sample_per_tensor'})
            self.assertEqual(refused.exception.code, 'too-large')
        engine = 'numpy' if large else 'python'
        result = run('compare-weights', self.folder, runs[1], path, runs[0], path, '--json', '--engine', engine)
        self.assertEqual(result.returncode, 0, result.stderr)
        scan = json.loads(result.stdout)
        self.assertTrue(scan['coverage']['complete'])
        self.assertEqual(scan['total']['parameters'], n)
        self.assertEqual(scan['total']['difference_norm'], 1)
        self.assertEqual(scan['total']['largest_change'], 1)
        self.assertEqual([r['array'] for r in scan['tensors'] if r['difference_norm']], ['block.76.weight'])

    def test_cli_does_not_report_a_clean_scan_for_nonfinite_values(self):
        from test_tuldok_project_cli import run

        (first, before), (second, after) = self.runs_made
        path = 'model.safetensors'
        for folder in (before, after):
            weights = [(f'layer.{i}.weight', 'F32', [1], packed('F32', [i if folder == after else 0]))
                       for i in range(25)]
            value = float('nan') if folder == after else 0
            weights.append(('last', 'F32', [1], packed('F32', [value])))
            (folder / path).write_bytes(safetensors(weights))
        args = ['compare-weights', self.folder, second, path, first, path]
        shown = run(*args)
        self.assertEqual(shown.returncode, 3, shown.stderr)
        self.assertIn('nonfinite values 1', shown.stdout)
        self.assertIn('Showing 20 tensors', shown.stdout)
        self.assertLess(shown.stdout.index("'last'"), shown.stdout.index("'layer.24.weight'"))
        self.assertNotIn("'layer.0.weight'", shown.stdout)
        export = run(*args, '--json')
        self.assertEqual(export.returncode, 3)
        report = json.loads(export.stdout)
        self.assertTrue(report['coverage']['complete'])
        self.assertIsNone(report['total']['difference_norm'])
        self.assertEqual(len(report['tensors']), 26)

    def test_exact_cli_distinguishes_match_change_and_no_verdict(self):
        from test_tuldok_project_cli import run
        from tuldok_project import v1

        (first, before), (second, after) = self.runs_made
        path = 'model.safetensors'
        for folder, value in ((before, 0), (after, 1)):
            (folder / path).write_bytes(safetensors([
                ('head.w', 'I64', [1], struct.pack('<q', 2**60 + value)),
                ('body.w', 'F32', [1], packed('F32', [2])),
                ('bad', 'unknown', [1], b'x')]))
        args = ['compare-weights', self.folder, second, path, first, path, '--engine', 'exact']
        shown = run(*args)
        self.assertEqual(shown.returncode, 3, shown.stderr)
        self.assertIn('Incomplete selection', shown.stdout)
        self.assertIn('inconclusive', shown.stdout)
        shown = run(*args, '--layer', 'body')
        self.assertEqual(shown.returncode, 0, shown.stderr)
        self.assertIn('Selected layers only', shown.stdout)
        self.assertIn('identical', shown.stdout)
        shown = run(*args, '--layer', 'head')
        self.assertEqual(shown.returncode, 4, shown.stderr)
        self.assertIn('head.w', shown.stdout)
        report = json.loads(run(*args, '--layer', 'head', '--json').stdout)
        self.assertEqual(report['format'], v1.capabilities()['weight_scan']['exact_format'])
        self.assertFalse(report['total']['identical'])
        self.assertFalse(report['coverage']['complete'])

    def test_local_weight_scan_resolves_historical_runs_and_keeps_partial_coverage_visible(self):
        from test_tuldok_project_cli import run
        from tuldok_project import v1

        (first, before), (second, after) = self.runs_made
        path = 'model.safetensors.index.json'
        for root, tensor in [(before, 'old'), (after, 'new')]:
            (root / path).write_text(json.dumps({'weight_map': {tensor: 'part.safetensors',
                                                               'body.weight': 'part.safetensors'}}))
            (root / 'part.safetensors').write_bytes(safetensors([
                ('body.weight', 'F32', [1], packed('F32', [1 if root == before else 3])),
                (tensor, 'I8', [1], packed('I8', [1]))]))
        args = [self.folder, second[:10], path, first, path]
        result = v1.compare_weights(*args)
        self.assertEqual(result['source'], dict(run=second, path=path, other_run=first, other_path=path))
        self.assertEqual(result['only_here'], ['new'])
        self.assertEqual(result['only_there'], ['old'])
        self.assertEqual(result['total']['difference_norm'], 2)
        self.assertFalse(result['coverage']['complete'])
        shown = run('compare-weights', *args, '--json')
        self.assertEqual(shown.returncode, 3, shown.stderr)
        self.assertEqual(json.loads(shown.stdout), result)
        shown = run('compare-weights', *args)
        self.assertEqual(shown.returncode, 3)
        self.assertIn('Incomplete selection', shown.stdout)
        self.assertIn('body.weight', shown.stdout)
        shown = run('compare-weights', *args, '--layer', 'body')
        self.assertEqual(shown.returncode, 0, shown.stderr)
        self.assertIn('Selected layers only', shown.stdout)
        self.assertIn('1 of 2', shown.stdout)
        self.assertEqual(v1.capabilities()['weight_scan']['format'], result['format'])
        with self.assertRaises(store.ProjectError):
            v1.compare_weights(self.folder, second, '../outside.safetensors', first, path)
        if importlib.util.find_spec('numpy'):
            shown = run('compare-weights', *args, '--engine', 'numpy', '--layer', 'body', '--json')
            self.assertEqual(shown.returncode, 0, shown.stderr)
            self.assertEqual(json.loads(shown.stdout), dict(v1.compare_weights(*args, select_layers=['body']),
                                                            engine='numpy'))

    def test_indexed_sampling_with_the_negotiated_contract(self):
        (first, before), (second, after) = self.runs_made
        path = 'model.safetensors.index.json'
        for root, factor in ((before, 1), (after, 2)):
            (root / path).write_text(json.dumps({'weight_map': {'body.weight': 'one.safetensors'}}))
            (root / 'one.safetensors').write_bytes(safetensors([('body.weight', 'F16', [4],
                                                                  packed('F16', [factor] * 4))]))
        args = dict(run=second[:8], other_run=first, path=path, other_path=path, sample_per_tensor=1,
                    select_layers=['body'])
        for version in (1, 2):
            with self.assertRaises(store.ProjectError) as caught:
                self.service.call('weights_compare', args, OWNER, contract_version=version)
            self.assertEqual(caught.exception.code, 'invalid')
        result = self.service.call('weights_compare', args, OWNER, contract_version=3)
        self.assertEqual(result['source'], dict(run=second, other_run=first, path=path, other_path=path))
        self.assertEqual(result['total']['difference_norm'], 1)
        self.assertFalse(result['coverage']['complete'])
        agent_api.validate_output('project.weights_compare', dict(status=200, result=result), version=3)

    def test_the_three_operations(self):
        (first, _), (second, output) = self.runs_made
        shutil.copyfile(self.temporary / 'weights-1.0.npz', output / 'initial-weights.npz')
        (output / 'model.pt').write_bytes(b'pickle')
        [found] = self.call('weights', run=second)['files']   # the declared output only: model.pt is not one
        self.assertEqual((found['path'], found['output'], found['readable'], found['starts_from'],
                          found['parameters']), ('weights.npz', 'model', True, 'initial-weights.npz', 9))
        self.assertEqual([layer['name'] for layer in found['layers']], ['layer'])
        started = self.call('weights_compare', run=second, path='weights.npz', other_run=second,
                            other_path='initial-weights.npz')
        other = self.call('weights_compare', run=second[:8], path='weights.npz', other_run=first,
                          other_path='weights.npz')
        self.assertEqual(started.pop('source'), dict(run=second, path='weights.npz', other_run=second,
                                                     other_path='initial-weights.npz'))
        self.assertEqual(other.pop('source'), dict(run=second, path='weights.npz', other_run=first,
                                                   other_path='weights.npz'))
        self.assertEqual(started, other)
        self.assertIn('coverage', operations.by_name('weights_compare', contract_version=2).result)
        self.assertEqual(other['coverage']['compared_parameters'], 9)
        weight = other['tensors'][0]
        self.assertEqual((weight['array'], weight['relative_change'], weight['cosine']), ('layer.weight', 1.0, 1.0))
        self.assertEqual(other['tensors'][1]['difference_norm'], 0.0)
        (output / 'kernel.npy').write_bytes(npy((3, 2, 2), '<f4', lambda index: float(index[0])))
        tiles = self.call('array_tiles', run=second, path='kernel.npy', first=1)
        self.assertEqual((tiles['tiles'], floats(tiles['values_f32'])), (2, [1.0] * 4 + [2.0] * 4))
        refused = []
        for name, arguments in (('array_tiles', {'path': 'weights.npz', 'array': 'layer.weight'}),
                                ('weights_compare', {'path': 'model.pt', 'other_run': first, 'other_path': 'x.npz'}),
                                ('weights_compare', {'path': 'weights.npz', 'other_run': 'f' * 32,
                                                     'other_path': 'weights.npz'}),
                                ('weights', {'colour': 'red'}), ('array_tiles', {'path': 'weights.npz', 'most': 65})):
            with self.assertRaises(store.ProjectError) as caught:
                self.service.call(name, {'run': second, **arguments}, OWNER)
            refused.append(caught.exception.code)
        self.assertEqual(refused, ['invalid', 'unsupported', 'not-found', 'invalid', 'invalid'])

    def test_a_run_without_declared_weights_is_read_by_name_and_nothing_is_written(self):
        (first, output), _ = self.runs_made
        with self.opened() as project:
            project._execute("UPDATE {schema}.products SET outputs = '{{}}'::jsonb WHERE run_id = %s", (first,))
        (output / 'model.pt').write_bytes(b'pickle')
        before = sorted((path, path.stat().st_mtime_ns) for path in self.home.rglob('*') if path.is_file())
        files = self.call('weights', run=first)['files']
        self.assertEqual([(item['path'], item['output'], item['readable']) for item in files],
                         [('model.pt', None, False), ('weights.npz', None, True)])
        self.call('weights_compare', run=first, path='weights.npz', other_run=first, other_path='weights.npz')
        after = sorted((path, path.stat().st_mtime_ns) for path in self.home.rglob('*') if path.is_file())
        self.assertEqual(before, after)
        with self.opened() as project:
            self.assertEqual(project._execute('SELECT count(*) FROM {schema}.activity').fetchone()[0], 0)


class ScanEvidence(unittest.TestCase):
    def test_recorded_scans_match_the_full_analytical_pattern(self):
        path = Path(__file__).resolve().parents[1] / 'docs/plans/single-computer-ai-research/m5-scans.json'
        record = json.loads(path.read_text())
        self.assertEqual(record['protocol'], 'M5')
        expected = [('python', 'BF16', 1_000_000_000, 8)]
        expected += [('numpy', 'BF16', 1_000_000_000, 8)] * 3
        expected += [('numpy', 'F16', 100_000_000, 4)] * 3
        expected += [('numpy', 'F32', 100_000_000, 4)] * 3
        expected += [('numpy', 'BF16', 20_029_440, 0)] * 3
        for trial, settings in zip(record['trials'], expected, strict=True):
            self.assertEqual(tuple(trial[k] for k in ('engine', 'dtype', 'parameters', 'shards')), settings)
            self.assertTrue(trial['complete'])
            self.assertIsNone(trial['sample_per_tensor'])
            self.assertEqual((trial['tensors'], trial['unread']), (77, 0))
            self.assertEqual(trial['compared'], trial['parameters'])
            # Each four-value cycle contributes 0.5² + 0² + 0.5² + 1².
            norm = math.sqrt(0.375 * trial['parameters'])
            self.assertEqual(trial['expected'], norm)
            self.assertTrue(math.isclose(trial['measured'], norm, rel_tol=1e-12))
            self.assertTrue(0 < trial['peak_mib'] < 128)
            self.assertGreater(trial['seconds'], 0)
            if trial['engine'] == 'numpy':
                self.assertLess(trial['seconds'], 30)


class Published(unittest.TestCase):

    def test_the_three_are_in_the_project_folder_profile_and_not_in_the_catalog(self):
        for name in WEIGHTS:
            operation = operations.by_name(name)
            self.assertEqual((operation.who, operation.mutation), ('inspect', False))
        from tuldok_project import service
        self.assertTrue(set(WEIGHTS) <= set(service.INSIDE_READS))
        folder = {item['id'] for item in agent_api.capabilities('b' * 32, profile='project_folder')['operations']}
        catalog = agent_api.capabilities('b' * 32)
        self.assertTrue({'project.' + name for name in WEIGHTS} <= folder)
        self.assertFalse({'project.' + name for name in WEIGHTS} & {item['id'] for item in catalog['operations']})
        self.assertEqual((len(catalog['operations']), hashlib.sha256(agent_api.encoded(catalog)).hexdigest()),
                         (110, 'ad5cc7ac91646b39b7a20b9dfca5ec79ed96ded4b5e36732fcf1145f1cc24460'))


if __name__ == '__main__':
    unittest.main()
