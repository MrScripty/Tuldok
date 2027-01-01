"""Scripted memory readings. Only used by tests in place of the isolated NVML process."""
import json
from pathlib import Path
import sys
import time

root = Path(__file__).parent
sequence = json.loads((root / 'readings.json').read_text())
index = 0
while sys.stdin.buffer.read(1) == b'.':
    value = sequence[min(index, len(sequence) - 1)]
    if isinstance(value, dict) and 'after_start' in value:
        # Keep returning the initial healthy reading during admission and startup.
        pid = root / 'pid'
        if not pid.exists() or not pid.read_text().isdigit():
            value = sequence[0]
        else:
            value = value['after_start']
    index += 1
    with (root / 'count').open('a') as log:
        print(index, file=log)
    if value == 'hang':
        time.sleep(60)
    elif value == 'oversized':
        print('X' * 65536, flush=True)
    elif value == 'exit':
        break
    else:
        if isinstance(value, dict) and 'own' in value:
            value = dict(value)
            if (root / 'pid').exists():
                value['compute'] = value.get('compute', []) + [[int((root / 'pid').read_text()), value.pop('own')]]
        print(json.dumps(value), flush=True)
