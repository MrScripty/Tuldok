"""Ask a running 50M CPU decoder to stop while writing its scheduled save."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import time
from unittest.mock import patch

from scripts import benchmark_research as b1, check_measured_stop as measured
from tuldok_log import checkpoints
from tuldok_project import v1


def stop_in_write(flow, _threshold):
    with ThreadPoolExecutor(max_workers=1) as pool:
        job = pool.submit(flow.tu, 'build', flow.refs[1], '--yes')
        run, _ = measured.observe(flow, job, 23)
        with patch.dict(os.environ, TULDOK_PROJECT_HOME=str(flow.root/'products'),
                        TULDOK_SETTINGS=str(flow.root/'settings.local')):
            before, = (flow.root/'products').glob(f'*/runs/{run}/output')
            while not job.done():
                pending = next((before/'checkpoints-v1').glob('.writing-*/state'), None)
                if pending and pending.stat().st_size:
                    break
                time.sleep(.005)
            else:
                job.result()
                raise RuntimeError('Missed the write.')
            first = pending.stat()
            start = time.monotonic()
            request = v1.request_checkpoint_stop(flow.root/'project', run)
            last = pending.stat()
            b1.require(request['checkpoint_requested'] and not request['already_asked'],
                       'Expected one new request.')
        try:
            job.result()
        except RuntimeError as exc:
            (flow.root.parent/'interruption.log').write_text(str(exc))
        else:
            raise ValueError('The trainer completed instead of stopping.')
        elapsed = time.monotonic() - start
    record = json.loads(flow.tu('run', run, '--json'))
    b1.write(flow.root.parent/'parent.json', record)
    ack = b1.read(before.parent/'checkpoint-stopped')
    item = checkpoints.inspect_checkpoint(before, ack['step'])
    b1.require(record['state'] == 'cancelled' and item.run_id == run and item.identity == ack['identity']
               and not (before/'model.safetensors').exists()
               and item.step == len((before/'trace.jsonl').read_bytes().splitlines()), 'Unexpected stop.')
    b1.require(first.st_ino == last.st_ino and 0 < first.st_size <= last.st_size < item.size,
               'Cannot establish that the request landed during serialization.')
    return item, before, dict(observed=24, saved=item.step, bytes_before=first.st_size,
                              bytes_after=last.st_size, checkpoint_bytes=item.size, request_to_exit=elapsed)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('destination', type=Path)
    parser.add_argument('--prior', action='store_true', help='Expect the old trainer to write again at step 25.')
    args = parser.parse_args()
    root = args.destination.resolve()
    b1.require(os.environ.get('TULDOK_DATABASE_URL') and not root.is_relative_to(b1.ROOT)
               and not any((p/'.git').exists() for p in root.parents), 'Use isolated storage outside Git.')
    root.mkdir(mode=0o700)
    with patch.object(measured, 'interrupt', stop_in_write):
        report = measured.compare(root, 'byte-decoder', None)
    b1.write(root/'report.json', report)
    b1.require(report['times']['saved'] == (25 if args.prior else 24), 'Unexpected checkpoint boundary.')
