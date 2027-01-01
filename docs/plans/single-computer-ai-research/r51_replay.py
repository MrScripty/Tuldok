"""R51. Use trusted local decoder code, controls and saves only."""
import hashlib
import importlib.util
import itertools
import json
import os
from pathlib import Path
import resource
import sys
import time
import uuid

from tuldok_log import checkpoints as cp
from tuldok_project import checkpoint_selections


def advance(source, work, step):
    sys.path.insert(0, str(source/'template/code'))
    import train

    spec = json.loads((source/'restore.json').read_bytes())
    previous = source if step == 25 else work/str(step-1)
    parent = cp.inspect_checkpoint(previous, step-1)
    if step == 25:
        assert parent.identity == spec['identity']
    else:
        assert parent.identity == json.loads((previous/'record.json').read_bytes())['identity']
    output = work/str(step)
    output.mkdir()
    os.environ['TULDOK_RUN_ID'] = run = uuid.uuid4().hex
    fit = train.Fit(spec['settings'], source/'train.bin', resume=(previous, step-1, parent.identity), output=output)
    actual = fit.update(None)
    expected = json.loads(Path(__file__).with_name('b48-starts.json').read_bytes())['trace'][step-25]
    assert actual == expected and actual['step'] == step and fit.parent == parent
    report = dict(update=actual, run=run, restored=parent.identity)
    if step < 27:
        writer = cp.CheckpointWriter(output, compatibility=fit.key, parent=fit.parent)
        item = writer.save(step, fit.write)
        assert item.parent == parent.identity and item.run_id == run
        report.update(identity=item.identity, size=item.size)
    (output/'record.json').write_text(json.dumps(report))
    print(json.dumps(report), flush=True)


def selection(output, step):
    item = cp.inspect_checkpoint(output, step)
    assert item.run_id
    return dict(output=output, run=item.run_id, step=step, identity=item.identity)


def direct(choice):
    folder = choice['output']/'checkpoints-v1'/f"step-{choice['step']}"
    raw = (folder/(choice['identity']+'.json')).read_bytes()
    assert hashlib.sha256(raw).hexdigest() == choice['identity']
    receipt = json.loads(raw)
    assert receipt['run_id'] == choice['run'] and receipt['step'] == choice['step']
    with (folder/'state').open('rb') as stream:
        assert hashlib.file_digest(stream, 'sha256').hexdigest() == receipt['sha256']
        assert os.fstat(stream.fileno()).st_size == receipt['size']
    return dict(status='verified', bytes=receipt['size'], manifest_parent=receipt['parent'])


def control(choices):
    if len(choices) > 1 and len(os.sched_getaffinity(0)) > 1:
        from concurrent.futures import ThreadPoolExecutor
        with ThreadPoolExecutor(max_workers=1) as pool:
            first = pool.submit(direct, choices[0])
            second = direct(choices[1])
            return dict(byte_limit=8 << 30, checks=[first.result(), second])
    return dict(byte_limit=8 << 30, checks=list(map(direct, choices)))


def decoder(work):
    choices = [selection(work/str(step), step) for step in (26, 25)]
    assert choices[0]['run'] != choices[1]['run']
    for step, choice in zip((27, 26), choices, strict=True):
        assert json.loads((work/str(step)/'record.json').read_bytes())['restored'] == choice['identity']
    return choices


def compare(work, plume):
    spec = importlib.util.spec_from_file_location('prior', work/'before.py')
    old = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(old)
    methods = dict(original=old.verify_selections, revised=checkpoint_selections.verify_selections, direct=control)
    for study, choices, repeat in [('decoder', decoder(work), 1), ('plume', [selection(plume, 739)], 100)]:
        expected = control(choices)
        if study == 'decoder':
            assert expected['checks'][0]['manifest_parent'] == choices[1]['identity']
            assert expected['checks'][1]['manifest_parent'] == json.loads((work/'25/record.json').read_bytes())['restored']
        for sample, order in enumerate([tuple(methods), *list(itertools.permutations(methods))*2]):
            for key in order:
                method = methods[key]
                cpu, wall = time.process_time_ns(), time.perf_counter_ns()
                for _ in range(repeat):
                    assert method(choices) == expected
                elapsed, busy = time.perf_counter_ns()-wall, time.process_time_ns()-cpu
                rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
                assert rss < 65536
                print(json.dumps(dict(study=study, cpus=sorted(os.sched_getaffinity(0)), method=key,
                                      sample=sample, calls=repeat, wall_ns=elapsed, cpu_ns=busy,
                                      peak_kib=rss)), flush=True)


def faults(work, scratch):
    import shutil
    scratch.mkdir()
    for choice in decoder(work):
        shutil.copytree(choice['output'], scratch/str(choice['step']))
    choices = decoder(work)
    for choice in choices:
        choice['output'] = scratch/str(choice['step'])
    verify = checkpoint_selections.verify_selections
    clean = control(choices)
    assert verify(choices) == clean
    for index, expected in [(0, ['invalid', 'verified']), (1, ['invalid', 'invalid']),
                            (0, ['verified', 'invalid']), (1, ['verified', 'verified'])]:
        row = choices[index]
        path = row['output']/'checkpoints-v1'/f"step-{row['step']}"/'state'
        stat = path.stat()
        with path.open('r+b') as stream:
            byte = stream.read(1)
            stream.seek(0)
            stream.write(bytes([byte[0] ^ 1]))
        os.utime(path, ns=(stat.st_atime_ns, stat.st_mtime_ns))
        result = verify(choices)
        assert [r['status'] for r in result['checks']] == expected
        print(json.dumps(result))
    assert result == clean == verify(decoder(work))


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Assertions required.')
    action = sys.argv[1]
    if action == 'advance':
        advance(Path(sys.argv[2]), Path(sys.argv[3]), int(sys.argv[4]))
    elif action == 'faults':
        faults(Path(sys.argv[2]), Path(sys.argv[3]))
    elif action == 'compare':
        compare(Path(sys.argv[2]), Path(sys.argv[3]))
    else:
        raise ValueError('Choose advance, faults or compare.')
