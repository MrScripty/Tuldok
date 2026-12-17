"""Standard-library writer for small benchmark results. May travel with an evaluator."""
from datetime import datetime, timezone
import json
import os
from pathlib import Path

FORMAT = 'tuldok_results_v1'
VALUES_LIMIT = 64 * 1024 * 1024


def document(benchmark, subject, values, *, commit, produced):
    """Build the values envelope. The project checks every row against the registered study."""
    return dict(format=FORMAT, benchmark=benchmark, subject=subject, commit=commit, produced=produced, values=values)


def write_results(path, *, benchmark, subject, values):
    """Write a new values file from an iterable of case, metric and value records."""
    data = document(benchmark, subject, list(values), commit=os.environ.get('TULDOK_SNAPSHOT_COMMIT', ''),
                    produced=datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'))
    if not data['values']:
        raise ValueError('Supply observations for this subject.')
    raw = (json.dumps(data, ensure_ascii=False, allow_nan=False, separators=(',', ':')) + '\n').encode('utf-8')
    if len(raw) > VALUES_LIMIT:
        raise ValueError('The values file exceeds 64 MiB.')
    with Path(path).open('xb') as stream:
        stream.write(raw)
