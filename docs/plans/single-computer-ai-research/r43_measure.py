"""Compare SHA-256 reviews on warm, private, stationary two-slot histories."""
import concurrent.futures
import hashlib
import importlib.util
import itertools
import json
import os
from pathlib import Path
import resource
import sys
import time

from tuldok_log import checkpoints


def baseline(path):
    name = 'tuldok_log._prior_checkpoints'
    spec = importlib.util.spec_from_file_location(name, path/'tuldok_log/checkpoints.py')
    mod = sys.modules[name] = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.verify_recent


def direct(slot):
    receipt, = slot.glob('*.json')
    raw = receipt.read_bytes()
    identity = hashlib.sha256(raw).hexdigest()
    data = json.loads(raw)
    state = slot/'state'
    with state.open('rb') as stream:
        digest = hashlib.file_digest(stream, 'sha256').hexdigest()
    if (digest != data['sha256'] or state.stat().st_size != data['size'] or identity != receipt.stem
            or slot.name != 'step-'+str(data['step'])):
        raise ValueError('Invalid saved checkpoint.')
    return data['run_id'], dict(step=data['step'], status='verified', identity=identity, bytes=data['size'])


def measure(root, previous, history):
    cpus = sorted(os.sched_getaffinity(0))
    steps = [26,25] if history == 'decoder' else [739,600]
    output = root/history
    slots = [output/'checkpoints-v1'/f'step-{step}' for step in steps]
    copies = [direct(slot) for slot in slots]
    run = copies[0][0]
    if not run or copies[1][0] != run:
        raise ValueError('Expected a single run.')
    expected = dict(format='tuldok_checkpoint_check_v1', run=run, status='verified', count=2, omitted=0,
                    unpublished_writes=0, byte_limit=8<<30, checkpoints=[r for _,r in copies])
    print(json.dumps(dict(history=history,cpus=cpus,expected=expected)),flush=True)

    def python():
        if len(cpus) > 1 and history == 'decoder':
            with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
                return list(pool.map(direct, slots))
        return [direct(slot) for slot in slots]

    methods = dict(prior=lambda: previous(output,run), current=lambda: checkpoints.verify_recent(output,run),
                   python=python)
    n = 1 if history == 'decoder' else 100
    for group, order in enumerate([tuple(methods), *itertools.permutations(methods)]):
        for position, method in enumerate(order):
            call = methods[method]
            truth = copies if method == 'python' else expected
            begin = time.perf_counter_ns()
            start = time.process_time_ns()
            for _ in range(n):
                if call() != truth:
                    raise ValueError(f'Unexpected result from {method}.')
            cpu = time.process_time_ns()-start
            wall = time.perf_counter_ns()-begin
            peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
            if peak >= 65536:
                raise ValueError('Reader RSS limit exceeded.')
            print(json.dumps(dict(history=history,cpus=cpus,group=group,position=position,method=method,
                                  calls=n,wall_ns=wall,cpu_ns=cpu,peak_kib=peak)),flush=True)


if __name__ == '__main__':
    old = baseline(Path(sys.argv[1]))
    for history in ('decoder','plume'):
        measure(Path(sys.argv[2]),old,history)
