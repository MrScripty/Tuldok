"""Exercise the starting-teacher intervention without changing student weights or training randomness."""
from importlib import metadata
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch


class TeacherStart(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            if not metadata.version('torch').endswith('+cpu'):
                raise unittest.SkipTest('Requires CPU PyTorch.')
            metadata.version('safetensors')
        except metadata.PackageNotFoundError as exc:
            raise unittest.SkipTest('Requires PyTorch and SafeTensors.') from exc
        import torch
        from safetensors import torch as tensors  # noqa: F401
        from tuldok_project import v1  # noqa: F401
        cls.torch = torch
        cls.addClassCleanup(torch.set_rng_state, torch.get_rng_state())
        root = Path(__file__).resolve().parents[1]/'examples'
        paths = [str(root/'plume-jepa'), str(root/'plume-world/code'), *sys.path]
        with patch.object(sys, 'path', paths), patch.dict(sys.modules):
            for name in ('jepa', 'simulate', 'prepare_readouts', 'prepare_teacher', 'prepare_teacher_start'):
                sys.modules.pop(name, None)
            import jepa
            import prepare_teacher_start
            cls.jepa, cls.study = jepa, prepare_teacher_start

    def test_only_the_frozen_target_changes(self):
        torch = self.torch
        torch.manual_seed(71)
        donor = self.jepa.JEPA(16)
        torch.manual_seed(97)
        model = self.jepa.JEPA(16)
        before = {k: v.clone() for k, v in model.state_dict().items()}
        state = torch.get_rng_state()
        model.start_teacher(71)
        self.assertTrue(torch.equal(state, torch.get_rng_state()))
        self.assertFalse(any(p.requires_grad for p in model.target.parameters()))
        for k, v in model.state_dict().items():
            expected = donor.state_dict()[k] if k.startswith('target.') else before[k]
            self.assertTrue(torch.equal(expected, v), k)
        model.update_target()
        for target, old, student in zip(model.target.parameters(), donor.target.parameters(),
                                        model.context.parameters(), strict=True):
            self.assertTrue(torch.equal(target, old.lerp(student, 0.01)))

    def test_teacher_does_not_override_the_encoder_or_predictor_draw(self):
        model = self.jepa.initialize(dict(width=16, seed=97, encoder_seed=71, predictor_seed=83, teacher_seed=109))
        for name, seed in [('context', 71), ('predictor', 83), ('target', 109)]:
            self.torch.manual_seed(seed)
            source = getattr(self.jepa.JEPA(16), name)
            for a, b in zip(getattr(model, name).parameters(), source.parameters(), strict=True):
                self.assertTrue(self.torch.equal(a, b), name)

    def test_pilot_has_a_matched_control_per_student(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)/'study'
            self.study.prepare(root, quick=True)
            files = root/'project/recipes'
            self.assertEqual(len(list(files.glob('*.json'))), 8)
            for student in (307, 311):
                for teacher in (307, 311):
                    for arm in ('jepa', 'center'):
                        key = f'{arm}-s{student}-t{teacher}'
                        recipe = json.loads((files/(key+'.json')).read_text())
                        cfg = recipe['run']['settings']
                        self.assertEqual((cfg['seed'], cfg['teacher_seed'], cfg['stream']), (student, teacher, 307))
                        self.assertEqual('derived_from' in recipe, arm != 'jepa' or student != teacher)
            with self.assertRaises(ValueError):
                self.study.prepare(root, quick=True)
