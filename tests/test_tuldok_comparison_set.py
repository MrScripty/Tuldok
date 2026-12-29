"""One read of current evidence must give the same answers as individual comparisons."""
import json
from pathlib import Path
import unittest
from unittest.mock import patch

from test_tuldok_project_builds import BuildCase
from test_tuldok_project_cli import run
from tuldok_project import study_runs, v1
from tuldok_project.errors import ProjectError


DESIGN = dict(benchmark='score', contrasts=[['base-', 'try-'], ['try-', 'base-']],
              outcomes=[['error'], ['seconds', 'error']])


def expand(result):
    for report in result['reports']:
        rows = []
        for pair in report['pairs']:
            row = dict(pair)
            for side in ('baseline', 'candidate'):
                row[side] = result['evidence'][row.pop(side+'_index')]
            rows.append(row)
        yield dict(report, format=result['report_format'], pairs=rows)


class Selection(unittest.TestCase):
    def test_existing_metric_can_follow_options(self):
        from tuldok_project.__main__ import _parse

        args = ['uncertainty', 'project', '--unit', 'fit', '--pair', 'aa', 'bb']
        for position in (2, 4, len(args)):
            parsed = _parse([*args[:position], 'error', *args[position:]])
            self.assertEqual((parsed.folder, parsed.metric, parsed.pair), ('project', 'error', [['aa', 'bb']]))
        extra = run(*args, 'error', 'seconds', database=False)
        self.assertEqual(extra.returncode, 2)
        self.assertIn('unrecognized arguments', extra.stderr)


    def test_closed_and_bounded_before_project_access(self):
        for change in [dict(extra=1), dict(benchmark=['x']), dict(contrasts=[]),
                       dict(contrasts=[['left', 'right']]*2), dict(contrasts=[['x', 'x']]),
                       dict(contrasts=[['x', ['y']]]), dict(outcomes=[['x', 'x']]),
                       dict(outcomes=['error']), dict(outcomes=[['x', 'y', 'z']]),
                       dict(outcomes=[[f'm{i}'] for i in range(9)]),
                       dict(contrasts=[['a', f'b{i}'] for i in range(33)])]:
            with self.subTest(change=change), self.assertRaises(ProjectError):
                v1.uncertainty('unused', comparisons=dict(DESIGN, **change), unit='fit')
        for option in [dict(metric='x'), dict(pairs=[]), dict(tradeoff='x'), dict(components=[]),
                       dict(arm='other'), dict(matrix_design={}), dict(final=True), dict(change=[]),
                       dict(secondary_metric='x'), dict(margins=(0, 0))]:
            with self.subTest(option=option), self.assertRaises(ProjectError):
                v1.uncertainty('unused', unit='fit', comparisons=DESIGN, interval_method='paired-t', **option)
        with self.assertRaisesRegex(ProjectError, 'within-fit'):
            v1.uncertainty('unused', comparisons=DESIGN, unit='case')


