"""Stage each panel with edit access, build explicitly and inspect both as a reader."""
import subprocess
import unittest

import test_tuldok_project_matrix as fixture
from tuldok_project import builds


class Browser(fixture.Managed):
    def prepare_panel(self, stage, **options):
        expected = self.matrix(**options)
        with self.opened() as project:
            runs = builds.runs(project)
        subprocess.run(['node', 'tests/browser_project_workspace.cjs', '--matrix-only', '--draft-' + stage,
                        '--lab-root', str(self.folder)], cwd=fixture.REPOSITORY, check=True, timeout=180)
        with self.opened() as project:
            self.assertEqual(builds.runs(project), runs)
            for ref in expected['definitions']:
                self.assertTrue(project.definition_record(ref)['unsaved'])
                self.assertFalse((self.folder / (ref + '.json')).exists())
            project.save()
        self.commit('Save reviewed ' + stage + ' panel.')
        built = self.build(expected['target'], extra_env={'PYTHONPATH': str(fixture.REPOSITORY)})
        self.assertTrue(built['ok'], self.ran(built))
        if stage == 'final':
            self.assertEqual(self.ran(built), [(expected['target'], subject, 'succeeded')
                                               for subject in expected['subjects']])
        return self.matrix(report=True, **options)

    def test_inspect(self):
        self.edit('benchmarks/dev', lambda doc: doc.update(summary=dict(group_by=['source', 'view'])))
        self.write_code('score.py', fixture.SCORE + """
if p['variant'] == 'wide' and p['seed'] == 2:
    # Preserve the aggregate while hiding a seed-5 loss on the last case.
    rows[4]['value'] += 8
    rows[5]['value'] -= 8
    Path(out, 'values.json').write_text(json.dumps(doc))
if split == 'validation':
    shift = 1 if p['variant'] == 'wide' else 0
    rows = [dict(row, group=dict(view=view, source='camera'), value=row['value'] + offset)
            for row in rows for view, offset in [('left', -shift), ('right', 100 + shift)]]
    if p['variant'] == 'wide' and p['seed'] == 2:
        # Keep the case mean and interval unchanged while one view improves and the other regresses.
        rows[6]['value'] -= 3
        rows[7]['value'] += 3
    Path(out, 'values.json').write_text(json.dumps(dict(doc, values=rows)))
traces = [dict(case=r['case'], group='source=camera;view=' + r['group']['view'] if 'group' in r else '',
               target='fixed', prediction=name, error=r['value'], step=3) for r in rows]
Path(out, 'predictions.json').write_text(json.dumps(traces))
""")
        self.commit('Retain two views for each validation case and one final measurement.')
        validation = self.prepare_panel('validation')
        with self.opened() as project:
            project.save()
        self.commit('Keep validation results.')
        final = self.prepare_panel('final', finalist='wide')
        self.assertEqual(final['fits'], validation['fits'])
        with self.opened() as project:
            before = builds.runs(project)
        subprocess.run(['node', 'tests/browser_project_workspace.cjs', '--matrix-only', '--lab-root', str(self.folder)],
                       cwd=fixture.REPOSITORY, check=True, timeout=180)
        with self.opened() as project:
            self.assertEqual(builds.runs(project), before)


if __name__ == '__main__':
    unittest.main(defaultTest='Browser.test_inspect')
