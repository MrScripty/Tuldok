"""Run with a disposable PostgreSQL service, Node and headless Chromium."""
import os
import subprocess
import sys
import unittest

import test_tuldok_project_builds as fixture
from test_tuldok_project_case_inspection import build_regression_panel


class Inspection(fixture.BuildCase):
    def browse(self, scenario):
        subprocess.run(['node', 'tests/acceptance_project_workspace.cjs', self.folder,
                        sys.executable, '--cases', os.environ.get('TULDOK_CASE_SHOTS', self.temporary / 'shots'),
                        scenario], cwd=fixture.REPOSITORY, check=True, timeout=120)

    def test_paired_order(self):
        build_regression_panel(self)
        before = self.runs()
        self.browse('regression')
        self.assertEqual(self.runs(), before)

    def test_committed_recovery(self):
        self.recover('recover')

    def test_delayed_committed_recovery(self):
        self.recover('recover-delayed')

    def recover(self, scenario):
        self.assertTrue(self.build('benchmarks/score', scratch=True)['ok'])
        self.browse(scenario)
        self.assertEqual(self.plan('benchmarks/score')['counts']['build'], 0)
        self.assertFalse(any(p['scratch'] for p in self.products()))

    def test_repeated_case(self):
        self.edit('benchmarks/score', lambda doc: doc.update(summary={'group_by': ['region']}))
        source = (self.code / 'score.py').read_text()
        self.write_code('score.py', source[:source.index('values = []')] + """
values = [dict(case='case-2', metric='error', value=5, group=dict(region='upper')),
          dict(case='case-2', metric='error', value=4, group=dict(region='lower'))]
with open(os.path.join(arguments.out, 'predictions.json'), 'w') as handle:
    json.dump([dict(case='case-2', target=1, prediction=6, error=5)], handle)
""" + source[source.index('document = '):])
        self.commit('Repeat one case across regions')
        self.build_all()
        self.browse('regions')

    def test_chart_group(self):
        def benchmark(doc):
            doc['subjects'] = [dict(doc['subjects'][0], title='PLIC')]
            doc['metrics'].reverse()  # the chart metric is not the default
            doc['metrics'][1].update(units='mm')
            doc['summary'] = {'group_by': ['grid', 'region']}
        self.edit('benchmarks/score', benchmark)
        self.edit('charts/score-ranking', lambda doc: doc.update(group='grid', statistic='max'))
        # Small stand-in with a second dimension and enough observations for two pages.
        source = (self.code / 'score.py').read_text()
        self.write_code('score.py', source[:source.index('values = []')] + """
values = [
    dict(case='coarse', metric='error', value=5.88, group=dict(grid='G15')),
    dict(case='fine', metric='error', value=2.45, group=dict(grid='G60', region='top')),
    dict(case='missing', metric='error', value=None, reason='sensor offline', group=dict(grid='G60')),
    dict(case='elapsed', metric='seconds', value=0.1, group=dict(grid='G60')),
]
values.extend(dict(case=f'other-{i}', metric='error', value=1, group=dict(grid='G60')) for i in range(50))
""" + source[source.index('document = '):])
        self.commit('Measure PLIC by grid')
        self.build_all()
        self.browse('grid')


if __name__ == '__main__':
    unittest.main()
