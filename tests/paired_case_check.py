"""Cross-check the selected seed's full primary panel using the raw values interface."""
import json

from tuldok_project import v1


def check_paired_cases(test, cli, design, benchmark):
    control, candidate = [f"{design['name']}-{arm['name']}-s17" for arm in design['arms']]
    metric = design['metric']

    def runs():
        return {row['id'] for row in json.loads(cli('runs', '--json'))}

    def read(subject):
        doc = json.loads(cli('values', benchmark, '--subject', subject, '--metric', metric, '--json'))
        values = {(row['case'], row['group']): row['value'] for row in doc['values']}
        test.assertEqual(len(values), doc['total'])
        return values

    before = runs()
    left, right = read(control), read(candidate)
    test.assertTrue(left)
    test.assertEqual(left.keys(), right.keys())
    expected = sorted(left, key=lambda k: (left[k] - right[k], k))
    page = json.loads(cli('cases', benchmark, '--subject', candidate, '--metric', metric,
                          '--baseline', control, '--rank', 'regression', '--limit', '50', '--json'))
    # All three reference studies prepare an isolated study/project under the test root.
    with v1.Project(test.root / 'study' / 'project') as project:
        ranked = project.compare(benchmark, candidate, control, metric, rank='regression')
    for field in ('selected', 'selected_group', 'total', 'rows', 'lineage', 'comparison'):
        test.assertEqual(ranked[field], page[field])
    test.assertEqual(page['better'], 'lower')
    test.assertEqual(page['total'], len(expected))
    test.assertEqual([(r['case'], r['group']) for r in page['rows']], expected)
    test.assertEqual((page['selected'], page['selected_group']), expected[0])
    for key, row in zip(expected, page['rows'], strict=True):
        test.assertEqual((row['value'], row['baseline']), (right[key], left[key]))
        test.assertEqual(row['difference'], right[key] - left[key])
        outcome = 'equal' if right[key] == left[key] else 'worse' if right[key] > left[key] else 'better'
        test.assertEqual(row['outcome'], outcome)
    for source, name in [(page, candidate), (page['comparison'], control)]:
        lineage = {r['reference']: r['run'] for r in source['lineage']}
        test.assertIn(benchmark, lineage)
        test.assertIn('recipes/' + name, lineage)
        test.assertTrue(any(ref.startswith('datasets/') for ref in lineage))
        test.assertTrue(set(lineage.values()) <= before)
    test.assertEqual(before, runs())
