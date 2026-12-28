"""Exercise both built panels through the workspace in an inspect-only browser session."""
import subprocess
import unittest

import test_tuldok_project_matrix as fixture
from tuldok_project import builds


class Browser(fixture.Managed):
    def test_inspect(self):
        self.edit('benchmarks/dev', lambda doc: doc.update(summary=dict(group_by=['source', 'view'])))
        self.write_code('score.py', fixture.SCORE + """
if split == 'validation':
    shift = 1 if p['variant'] == 'wide' else 0
    rows = [dict(row, group=dict(view=view, source='camera'), value=row['value'] + offset)
            for row in rows for view, offset in [('left', -shift), ('right', 100 + shift)]]
    Path(out, 'values.json').write_text(json.dumps(dict(doc, values=rows)))
traces = [dict(case=r['case'], group='source=camera;view=' + r['group']['view'] if 'group' in r else '',
               target='fixed', prediction=name, error=r['value'], step=3) for r in rows]
Path(out, 'predictions.json').write_text(json.dumps(traces))
""")
        self.commit('Retain two views for each validation case and one final measurement.')
        self.build_matrix()
        with self.opened() as project:
            project.save()
        self.commit('Keep validation results.')
        self.build_matrix(finalist='wide')
        with self.opened() as project:
            before = builds.runs(project)
        subprocess.run(['node', 'tests/browser_project_workspace.cjs', '--matrix-only', '--lab-root', str(self.folder)],
                       cwd=fixture.REPOSITORY, check=True, timeout=180)
        with self.opened() as project:
            self.assertEqual(builds.runs(project), before)


if __name__ == '__main__':
    unittest.main(defaultTest='Browser.test_inspect')
