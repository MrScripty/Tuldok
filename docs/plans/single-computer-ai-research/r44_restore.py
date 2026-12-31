"""Recheck R21 using trusted private recoveries, one committed fit per score."""
import hashlib
from itertools import permutations
import json
import os
from pathlib import Path
from statistics import median
import sys
from time import perf_counter_ns

import psycopg
from psycopg import sql

from tuldok_project import builds, run_lineage, v1


def require(condition, message):
    if not condition:
        raise ValueError(message)


def direct(folder, score):
    # This control knows the entire topology of the three trusted R21 runs.
    schema = 'project_' + json.loads((folder/'tuldok.json').read_bytes())['id']
    query = sql.SQL("""SELECT fit.id, parent.id, parent.commit, fit.continuation, parent.directory
                       FROM {0}.runs score
                       JOIN {0}.runs fit ON fit.id = score.inputs -> %s ->> 'run_id'
                       JOIN {0}.runs parent ON parent.id = fit.continuation ->> 'run'
                       WHERE score.id = %s AND score.state = 'succeeded' AND fit.state = 'succeeded'
                         AND fit.restoration ->> 'status' = 'confirmed'
                         AND fit.reference = parent.reference AND parent.state = 'cancelled'""").format(
                             sql.Identifier(schema))
    with psycopg.connect(os.environ['TULDOK_DATABASE_URL']) as db:
        fit, parent, commit, chosen, root = db.execute(query, ('{recipe}', score)).fetchone()
    step, identity = chosen['step'], chosen['identity']
    folder = Path(root)/'output'/'checkpoints-v1'/f'step-{step}'
    raw = (folder/(identity + '.json')).read_bytes()
    require(hashlib.sha256(raw).hexdigest() == identity, 'Manifest changed')
    entry = json.loads(raw)
    require((entry['run_id'], entry['step']) == (parent, step), 'Checkpoint moved')
    with (folder/'state').open('rb') as stream:
        require(os.fstat(stream.fileno()).st_size == entry['size'], 'Size changed')
        require(hashlib.file_digest(stream, 'sha256').hexdigest() == entry['sha256'], 'State changed')
    return [score, fit, parent, commit, step, identity, entry['size']]


def recent(folder, score):
    with builds.opened(folder) as project:
        graph = run_lineage.recorded_lineage(project, builds.run_details(project, score), checkpoints=True)
    require(graph['state'] == 'complete', graph['state'])
    fit, = [record for record in graph['runs'] if record['reference'].startswith('recipes/')]
    history = fit['checkpoint_history']
    parent, = history['selections']
    require(history['state'] == 'complete' and parent['restoration'] == 'confirmed', 'History')
    audit = v1.verify_checkpoints(folder, parent['run'])
    selected, = [item for item in audit['checkpoints'] if item['step'] == parent['step']]
    require(selected['status'] == 'verified' and selected['identity'] == parent['identity'], 'Selected state')
    return [score, fit['run'], parent['run'], parent['commit'], parent['step'], parent['identity'], selected['bytes']]


def selected(folder, score):
    report = v1.verify_restores(folder, score)
    require(report['status'] == 'verified', report)
    item, = report['checks']
    return [report['run'], item['fit'], item['run'], item['commit'], item['step'], item['identity'], item['bytes']]


def study(root, receipt):
    name = receipt['study']
    folder = root/name/'project'
    runs = json.loads((root/(name+'-runs.json')).read_bytes())
    score, = [r['id'] for r in runs if r['reference'] == 'benchmarks/validation']
    old, resumed = receipt['effective']['attempts']
    project = json.loads((folder/'tuldok.json').read_bytes())['id']
    parent = Path(os.environ['TULDOK_PROJECT_HOME'])/project/'runs'/old['run']/'output'
    manifest = parent/'checkpoints-v1'/f"step-{resumed['restored_step']}"/(resumed['checkpoint']+'.json')
    raw = manifest.read_bytes()
    require(hashlib.sha256(raw).hexdigest() == resumed['checkpoint'], 'R21 receipt mismatch')
    expected = [score, resumed['run'], old['run'], receipt['revision'], resumed['restored_step'],
                resumed['checkpoint'], json.loads(raw)['size']]
    methods = (recent, selected, direct)
    timings = []
    for order in [methods, *permutations(methods), *permutations(methods)]:
        row = {}
        for method in order:
            start = perf_counter_ns()
            answer = method(folder, score)
            row[method.__name__] = perf_counter_ns() - start
            require(answer == expected, (name, answer))
        timings.append(row)
    return dict(study=name, answer=expected, warmup_ns=timings[0], rounds_ns=timings[1:],
                median_ms={key: median(r[key] for r in timings[1:])/1e6 for key in timings[0]})


if __name__ == '__main__':
    for record in json.loads(Path(__file__).with_name('r21-recovery.json').read_bytes()):
        print(json.dumps(study(Path(sys.argv[1]), record)), flush=True)
