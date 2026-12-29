"""Practical criteria use both intervals on exactly the same training seeds."""
import unittest

from test_tuldok_project_builds import BuildCase
from test_tuldok_project_uncertainty import _pair, _study
from tuldok_project import uncertainty, v1
from tuldok_project.errors import ProjectError


def study(primary='lower', other='higher', within=False, constant=False):
    def panel(label, direction, values):
        result = _study([_pair(i, [d, d]) for i, d in enumerate(values)], count=2)
        result.benchmark['metric'] = dict(id=label, better=direction)
        if within:
            for a, b in result.pairs:
                b.evidence['fit']['run'] = a.evidence['fit']['run']
                b.evidence['training_runs'] = a.evidence['training_runs'][:]
        return result
    total = panel('cost', primary, (-4., -3., -4., -5.))
    total.secondary = panel('quality', other, [0.]*4 if constant else (0., -.1, 0., .1))
    return total


class Margins(unittest.TestCase):
    def compare(self, data, margins, unit='fit'):
        return uncertainty.tradeoff(data, fields=[], limit=1, interval_method='paired-t', unit=unit,
                                    margins=margins)['tradeoff']['margins']

    def test_boundaries_are_strict_and_use_even_hidden_pairs(self):
        result = self.compare(study(), (2., .2))
        self.assertEqual(result['status'], 'met')
        gain, loss = result['gain_lower'], result['loss_upper']
        self.assertAlmostEqual(gain, 4-3.1824463052837095/6**.5)
        self.assertAlmostEqual(loss, .1*3.1824463052837095/6**.5)
        for limits in ((gain, .2), (2., loss), (3., .2), (2., .1)):
            self.assertEqual(self.compare(study(), limits)['status'], 'not_met')
        self.assertEqual(self.compare(study(primary='higher'), (0., 1.))['status'], 'not_met')

    def test_opposite_directions_and_unavailable_interval(self):
        data = study(primary='higher', other='lower')
        for pair in data.pairs:
            for key, (x, _) in pair[0].rows.items():
                pair[0].rows[key] = (x-10, None)
        for pair in data.secondary.pairs:
            for key, (x, _) in pair[1].rows.items():
                pair[1].rows[key] = (x+.2, None)
        result = self.compare(data, (4., .3))
        self.assertAlmostEqual(result['gain_lower'], 6-3.1824463052837095/6**.5)
        self.assertAlmostEqual(result['loss_upper'], .2+.1*3.1824463052837095/6**.5)
        self.assertEqual(result['status'], 'not_met')
        missing = self.compare(study(constant=True), (0., .1))
        self.assertEqual(missing['status'], 'unavailable')
        self.assertIsNone(missing['loss_upper'])

    def test_shared_within_each_pair_only(self):
        with self.assertRaisesRegex(ProjectError, 'same recorded'):
            self.compare(study(), (1., .2), 'within-fit')
        data = study(within=True)
        self.assertEqual(self.compare(data, (1., .2), 'within-fit')['status'], 'met')
        for panel in (data, data.secondary):
            for side in panel.pairs[-1]:
                side.evidence['training_runs'].append('a0')
        with self.assertRaisesRegex(ProjectError, 'across pairs'):
            self.compare(data, (1., .2), 'within-fit')

    def test_options(self):
        def check(**opts):
            with self.assertRaisesRegex(ProjectError, 'margins'):
                v1.uncertainty('unused', 'cost', [], unit='fit', **opts)
        for bad in [(1., -1.), (-1., 0), (True, 0), [1, float('nan')], [1, float('inf')], [1], 'xy', (10**500, 0)]:
            check(tradeoff='quality', margins=bad, interval_method='paired-t')
        check(margins=(1, 0), interval_method='paired-t')
        check(tradeoff='quality', margins=(0., 1.))




class ManagedMargins(BuildCase):
    def test_same_fits_both_metrics_and_exit_status(self):
        import json
        from test_tuldok_project_cli import run

        subjects = []
        for seed in (1, 2, 3, 4):
            recipe = json.loads((self.folder/'recipes/fit-b.json').read_bytes())
            recipe['run']['settings']['seed'] = seed
            name = f'fit-{seed}'
            (self.folder/f'recipes/{name}.json').write_text(json.dumps(recipe))
            for arg in ['raw', 'changed']:
                subjects.append(dict(name=f'{arg}-{seed}', recipe='recipes/'+name,
                                     argument=arg+':{recipe}/weights.json'))
        self.edit('benchmarks/score', lambda doc: doc.update(subjects=subjects))
        script = self.code/'score.py'
        self.write_code('score.py', script.read_text().replace('open(arguments.subject,',
                      "open(arguments.subject.partition(':')[2],").replace('error = abs(number - constant)', """
    change = arguments.subject.startswith('changed:')
    seed = int(arguments.name[-1])
    error = 10 - (2 + .1*seed if change else 0)""").replace(
            'time.perf_counter() - started', '1 + (.01*seed if change else 0)'))
        self.commit('Two physical corrections on each of four fits.')
        self.build_all()
        before = self.runs()
        pairs = v1.pair_seeds('score', 'raw-', 'changed-')
        args = ('uncertainty', self.folder, 'error', '--unit', 'within-fit', '--pair-seeds', 'score', 'raw-',
                'changed-', '--tradeoff', 'seconds', '--interval-method', 'paired-t', '--require-margins', '2')
        for maximum, code in [(.1, 0), (.04, 3)]:
            api = v1.uncertainty(self.folder, 'error', pairs, unit='within-fit', tradeoff='seconds',
                                 interval_method='paired-t', margins=(2, maximum))
            cli = run(*args, str(maximum), '--json')
            self.assertEqual(cli.returncode, code, cli.stderr)
            self.assertEqual(json.loads(cli.stdout), api)
            self.assertEqual(api['tradeoff']['counts'], {'better_worse': 4})
        self.assertIn('loss upper bound', run(*args, '.04').stdout)
        self.assertEqual(self.runs(), before)
