"""Check two trusted JEPA archives against their original analyses. Run on one CPU."""
from itertools import permutations
import json
from pathlib import Path
from statistics import median
import subprocess
import sys
from time import perf_counter

FACTORS = {'w63': ('seed', 'stream'), 'w64': ('encoder_seed', 'predictor_seed')}


def direct(root, metric, verify):
    """Shortcut for the two known balanced panels. Assumes correct files, labels and complete pairing."""
    by_arm = {}
    for row in json.loads((root/'outputs/products.json').read_bytes())['products']:
        if row['reference'] != 'benchmarks/test':
            continue
        arm, a, b = row['subject'].split('-')
        folder = root/'outputs'/row['run_id']
        if verify:
            from tuldok_project.integrity import verified_files
            data = verified_files(folder, row['content_sha256'], ['results.json'], limit=64*1024*1024)['results.json']
        else:
            data = (folder/'results.json').read_bytes()
        doc = json.loads(data)
        scores = [v['value'] for v in doc['values'] if v['metric'] == metric]
        by_arm[arm, int(a[1:]), int(b[1:])] = sum(scores)/len(scores)
    grid = {(a, b): v - by_arm['center', a, b] for (arm, a, b), v in by_arm.items() if arm == 'jepa'}
    base = grid[97, 97]
    effects = {}
    for k in (71, 83, 109, 127, 139):
        a, b, both = grid[k, 97]-base, grid[97, k]-base, grid[k, k]-base
        effects[k] = [a, b, both, both-a-b]

    def average(skip):
        return [sum(xs)/len(xs) for xs in zip(*(v for k, v in effects.items() if k != skip), strict=True)]

    means = [average(skip) for skip in [None, *effects]]
    passes = [all(v[i] > 0 for v in effects.values()) and all(m[2] > 0 and m[i] > m[2]/2 for m in means)
              for i in (0, 1)]
    print(json.dumps([*effects.values(), *means, passes]))


def read(root, study, metric, route='cli'):
    args = ([__file__, route, root, metric] if route != 'cli' else
            ['-m', 'tuldok_project', 'compare-saved-switches', root/'workspace/project', root/'outputs',
             'test', metric, '--arms', 'objective', 'center', 'jepa', '--factors', *FACTORS[study],
             '--anchor', '97', '--average-over', 'future', 'continue', 'turn', '--majority', 'increase', '--json'])
    start = perf_counter()
    output = subprocess.check_output([sys.executable, *args])
    return perf_counter()-start, json.loads(output)


def check(root, study):
    original = json.loads((root/'verified.json').read_bytes())
    if study == 'w63':
        metrics = original['results']
        axes, names = ('init', 'stream'), ('initialization', 'stream', 'diagonal', 'interaction')
    else:
        metrics = original['effects']
        axes, names = ('encoder', 'predictor'), ('encoder', 'predictor', 'both', 'interaction')
    assert set(metrics) == {'ordinary_field', 'ordinary_raw', 'sharp_field', 'sharp_raw'}
    differences = []
    keys = ('first', 'second', 'both', 'interaction')
    for metric, ref in metrics.items():
        for source in ('study', 'replay'):
            _, report = read(root/'six'/source, study, metric)
            assert report['cases'] == 64 and report['factors'] == list(FACTORS[study])
            cells = {(r['first'], r['second']): r for r in report['cells']}
            assert len(cells) == len(original['cells']) == (36 if study == 'w63' else 16)
            for row in original['cells']:
                pair = cells[row[axes[0]], row[axes[1]]]
                for arm, key in [('center', 'baseline_mean'), ('jepa', 'candidate_mean')]:
                    differences.append(100*(pair[key]-row[arm][metric]))
                differences.append(100*(pair['gap']-(row['jepa'][metric]-row['center'][metric])))
            differences.append(100*report['anchor_gap']-ref.get('base', ref.get('gain')))
            targets = ref.get('switches', ref.get('changes'))
            assert [r['alternative'] for r in report['changes']] == [v['seed'] for v in targets]
            assert [r['omitted'] for r in report['omissions']] == [v['seed'] for v in targets]
            expected = [*targets, ref.get('average', ref.get('mean')), *(ref['omissions'][str(v['seed'])] for v in targets)]
            actual = [*report['changes'], report['mean'], *report['omissions']]
            for got, want in zip(actual, expected, strict=True):
                differences.extend(100*got[k]-want[n] for k, n in zip(keys, names, strict=True))
            for i in range(2):
                assert report['majority'][keys[i]]['passed'] is ref['sufficient'][names[i]]
            comparable = [[r[k] for k in keys] for r in actual] + [[report['majority'][k]['passed'] for k in keys[:2]]]
            if source == 'study':
                saved = comparable
            else:
                assert comparable == saved
    assert all(abs(d) <= 1e-10 for d in differences)
    print(study, len(differences), 'checks, max error in points', max(map(abs, differences)), flush=True)
    times = {'cli': [], 'direct': [], 'verified': []}
    for trial, order in enumerate([tuple(times), *permutations(times)]):
        controls = []
        for route in order:
            elapsed, result = read(root/'six/study', study, 'sharp_field', route)
            if route == 'cli':
                rows = [*result['changes'], result['mean'], *result['omissions']]
                cli = [[r[k] for k in keys] for r in rows] + [[result['majority'][k]['passed'] for k in keys[:2]]]
            else:
                controls.append(result)
            if trial:
                times[route].append(elapsed)
        for control in controls:
            assert cli[-1] == control[-1]
            for a, b in zip(cli[:-1], control[:-1], strict=True):
                assert all(abs(x-y) <= 1e-12 for x, y in zip(a, b, strict=True))
    for route, observations in times.items():
        print(study, route, median(observations), observations, flush=True)


if __name__ == '__main__':
    if sys.argv[1] in ('direct', 'verified'):
        direct(Path(sys.argv[2]), sys.argv[3], sys.argv[1] == 'verified')
    else:
        for name, archive in zip(FACTORS, sys.argv[1:], strict=True):
            check(Path(archive), name)
