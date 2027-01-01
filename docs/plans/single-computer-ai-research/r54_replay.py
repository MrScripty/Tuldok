"""R54. Only for trusted recovered G30 projects. Runs their committed evaluator."""
import os
from pathlib import Path
import sys

from scripts import benchmark_research as b
from tuldok_project import v1


def verify(work, evidence, choice):
    repo = work/'checkout'
    folder = repo/'project'
    row = b.read(evidence/(choice+'.child.json'))
    parent = b.read(evidence/'parent.json')
    ref, = [r for r in b.read(Path(__file__).with_name('g30-intervals.json'))
            if r['recovery']['parent'] == parent['id']]
    review = b.read(evidence/(choice+'.review'))['continuation']
    assert row['id'] != ref['recovery']['child'] and row['state'] == 'succeeded'
    assert row['continuation'] == review and review['run'] == parent['id']
    assert row['commit'] == parent['commit'] == review['parent_commit']
    assert row['restoration']['status'] == 'confirmed' and not row['product']['current']
    assert row['inputs'] == parent['inputs']
    step = review['step']
    stopped = ref['recovery']['stopped']
    assert step == ref['recovery']['verified_steps'][0 if choice == 'latest' else 1]
    control = evidence/'control.jsonl'
    assert b.file_digest(control) == ref['trace']
    expected = control.read_bytes().splitlines(keepends=True)
    assert len(expected) == ref['total']
    runs = work/'products'/b.read(folder/'tuldok.json')['id']/'runs'
    fit = runs/row['id']/'output'
    previous = runs/parent['id']/'output'
    assert (previous/'trace.jsonl').read_bytes() == b''.join(expected[:stopped])
    assert (fit/'trace.jsonl').read_bytes() == b''.join(expected[step:])
    trace = v1.check_restart_trace(folder, row['id'], control, through=ref['total'])
    assert trace['status'] == 'exact' and trace['repeated'] == stopped-step
    assert trace['control_sha256'] == ref['trace']
    assert row['restoration']['logged_step_gap'] == trace['repeated']
    assert {name: b.tensors(fit/name) for name in ref['weights']} == ref['weights']

    design = b.read(repo/'design.json')
    benchmark = b.read(folder/(b.TARGET+'.json'))
    evaluator = benchmark['run']
    subject, = benchmark['subjects']
    assert subject['recipe'] == row['reference'] == design['recipe']
    assert not b.invoke(repo, 'git', 'diff', row['commit'], '--', 'code', 'project')
    output = evidence/(choice+'-validation')
    assert not output.exists()
    args = {'{output}': str(output), '{subject.name}': subject['name'], '{benchmark.name}': 'validation',
            '{subject}': subject['argument'].replace('{recipe}', str(fit))}
    for key, link in evaluator['inputs'].items():
        data = b.read(folder/(link['from']+'.json'))['run']
        assert link['from'] == row['inputs']['data']['reference']
        path = data['outputs'][link['output']]['path']
        args['{inputs.'+key+'}'] = str(runs/row['inputs']['data']['run_id']/'output'/path)
    command = [args.get(word, word) for word in evaluator['command'][1:]]
    assert all('{' not in word for word in command)
    b.invoke(repo/'code', sys.executable, *command, variables=evaluator['env'])
    validation = b.verify_results(output, benchmark, design['metric'], 1)
    assert validation == ref['validation']
    b.write(evidence/(choice+'.trace.json'), trace)
    print(ref['study'], choice, step, trace['status'], trace['repeated'], validation['observations'], flush=True)


if __name__ == '__main__':
    if not __debug__ or os.environ.get('CUDA_VISIBLE_DEVICES') != '' or sys.argv[3] not in ('latest', 'earlier'):
        raise SystemExit('Enable assertions, hide CUDA and choose latest or earlier.')
    verify(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve(), sys.argv[3])
