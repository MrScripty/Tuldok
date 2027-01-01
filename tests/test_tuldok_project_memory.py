"""Private phase accounting, using CPU PyTorch only. No device or driver discovery."""
import gc
from importlib import metadata
import json
import os
from pathlib import Path
import random
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch
import weakref

from test_tuldok_project_cli import DATABASE, REPOSITORY, run
import tuldok_log
from tuldok_log import memory
from tuldok_project import builds, local, store, v1, work_budget

try:
    CPU = metadata.version('torch').endswith('+cpu')
except metadata.PackageNotFoundError:
    CPU = False
if CPU:
    import torch


class Protocol(unittest.TestCase):
    def test_overlaps_match_an_independent_byte_by_byte_oracle(self):
        rng = random.Random(297)
        for _ in range(100):
            spans = []
            owners = [None] * 256
            for group in range(len(memory.GROUPS)):
                for _ in range(rng.randrange(8)):
                    start = rng.randrange(256)
                    stop = min(256, start + rng.randrange(1, 64))
                    spans.append((start, stop, group))
                    for index in range(start, stop):
                        if owners[index] is None:
                            owners[index] = group
            rng.shuffle(spans)
            expected = {name + '_bytes': owners.count(i) for i, name in enumerate(memory.GROUPS)}
            expected['tensor_bytes'] = 256 - owners.count(None)
            self.assertEqual(memory._attribute(spans, memory.GROUPS), expected)

    def test_allocator_uses_only_an_initialized_device_and_never_resets_peaks(self):
        binding = Mock()
        del binding.cuda.memory_stats_as_nested_dict
        binding.cuda.is_initialized.return_value = False
        self.assertIsNone(memory._allocator(binding, 'cpu'))
        binding.cuda.is_initialized.assert_not_called()
        self.assertIsNone(memory._allocator(binding, 'cuda:0'))
        binding.cuda.memory_stats.assert_not_called()
        binding.cuda.is_initialized.return_value = True
        binding.cuda.memory_stats.return_value = {'allocated_bytes.all.current': 100, 'allocated_bytes.all.peak': 250,
                                                  'reserved_bytes.all.current': 200, 'reserved_bytes.all.peak': 350}
        self.assertEqual(memory._allocator(binding, 'cuda:0'), dict(allocated_bytes=100, peak_allocated_bytes=250,
                                                                   reserved_bytes=200, peak_reserved_bytes=350))
        binding.cuda.memory_stats.assert_called_once_with('cuda:0')
        for missing in (None, {}, {'allocated_bytes.all.current': 0}):
            binding.cuda.memory_stats.return_value = missing
            self.assertIsNone(memory._allocator(binding, 'cuda:0'))
        binding.cuda.memory_stats.side_effect = RuntimeError('fixture allocator unavailable')
        self.assertIsNone(memory._allocator(binding, 'cuda:0'))
        binding.cuda.reset_peak_memory_stats.assert_not_called()
        binding.cuda.synchronize.assert_not_called()

    def test_nested_allocator_reads_only_one_snapshot_for_the_requested_device(self):
        binding = Mock()
        cuda = binding.cuda
        read = cuda.memory_stats_as_nested_dict
        cuda.is_initialized.return_value = False
        self.assertIsNone(memory._allocator(binding, 'cuda:3'))
        cuda.is_initialized.return_value = True
        self.assertIsNone(memory._allocator(binding, 'cpu'))
        read.assert_not_called()
        read.return_value = {
            'allocated_bytes': {'all': {'current': 30, 'peak': 60}, 'small_pool': {'current': 2}},
            'reserved_bytes': {'all': {'current': 50, 'peak': 80}},
            'reserved_bytes_by_private_pools': {(0, 2): {'all': {'current': 7}}}}
        self.assertEqual(memory._allocator(binding, 'cuda:3'),
                         dict(allocated_bytes=30, reserved_bytes=50, peak_allocated_bytes=60, peak_reserved_bytes=80))
        read.assert_called_once_with('cuda:3')
        read.return_value['allocated_bytes']['all']['current'] = 40
        self.assertEqual(memory._allocator(binding, 'cuda:3')['allocated_bytes'], 40)
        self.assertEqual(read.call_count, 2)
        cuda.memory_stats.assert_not_called()
        cuda.reset_peak_memory_stats.assert_not_called()
        cuda.synchronize.assert_not_called()

    def test_unavailable_allocator_never_mixes_snapshots_or_retries_flat(self):
        binding = Mock()
        binding.cuda.is_initialized.return_value = True
        read = binding.cuda.memory_stats_as_nested_dict
        stats = {'allocated_bytes': {'all': {'current': 10, 'peak': 20}},
                 'reserved_bytes': {'all': {'current': 30, 'peak': 40}}}
        cases = [None, {}, [], dict(stats, allocated_bytes=None), dict(stats, reserved_bytes={'all': {}}),
                 RuntimeError('unavailable'), OSError('device lost')]
        for count in (0, True, -1, 21, memory.MAX_BYTES + 1):
            cases.append(dict(stats, allocated_bytes={'all': {'current': count, 'peak': 20}}))
        read.side_effect = cases
        for case in cases:
            with self.subTest(case=case):
                self.assertIsNone(memory._allocator(binding, 'cuda:0'))
        self.assertEqual(read.call_count, len(cases))
        binding.cuda.memory_stats.assert_not_called()

    def test_bounded_strict_reader_distinguishes_absent_invalid_and_unavailable(self):
        record = dict(weights_bytes=128, gradients_bytes=0, optimizer_bytes=None, buffers_bytes=0,
                      inputs_bytes=None, activations_bytes=None, temporary_bytes=None, tensor_bytes=128,
                      allocator=dict(allocated_bytes=140, reserved_bytes=200, peak_allocated_bytes=180,
                                     peak_reserved_bytes=250))
        sample = dict(phase='forward', skipped_tensors=0, devices={'cuda:0': record})
        report = dict(format='tuldok_memory_v1', samples=[sample])
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder, 'memory.json')
            self.assertIsNone(work_budget.capture_memory(folder))
            path.write_text(json.dumps(report))
            self.assertEqual(work_budget.capture_memory(folder), report)
            bad = [dict(report, samples=[]), dict(report, samples=[sample] * 17), dict(report, format='other')]
            for change in (dict(phase='loss\n'), dict(skipped_tensors=-1), dict(devices={'cpu': record}),
                           dict(devices={'unknown': record}), dict(debug='secret')):
                bad.append(dict(report, samples=[dict(sample, **change)]))
            for change in (dict(gradients_bytes=True), dict(optimizer_bytes=3), dict(temporary_bytes=-2),
                           dict(weights_bytes=None), dict(tensor_bytes=129), dict(address=100),
                           dict(allocator=dict(record['allocator'], peak_allocated_bytes=100))):
                bad.append(dict(report, samples=[dict(sample, devices={'cuda:0': dict(record, **change)})]))
            for value in [json.dumps(obj) for obj in bad] + [
                    '[' * 1500, ' ' * (work_budget.MEMORY_LIMIT + 1), '{"samples":[],' + json.dumps(report)[1:]]:
                path.write_text(value)
                self.assertEqual(work_budget.capture_memory(folder), {'status': 'invalid'})
            path.unlink()
            os.mkfifo(path)
            self.assertEqual(work_budget.capture_memory(folder), {'status': 'invalid'})


