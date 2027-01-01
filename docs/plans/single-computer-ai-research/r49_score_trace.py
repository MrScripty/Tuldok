"""Compare warm score-to-trace calls on the four small, trusted R48 histories."""
from hashlib import sha256
from itertools import permutations
import json
import os
from pathlib import Path
from statistics import median
import sys
from time import perf_counter_ns, process_time_ns

import psycopg
from psycopg import sql

from tuldok_project import v1


def read(path):
    return json.loads(path.read_bytes())


def direct(connection, query, score, control, through):
    # Specialize to these two-attempt histories. Trust the records and the
    # controls, whose sequence and fields were checked before measurement.
    parent, before, child, after, selection = connection.execute(query, ('{recipe}', score)).fetchone()
    logs = [control, Path(before)/'output/trace.jsonl', Path(after)/'output/trace.jsonl']
    data = [path.read_bytes() for path in logs]
    expected, prefix, suffix = [raw.splitlines() for raw in data]
    step = selection['step']
    if len(expected) != through or not step <= len(prefix) <= through or len(suffix) != through-step:
        raise ValueError('Unexpected trace length.')
    same = prefix == expected[:len(prefix)] and suffix == expected[step:]
    return parent, child, selection, len(prefix)-step, same, [sha256(raw).hexdigest() for raw in data]


def answer(report):
    first, last = report['attempts']
    return (first['run'], last['run'], first['selected'], report['repeated'], report['status'] == 'exact',
            [report['control_sha256'], first['sha256'], last['sha256']])


def compare(connection, root, study, control):
    project = root/study['study']/'project'
    expected = study['report']
    through = expected['through']
    schema = sql.Identifier('project_' + read(project/'tuldok.json')['id'])
    query = sql.SQL("""
        SELECT p.id, p.directory, f.id, f.directory, f.continuation
          FROM {s}.runs b
          JOIN {s}.runs f ON f.id = b.inputs->%s->>'run_id'
          JOIN {s}.runs p ON p.id = f.continuation->>'run'
         WHERE b.reference = 'benchmarks/validation' AND b.subject = 'baseline' AND b.id = %s
    """).format(s=schema)
    with v1.Project(project) as client:
        records = client.call('runs')['runs']
        score, = (r['id'] for r in records if r['reference'] == 'benchmarks/validation')
        record = client.call('run', run=score)
        identity = dict(run=score, reference=record['reference'], subject=record['subject'],
                        commit=record['commit'], fit=expected['attempts'][-1]['run'])

        def previous():
            fit = client.call('run', run=score)['inputs']['{recipe}']['run_id']
            return v1.check_restart_trace(project, fit, control, through=through)

        def current():
            return v1.check_restart_trace(project, score, control, through=through)

        def shortcut():
            return direct(connection, query, score, control, through)

        methods = dict(previous=previous, current=current, direct=shortcut)
        old_answer = answer(expected)
        rounds, cpu = [], []
        for order in [list(methods), *list(permutations(methods))*2]:
            elapsed, used = {}, {}
            for name in order:
                begin = process_time_ns()
                start = perf_counter_ns()
                report = methods[name]()
                elapsed[name] = perf_counter_ns()-start
                used[name] = process_time_ns()-begin
                correct = {'previous': expected, 'current': dict(expected, score=identity), 'direct': old_answer}
                if report != correct[name]:
                    raise ValueError((study['study'], name, report))
            rounds.append(elapsed)
            cpu.append(used)
        if records != client.call('runs')['runs']:
            raise ValueError('Run history changed.')
    return dict(study=study['study'], score=identity, through=through, repeated=expected['repeated'],
                median_ms={m: median(r[m] for r in rounds[1:])/1e6 for m in methods},
                warmup_ns=rounds[0], rounds_ns=rounds[1:], cpu_warmup_ns=cpu[0], cpu_ns=cpu[1:])


if __name__ == '__main__':
    directory, reports = map(Path, sys.argv[1:])
    with psycopg.connect(os.environ['TULDOK_DATABASE_URL'], autocommit=True) as db:
        for entry in read(reports):
            source = directory/(entry['study']+'-control.jsonl')
            print(json.dumps(compare(db, directory, entry, source)), flush=True)
