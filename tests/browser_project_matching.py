"""Exercise read-only score recovery against files saved before changing the evaluator."""
import json
from pathlib import Path
import subprocess
import tempfile
import unittest

import test_tuldok_matching_evaluations as fixture
from test_tuldok_project_builds import REPOSITORY


def inspect(folder, plan, original, metric):
    output = next(item['path'] for item in original['outputs'].values() if item['role'] == 'results')
    document = json.loads((Path(original['directory']) / output).read_text())
    values = [row for row in document['values'] if row['metric'] == metric]
    expected = dict(benchmark=document['benchmark'], metric=metric, subject=document['subject'],
                    run=original['run_id'], commit=original['commit'], plan_id=plan, count=len(values),
                    rows=sorted(values, key=lambda row: (-row['value'], row['case']))[:5])
    with tempfile.TemporaryDirectory() as temporary:
        path = Path(temporary) / 'expected.json'
        path.write_text(json.dumps(expected))
        subprocess.run(['node', 'tests/browser_project_workspace.cjs', '--matching-only', str(path),
                        '--lab-root', str(folder)], cwd=REPOSITORY, check=True, timeout=120)


class Browser(fixture.Matching):
    def test_inspect(self):
        plan, products = self.detour()
        history = self.runs(), self.products(), self.status()
        original = next(p for p in products if p['subject'] == 'zero')
        inspect(self.folder, plan, original, 'error')
        self.assertEqual((self.runs(), self.products(), self.status()), history)


if __name__ == '__main__':
    unittest.main(defaultTest='Browser.test_inspect')
