"""Preparation must reject a missing training adapter before creating a project."""
from importlib import metadata
from pathlib import Path
import runpy
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

EXAMPLES = Path(__file__).resolve().parents[1] / 'examples'


class StudyRuntime(unittest.TestCase):
    def test_only_pin_packaging_for_writer_versions_that_declare_it(self):
        try:
            import packaging.version  # noqa: F401
        except ImportError:
            self.skipTest('Requires packaging to check optional requirement markers.')
        packages = runpy.run_path(str(EXAMPLES / 'study_runtime.py'))['training_packages']
        modules = {'torch': SimpleNamespace(version=SimpleNamespace(cuda='12.8')),
                   'safetensors.torch': SimpleNamespace(save_file=object())}
        with patch.dict(sys.modules, modules), patch.object(metadata, 'version', return_value='1.0'):
            for dependencies, needed in [([], False), (["packaging ; extra == 'testing'"], False),
                                         (["packaging ; extra == 'torch'"], True)]:
                with self.subTest(dependencies=dependencies), patch.object(metadata, 'requires', return_value=dependencies):
                    self.assertEqual('packaging' in packages(True), needed)

    def test_missing_writer_stops_all_three_studies_before_data_or_gpu_access(self):
        try:
            import torch
            import numpy  # noqa: F401
        except ImportError:
            self.skipTest('Requires PyTorch and NumPy.')
        with tempfile.TemporaryDirectory() as tmp, \
                patch.object(torch.version, 'cuda', '12.8'), \
                patch.object(torch.cuda, 'is_available', side_effect=AssertionError), \
                patch.object(metadata, 'version', return_value='1.0'):
            for name in ('byte-decoder', 'character-flow', 'plume-world'):
                root = Path(tmp) / name
                extra = [root / 'absent'] if name == 'character-flow' else []
                with self.subTest(name=name), patch.object(sys, 'path', sys.path.copy()), \
                        patch.dict(sys.modules, {'safetensors.torch': None}):
                    module = runpy.run_path(str(EXAMPLES / name / 'prepare.py'))
                    with self.assertRaisesRegex(ValueError, r'safetensors\[torch\]'):
                        module['prepare'](root, *extra, 'study')
                    self.assertFalse(root.exists())