@unittest.skipUnless(CPU, 'Use CPU-only PyTorch.')
class Storage(unittest.TestCase):
    def test_finished_and_refused_censuses_release_addresses_without_cyclic_gc(self):
        refs = []

        class Watch(memory._Census):
            def __init__(self, torch):
                super().__init__(torch)
                refs.append(weakref.ref(self))

        meter = tuldok_log.MemoryMeter(torch.nn.Linear(2, 1))
        nested = [torch.ones(1)]
        nested.append(nested)
        enabled = gc.isenabled()
        gc.disable()
        try:
            with patch.object(memory, '_Census', Watch):
                meter.sample('complete', inputs=nested)
                with patch.object(memory, 'MAX_NODES', 4), self.assertRaisesRegex(ValueError, 'traversal'):
                    meter.sample('refused', inputs=nested + [0])
            self.assertEqual([reference() for reference in refs], [None, None])
        finally:
            if enabled:
                gc.enable()

    def test_lazy_mapping_entries_keep_distinct_live_tensors_visible(self):
        from collections.abc import Mapping

        class Entry(dict):
            pass

        class Wrapped(Mapping):
            def __init__(self, tensors):
                self.tensors = tensors
                self.entries = []

            def __iter__(self):
                return iter(range(len(self.tensors)))

            def __len__(self):
                return len(self.tensors)

            def __getitem__(self, index):
                wrapper = Entry(value=self.tensors[index])
                self.entries.append(weakref.ref(wrapper))
                return wrapper

        tensors = [torch.ones(n, dtype=torch.uint8) for n in range(1, 65)]
        wrapped = Wrapped(tensors)
        model = torch.nn.Linear(1, 1)
        optimizer = torch.optim.SGD(model.parameters())
        meter = tuldok_log.MemoryMeter(model, optimizer)
        meter.sample('inputs', inputs=wrapped)
        optimizer.state[model.weight]['layers'] = wrapped
        tensors[-1] = tensors[0]
        meter.sample('optimizer', inputs=wrapped)
        first, second = meter.summary()['samples']
        self.assertEqual(first['devices']['cpu']['inputs_bytes'], sum(range(1, 65)))
        self.assertEqual(second['devices']['cpu']['optimizer_bytes'], sum(range(1, 64)))
        self.assertEqual(second['devices']['cpu']['inputs_bytes'], 0)
        self.assertEqual(first['skipped_tensors'] + second['skipped_tensors'], 0)
        self.assertTrue(all(ref() is None for ref in wrapped.entries))

    def test_shared_storage_can_change_priority_between_phases(self):
        model = torch.nn.Linear(3, 1, bias=False)
        opt = torch.optim.SGD(model.parameters())
        source = bytearray(128)

        def part(start, end):
            return torch.frombuffer(source, dtype=torch.uint8, offset=start, count=end - start)

        model.register_buffer('slice', part(40, 53))
        opt.state[model.weight] = dict(left=part(21, 45), right=part(51, 60))
        meter = tuldok_log.MemoryMeter(model, opt)
        for name in ('overlap', 'replaced'):
            meter.sample(name, inputs=part(0, 70), activations=[part(0, 90)] * 2, temporary=part(59, 128))
            model.slice = part(0, 3)
        first, second = (s['devices']['cpu'] for s in meter.summary()['samples'])
        for sample, expected in [(first, [12, 13, 0, 26, 31, 20, 38]), (second, [12, 3, 0, 33, 34, 20, 38])]:
            self.assertEqual([sample[name+'_bytes'] for name in memory.GROUPS], expected)
            self.assertEqual(sample['tensor_bytes'], 140)

    def test_bounded_cyclic_state_repeat_limits_and_summary_isolation(self):
        model = torch.nn.Linear(2, 1)
        optimizer = torch.optim.SGD(model.parameters())
        state = optimizer.state[model.weight]
        state.update(other=state, scalar=torch.zeros(1))
        meter = tuldok_log.MemoryMeter(model, optimizer)
        with self.assertRaises(ValueError):
            meter.sample('bad\nname')
        with patch.object(memory, 'MAX_NODES', 2), self.assertRaisesRegex(ValueError, 'traversal'):
            meter.sample('large')
        for _ in range(memory.MAX_SAMPLES):
            meter.sample('step')
        with self.assertRaisesRegex(ValueError, '16'):
            meter.sample('overflow')
        read = meter.summary()
        read['samples'][0]['devices']['cpu']['optimizer_bytes'] = 0
        self.assertEqual(meter.summary()['samples'][0]['devices']['cpu']['optimizer_bytes'], 4)

    def test_tied_weight_gradient_and_adam_state_do_not_change_the_training_step(self):
        def train(measure):
            torch.manual_seed(623)
            model = torch.nn.Linear(4, 3, bias=False)
            model.register_buffer('shared', model.weight.detach()[0])
            model.register_buffer('counter', torch.zeros(1, dtype=torch.int64))
            optimizer = torch.optim.AdamW(model.parameters())
            data = torch.ones(2, 4)
            output = model(data)
            meter = tuldok_log.MemoryMeter(model, optimizer) if measure else None
            if measure:
                meter.sample('forward', inputs=data, activations=(output, output.T))
            output.square().sum().backward()
            optimizer.step()
            if measure:
                meter.sample('update')
            return model.weight.detach(), model.weight.grad, meter.summary() if measure else None

        with patch.object(torch.cuda, 'memory_stats', side_effect=AssertionError('CPU-only')):
            a, b, report = train(True)
            expected, gradients, _ = train(False)
        self.assertTrue(torch.equal(a, expected))
        self.assertTrue(torch.equal(b, gradients))
        before, after = [sample['devices']['cpu'] for sample in report['samples']]
        self.assertEqual(before, dict(weights_bytes=48, buffers_bytes=8, gradients_bytes=0,
                                      optimizer_bytes=0, inputs_bytes=32, activations_bytes=24,
                                      temporary_bytes=None, tensor_bytes=112, allocator=None))
        self.assertEqual(after['gradients_bytes'], 48)
        self.assertEqual(after['optimizer_bytes'], 48 * 2 + 4)
        self.assertEqual(after['tensor_bytes'], 204)
        self.assertIsNone(after['activations_bytes'])
        self.assertNotIn(str(a.data_ptr()), json.dumps(report))

    def test_one_parameter_walk_per_snapshot_including_replaced_gradients(self):
        model = torch.nn.Linear(3, 2, bias=False)
        model.weight.grad = model.weight.detach()
        meter = tuldok_log.MemoryMeter(model)
        with patch.object(model, 'parameters', wraps=model.parameters) as parameters:
            meter.sample('shared')
            model.weight.grad = torch.ones_like(model.weight)
            meter.sample('separate')
            self.assertEqual(parameters.call_count, 2)
        first, second = [s['devices']['cpu'] for s in meter.summary()['samples']]
        self.assertEqual((first['weights_bytes'], first['gradients_bytes']), (24, 0))
        self.assertEqual((second['weights_bytes'], second['gradients_bytes']), (24, 24))
        with patch.object(memory, 'MAX_NODES', 1), self.assertRaisesRegex(ValueError, 'traversal'):
            meter.sample('bounded')

    def test_partially_overlapping_storages_nested_state_and_no_live_reference(self):
        raw = bytearray(100)
        data = torch.frombuffer(raw, dtype=torch.uint8, count=60)
        more = torch.frombuffer(raw, dtype=torch.uint8, count=60, offset=30)
        model = torch.nn.Linear(1, 2, bias=False, dtype=torch.bfloat16)
        opt = torch.optim.SGD(model.parameters())
        opt.state[model.weight]['nested'] = {'a': [model.weight.detach(), torch.zeros(5)]}
        extra = torch.zeros(2, dtype=torch.float16)
        reference = weakref.ref(extra)
        meter = tuldok_log.MemoryMeter(model, opt)
        meter.sample('nested', inputs=data, activations={'a': more}, temporary=(more, extra))
        del extra
        self.assertIsNone(reference())
        sample = meter.summary()['samples'][0]['devices']['cpu']
        self.assertEqual(sample['weights_bytes'], 4)
        self.assertEqual(sample['optimizer_bytes'], 20)
        self.assertEqual(sample['inputs_bytes'], 60)
        self.assertEqual(sample['activations_bytes'], 30)
        self.assertEqual(sample['temporary_bytes'], 4)
        self.assertEqual(sample['tensor_bytes'], 118)

    def test_unavailable_storage_and_unknown_categories_are_explicit(self):
        model = torch.nn.Linear(2, 2)
        meter = tuldok_log.MemoryMeter(model)
        meter.sample('inspect', inputs=torch.empty(0), activations=torch.empty(8, device='meta'))
        sample = meter.summary()['samples'][0]
        self.assertEqual(sample['skipped_tensors'], 1)
        self.assertEqual(sample['devices']['cpu']['inputs_bytes'], 0)
        self.assertIsNone(sample['devices']['cpu']['optimizer_bytes'])
        self.assertIsNone(sample['devices']['cpu']['temporary_bytes'])

    def test_publication_during_failure_preserves_exception(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder, 'memory.json')
            with patch.dict(os.environ, {'TULDOK_MEMORY_REPORT': str(path)}):
                for _ in range(2):
                    with self.assertRaisesRegex(RuntimeError, 'original'):
                        with tuldok_log.MemoryMeter(torch.nn.Linear(1, 1)) as meter:
                            meter.sample('ready')
                            raise RuntimeError('original')
                self.assertEqual(json.loads(path.read_bytes())['samples'][0]['phase'], 'ready')


