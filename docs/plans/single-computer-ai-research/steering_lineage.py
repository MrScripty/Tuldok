"""Recheck the retained steering exports and Map against the January 1 study record."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys

from tuldok_project import v1


def read_export(root, pin, project):
    path = root/'products.json'
    raw = path.read_bytes()
    assert hashlib.sha256(raw).hexdigest() == pin, path
    data = json.loads(raw)
    result = v1.diagnose_saved_products(root)
    assert result['complete'] and not result['unexpected_entries'], path
    assert result['project_id'] == data['project_id'] == project
    assert path.read_bytes() == raw
    return {r['run_id']: dict(r, inputs=data['inputs'][r['run_id']]) for r in data['products']}


def check_replay(folder, originals, replay):
    def index(rows):
        pairs = {(r['reference'], r['subject']): r for r in rows.values()}
        assert len(pairs) == len(rows) == 128
        return pairs

    left, right = index(originals), index(replay)
    assert left.keys() == right.keys()
    assert sum(bool(subject) for _, subject in left) == 64
    for key, a in left.items():
        b = right[key]
        if a['subject']:
            assert a['content_sha256'] == b['content_sha256'], key
            assert a['inputs']['{recipe}']['reference'] == b['inputs']['{recipe}']['reference']
            continue
        assert a['content_sha256'] != b['content_sha256'], key
        first = folder/'study-scores'/a['run_id']
        second = folder/'replay-scores'/b['run_id']
        for name in ('model.safetensors', 'trace.jsonl', 'checkpoints-v1/step-180/state'):
            assert (first/name).read_bytes() == (second/name).read_bytes(), (key, name)


def selected_fits(study, revision, rows, measures, expected):
    selected = [r for r in rows.values() if r['reference'] in {'benchmarks/'+m for m in measures}]
    assert len(selected) == expected
    models = {m['id'] for m in study['models']}
    fits = set()
    for row in selected:
        assert row['commit'] == revision
        edge = row['inputs']['{recipe}']
        fit = rows[edge['run_id']]
        assert fit['reference'] == edge['reference'] and fit['reference'] in models
        fits.add(fit['run_id'])
    return fits


def check(library):
    archive = library/'Reinforcement learning'
    index = library/'Research comparisons.map.json'
    snapshot = index.read_bytes()
    studies = json.loads(snapshot)['studies']
    parent, = [s for s in studies if s['id'] == 'model-families']
    project = parent['project']
    record = json.loads(Path(__file__).with_name('steering-lineage.json').read_bytes())
    runs, previous, cohorts = {}, {}, {}
    common = None
    for i, entry in enumerate(record['chain'], 3):
        key = entry['name']
        branch = 'study/steering-'+key
        commit = entry['revision']
        subject, = [s for s in studies if s.get('project') == project and s.get('revision') == commit]
        git = ['git', '-C', library/'model-families', 'show', '-s', '--format=%H %P', 'refs/heads/'+branch]
        assert subprocess.check_output(git, text=True).split() == [commit, parent['revision']]
        assert branch in subject['gitBranches'] and subject['gitParents'] == [parent['revision']]
        assert subject['links'].get(parent['id']) == ['Follow-up'], f"F{i} missing link to {parent['id']}"
        folder = archive if i == 3 else archive/('Steering '+key)
        rows = read_export(folder/('study-scores' if i == 19 else 'outputs'), entry['inventory'], project)
        for run, item in rows.items():
            assert runs.setdefault(run, item) == item, run
        measures = {3: ['steering-original', 'steering-repeat'], 4: ['clock'], 19: ['lookahead']}.get(i, [key])
        fits = selected_fits(subject, parent['revision'] if i == 19 else commit, rows, measures, entry['evaluations'])
        if i in (3, 4, 5, 7):
            assert all(rows[r]['commit'] == (parent['revision'] if i == 3 else commit) for r in fits)
            assert fits.isdisjoint(set().union(*cohorts.values()))
            cohorts[i] = fits
        assert len(fits) == entry['used_fits'] and fits <= cohorts[entry['cohort']]
        if i == 6 or 8 <= i <= 18:
            assert all(rows[k] == v for k, v in previous.items())
        if i == 8:
            common = fits
        if i >= 8:
            assert fits == common
        if i == 19:
            assert all(previous[k] == v for k, v in rows.items())
            replay = read_export(folder/'replay-scores', record['replay_inventory'], project)
            assert replay.keys().isdisjoint(runs)
            check_replay(folder, rows, replay)
        print(f"F{i} {key} at {commit[:8]} used {len(fits)} fits from F{entry['cohort']}.")
        parent, previous = subject, rows
    assert len(record['chain']) == 17 and len(runs) == 1352
    assert {i: len(fits) for i, fits in cohorts.items()} == {3: 2, 4: 32, 5: 128, 7: 96}
    assert {r for r, item in runs.items() if item['reference'].startswith('recipes/')} == set().union(*cohorts.values())
    assert index.read_bytes() == snapshot
    print('Verified 17 follow-ups and 1,352 distinct original products, including 258 fits.')


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Run without -O to enable checks.')
    check(Path(sys.argv[1]))
