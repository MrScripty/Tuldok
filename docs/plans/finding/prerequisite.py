"""One diagnostic from a fresh profile prepared as in reports/prerequisite.md."""
from datetime import datetime
import json
import os
from pathlib import Path
import resource
import shutil
import subprocess
import sys
import threading
import time
from unittest.mock import patch
import uuid

task, route = sys.argv[1:]
root = Path(os.environ['D'])
cpu = os.environ['CPU']
lab = task == 'lab'
results = {'task': task, 'route': route}


def independent():
    tests = ['surrogate.tests.test_equal_duration'] if lab else ['test_digits', 'test_local_archive']
    start = time.time()
    with (root / 'tests.log').open('wb') as log:
        subprocess.run([cpu, '-B', '-m', 'unittest', *tests], cwd=root / 'edit', check=True,
                       stdout=log, stderr=subprocess.STDOUT, timeout=120)
    return start, time.time()


def overlap(start, end, tests):
    results.update(seconds=end-start, tests=tests[1]-tests[0],
                   overlap=max(0, min(end, tests[1])-max(start, tests[0])))


def native():
    if lab:
        command = ['cargo', 'build', '--locked', '--release', '--manifest-path', 'probes/shear-wave-v2/Cargo.toml']
        os.environ['CARGO_TARGET_DIR'] = str(root / 'target')
        product = root / 'target/release/rheon-shear-wave-v2'
    else:
        product = root / 'digits.csv.gz'
        command = [cpu, '-B', 'local_archive.py', product]
    # The helper records exit independently even when the test work takes longer.
    with (root / 'command.log').open('wb') as log:
        start = time.time()
        with subprocess.Popen(command, stdout=log, stderr=subprocess.STDOUT) as process:
            ended = []
            waiter = threading.Thread(target=lambda: ended.append((process.wait(), time.time())))
            waiter.start()
            tests = independent()
            waiter.join(600)
            if waiter.is_alive():
                process.kill()
                waiter.join()
            code, end = ended[0]
            assert code == 0, code
    overlap(start, end, tests)
    return product


def main():
    if task not in ('lab', 'digit') or route not in ('native', 'poll', 'watch'):
        raise ValueError('Choose lab or digit and native, poll or watch.')
    if Path.cwd() != root / 'work' or (root / 'prerequisite').exists():
        raise ValueError('Use a fresh prepared clone.')
    if lab and (shutil.which('cargo') != str(root / 'cargo') or os.getenv('CARGO_NET_OFFLINE') != 'true'):
        raise ValueError('Use the installed offline launcher from prepare.sh.')
    if route != 'native' and (not (root / 'pg/cluster/postmaster.pid').is_file()
                              or shutil.which('tu') != str(root / 'tu')):
        raise ValueError('Use a disposable database and the prepared launcher.')
    start = time.monotonic()
    product = native() if route == 'native' else managed()
    assert product.is_file(), product
    (root / 'prerequisite').write_text(str(product))
    usage = resource.getrusage(resource.RUSAGE_CHILDREN)
    results.update(wall=time.monotonic()-start, child_cpu=usage.ru_utime+usage.ru_stime)
    print(json.dumps(results))


def collect(client, request):
    reads = 0
    deadline = time.monotonic()+600
    with patch.object(client._service, '_open', wraps=client._service._open) as opened:
        while time.monotonic() < deadline:
            reads += 1
            if route == 'poll':
                status = client.status(request)
                if status['state'] in ('awaiting-approval', 'queued', 'running'):
                    time.sleep(2)
                    continue
            else:
                status = client.wait(request, seconds=120)
                if not status['ended']:
                    continue
            results.update(reads=reads, opens=opened.call_count, heard=time.time())
            return status
    raise TimeoutError(request)


def managed():
    from tuldok_project import build_requests, v1
    from tuldok_project.service import Service

    folder = 'projects/surrogate-lab' if lab else 'project'
    target = 'steps/shear-wave-v2-recorder' if lab else 'steps/data'
    signal = threading.Event()
    started = build_requests.started

    def observed(*args):
        value = started(*args)
        signal.set()
        return value

    worker = Service(folder)
    try:
        with patch.object(build_requests, 'started', observed):
            worker.start()
            key = uuid.uuid4().hex
            with v1.Project(folder, request=True) as first:
                plan = first.plan(target)
                if [s['reference'] for s in plan['steps'] if s['action'] == 'build'] != [target]:
                    raise ValueError('Unexpected selection. Stop and review the plan.')
                receipt = first.submit(plan, key=key)
                assert receipt['state'] == 'awaiting-approval'
            with v1.Project(folder, request=True) as client:
                request = client.submit(plan, key=key)['id']
                assert request == receipt['id']
                print(request, file=sys.stderr, flush=True)
                start = time.monotonic()
                with (root / 'approval.log').open('wb') as log:
                    subprocess.run(['tu', 'approve', folder, request, '--yes'], stdout=log, stderr=subprocess.STDOUT,
                                   check=True, timeout=90)
                results['approval'] = time.monotonic()-start
                assert signal.wait(90), client.status(request)
                tests = independent()
                status = collect(client, request)
                assert status['state'] == 'succeeded', status['problem']
                assert client.submit(plan, key=key)['id'] == request
                assert len(client.call('build_requests')['requests']) == 1
                run, = status['runs']
                start, end = (datetime.fromisoformat(run[field]).timestamp() for field in ('started_at', 'finished_at'))
                overlap(start, end, tests)
                results.update(request=request, run=run['id'], lag=results.pop('heard')-end)
                product, = client.call('products', reference=target)['products']
                assert product['run_id'] == run['id']
                return Path(product['directory']) / product['outputs']['probe' if lab else 'archive']['path']
    finally:
        worker.close()


if __name__ == '__main__':
    main()
