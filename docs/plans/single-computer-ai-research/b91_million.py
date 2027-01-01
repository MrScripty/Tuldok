"""Exercise the explicit ceiling on a disposable synthetic panel with the steering schema."""
import json
from pathlib import Path
import resource
import subprocess
import sys
import tempfile
from time import perf_counter_ns

from tuldok_project import integrity, saved_products, v1


def exercise(bundle, temporary):
    checkout = temporary/'study'
    subprocess.run(['git', 'clone', '-q', '-b', 'study/steering-veto', bundle, checkout], check=True)
    definition = checkout/'project/benchmarks/veto.json'
    doc = json.loads(definition.read_bytes())
    doc['subjects'] = doc['subjects'][:50]
    doc['cases']['count'] = count = 2500
    metrics = [m['id'] for m in doc['metrics']]
    assert len(metrics) == 8
    definition.write_text(json.dumps(doc))
    git = ['git', '-C', checkout, '-c', 'user.name=Fixture', '-c', 'user.email=fixture@example.invalid']
    subprocess.run([*git, 'commit', '-qm', 'Synthetic reading budget fixture', '--', definition], check=True)
    commit = subprocess.check_output([*git, 'rev-parse', 'HEAD'], text=True).strip()
    outputs = temporary/'synthetic'
    products, total = [], 0
    for i, subject in enumerate(doc['subjects']):
        name = subject['name']
        tree = outputs/f'{i:032x}'
        tree.mkdir(parents=True)
        values = [dict(case=str(case), metric=metric, value=j if '-clock-' in name else 0)
                  for case in range(count) for j, metric in enumerate(metrics)]
        report = dict(format='tuldok_results_v1', benchmark='veto', subject=name, values=values,
                      produced='2027-01-01', commit='')
        data = json.dumps(report, separators=(',', ':')).encode()
        total += len(data)
        (tree/'results.json').write_bytes(data)
        products.append(dict(reference='benchmarks/veto', subject=name, run_id=tree.name, scratch=False,
                             adopted=False, commit=commit, content_sha256=integrity.tree_digest(tree)))
    project = checkout/'project'
    project_id = json.loads((project/'tuldok.json').read_bytes())['id']
    inventory = dict(format=saved_products.FORMAT, project_id=project_id, products=products)
    (outputs/'products.json').write_text(json.dumps(inventory))
    assert total <= 64*1024**2
    integrity._files.close()
    start = perf_counter_ns()
    result = v1.compare_saved_seed_metrics(project, outputs, 'veto', metrics, arms=['signal', 'constant', 'clock'],
                                           reading_limit=1_000_000, case_ids=['2499'], paired_change='describe',
                                           metric_pairs=list(zip(metrics[::2], metrics[1::2], strict=True)))
    elapsed = perf_counter_ns()-start
    assert len(result['runs']) == 25 and len(result['paired_changes']) == 4 and len(result['metrics']) == 8
    for i, metric in enumerate(result['metrics']):
        diff, = metric['comparisons']
        assert metric['readings_per_run'] == count and diff['by_seed'] == [i]*25
        assert diff['unanimous_regressions'] == (count if i else 0)
        assert diff['case_details'][0]['by_seed'] == [i]*25
    for pair in result['paired_changes']:
        assert pair['by_seed'] == [-1.]*25
    return dict(bytes=total, rows=count*50*8, elapsed_ns=elapsed, peak_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Enable checks.')
    with tempfile.TemporaryDirectory() as tmp:
        print(json.dumps(exercise(Path(sys.argv[1]), Path(tmp))))
