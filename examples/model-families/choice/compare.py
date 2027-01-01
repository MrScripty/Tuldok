"""Check every per-controller difference against Tuldok's single-arm comparison."""
import json
from pathlib import Path
import sys

from tuldok_project import v1


def compare(project, scores, pin, result):
    metrics = ['short', 'deep', 'near', 'reverse', 'chosen']
    pairs = [('short', m) for m in metrics[1:]] + [('near', 'reverse'), ('near', 'chosen'), ('reverse', 'chosen')]
    doc = v1.compare_saved_seed_metrics(project, scores, 'choice', metrics, arms=['signal', 'clock'],
                                        paired_change='within-arm', metric_pairs=pairs,
                                        expect_inventory=pin, reading_limit=1000000)
    records = result['records']
    assert len(doc['runs']) == len(records) == 24
    assert len(doc['verified_inputs']['products']) == 48
    for row in doc['runs']:
        m = records[str(row['seed'])]
        run = row['arms']['clock']['run_id']
        assert m['evaluation'] == run and m['fit'] == doc['fit_inputs']['by_evaluation'][run]['run_id']
    for c, (before, after) in zip(doc['paired_changes'], pairs, strict=True):
        assert (c['before'], c['after']) == (before, after)
        assert c['better'] == 'lower' and c['positive_means'] == 'improvement'
        gaps = [sum(p[before]-p[after] for p in records[str(s)]['panels'].values())/2048 for s in range(301, 325)]
        assert all(abs(a-b) < 1e-12 for a, b in zip(gaps, c['by_seed'], strict=True))
        assert abs(c['mean']-sum(gaps)/24) < 1e-12
    return doc


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Enable assertions.')
    result = compare(Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3], json.loads(Path(sys.argv[4]).read_bytes()))
    print(json.dumps(result, allow_nan=False))
