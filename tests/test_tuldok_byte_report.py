"""Independent checks for the offline decoder validation report."""
import importlib.util
from pathlib import Path
import unittest


path = Path(__file__).resolve().parents[1] / 'examples/byte-decoder/byte_report.py'
spec = importlib.util.spec_from_file_location('byte_report', path)
report = importlib.util.module_from_spec(spec)
spec.loader.exec_module(report)


def points():
    return [dict(case='a', step=i, target=255, prediction=257, byte_nll=2., nll=2.) for i in range(1, 129)]


class ByteReport(unittest.TestCase):
    def test_align_steps_and_preserve_special_predictions(self):
        self.assertEqual(report.panel(reversed(points()), {'a': 2.}), {'a': points()})

    def test_refuse_invalid_windows(self):
        rows = points()
        for bad in (rows[:-1], rows + rows[:1], rows[1:] + [dict(rows[0], step=129)]):
            with self.assertRaises(ValueError):
                report.panel(bad, {'a': 2.})
        for key, value in [('case', 'b'), ('step', True), ('target', -1), ('target', 256),
                           ('prediction', 258), ('prediction', False), ('byte_nll', float('nan')),
                           ('nll', float('inf')), ('byte_nll', -1), ('nll', 1.5)]:
            with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                report.panel([dict(rows[0], **{key: value}), *rows[1:]], {'a': 2.})
        with self.assertRaisesRegex(ValueError, 'Terminal'):
            report.panel(rows, {'a': 2.01})

    def test_pair_before_ranking_and_use_the_same_omission(self):
        pairs = [dict(seed=s, full={'b': points(), 'a': points()}, local={'a': points(), 'b': points()})
                 for s in (17, 29)]
        # Opposite seed effects, tied mean increases at steps 1 and 33.
        for pair, losses in zip(pairs, [(5., 4.), (1., 2.)], strict=True):
            for case in pair['local'].values():
                case[0]['byte_nll'], case[32]['byte_nll'] = losses
        result = report.describe(pairs, 32)
        peak = result['largest']
        self.assertEqual((result['worse'], peak['case'], peak['step']), (2, 'a', 1))
        self.assertEqual([x['mean'] for x in result['seeds']], [5/128, -1/128])
        self.assertEqual(result['seeds'][0]['inside'], 3/32)
        self.assertEqual(result['seeds'][0]['beyond'], 2/96)
        self.assertEqual(peak['without_position'], 1/127)
        self.assertEqual([x['without_position'] for x in peak['by_seed']], [2/127, 0])
        pairs[1]['local']['a'][0]['target'] = 0
        with self.assertRaises(ValueError):
            report.describe(pairs, 32)
        del pairs[1]['local']['a']
        with self.assertRaises(ValueError):
            report.describe(pairs, 32)
