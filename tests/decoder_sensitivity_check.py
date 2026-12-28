"""Cross-check every reported mean directly from JSON decimal values and independent case sets."""
from decimal import Decimal
import json
from pathlib import Path


def verify(test, products, report, matched):
    scores = {}
    for product in products:
        if product['reference'] == 'benchmarks/span-validation':
            name = product['subject']
            test.assertEqual(product['run_id'], report['evaluations'][name])
            values = json.loads((Path(product['directory']) / 'results.json').read_bytes(), parse_float=Decimal)['values']
            scores[name] = {row['case']: row['value'] for row in values}
            test.assertEqual(len(scores[name]), 32)

    errors = []
    seeds = sorted({int(name.rsplit('-s', 1)[1]) for name in scores})
    panel = set(next(iter(scores.values())))

    def check(group, selected):
        if not selected:
            test.assertIsNone(group)
            return
        test.assertEqual(group['cases'], len(selected))
        test.assertEqual([r['seed'] for r in group['by_seed']], seeds)
        for key in ('full', 'local', 'difference'):
            sums = []
            for row in group['by_seed']:
                seed = row['seed']
                full, local = (sum(scores[f'span-{arm}-s{seed}'][c] for c in selected) for arm in ('full', 'local'))
                total = {'full': full, 'local': local, 'difference': local - full}[key]
                sums.append(total)
                errors.append(abs(Decimal(row[key]) - total / len(selected)))
            errors.append(abs(Decimal(group[key]) - sum(sums) / (len(selected) * len(seeds))))

    check(report['primary'], panel)
    test.assertEqual([view['phrase_words'] for view in report['sensitivity']], [5, 3])
    for view in report['sensitivity']:
        hits = matched[view['phrase_words']]
        test.assertEqual(view['matched_cases'], sorted(hits))
        check(view['matched'], hits)
        check(view['remaining'], panel - hits)
    test.assertLessEqual(max(errors), Decimal('1e-12'))
    return len(errors), max(errors)
