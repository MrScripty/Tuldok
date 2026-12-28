"""Exercise both built panels through the workspace in an inspect-only browser session."""
import subprocess
import unittest

import test_tuldok_project_matrix as fixture
from tuldok_project import builds


class Browser(fixture.Managed):
    def test_inspect(self):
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
