"""Count receipt work on each local revision. Run from the merged Lab checkout with the same private profile."""
import hashlib
import json
from pathlib import Path
from unittest.mock import patch

from tuldok_project import assessment, integrity, run_lineage, store, v1


def inspect(client, file, final):
    with patch.object(store.Project, '_execute', autospec=True, side_effect=store.Project._execute) as sql, \
            patch.object(integrity, 'verified_files', wraps=integrity.verified_files) as files, \
            patch.object(integrity, 'tree_digest', wraps=integrity.tree_digest) as trees, \
            patch.object(run_lineage, '_read_missing', wraps=run_lineage._read_missing) as history, \
            patch.object(assessment, '_observations', wraps=assessment._observations) as measurements:
        result = client.resume(Path(file).read_text(), include_final=final)
    assert result['receipt_check']['all_files_matched'] and result['plan']['counts']['build'] == 0
    fields = 'files', 'assessments', 'coverage', 'receipt_check', 'count_checks', 'state'
    data = json.dumps({k: result[k] for k in fields}, sort_keys=True).encode()
    counts = [m.call_count for m in (sql, files, trees, history, measurements)]
    print(file, counts, len(result.get('shared_inputs', {}).get('shared', [])), hashlib.sha256(data).hexdigest())


if __name__ == '__main__':
    with v1.Project('projects/surrogate-lab') as client:
        before = client.call('runs')
        inspect(client, 'HANDOFF.md', True)
        inspect(client, 'docs/quarter-step-validation.md', False)
        assert before == client.call('runs')