@unittest.skipUnless(DATABASE, 'Use disposable PostgreSQL.')
class Trial(unittest.TestCase):
    def setUp(self):
        root = tempfile.TemporaryDirectory()
        self.addCleanup(root.cleanup)
        self.root = Path(root.name)
        self.folder = self.root / 'project'
        env = patch.dict(os.environ, {local.HOME_VARIABLE: str(self.root / 'private'), 'CUDA_VISIBLE_DEVICES': ''})
        env.start()
        self.addCleanup(env.stop)
        self.addCleanup(self.drop)

    def drop(self):
        path = self.folder / 'tuldok.json'
        if path.exists():
            store.drop_project(json.loads(path.read_text())['id'])

    def trial(self, script, *args, output='weights.bin'):
        (self.root / 'fit.py').write_text(script)
        done = v1.trial(self.folder, 'profile', ['python', 'fit.py', '{output}', *args],
                        outputs={'weights': output}, interpreter=sys.executable,
                        use=['torch'] if CPU else [], stdlib=not CPU,
                        extra_env={'PYTHONPATH': str(REPOSITORY)}, confirm=lambda _: True)
        with store.open_project(self.folder) as project:
            return builds.run_details(project, done['run'])

    @unittest.skipUnless(CPU, 'Use CPU-only PyTorch.')
    def test_example_measures_attention_views_and_cross_entropy_targets(self):
        file = REPOSITORY / 'examples/work-budget/fit.py'
        row = self.trial(file.read_text(), '--memory', '--steps', '3', output='weights.pt')
        self.assertEqual(row['state'], 'succeeded', row['problem'])
        snapshots = row['memory_report']['samples']
        self.assertEqual([s['phase'] for s in snapshots], ['attention', 'loss', 'backward', 'update'])
        attention, loss, backward, update = [s['devices']['cpu'] for s in snapshots]
        # Embedding, QKV, LayerNorm and output projection. AdamW adds two
        # full moments and seven FP32 step counters, one per parameter tensor.
        weights = (256 * 64 + 3 * 64 * 65 + 2 * 64 + 256 * 65) * 4
        self.assertEqual(attention['weights_bytes'], weights)
        self.assertEqual(attention['inputs_bytes'], 8 * 97 * 8)
        self.assertEqual(attention['optimizer_bytes'], 2 * weights + 7 * 4)
        self.assertEqual(attention['activations_bytes'], 8 * 96 * 64 * 4 * (1 + 3 + 1))
        self.assertEqual(loss['temporary_bytes'], 8 * 96 * 8)
        self.assertEqual(loss['activations_bytes'], 4 * (8 * 96 * 256 + 1))
        self.assertEqual(backward['gradients_bytes'], weights)
        self.assertEqual(update['gradients_bytes'], weights)
        self.assertIsNone(update['temporary_bytes'])
        self.assertEqual(row['work_report']['window']['units'], 3 * 8 * 96)

    @unittest.skipUnless(CPU, 'Use CPU-only PyTorch.')
    def test_controlled_oom_keeps_prior_observations_and_never_creates_a_product(self):
        row = self.trial("""import torch
from tuldok_log import MemoryMeter
with MemoryMeter(torch.nn.Linear(4, 3)) as memory:
    memory.sample('before')
    raise RuntimeError('simulated CUDA out of memory')
""")
        self.assertEqual(row['state'], 'failed')
        self.assertIsNone(row['product'])
        self.assertEqual(row['memory_report']['samples'][0]['devices']['cpu']['weights_bytes'], 60)

    @unittest.skipUnless(CPU, 'Use CPU-only PyTorch.')
    def test_storage_is_private_immutable_and_visible_in_cli_and_budget(self):
        row = self.trial("""import pathlib, sys, torch
from tuldok_log import WorkMeter, MemoryMeter
model = torch.nn.Linear(4, 3)
meter = WorkMeter('small', 'items')
with MemoryMeter(model) as memory:
    with meter.step() as step:
        x = torch.ones(2, 4)
        step.compute(2)
        y = model(x)
    memory.sample('forward', inputs=x, activations=y)
meter.publish()
pathlib.Path(sys.argv[1], 'weights.bin').write_bytes(b'model')
""")
        self.assertEqual(row['state'], 'succeeded', row['problem'])
        self.assertEqual(os.listdir(row['product']['directory']), ['weights.bin'])
        report = row['memory_report']
        self.assertEqual(report['samples'][0]['devices']['cpu']['tensor_bytes'], 116)
        Path(row['directory'], 'memory.json').write_text('{}')
        self.assertEqual(v1.budget(self.folder, [row['id']])['runs'][0]['memory_report'], report)
        for command in ('run', 'budget'):
            shown = run(command, self.folder, row['id'])
            self.assertEqual(shown.returncode, 0, shown.stderr)
            self.assertIn('forward', shown.stdout)
            self.assertIn('116 B', shown.stdout)

    def test_unsafe_measurement_does_not_discard_valid_product(self):
        row = self.trial("""import os, pathlib, sys
pathlib.Path(sys.argv[1], 'weights.bin').write_bytes(b'model')
pathlib.Path(os.environ['TULDOK_MEMORY_REPORT']).symlink_to('/dev/zero')
""")
        self.assertEqual(row['state'], 'succeeded', row['problem'])
        self.assertEqual(row['memory_report'], {'status': 'invalid'})
