"""Count internal assessment work during public Lab replay. Run from the private Git root."""
import hashlib
import json
from pathlib import Path
from unittest.mock import patch

from tuldok_project import assessment, v1


def measure(project, path, include_final):
    with patch.object(assessment, '_objective', wraps=assessment._objective) as decisions, \
            patch.object(assessment, '_observations', wraps=assessment._observations) as reads:
        result = project.resume(Path(path).read_text(), include_final=include_final)
    assert result['receipt_check']['all_files_matched'] and result['plan']['counts']['build'] == 0
    assert result['count_checks'] and all(c['state'] == 'matched' for c in result['count_checks'])
    cases = 0
    for call in decisions.call_args_list:
        rule, declared, values = call.args
        actual = len(values[rule['subject'], rule['metric']])
        assert actual == declared
        cases += actual
    keys = ('state', 'coverage', 'assessments', 'files', 'count_checks', 'receipt_check')
    encoded = json.dumps({key: result[key] for key in keys}, sort_keys=True).encode()
    print(path, reads.call_count, decisions.call_count, cases, hashlib.sha256(encoded).hexdigest())


if __name__ == '__main__':
    with v1.Project('projects/surrogate-lab') as project:
        before = project.call('runs')
        measure(project, 'HANDOFF.md', True)
        measure(project, 'docs/quarter-step-validation.md', False)
        assert before == project.call('runs')
