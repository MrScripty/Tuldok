"""Descriptive contrasts with all evaluation inputs taken from saved products and Git."""
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from test_tuldok_project_cli import run
from tuldok_project import integrity, saved_cases, saved_conditions, saved_products, study_runs, v1


class Conditions(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.project, self.outputs = self.root/'project', self.root/'outputs'
        fixture = Path(__file__).parent/'fixtures/tuldok_project/buildable/project'
        shutil.copytree(fixture, self.project)
        self.outputs.mkdir()
        self.git('init', '-q')
        self.recipe = self.project/'recipes/fit-b.json'
        template = json.loads(self.recipe.read_bytes())
        self.definition = self.project/'benchmarks/score.json'
        doc = json.loads(self.definition.read_bytes())
        doc['summary'] = dict(group_by=['read', 'move'])
        doc['cases']['count'] = 2
        doc['subjects'] = []
        self.rows = []
        self.files = []
        self.manifest = self.outputs/'products.json'
        self.project_id = json.loads((self.project/'tuldok.json').read_bytes())['id']
        # Neither the lexical order nor the inventory order pairs the seeds.
        for i, (arm, seed) in enumerate([('y', 9), ('x', 2), ('x', 9), ('y', 2)]):
            name = f'arm-{i}'
            ref = f'recipes/{name}'
            doc['subjects'].append(dict(name=name, recipe=ref, argument='{recipe}/weights.json'))
            settings = dict(arm=arm, seed=seed)
            command = dict(template['run'], settings=settings)
            if i == 0:
                self.settings = self.root/'code/config.json'
                self.settings.parent.mkdir()
                self.settings.write_text(json.dumps(command.pop('settings')))
                command['settings_file'] = 'config.json'
            (self.project/(ref+'.json')).write_text(json.dumps(dict(template, run=command)))
            key = str(i+1)*32
            directory = self.outputs/key
            directory.mkdir()
            self.rows.append(dict(reference='benchmarks/score', subject=name, run_id=key, scratch=False, adopted=False))
            values = []
            for case in (1, 2):
                for move in ('stay', 'turn'):
                    for read in ('a', 'b'):
                        gap = -1 if read == 'a' else (case if move == 'stay' else seed)
                        values.append(dict(case=str(case), metric='error', group=dict(read=read, move=move),
                                           value=100*case + (gap if arm == 'y' else 0)))
            self.files.append(dict(format='tuldok_results_v1', benchmark='score', subject=name,
                                   commit='', produced='2026-12-28', values=values[::(-1 if i % 2 else 1)]))
        self.definition.write_text(json.dumps(doc))
        self.commit()
        self.save()

    def git(self, *args):
        return subprocess.check_output(['git', '-C', str(self.root), '-c', 'user.name=Example',
                                        '-c', 'user.email=test@example.invalid', *args], text=True).strip()

    def commit(self):
        self.git('add', 'project', 'code')
        self.git('commit', '-qm', 'Record protocol')
        commit = self.git('rev-parse', 'HEAD')
        for row in self.rows:
            row['commit'] = commit

    def save(self):
        for row, data in zip(self.rows, self.files, strict=True):
            directory = self.outputs/row['run_id']
            (directory/'values.json').write_text(json.dumps(data))
            row['content_sha256'] = integrity.tree_digest(directory)
        self.record()

    def record(self):
        self.manifest.write_text(json.dumps(dict(format=saved_products.FORMAT, project_id=self.project_id,
                                                 products=self.rows)))

    def read(self, **options):
        args = dict(arms=('arm', 'x', 'y'), change=('read', 'a', 'b'), split=('move', 'stay', 'turn'))
        return v1.compare_saved_conditions(self.project, self.outputs, 'score', 'error', **(args | options))

    def cli(self, *options):
        return run('compare-saved-conditions', self.project, self.outputs, 'benchmarks/score', 'error',
                   '--arms', 'arm', 'x', 'y', '--change', 'read', 'a', 'b', '--split', 'move', 'stay', 'turn',
                   *options, database=False)

    def test_pair_from_git_and_keep_repeated_observations_together(self):
        self.settings.unlink()
        self.definition.write_text('{}')
        self.commit()
        with patch('psycopg.connect', side_effect=AssertionError):
            report = self.read()
        self.assertEqual([row['seed'] for row in report['pairs']], [2, 9])
        self.assertEqual(report['pairs'][0]['candidate']['subject'], 'arm-3')
        self.assertFalse(report['fit_lineage_verified'])
        self.assertEqual(report['pooled']['before']['mean'], -1)
        self.assertEqual(report['pooled']['after']['mean'], 3.5)
        self.assertEqual(report['pooled']['change']['mean'], 4.5)
        self.assertEqual(report['levels'][0]['change']['by_seed'], [2.5, 2.5])
        self.assertEqual(report['levels'][1]['change']['by_seed'], [3, 10])
        delta = report['interaction']
        self.assertEqual(delta['mean'], 4)
        self.assertEqual(delta['seed']['omit_one_range'], [0.5, 7.5])
        self.assertEqual(delta['case']['omit_one_range'], [3.5, 4.5])
        self.assertEqual(self.read(arms=('arm', 'y', 'x'))['interaction']['mean'], -4)
        self.assertEqual(self.read(split=('move', 'turn', 'stay'))['interaction']['mean'], -4)
        result = self.cli('--json')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout), json.loads(json.dumps(report)))
        self.assertIn('Fit lineage', self.cli().stdout)

    def test_absent_subject_or_complete_pair_and_inconsistent_metadata(self):
        all_rows = self.rows
        for rows in (all_rows[1:], all_rows[1::2], [dict(all_rows[0], scratch=True), *all_rows[1:]],
                     [dict(all_rows[0], commit='a'*40), *all_rows[1:]]):
            self.rows = rows
            self.record()
            for row in all_rows:
                directory = self.outputs/row['run_id']
                if not any(row['run_id'] == item['run_id'] for item in rows):
                    directory.rename(self.root/row['run_id'])
            with self.assertRaises(v1.Error):
                self.read()
            for directory in self.root.glob('?'*32):
                directory.rename(self.outputs/directory.name)

    def test_shared_missing_cell_changed_case_duplicate_and_unavailable(self):
        for data in self.files:
            data['values'].sort(key=lambda v: (v['case'], v['group']['move'], v['group']['read']))
        originals = [data['values'][:] for data in self.files]
        for data in self.files:
            data['values'].pop()
        self.save()
        with self.assertRaisesRegex(v1.Error, 'Missing'):
            self.read()
        for data, rows in zip(self.files, originals, strict=True):
            data['values'] = rows
        rows = originals[0]
        for altered in [rows + rows[:1], [dict(rows[0], value=None, reason='failed'), *rows[1:]],
                        [dict(row, case='other') for row in rows[:4]] + rows[4:], rows[4:],
                        [dict(rows[0], group={'read': 'a'}), *rows[1:]]]:
            self.files[0]['values'] = altered
            self.save()
            with self.assertRaises(v1.Error):
                self.read()

    def test_refuse_conflicting_settings_and_changed_recipe(self):
        for settings in (dict(seed=2, arm='y'), dict(seed=7, arm='y'), dict(seed=True, arm='y'),
                         dict(seed=9, arm='y', width=2)):
            self.settings.write_text(json.dumps(settings))
            self.commit()
            self.save()
            with self.assertRaises(v1.Error):
                self.read()

    def test_damaged_last_product_no_partial_report(self):
        (self.outputs/self.rows[-1]['run_id']/'extra').touch()
        result = self.cli('--json')
        self.assertEqual((result.returncode, result.stdout), (1, ''), result.stderr)
        self.assertNotIn('Traceback', result.stderr)

    def test_refuse_inventory_change_after_last_capture(self):
        original = saved_cases.measurements

        def swap(*args, **kwargs):
            scores = original(*args, **kwargs)
            if args[1]['subject'] == 'arm-0':
                self.rows[0]['content_sha256'] = 'f' * 64
                self.record()
            return scores

        with patch.object(saved_cases, 'measurements', swap), self.assertRaisesRegex(v1.Error, 'identities changed'):
            self.read()

    def test_historical_settings_link_refused(self):
        original = self.settings.rename(self.settings.with_name('real.json'))
        self.settings.symlink_to(original.name)
        self.commit()
        self.save()
        with self.assertRaisesRegex(v1.Error, 'config.json'):
            self.read()

    def test_large_gap_cannot_create_an_infinite_report(self):
        for row in self.files[0]['values']:
            row['value'] = 1e308
        for row in self.files[2]['values']:
            row['value'] = -1e308
        self.save()
        with self.assertRaises(v1.Error):
            self.read()

    def test_single_unit_and_cancellation(self):
        self.assertIsNone(saved_conditions._direction([1])['omit_one_range'])
        self.assertEqual(saved_conditions._direction([1e22, -2, 1])['omit_one_range'][0], -0.5)

    def test_options_and_combined_limits(self):
        for options in (dict(change='abc'), dict(split=['move', 'turn', 'turn']), dict(seed_key='arm'),
                        dict(split=('read', 'a', 'b')), dict(arms=('key', 'z', None))):
            with self.assertRaises(v1.Error):
                self.read(**options)
        with patch.object(study_runs, 'MAX_ROWS', 31), self.assertRaises(v1.Error):
            self.read()
        with patch.object(study_runs, 'MAX_BYTES', 1), self.assertRaises(v1.Error):
            self.read()
