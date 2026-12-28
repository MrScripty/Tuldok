"""A CUDA interpreter can also run CPU-only steps without touching a device."""
import json
import os
from pathlib import Path
import sys
from unittest import mock

from test_tuldok_project_builds import BuildCase
from tuldok_project import builds, environments, store


class SharedRuntime(BuildCase):
    reference = 'environments/test-python'
    cpu = 'steps/gpu-one'
    gpu = 'steps/gpu-two'

    def setUp(self):
        super().setUp()
        self.enterContext(mock.patch.dict(os.environ, CUDA_VISIBLE_DEVICES=''))
        self.edit(self.reference, lambda d: d.update(device='cuda', packages={'torch': '2.5.1'}))
        self.edit(self.cpu, lambda d: d['run']['resources'].update(gpu=False))
        self.commit('Use the same environment for a CPU step and a GPU step.')
        self.record = dict(python='3.12.3', executable=sys.executable, packages={'torch': '2.5.1'},
                           cuda=dict(available=True, device='fixture'))
        with self.opened() as project, mock.patch.object(environments, 'probe', return_value=(self.record, [])):
            self.connected = environments.connect(project, self.reference, sys.executable)
        self.assertTrue(self.connected['ok'])

    def metadata(self, **changes):
        report = {key: value for key, value in self.record.items() if key != 'cuda'}
        return mock.patch.object(environments, 'probe', return_value=(dict(report, **changes), []))

    def assert_binding_unchanged(self):
        with self.opened() as project:
            self.assertEqual(environments.show(project, self.reference), self.connected)

    def test_hidden_cpu_build_while_gpu_is_reserved(self):
        with builds.gpu_slot(True), self.metadata() as probe:
            result = self.build(self.cpu)
        self.assertTrue(result['ok'])
        self.assertEqual(probe.call_count, 1)
        self.assertEqual(probe.call_args.args[1]['device'], 'cpu')
        product, = self.products(self.cpu)
        times = json.loads((Path(product['directory']) / 'times.json').read_bytes())
        self.assertEqual(times['cuda_visible_devices'], '')
        self.assert_binding_unchanged()

    def test_cpu_launch_still_requires_the_recorded_metadata(self):
        for change in (dict(python='3.12.4'), dict(executable='/changed'), dict(packages={'torch': '2.5.0'})):
            with self.subTest(change=change), self.metadata(**change):
                with self.assertRaisesRegex(store.ProjectError, 'changed|torch'):
                    self.build(self.cpu)
                self.assertFalse(self.runs())
                self.assert_binding_unchanged()

    def test_failed_probe_cannot_launch_or_overwrite_the_binding(self):
        with mock.patch.object(environments, 'probe', return_value=(None, ['interpreter unavailable'])):
            with self.assertRaisesRegex(store.ProjectError, 'interpreter unavailable'):
                self.build(self.cpu)
        self.assertFalse(self.runs())
        self.assert_binding_unchanged()

    def test_hidden_gpu_build_still_refuses_to_start(self):
        with mock.patch.object(environments, 'probe', side_effect=AssertionError('unexpected probe')):
            result = self.build(self.gpu)
        self.assertFalse(result['ok'])
        self.assertFalse(self.products(self.gpu))
        self.assert_binding_unchanged()

    def test_mixed_plan_rechecks_device_before_gpu_launch(self):
        def probe(_python, definition, *, device_env=None):
            if definition['device'] == 'cpu':
                return {key: value for key, value in self.record.items() if key != 'cuda'}, []
            self.assertEqual(device_env['CUDA_VISIBLE_DEVICES'], 'fixture-only')
            with self.assertRaisesRegex(store.ProjectError, 'GPU is busy'), builds.gpu_slot(True):
                self.fail('CUDA verification needs the reservation')
            return dict(self.record, cuda=dict(available=True, device='replacement')), []

        with mock.patch.dict(os.environ, CUDA_VISIBLE_DEVICES='fixture-only'), \
                mock.patch.object(environments, 'probe', side_effect=probe) as checks:
            result = self.build(self.cpu, self.gpu)
        self.assertFalse(result['ok'])
        self.assertEqual([call.args[1]['device'] for call in checks.call_args_list], ['cpu', 'cuda'])
        self.assertEqual(len(self.products(self.cpu)), 1)
        self.assertFalse(self.products(self.gpu))
        self.assert_binding_unchanged()

    def test_unverified_binding_does_not_get_a_cpu_shortcut(self):
        failed = dict(self.record, cuda=dict(available=False))
        with mock.patch.object(environments, 'probe', return_value=(failed, [])) as checks:
            with self.opened() as project:
                self.assertFalse(environments.check(project, self.reference)['ok'])
            with self.assertRaisesRegex(store.ProjectError, 'CUDA|failing|not ready'):
                self.build(self.cpu)
        self.assertTrue(all(call.args[1]['device'] == 'cuda' for call in checks.call_args_list))
        self.assertFalse(self.runs())
