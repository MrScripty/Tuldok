"""Revisit the same starts with a fifth prediction. Use verified local F20 exports."""
import json
from pathlib import Path
import sys

import numpy as np
import torch

from tuldok_project import v1
from verify import PANELS, SEEDS, two


def panel(data, number):
    def read(field):
        return data[f'{number}_{field}']

    def costs(key):
        return two.trajectory(read('states'), read(key+'_actions'))[0][:512]

    main, skip = costs('intact'), costs('cheap')
    offer = read('cheap_offer')
    diff = main.astype(float)-skip
    paths = {}
    for horizon, label in [(2, 'lookahead'), (4, 'feedback'), (5, None)]:
        take = np.where(np.arange(10) < offer[:, None]+horizon, diff, 0).sum(1) > 0
        paths[horizon] = np.where(take[:, None], skip, main)
        if label:
            np.testing.assert_array_equal(costs(label), paths[horizon])
    totals = {k: torch.from_numpy(v).sum(1).numpy().astype(float) for k, v in paths.items()}
    return {f'p{number}-{i}': dict(four=float(totals[2][i]-totals[4][i]),
                                    five=float(totals[2][i]-totals[5][i]),
                                    offer=int(offer[i])+1,
                                    savings=(paths[2][i].astype(float)-paths[4][i]).tolist())
            for i in range(512)}


def inspect(project, scores, pin):
    verified = v1.verify_saved_benchmark_inputs(scores, 'depth', expect=pin)
    runs = {p['subject']: p['run_id'] for p in verified['products'] if p['run_id'] in verified['roots']}
    result = {}
    for seed in SEEDS:
        subject = f'timing-clock-{seed}'
        report = v1.compare_saved_cases(project, scores, 'depth', subject, None, 'feedback',
                                        baseline_metric='lookahead', limit=1)
        run = runs[subject]
        assert report['evaluation']['run_id'] == run
        with np.load(scores/run/'episodes.npz') as data:
            rows = {case: row for n in PANELS for case, row in panel(data, n).items()}
        four, five = (np.array([r[k] for r in rows.values()]) for k in ('four', 'five'))
        ranking = report['ranking']
        assert ranking['complete'] and ranking['counts']['regressed'] == (four < 0).sum()
        worst = min(rows, key=lambda case: (rows[case]['four'], case))
        first = ranking['rows'][0]
        assert first['case'] == worst and first['difference'] == rows[worst]['four']
        result[seed] = dict(removed=int(((four < 0) & (five >= 0)).sum()),
                            introduced=int(((four >= 0) & (five < 0)).sum()),
                            remained=int(((four < 0) & (five < 0)).sum()),
                            gain=float((five-four).mean()), worst=dict(case=worst, **rows[worst]))
    return result


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Enable assertions.')
    first, second = [inspect(Path(p), Path(s), sha) for p, s, sha in (sys.argv[1:4], sys.argv[4:7])]
    assert first == second
    counts = {k: sum(r[k] for r in first.values()) for k in ('removed', 'introduced', 'remained')}
    print(json.dumps(dict(**counts, change=two.lottery.describe([r['gain'] for r in first.values()]),
                          worst_seed=min(first, key=lambda s: first[s]['worst']['four']), fits=first),
                     indent=2, allow_nan=False))
