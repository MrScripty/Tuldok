"""Generate the logs and check them in separate processes."""
import json
from pathlib import Path
import resource
import sys
import time

from tuldok_project.restart_trace import compare

if len(sys.argv) != 3 or sys.argv[2] not in ("create", "check"):
    raise SystemExit("Usage: r48_scale.py DIRECTORY create|check")
root = Path(sys.argv[1])
parent, child = root/'a', root/'b'
control = root/'control.jsonl'
a, b = parent/'trace.jsonl', child/'trace.jsonl'
choice = dict(run='a'*32, identity='c'*64, step=50000)
last = 'b'*32
chain = [(parent, dict(run=choice['run'], selected=choice)), (child, dict(run=last, selected=None))]
if sys.argv[2] == 'create':
    parent.mkdir(parents=True)
    child.mkdir()
    (child/'continuation.json').write_text(json.dumps(dict(
        parent_run=choice['run'], parent_checkpoint=choice['identity'], restored_step=50000)))
    with control.open('x') as ref, a.open('x') as earlier, b.open('x') as later:
        for i in range(1, 100001):
            row = dict(step=i, offsets=list(range(i, i+12)), lr=0.0001, loss=1.0/i, gradient=0.2345678901)
            line = json.dumps(row)+'\n'
            ref.write(line)
            if i <= 60000:
                earlier.write(line)
            if i > 50000:
                if i == 99999:
                    row['offsets'][0] += 1
                    line = json.dumps(row)+'\n'
                later.write(line)
else:
    total = sum(p.stat().st_size for p in (a, b, control))
    assert total > 24 << 20
    before = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    start = time.perf_counter()
    report = compare(control, chain, 100000)
    elapsed = time.perf_counter()-start
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    print(json.dumps(dict(bytes=total, before_kib=before, peak_kib=peak, seconds=elapsed, report=report)))
    mismatch = dict(run=last, fields=['offsets'], step=99999, retained=True)
    assert report['first_retained_mismatch'] == report['first_mismatch'] == report['first_difference'] == mismatch
    assert report['repeated'] == 10000 and report['status'] == 'different'
    assert [a['mismatched_rows'] for a in report['attempts']] == [0, 1]
    assert peak-before < 16384
