"""Time the two read-only process checks inside the original R44 study."""
import json
from pathlib import Path
import sys
from unittest.mock import patch

from r44_restore import direct, require, selected, study
from tuldok_project import launcher


def previous(run_id):
    # The implementation at d7ec7b7c. The custodian's scan is unchanged.
    launcher._check_run_id(run_id)
    return sorted(launcher._Sweeper(run_id).scan())


def original(folder, score):
    with patch.object(launcher, 'strays', previous):
        return selected(folder, score)


if __name__ == '__main__':
    path = Path(__file__).parent
    receipts = json.loads((path/'r21-recovery.json').read_bytes())
    expected = {r['study']: r['answer'] for r in map(json.loads, (path/'r44-times.jsonl').read_text().splitlines())}
    for receipt in receipts:
        result = study(Path(sys.argv[1]), receipt, methods=(original, selected, direct))
        require(result['answer'] == expected[receipt['study']], 'Changed R44 answer')
        print(json.dumps(result), flush=True)
