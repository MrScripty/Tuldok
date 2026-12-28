"""Exercise the search comparison without making Optuna an application dependency."""
import unittest

from scripts import benchmark_halving as search


class Comparison(unittest.TestCase):
    def test_report_matches_unpruned_g12_scores_and_independent_decisions(self):
        root = search.base.ROOT / 'docs/plans/single-computer-ai-research'
        baseline = search.base.read(root / 'g12-halving.json')['results'][0]['control']['trials']
        report = search.base.read(root / 'b14-halving.json')
        controls = {c['rate']: c for c in report['controls']}
        for trial in baseline:
            self.assertEqual(controls[trial['rate']]['validation'], trial['validation'])
        self.assertEqual(len(report['blocks']), 4)
        self.assertEqual(report['summary'], search.summarize(report['blocks']))
        for block in report['blocks']:
            rates = block['rates']
            a, b = (dict(controls[rate]['validation']) for rate in rates)
            for engine in search.ENGINES:
                run = block[engine]
                first, new = run['trials']
                self.assertGreater(min(run['first'], run['extension']), 0)
                self.assertEqual([first['rate'], new['rate']], rates)
                self.assertEqual(run['winner'], [0.002, min(a[240], b[240])])
                self.assertEqual(first['state'], 'completed')
                self.assertEqual(first['decisions'], [[s, True] for s in search.RUNGS])
                for trial in (first, new):
                    if trial['state'] == 'completed':
                        self.assertEqual(trial['trace'], controls[trial['rate']]['trace'])
                expected = [list(row) for row in search.decisions(b, a)]
                self.assertEqual(search.check_extension(first, run['trials'], expected), run['gap'])

    def test_decisions_use_only_available_scores_and_stop_at_rejection(self):
        first = {20: 1., 40: 2., 60: 3., 80: 4.}
        self.assertEqual(search.decisions(first, {}), [(20, True), (40, True), (80, True)])
        self.assertEqual(search.decisions(first, {20: 1., 40: 1., 80: 4.}), [(20, True), (40, False)])
        self.assertEqual(search.decisions(first, {20: 0.}), [(20, False)])

    def test_check_rejects_wrong_fit_reuse_and_late_or_false_decisions(self):
        first = dict(fit='a', state='completed', steps=240, decisions=[(20, True)])
        other = dict(fit='b', state='pruned', steps=26, decisions=[(20, False)])
        self.assertEqual(search.check_extension(first, [first, other], [(20, False)]), 6)
        for changed in [dict(first, fit='x'), dict(first, steps=239)]:
            with self.assertRaises(ValueError):
                search.check_extension(first, [changed, other], [(20, False)])
        for changed in [dict(other, fit='a'), dict(other, state='completed'),
                        dict(other, decisions=[(40, False)]), dict(other, steps=19)]:
            with self.assertRaises(ValueError):
                search.check_extension(first, [first, changed], [(20, False)])