class Comparisons(BuildCase):
    def prepare(self):
        subjects = []
        for seed in (1, 2, 3):
            recipe = json.loads((self.folder/'recipes/fit-b.json').read_bytes())
            recipe['run']['settings']['seed'] = seed
            (self.folder/f'recipes/fit-{seed}.json').write_text(json.dumps(recipe))
            for arm in ('base', 'try'):
                subjects.append(dict(name=f'{arm}-{seed}', recipe=f'recipes/fit-{seed}',
                                     argument=arm+':{recipe}/weights.json'))
        self.edit('benchmarks/score', lambda doc: doc.update(subjects=subjects))
        code = (self.code/'score.py').read_text().replace('open(arguments.subject,',
                                                          "open(arguments.subject.partition(':')[2],")
        self.write_code('score.py', code.replace('error = abs(number - constant)', """
    seed = int(arguments.name[-1])
    changed = arguments.subject.startswith('try:')
    error = 10 - seed if changed else 10""").replace('time.perf_counter() - started', '1.'))
        self.commit('Compare two treatments of the same weights')
        self.build_all()

    def test_reuse_output_order_limits_intervals_and_exit(self):
        self.prepare()
        before = self.runs()
        options = dict(unit='within-fit', interval_method='paired-t', limit=1)
        with patch.object(study_runs, '_observations', wraps=study_runs._observations) as read:
            result = v1.uncertainty(self.folder, comparisons=DESIGN, **options)
        self.assertEqual(read.call_count, 6)
        self.assertEqual(len(result['evidence']), 6)
        self.assertEqual(result['format'], 'tuldok_uncertainty_set_v1')
        self.assertEqual(result['selection'], DESIGN)
        reports = list(expand(result))
        self.assertEqual(len(reports), 4)
        for i, (left, right) in enumerate(DESIGN['contrasts']):
            pairs = v1.pair_seeds('score', left, right)
            self.assertEqual(reports[2*i], v1.uncertainty(self.folder, 'error', pairs, **options))
            self.assertEqual(reports[2*i+1], v1.uncertainty(self.folder, 'seconds', pairs, tradeoff='error', **options))
        self.assertEqual(reports[0]['estimate']['difference'], -2.)
        self.assertIsNone(reports[1]['interval'])
        args = ('uncertainty', self.folder, '--comparisons', '-', '--unit', 'within-fit', '--limit', '1',
                '--interval-method', 'paired-t')
        repeated = run(*args, '--comparisons', '-', stdin=json.dumps(DESIGN))
        self.assertIn('once', repeated.stderr)
        cli = run(*args, '--require-interval', '--json', stdin=json.dumps(DESIGN))
        self.assertEqual(cli.returncode, 3, cli.stderr)
        self.assertEqual(json.loads(cli.stdout), result)
        design = dict(DESIGN, outcomes=[['error', 'seconds']])
        cli = run(*args, '--require-margins', '0', '0', stdin=json.dumps(design))
        self.assertEqual(cli.returncode, 3, cli.stderr)
        self.assertIn('loss upper bound unavailable', cli.stdout)
        self.assertIn('pointwise', cli.stdout)
        self.assertIn('lower is better', cli.stdout)
        with self.assertRaisesRegex(ProjectError, 'Shared'):
            v1.uncertainty(self.folder, comparisons=design, unit='fit')
        self.assertEqual(self.runs(), before)

    def test_invalid_last_group_or_metric_corruption_and_combined_limits(self):
        self.prepare()
        args = ('uncertainty', self.folder, '--comparisons', '-', '--unit', 'within-fit', '--json')
        for change in [dict(contrasts=[['base-', 'try-'], ['try-', 'try-1']]),
                       dict(outcomes=[['error'], ['absent']])]:
            cli = run(*args, stdin=json.dumps(dict(DESIGN, **change)))
            self.assertNotEqual(cli.returncode, 0)
            self.assertEqual(cli.stdout, '')
        code = self.code/'score.py'
        original = code.read_bytes()
        code.write_bytes(original+b'\n')
        with self.assertRaisesRegex(ProjectError, 'built and current'):
            v1.uncertainty(self.folder, comparisons=DESIGN, unit='within-fit')
        code.write_bytes(original)
        with patch.object(study_runs, 'MAX_ROWS', 1), self.assertRaisesRegex(ProjectError, 'measurement rows'):
            v1.uncertainty(self.folder, comparisons=DESIGN, unit='within-fit')
        files = self.products('benchmarks/score')
        combined = sum(p['outputs']['results']['bytes'] for p in files)
        with patch.object(study_runs, 'MAX_BYTES', combined - 1), self.assertRaises(ProjectError):
            v1.uncertainty(self.folder, comparisons=DESIGN, unit='within-fit')
        product = files[-1]
        path = Path(product['directory'], product['outputs']['results']['path'])
        path.chmod(0o644)
        path.write_bytes(path.read_bytes()+b' ')
        with self.assertRaises(ProjectError):
            v1.uncertainty(self.folder, comparisons=DESIGN, unit='within-fit')
