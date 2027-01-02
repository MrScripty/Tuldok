"""Descriptive contrasts with all evaluation inputs taken from saved products and Git."""
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from test_tuldok_project_cli import run
from tuldok_project import folder, integrity, saved_cases, saved_conditions, saved_products, snapshot, study_limits, v1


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

    def test_recipients_can_diagnose_and_refuse_corruption_without_postgres_driver(self):
        # Fresh interpreter, keeping the real JSON schema validator available.
        script = ("import runpy, sys; sys.modules['psycopg'] = None; "
                  "runpy.run_module('tuldok_project', run_name='__main__')")
        common = (self.project, self.outputs, 'score')
        arms = ('--arms', 'arm', 'x', 'y')
        commands = [
            ('compare-saved-cases', *common, 'arm-0', 'arm-2', 'error'),
            ('compare-saved-seeds', *common, 'error', *arms),
            ('compare-saved-conditions', *common, 'error', *arms, '--change', 'read', 'a', 'b',
             '--split', 'move', 'stay', 'turn'),
        ]
        expected = [v1.compare_saved_cases(self.project, self.outputs, 'score', 'arm-0', 'arm-2', 'error'),
                    self.seeds(), self.read()]
        for altered in (False, True):
            if altered:
                path = self.outputs/self.rows[0]['run_id']/'values.json'
                path.write_bytes(path.read_bytes().replace(b'2026', b'2025'))
            for command, answer in zip(commands, expected, strict=True):
                with self.subTest(command=command[0], altered=altered):
                    result = subprocess.run([sys.executable, '-c', script, *command, '--json'],
                                            cwd=Path(__file__).resolve().parents[1], timeout=60,
                                            capture_output=True, text=True)
                    if altered:
                        self.assertEqual(result.returncode, 1, result.stderr)
                        self.assertEqual(result.stdout, '')
                        self.assertNotIn('Traceback', result.stderr)
                        self.assertIn('changed', result.stderr.lower())
                    else:
                        self.assertEqual(result.returncode, 0, result.stderr)
                        self.assertEqual(json.loads(result.stdout), answer)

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
        text = self.cli().stdout
        self.assertIn('Fit lineage', text)
        self.assertIn('y to x', text)
        self.assertIn('2 both', text)
        self.assertEqual(report['pooled']['reversals']['candidate_to_baseline'],
                         dict(case_mean=2, strict_majority=2, both=2, unanimous=2, by_seed=[2, 2]))

    def test_case_details_retain_readings_and_full_report(self):
        default = self.read()
        self.assertNotIn('case_details', default)
        report = self.read(case_ids=['2', '1'])
        self.assertEqual(report, json.loads(self.cli('--case', '2', '--case', '1', '--json').stdout))
        details = report.pop('case_details')
        self.assertEqual(report, default)
        self.assertEqual([d['case'] for d in details], ['2', '1'])
        self.assertEqual(self.read(all_cases=True)['case_details'], details[::-1])
        self.assertEqual(self.read(case_ids=['2'])['case_details'], details[:1])
        pooled = details[0]['pooled']
        self.assertEqual(pooled['before']['gap'], -1)
        self.assertEqual(pooled['after']['gap'], 3.75)
        levels = details[0]['levels']
        self.assertEqual([r['level'] for r in levels], ['stay', 'turn'])
        self.assertEqual(levels[1]['after']['by_seed'],
                         [dict(baseline=200, candidate=202, gap=2), dict(baseline=200, candidate=209, gap=9)])
        self.assertEqual(levels[0]['after']['candidate'], 202)
        self.assertEqual(levels[1]['after']['baseline'], 200)
        self.assertEqual(levels[1]['after']['gap'], 5.5)
        reverse = self.read(case_ids=['2'], change=['read', 'b', 'a'], split=['move', 'turn', 'stay'],
                            arms=['arm', 'y', 'x'])['case_details'][0]
        self.assertEqual(reverse['levels'][0]['before']['gap'], -5.5)
        text = self.cli('--case', '2').stdout
        self.assertIn("Case '2'", text)
        self.assertIn('move=turn', text)
        self.assertNotIn("Case '1'", text)
        spec = v1.capabilities()['offline_evidence']['compare_saved_conditions']
        self.assertEqual(set(default), set(spec['result_keys']))
        self.assertIn('case_details', spec['optional_result_keys'])
        self.assertIn('case_ids', spec['arguments']['properties'])

    def test_case_selection_never_weakens_validation(self):
        for selection in ([], ['1', '1'], ['1', 'missing'], '1', [True], [1]):
            with self.subTest(selection=selection), self.assertRaises(v1.Error):
                self.read(case_ids=selection)
        with self.assertRaises(v1.Error):
            self.read(case_ids=['1'], all_cases=True)
        with self.assertRaises(v1.Error):
            self.read(all_cases=1)
        self.files[-1]['values'] = [v for v in self.files[-1]['values'] if v['case'] != '2']
        self.save()
        result = self.cli('--case', '1', '--json')
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(result.stdout, '')

    def test_case_gaps_subtract_each_reading_before_averaging(self):
        for i, data in enumerate(self.files):
            for row in data['values']:
                row['value'] = 1e20 if row['group']['move'] == 'turn' else int(i in (0, 3))
        self.save()
        with patch.object(saved_cases, 'measurements', wraps=saved_cases.measurements) as capture:
            cell = self.read(all_cases=True)['case_details'][0]['pooled']['before']
        self.assertEqual(capture.call_count, 4)
        self.assertEqual(cell['baseline'], cell['candidate'])
        self.assertEqual(cell['gap'], 0.5)
        self.assertEqual(cell['by_seed'][1]['gap'], 0.5)

    def test_joint_reversal_needs_the_same_case_and_seed(self):
        # Case 1 reverses in the means but neither seed changes winner.
        # Case 2 reverses for seed 2 alone. Seed 9 ties on the second read.
        for index, gaps in [(3, [(-9, -1), (-2, 4)]), (0, [(1, 9), (1, 0)])]:
            for row in self.files[index]['values']:
                case = int(row['case'])
                before, after = gaps[case-1]
                row['value'] = 100*case + (before if row['group']['read'] == 'a' else after)
        self.save()
        expected = dict(case_mean=2, strict_majority=0, both=0, unanimous=0, by_seed=[1, 0])
        zero = dict(case_mean=0, strict_majority=0, both=0, unanimous=0, by_seed=[0, 0])
        with patch.object(saved_cases, 'measurements', wraps=saved_cases.measurements) as reads:
            result = self.read()['pooled']['reversals']
        self.assertEqual(reads.call_count, 4)
        self.assertEqual(result, dict(candidate_to_baseline=expected, baseline_to_candidate=zero))
        self.assertIn('0–1 cases per seed', self.cli().stdout)
        reverse = dict(candidate_to_baseline=zero, baseline_to_candidate=expected)
        self.assertEqual(self.read(change=('read', 'b', 'a'))['pooled']['reversals'], reverse)
        self.assertEqual(self.read(arms=('arm', 'y', 'x'))['pooled']['reversals'], reverse)
        doc = json.loads(self.definition.read_bytes())
        next(m for m in doc['metrics'] if m['id'] == 'error')['better'] = 'higher'
        self.definition.write_text(json.dumps(doc))
        self.commit()
        self.save()
        self.assertEqual(self.read()['pooled']['reversals'], reverse)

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

    def external_settings(self):
        paths = [self.settings]
        for i in (1, 2, 3):
            recipe = self.project/f'recipes/arm-{i}.json'
            doc = json.loads(recipe.read_bytes())
            path = self.settings.with_name(f'seed {4-i}.json')
            path.write_text(json.dumps(doc['run'].pop('settings')))
            doc['run']['settings_file'] = path.name
            recipe.write_text(json.dumps(doc))
            paths.append(path)
        self.commit()
        self.save()
        return paths

    def test_committed_settings_are_read_together_in_subject_order(self):
        expected = self.seeds()['comparisons']
        paths = self.external_settings()
        paths[1].unlink()
        paths[-1].write_text('wrong version')
        with patch.object(snapshot, '_git', wraps=snapshot._git) as git:
            self.assertEqual(self.seeds()['comparisons'], expected)
        lists = [call.args for call in git.call_args_list if 'ls-tree' in call.args]
        reads = [call.args for call in git.call_args_list if 'cat-file' in call.args]
        self.assertEqual(sum('--show-prefix' in c.args for c in git.call_args_list), 1)
        self.assertEqual(len(lists), 3)  # benchmark, recipes, settings
        self.assertEqual(len(reads), 3)
        self.assertIn('--batch', reads[-1])

    def test_missing_or_invalid_last_settings_identify_the_path(self):
        paths = self.external_settings()
        for value in (None, 'not json', ' ' * (folder.DEFINITION_LIMIT + 1)):
            if value is None:
                paths[-1].unlink()
            else:
                paths[-1].write_text(value)
            self.commit()
            self.save()
            with self.assertRaisesRegex(v1.Error, 'seed 1.json'):
                self.read()

    def test_repeated_settings_path_is_charged_and_decoded_per_recipe(self):
        self.external_settings()
        second = self.project/'recipes/arm-1.json'
        doc = json.loads(second.read_bytes())
        doc['run']['settings_file'] = self.settings.name
        second.write_text(json.dumps(doc))
        self.commit()
        manifest = json.loads((self.project/'tuldok.json').read_bytes())
        subjects = json.loads(self.definition.read_bytes())['subjects']
        size = 0
        for subject in subjects:
            recipe = self.project/(subject['recipe']+'.json')
            name = json.loads(recipe.read_bytes())['run']['settings_file']
            size += recipe.stat().st_size + (self.root/'code'/name).stat().st_size

        def read(limit):
            with patch.object(study_limits, 'MAX_BYTES', limit):
                return [run['settings'] for _, run in saved_conditions._recipes(
                    snapshot.ProjectDocuments(self.project, commit=self.rows[0]['commit']), manifest, subjects)]

        values = read(size)
        self.assertEqual(values[0], values[1])
        self.assertIsNot(values[0], values[1])
        with self.assertRaisesRegex(ValueError, '64 MiB'):
            read(size - 1)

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

    def test_swapped_model_links_cannot_silently_pair_scores(self):
        expected = self.seeds(), self.read()
        path = self.outputs/'products.json'
        inventory = json.loads(path.read_bytes())
        edges = {}
        for index, row in enumerate(self.rows):
            edges[row['run_id']] = {
                'data': dict(reference='datasets/numbers', output='data', run_id='a'*32),
                '{recipe}': dict(reference='recipes/'+row['subject'], output=None, run_id=str(index+5)*32)}
        inventory.update(format=saved_products.WITH_INPUTS, inputs=edges)
        path.write_text(json.dumps(inventory))
        with patch.object(snapshot, '_git', wraps=snapshot._git) as git:
            self.assertEqual(self.seeds(), expected[0])
        # The extra pair is the external settings file in this fixture.
        self.assertEqual([call.args[2] for call in git.call_args_list],
                         ['rev-parse', 'ls-tree', 'cat-file', 'ls-tree', 'cat-file'])
        self.assertEqual(self.read(), expected[1])
        x, y = [edges[self.rows[i]['run_id']] for i in (0, 2)]
        x['{recipe}'], y['{recipe}'] = y['{recipe}'], x['{recipe}']
        path.write_text(json.dumps(inventory))
        for reader in (self.seeds, self.read):
            with self.assertRaisesRegex(v1.Error, self.rows[0]['run_id']):
                reader()

    def test_single_unit_and_cancellation(self):
        self.assertIsNone(saved_conditions._direction([1])['omit_one_range'])
        self.assertEqual(saved_conditions._direction([1e22, -2, 1])['omit_one_range'][0], -0.5)

    def test_options_and_combined_limits(self):
        for options in (dict(change='abc'), dict(split=['move', 'turn', 'turn']), dict(seed_key='arm'),
                        dict(split=('read', 'a', 'b')), dict(arms=('key', 'z', None))):
            with self.assertRaises(v1.Error):
                self.read(**options)
        with patch.object(study_limits, 'MAX_ROWS', 31), self.assertRaises(v1.Error):
            self.read()
        with patch.object(study_limits, 'MAX_BYTES', 1), self.assertRaises(v1.Error):
            self.read()

    def seeds(self, **options):
        return v1.compare_saved_seeds(self.project, self.outputs, 'score', 'error',
                                      **(dict(arms=['arm', 'x', 'y']) | options))

    def complete_copy(self, fit_commit=None):
        inventory = json.loads(self.manifest.read_bytes())
        inputs = {}
        inventory.update(format=saved_products.WITH_INPUTS, inputs=inputs)
        data = dict(reference='datasets/numbers', output='data', run_id='a'*32)

        def add(edge, links):
            key = edge['run_id']
            path = self.outputs/key
            path.mkdir()
            (path/'payload').write_bytes(b'original')
            inventory['products'].append(dict(self.rows[0], reference=edge['reference'], subject='', run_id=key,
                                               commit=fit_commit or self.rows[0]['commit'],
                                               content_sha256=integrity.tree_digest(path)))
            inputs[key] = links

        add(data, {})
        for i, row in enumerate(self.rows):
            fit = dict(reference='recipes/'+row['subject'], output=None, run_id=str(i+5)*32)
            inputs[row['run_id']] = {'data': data, '{recipe}': fit}
            add(fit, dict(data=dict(data, output=None)))
        self.manifest.write_text(json.dumps(inventory))
        return inventory

    def test_condition_inputs_verify_each_fit_and_shared_data_once_before_returning_cases(self):
        plain = self.read(case_ids=['2'])
        with self.assertRaisesRegex(v1.Error, 'lineage'):
            self.read(verify_inputs=True)
        self.complete_copy()
        pin = hashlib.sha256(self.manifest.read_bytes()).hexdigest()
        with (patch.object(integrity, 'verified_files', wraps=integrity.verified_files) as capture,
              patch.object(saved_products, '_verify_run', wraps=saved_products._verify_run) as verify):
            result = self.read(case_ids=['2'], expect_inventory=pin)
        self.assertEqual((capture.call_count, verify.call_count), (4, 5))
        args = ('compare-saved-conditions', self.project, self.outputs, 'score', 'error',
                '--arms', 'arm', 'x', 'y', '--change', 'read', 'a', 'b', '--split', 'move', 'stay', 'turn',
                '--case', '2', '--expect-inventory', pin)
        self.assertEqual(json.loads(run(*args, '--json', database=False).stdout), result)
        text = run(*args, database=False).stdout
        self.assertIn('9 output trees', text)
        self.assertIn('independence unproven', text)
        self.assertIn('4 fits with identical output trees', text)
        self.assertIn(pin, text)
        trace = result.pop('verified_inputs')
        self.assertEqual(trace.pop('inventory_sha256'), pin)
        self.assertEqual(trace, v1.verify_saved_benchmark_inputs(self.outputs, 'score'))
        self.assertEqual(len(result.pop('fit_inputs')['by_evaluation']), 4)
        self.assertEqual(result, plain)
        duplicate = run(*args, '--expect-inventory', pin, '--json', database=False)
        self.assertEqual((duplicate.returncode, duplicate.stdout), (1, ''))
        (self.outputs/('a'*32)/'payload').write_bytes(b'corrupt')
        damaged = run(*args, '--json', database=False)
        self.assertEqual((damaged.returncode, damaged.stdout), (1, ''))
        self.assertEqual(self.read(case_ids=['2']), plain)

    def test_condition_verification_rejects_swapped_fits_and_inventory_changes(self):
        inventory = self.complete_copy()
        with self.assertRaises(v1.Error):
            self.read(expect_inventory='0'*64)
        with self.assertRaises(v1.Error):
            self.read(verify_inputs=1)
        first, second = (inventory['inputs'][row['run_id']] for row in self.rows[:2])
        first['{recipe}'], second['{recipe}'] = second['{recipe}'], first['{recipe}']
        self.manifest.write_text(json.dumps(inventory))
        with self.assertRaises(v1.Error):
            self.read(verify_inputs=True, all_cases=True)

    def test_checked_seed_metrics_verify_each_output_once_and_bind_inventory(self):
        self.with_second_metric()
        self.complete_copy()
        ordinary = self.paired_metrics()
        digest = hashlib.sha256(self.manifest.read_bytes()).hexdigest()
        with (patch.object(integrity, 'verified_files', wraps=integrity.verified_files) as capture,
              patch.object(saved_products, '_verify_run', wraps=saved_products._verify_run) as verify):
            answer = self.paired_metrics(expect_inventory=digest)
        self.assertEqual(capture.call_count, 4)
        self.assertEqual(verify.call_count, 5)
        info = answer.pop('fit_inputs')
        self.assertEqual(info['identical_fit_trees'], [[str(i)*32 for i in range(5, 9)]])
        audit = answer.pop('verified_inputs')
        self.assertEqual(audit.pop('inventory_sha256'), digest)
        self.assertEqual(audit, v1.verify_saved_benchmark_inputs(self.outputs, 'score'))
        self.assertEqual(answer, ordinary)
        self.assertFalse(answer['fit_lineage_verified'])
        args = ('compare-saved-seeds', self.project, self.outputs, 'score', '--metrics', 'error', 'seconds',
                '--arms', 'arm', 'x', 'y', '--verify-inputs')
        cmd = run(*args, '--json', database=False)
        self.assertEqual(cmd.returncode, 0, cmd.stderr)
        self.assertEqual(json.loads(cmd.stdout), self.paired_metrics(verify_inputs=True))
        self.assertIn('9 output trees', run(*args, database=False).stdout)
        wrong = run(*args, '--expect-inventory', '0'*64, '--json', database=False)
        self.assertEqual((wrong.returncode, wrong.stdout), (1, ''))
        self.assertIn('digest', wrong.stderr)
        spec = v1.capabilities()['offline_evidence']['compare_saved_seed_metrics']
        self.assertIn('verified_inputs', spec['optional_result_keys'])
        self.assertIn('verify_inputs', spec['arguments']['properties'])

    def test_checked_seeds_identify_repeated_fits_without_counting_shared_data(self):
        inventory = self.complete_copy()
        fit_id = '5'*32
        (self.outputs/fit_id/'payload').write_bytes(b'other policy')
        fit = next(item for item in inventory['products'] if item['run_id'] == fit_id)
        fit['content_sha256'] = integrity.tree_digest(self.outputs/fit_id)
        self.manifest.write_text(json.dumps(inventory))
        report = self.seeds(verify_inputs=True)
        info = report['fit_inputs']
        self.assertEqual(info['identical_fit_trees'], [['6'*32, '7'*32, '8'*32]])
        self.assertEqual(info['by_evaluation']['1'*32], fit)
        self.assertEqual(len(info['by_evaluation']), 4)
        self.assertFalse(report['fit_lineage_verified'])
        self.assertNotIn('fit_inputs', self.seeds())
        args = ('compare-saved-seeds', self.project, self.outputs, 'score', 'error',
                '--arms', 'arm', 'x', 'y', '--verify-inputs')
        result = run(*args, database=False)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('3 fits with identical output trees', result.stdout)
        self.assertIn('independence unproven', result.stdout)
        self.assertNotIn('fit lineage unverified', result.stdout)
        fit['subject'] = 'wrong'
        self.manifest.write_text(json.dumps(inventory))
        with self.assertRaisesRegex(v1.Error, fit_id):
            self.seeds(verify_inputs=True)

    def test_older_fits_share_one_settings_budget_across_revisions(self):
        revisions = []
        for n in range(2):
            self.git('commit', '--allow-empty', '-qm', f'Another revision {n}')
            revisions.append(self.git('rev-parse', 'HEAD'))
        inventory = self.complete_copy()
        for i in (0, 1):
            inventory['products'][5+i]['commit'] = revisions[i]
        self.manifest.write_text(json.dumps(inventory))
        self.seeds(verify_inputs=True)
        costs = [(self.project/'tuldok.json').stat().st_size +
                 (self.project/f'recipes/arm-{i}.json').stat().st_size for i in range(2)]
        costs[0] += self.settings.stat().st_size
        with patch.object(saved_conditions, '_HISTORICAL_LIMIT', sum(costs)):
            self.seeds(verify_inputs=True)
        with patch.object(saved_conditions, '_HISTORICAL_LIMIT', sum(costs)-1):
            with self.assertRaisesRegex(v1.Error, 'recipe definitions'):
                self.seeds(verify_inputs=True)

    def test_checked_seeds_skip_unrelated_trees_and_refuse_duplicate_inventory_pins(self):
        inventory = self.complete_copy()
        key = 'c'*32
        inventory['products'].append(dict(self.rows[0], run_id=key, subject='', reference='steps/other'))
        inventory['inputs'][key] = {}
        (self.outputs/key).mkdir()
        (self.outputs/key/'unrelated').write_bytes(b'not the expected digest')
        self.manifest.write_text(json.dumps(inventory))
        digest = hashlib.sha256(self.manifest.read_bytes()).hexdigest()
        answer = self.seeds(expect_inventory=digest)
        catalog = v1.capabilities()['offline_evidence']
        spec = catalog['compare_saved_seeds']
        for field in ('expect_inventory', 'verify_inputs'):
            self.assertEqual(spec['arguments']['properties'][field],
                             catalog['compare_saved_seed_metrics']['arguments']['properties'][field])
        self.assertEqual(set(answer) - set(spec['result_keys']), {'verified_inputs', 'fit_inputs'})
        self.assertTrue(set(answer) <= set(spec['result_keys'] + spec['optional_result_keys']))
        self.assertNotIn(key, {r['run_id'] for r in answer['verified_inputs']['products']})
        args = ('compare-saved-seeds', self.project, self.outputs, 'score', 'error', '--arms', 'arm', 'x', 'y',
                '--json', '--expect-inventory')
        self.assertEqual(json.loads(run(*args, digest, database=False).stdout), answer)
        repeated = run(*args, 'a'*64, '--expect-inventory', digest, database=False)
        self.assertEqual((repeated.returncode, repeated.stdout), (1, ''))
        self.assertIn('once', repeated.stderr)

    def test_checked_seeds_refuse_missing_or_damaged_inputs(self):
        original = self.seeds()
        with self.assertRaisesRegex(v1.Error, 'with-lineage'):
            self.seeds(verify_inputs=True)
        with self.assertRaises(v1.Error):
            self.seeds(verify_inputs='no')
        inventory = self.complete_copy()
        for key in ('5'*32, 'a'*32):
            path = self.outputs/key/'payload'
            path.write_bytes(b'modified')
            self.assertEqual(original, self.seeds())
            with self.assertRaisesRegex(v1.Error, key):
                self.seeds(verify_inputs=True)
            path.write_bytes(b'original')
        inventory['products'].pop()
        del inventory['inputs']['8'*32]
        shutil.rmtree(self.outputs/('8'*32))
        self.manifest.write_text(json.dumps(inventory))
        self.assertEqual(self.seeds(), original)
        with self.assertRaisesRegex(v1.Error, 'outside this copy'):
            self.seeds(verify_inputs=True)

    def test_checked_seeds_detect_changes_to_upstream_only(self):
        inventory = self.complete_copy()
        checked = self.seeds(verify_inputs=True)
        self.assertEqual(len(checked['verified_inputs']['products']), 9)
        original = saved_products._verify_run

        def replace(*args, **kwargs):
            original(*args, **kwargs)
            inventory['products'][4]['content_sha256'] = '0'*64
            self.manifest.write_text(json.dumps(inventory))

        with patch.object(saved_products, '_verify_run', side_effect=replace), self.assertRaisesRegex(v1.Error, 'digest'):
            self.seeds(verify_inputs=True)

    def test_checked_seeds_compare_fit_settings_and_declared_links_across_commits(self):
        commit = self.rows[0]['commit']
        self.git('commit', '--allow-empty', '-qm', 'An unrelated change')
        self.complete_copy(fit_commit=self.git('rev-parse', 'HEAD'))
        self.seeds(verify_inputs=True)
        self.settings.write_text(json.dumps(dict(arm='x', seed=9)))
        self.git('commit', '-qam', 'Change an external arm label')
        inventory = json.loads(self.manifest.read_bytes())
        fit = next(r for r in inventory['products'] if r['run_id'] == '5'*32)
        fit['commit'] = self.git('rev-parse', 'HEAD')
        self.manifest.write_text(json.dumps(inventory))
        with self.assertRaisesRegex(v1.Error, '5'*32):
            self.seeds(verify_inputs=True)
        fit['commit'] = commit
        del inventory['inputs'][fit['run_id']]['data']
        self.manifest.write_text(json.dumps(inventory))
        with self.assertRaisesRegex(v1.Error, '5'*32):
            self.seeds(verify_inputs=True)

    def set_arms(self, left, right):
        for i, value in enumerate((right, left, left, right)):
            path = self.project/f'recipes/arm-{i}.json' if i else self.settings
            doc = json.loads(path.read_bytes())
            settings = doc['run']['settings'] if i else doc
            settings['arm'] = value
            path.write_text(json.dumps(doc))
        self.commit()
        self.save()

    def test_typed_arms_across_both_readers_and_historical_settings(self):
        expected = self.seeds()['comparisons'][0]
        for kind, left, right, labels in [('integer', -2, 0, ['-2', '0']), ('boolean', False, True, ['false', 'true'])]:
            self.set_arms(left, right)
            self.settings.write_text('{}')
            args = dict(arms=['arm', *labels], arm_type=kind)
            report = self.seeds(**args)
            self.assertEqual(report['arm_type'], kind)
            self.assertEqual(report['comparisons'][0], dict(expected, candidate=labels[1]))
            self.assertEqual(list(report['levels']), labels)
            reversed_arms = self.seeds(arms=['arm', *reversed(labels)], arm_type=kind)
            self.assertEqual(reversed_arms['comparisons'][0]['mean'], -expected['mean'])
            conditions = self.read(**args)
            self.assertEqual(conditions['arm_type'], kind)
            self.assertEqual(conditions['interaction']['mean'], 4)
            for name, result, extra in [('seeds', report, []), ('conditions', conditions,
                                        ['--change', 'read', 'a', 'b', '--split', 'move', 'stay', 'turn'])]:
                cmd = run('compare-saved-'+name, self.project, self.outputs, 'score', 'error',
                          '--arms', *args['arms'], '--arm-type', kind, *extra, '--json', database=False)
                self.assertEqual(cmd.returncode, 0, cmd.stderr)
                self.assertEqual(json.loads(cmd.stdout), result)
            self.git('restore', 'code/config.json')
            with self.assertRaisesRegex(v1.Error, f'--arm-type {kind}'):
                self.seeds(arms=args['arms'])

    def test_arm_labels_do_not_cross_types(self):
        for left, right, kind, labels in [
                (0, 1, 'boolean', ['false', 'true']), (False, True, 'integer', ['0', '1']),
                (0.0, 1.0, 'integer', ['0', '1']), ('false', 'true', 'boolean', ['false', 'true']),
                (0, '1', 'integer', ['0', '1']), (0, 1, 'integer', ['0', '01']),
                (False, True, 'boolean', ['False', 'True']), (None, True, 'boolean', ['false', 'true'])]:
            self.set_arms(left, right)
            with self.subTest(kind=kind, left=left), self.assertRaises(v1.Error):
                self.seeds(arms=['arm', *labels], arm_type=kind)
        with self.assertRaises(v1.Error):
            self.seeds(arm_type='float')

    def test_seed_sensitivity_matches_every_pair_without_dropping_cases(self):
        from itertools import combinations, product
        from statistics import median
        for n in (1, 2):
            values = [1.] * n
            self.assertEqual(saved_conditions._seed_change(values)['seed'], saved_conditions._direction(values))
        for n in range(3, 7):
            for values in product((-2., 0., 3.), repeat=n):
                def remaining(pair):
                    return saved_conditions._mean([v for i, v in enumerate(values) if i not in pair])

                choices = [remaining(pair) for pair in combinations(range(n), 2)]
                result = saved_conditions._seed_change(list(values))['seed']
                self.assertEqual(result['median'], median(values))
                self.assertEqual(result['omit_two_range'], [min(choices), max(choices)])
                for pair, bound in zip(result['omit_two_indices'], result['omit_two_range'], strict=True):
                    self.assertEqual(len(set(pair)), 2)
                    self.assertEqual(remaining(pair), bound)
        summary = saved_conditions._summary([[v]*3 for v in (1e22, 1., -3., 2.)])
        self.assertEqual(summary['seed']['omit_two_range'][0], -1.)
        self.assertEqual(summary['seed']['omit_two_indices'][0], [0, 3])
        self.assertNotIn('median', summary['case'])

    def test_seed_sensitivity_labels_follow_the_supplied_seed_order(self):
        from contextlib import redirect_stdout
        from io import StringIO
        from tuldok_project import __main__ as cli
        runs = [dict(seed=s) for s in (99, 27, 34, 12, 42)]
        change = saved_conditions._seed_change([9., -2., -2., 8., -2.])
        with redirect_stdout(StringIO()) as text:
            cli._print_seed_sensitivity(runs, change['seed'])
        self.assertIn('median -2', text.getvalue())
        self.assertIn('omit 99, 12', text.getvalue())
        self.assertIn('omit 27, 34', text.getvalue())

    def test_saved_seed_means_weight_each_family_once_and_keep_all_runs(self):
        # Give the first case an extra measurement with a tie.
        for doc in self.files:
            doc['values'].append(dict(case='1', metric='error', value=17, group=dict(read='c', move='stay')))
        self.save()
        self.settings.unlink()
        with patch('psycopg.connect', side_effect=AssertionError):
            report = self.seeds(limit=1)
        spec = v1.capabilities()['offline_evidence']['compare_saved_seeds']
        self.assertEqual(report['format'], spec['result_format'])
        self.assertEqual(set(report), set(spec['result_keys']))
        self.assertFalse(report['fit_lineage_verified'])
        self.assertEqual([r['seed'] for r in report['runs']], [2, 9])
        self.assertEqual(report['runs'][0]['arms']['y']['run_id'], self.rows[3]['run_id'])
        row, = report['comparisons']
        # x is the baseline. y minus x on the two cases is (seed-1)/5 and seed/4.
        self.assertEqual(row['by_seed'], [.35, 1.925])
        self.assertAlmostEqual(row['mean'], 1.1375)
        self.assertEqual(row['seed']['omit_one_range'], [.35, 1.925])
        self.assertEqual(row['regressions'], [dict(case='2', mean=1.375, worse=2, tied=0, better=0)])
        self.assertEqual(row['regressed_cases'], 2)
        self.assertEqual(self.seeds(arms=['arm', 'y', 'x'])['comparisons'][0]['regressions'], [])

    def test_losing_seed_is_visible_when_the_case_mean_improves_or_ties(self):
        for i, gaps in [(0, (-7, -2)), (3, (3, 2))]:
            for row in self.files[i]['values']:
                case = int(row['case'])
                row['value'] = 100*case+gaps[case-1]
        self.save()
        report = self.seeds(limit=1)
        row, = report['comparisons']
        self.assertEqual(row['regressions'], [])
        self.assertEqual(row['seed_disagreement'], dict(
            worse_on_any_seed=2, mixed_cases=2, losses_without_mean_regression=2,
            largest_hidden_loss=dict(case='1', mean=-2, by_seed=[3, -7])))
        args = ('compare-saved-seeds', self.project, self.outputs, 'score', 'error', '--arms', 'arm', 'x', 'y')
        result = run(*args, database=False)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('2 cases worse on at least one seed', result.stdout)
        self.assertIn("Case '1' · seed 2 · +3", result.stdout)
        follow, = self.seeds(follow=True)['comparisons']
        self.assertEqual(follow['case_details'], [])
        self.assertEqual(follow.pop('hidden_case_detail'),
                         dict(case='1', regression_rank=None, mean=-2, by_seed=[3, -7],
                              baseline=[100, 100], candidate=[103, 93]))
        self.assertNotIn('hidden_case_detail', row)
        named, = self.seeds(case_ids=['2'])['comparisons']
        self.assertNotIn('hidden_case_detail', named)
        text = run(*args, '--follow', database=False).stdout
        self.assertIn('seed 2 · arm=x 100 · arm=y 103 · difference +3', text)
        reverse, = self.seeds(arms=['arm', 'y', 'x'])['comparisons']
        self.assertEqual(reverse['regressed_cases'], 1)
        self.assertEqual(reverse['seed_disagreement']['largest_hidden_loss'],
                         dict(case='2', mean=0, by_seed=[-2, 2]))

    def test_hidden_loss_uses_direction_case_id_and_all_seeds_before_limiting(self):
        rank = saved_conditions._regressions
        cases = ['z', 'a', 'tie', 'won', 'loss', 'mixed', 'other']
        gaps = [[-3, 3, 0, 0, -1, -2, -2], [3, -3, 0, 1, 0, 1, -1]]
        result, _, _ = rank(cases, gaps, 'higher', 1, None)
        self.assertEqual(result['regressed_cases'], 3)
        self.assertEqual(len(result['regressions']), 1)
        self.assertEqual(result['seed_disagreement'], dict(
            worse_on_any_seed=5, mixed_cases=3, losses_without_mean_regression=2,
            largest_hidden_loss=dict(case='a', mean=0, by_seed=[3, -3])))
        one, _, _ = rank(cases, gaps[:1], 'higher', 1, None)
        self.assertEqual(one['seed_disagreement'], dict(
            worse_on_any_seed=4, mixed_cases=0, losses_without_mean_regression=0, largest_hidden_loss=None))

    def test_saved_seed_three_arms_require_every_cell(self):
        doc = json.loads(self.definition.read_bytes())
        for i, seed in enumerate([9, 2], 4):
            ref = f'arm-{i}'
            template = json.loads(self.recipe.read_bytes())
            template['run']['settings'] = dict(arm='z', seed=seed)
            (self.project/f'recipes/{ref}.json').write_text(json.dumps(template))
            doc['subjects'].append(dict(doc['subjects'][0], name=ref, recipe='recipes/'+ref))
            self.files.append(dict(self.files[1], subject=ref))
            self.rows.append(dict(self.rows[0], subject=ref, run_id=str(i+1)*32))
            (self.outputs/self.rows[-1]['run_id']).mkdir()
        self.definition.write_text(json.dumps(doc))
        self.commit()
        self.save()
        with self.assertRaises(v1.Error):
            self.seeds()
        args = ('compare-saved-seeds', self.project, self.outputs, 'score', 'error', '--arms', 'arm', 'x', 'y', 'z')
        cli = run(*args, '--json', database=False)
        self.assertEqual(cli.returncode, 0, cli.stderr)
        report = self.seeds(arms=['arm', 'x', 'y', 'z'])
        self.assertEqual(json.loads(cli.stdout), report)
        self.assertEqual([r['candidate'] for r in report['comparisons']], ['y', 'z'])
        self.assertEqual(report['comparisons'][1]['seed']['tied'], 2)
        y, z = self.seeds(arms=['arm', 'x', 'y', 'z'], follow=True, limit=1)['comparisons']
        self.assertEqual(y['case_details'][0]['case'], '2')
        self.assertEqual(z['case_details'], [])
        text = run(*args, database=False).stdout
        self.assertIn('Matched seeds · 0 better · 2 worse · 0 tied', text)
        self.assertIn('Largest loss · seed 9 · +2.125', text)
        self.assertIn('Matched seeds · 0 better · 0 worse · 2 tied', text)
        self.assertEqual(text.count('Largest loss'), 1)
        self.assertNotIn('Largest gain', text)
        agreement = v1.compare_saved_seed_metrics(self.project, self.outputs, 'score', ['error'],
                                                  arms=['arm', 'x', 'y', 'z'])
        self.assertEqual([r['unanimous_regressions'] for r in agreement['metrics'][0]['comparisons']], [2, 0])
        self.assertIn('lineage', run(*args, database=False).stdout)
        (self.outputs/self.rows[-1]['run_id']/'damage').touch()
        cli = run(*args, '--json', database=False)
        self.assertEqual((cli.returncode, cli.stdout), (1, ''))

    def test_saved_seeds_require_complete_aligned_values_and_valid_options(self):
        for options in [dict(arms='axy'), dict(arms=['arm', 'x', 'x']), dict(limit=True), dict(limit=0),
                        dict(arms=['arm', 'x', 'y', 'z']), dict(seed_key='arm')]:
            with self.assertRaises(v1.Error):
                self.seeds(**options)
        with patch.object(study_limits, 'MAX_ROWS', 31), self.assertRaises(v1.Error):
            self.seeds()
        row = self.files[-1]['values'][0]
        row['group']['read'] = 'other'
        self.save()
        with self.assertRaises(v1.Error):
            self.seeds()
        row['value'] = None
        self.save()
        with self.assertRaises(v1.Error):
            self.seeds()

    def test_compare_seed_levels_and_higher_direction(self):
        doc = json.loads(self.definition.read_bytes())
        for metric in doc['metrics']:
            if metric['id'] == 'error':
                metric['better'] = 'higher'
        self.definition.write_text(json.dumps(doc))
        self.commit()
        self.save()
        text = run('compare-saved-seeds', self.project, self.outputs, 'score', 'error',
                   '--arms', 'arm', 'x', 'y', database=False).stdout
        self.assertIn('Matched seeds · 2 better · 0 worse · 0 tied', text)
        self.assertIn('Largest gain · seed 9 · +2.125', text)
        self.assertNotIn('Largest loss', text)
        report = self.seeds(arms=['arm', 'y', 'x'])
        self.assertEqual(report['levels']['x'], dict(mean=150., by_seed=[150., 150.]))
        self.assertEqual(report['levels']['y']['by_seed'], [150.375, 152.125])
        self.assertEqual(report['comparisons'][0]['regressions'][0]['case'], '2')
        self.assertEqual(report['comparisons'][0]['regressions'][0]['worse'], 2)

    def test_terminal_seed_examples_preserve_signed_losses_and_gains(self):
        for value in self.files[3]['values']:
            value['value'] -= 1
        self.save()
        text = run('compare-saved-seeds', self.project, self.outputs, 'score', 'error',
                   '--arms', 'arm', 'x', 'y', database=False).stdout
        self.assertIn('Matched seeds · 1 better · 1 worse · 0 tied', text)
        self.assertIn('Largest gain · seed 2 · -0.625', text)
        self.assertIn('Largest loss · seed 9 · +2.125', text)

    def test_small_paired_change_survives_large_case_scores(self):
        for doc in self.files:
            for row in doc['values']:
                if row['case'] == '1':
                    row['value'] = 1e25
        self.save()
        report = self.seeds()
        self.assertEqual(report['levels']['x']['mean'], report['levels']['y']['mean'])
        self.assertEqual(report['comparisons'][0]['mean'], .6875)

    def with_second_metric(self):
        doc = json.loads(self.definition.read_bytes())
        next(m for m in doc['metrics'] if m['id'] == 'seconds')['better'] = 'higher'
        self.definition.write_text(json.dumps(doc))
        self.commit()
        # Seed 9 loses case 1. Seed 2 gains less. Case 2 ties on the mean only.
        for data, gaps in zip(self.files, [(-3, 2), (0, 0), (0, 0), (1, -2)], strict=True):
            for case, gap in enumerate(gaps, 1):
                data['values'].append(dict(case=str(case), metric='seconds', group=dict(read='b', move='turn'),
                                            value=10+gap))
        self.save()

    def paired_metrics(self, metrics=('error', 'seconds'), **options):
        return v1.compare_saved_seed_metrics(self.project, self.outputs, 'score', metrics,
                                             arms=['arm', 'x', 'y'], **options)

    def test_selected_scores_skip_other_objects_but_check_all_rows(self):
        from tuldok_project import result_rows
        self.with_second_metric()
        count = sum(row['metric'] == 'seconds' for data in self.files for row in data['values'])
        with patch.object(result_rows, 'Value', wraps=result_rows.Value) as make:
            result = self.paired_metrics(['seconds'])
        self.assertEqual(make.call_count, count)
        self.assertEqual(result['metrics'], self.paired_metrics(['seconds', 'error'])['metrics'][:1])

        rows = self.files[0]['values']
        other = next(row for row in rows if row['metric'] == 'error')
        for change, reason in [({}, 'appears earlier'), ({'value': True}, 'finite number'),
                               ({'group': {'move': ';'}}, 'may not contain'),
                               ({'value': None}, 'needs a reason'), ({'metric': 'other'}, 'metric id')]:
            with self.subTest(change=change):
                rows.append(dict(other, **change))
                self.save()
                with self.assertRaisesRegex(v1.Error, reason):
                    self.paired_metrics(['seconds'])
                rows.pop()

    def change_fixture(self, direction='lower', units=None):
        doc = json.loads(self.definition.read_bytes())
        before, after = doc['metrics']
        before['better'] = after['better'] = direction
        after['id'] = 'after'
        if units is None:
            del after['units']
        else:
            after['units'] = units
        self.definition.write_text(json.dumps(doc))
        self.commit()
        for i, data in enumerate(self.files):
            # Case 2 has one reading, case 1 has four. Seed 2 improves by 3 and
            # seed 9 worsens by 1 after equal case weighting in the lower direction.
            before = [r for r in data['values'] if r['case'] == '1' or r['group'] == dict(read='a', move='stay')]
            delta = [2, 0, 0, -6][i]
            data['values'] = before + [dict(r, metric='after', value=r['value']+(delta if r['case'] == '2' else 0))
                                       for r in reversed(before)]
        self.save()

    def change(self, mode='describe', **options):
        return self.paired_metrics(('error', 'after'), paired_change=mode, **options)

    def one_arm(self, direction='lower'):
        self.change_fixture(direction)
        doc = json.loads(self.definition.read_bytes())
        doc['subjects'] = [doc['subjects'][i] for i in (0, 3)]
        self.definition.write_text(json.dumps(doc))
        for row in self.rows[1:3]:
            shutil.rmtree(self.outputs/row["run_id"])
        self.rows = [self.rows[i] for i in (0, 3)]
        self.files = [self.files[i] for i in (0, 3)]
        self.commit()
        self.save()

    def single(self, **kwargs):
        return v1.compare_saved_seed_metrics(self.project, self.outputs, 'score', ['error', 'after'],
                                             arms=['arm', 'y'], paired_change='within-arm', **kwargs)

    def test_one_arm_counts_cases_after_pairing_groups_and_names_disagreements(self):
        self.one_arm()
        doc = json.loads(self.definition.read_bytes())
        doc['cases']['count'] = 3
        self.definition.write_text(json.dumps(doc))
        self.commit()
        for data in self.files:
            rows = data['values']
            rows.extend(dict(r, case='3') for r in list(rows) if r['case'] == '2')
            for r in rows:
                # Four readings of case 1 count only once, despite its large loss.
                r['value'] = (9 if r['case'] == '1' else -2) if r['metric'] == 'after' else 0
        self.save()
        with patch.object(integrity, 'verified_files', wraps=integrity.verified_files) as capture:
            report = self.single(case_ids=['2'], limit=1)
        self.assertEqual(capture.call_count, 2)
        change = report['paired_change']
        counts = change['case_counts']
        self.assertEqual(counts['by_seed'], [dict(improved=2, worsened=1, tied=0)]*2)
        self.assertEqual(counts['opposite_indices'], [0, 1])
        self.assertEqual((counts['mean_gain'], counts['mean_loss']), (2., 9.))
        self.assertLess(change['mean'], 0)
        args = ('compare-saved-seeds', self.project, self.outputs, 'score', '--metrics', 'error', 'after',
                '--arms', 'arm', 'y', '--paired-change', 'within-arm', '--case', '2', '--limit', '1')
        self.assertEqual(json.loads(run(*args, '--json', database=False).stdout), report)
        text = run(*args, database=False).stdout
        self.assertIn('4 improved (mean gain 2)', text)
        self.assertIn('2 worsened (mean loss 9)', text)
        self.assertIn('opposite directions on seeds 2, 9', text)
        subset = self.single(case_subset=dict(prefix='1', count=1))['paired_change']['case_counts']
        self.assertIsNone(subset['mean_gain'])
        self.assertEqual(subset['by_seed'], [dict(improved=0, worsened=1, tied=0)]*2)
        self.assertFalse(subset['opposite_indices'])

    def test_equal_frequency_or_equal_mean_is_not_a_reversal(self):
        gaps = [[1., -5., 0.], [2., -1., -1.]]
        counts = saved_conditions._case_counts(gaps, 1, [-4/3, 0.])
        self.assertFalse(counts['opposite_indices'])
        self.assertEqual(counts['mean_gain'], 1.5)
        self.assertAlmostEqual(counts['mean_loss'], 7/3)
        large = saved_conditions._case_counts([[1e308, -1e308]]*2, -1, [0., 0.])
        self.assertEqual((large['mean_gain'], large['mean_loss']), (1e308, 1e308))

    def test_higher_metric_counts_ties_and_reverses_the_direction(self):
        self.one_arm('higher')
        counts = self.single()['paired_change']['case_counts']
        self.assertEqual(counts['by_seed'], [dict(improved=0, worsened=1, tied=1),
                                             dict(improved=1, worsened=0, tied=1)])
        self.assertEqual((counts['mean_gain'], counts['mean_loss']), (2., 6.))
        self.assertFalse(counts['opposite_indices'])
        subset = self.single(case_subset=dict(prefix='1', count=1))['paired_change']['case_counts']
        self.assertEqual(subset['by_seed'], [dict(improved=0, worsened=0, tied=1)]*2)
        self.assertIsNone(subset['mean_gain'])
        self.assertIsNone(subset['mean_loss'])

    def test_within_arm_shows_scores_for_a_hidden_loss_with_no_mean_regression(self):
        self.one_arm()
        for data, gap in zip(self.files, [-4, 2], strict=True):
            for row in data['values']:
                row['value'] = 10 + (gap if row['metric'] == 'after' and row['case'] == '2' else 0)
        self.save()
        report = self.single(follow=True)
        ranking = report['paired_change']['ranking']
        self.assertEqual(ranking['case_details'], [])
        self.assertEqual(ranking['hidden_case_detail'], dict(case='2', mean=-1., regression_rank=None,
                         baseline=[10, 10], candidate=[12, 6], by_seed=[2, -4]))
        args = ('compare-saved-seeds', self.project, self.outputs, 'score', '--metrics', 'error', 'after',
                '--arms', 'arm', 'y', '--paired-change', 'within-arm', '--follow')
        text = run(*args, database=False)
        self.assertEqual(text.returncode, 0, text.stderr)
        self.assertIn("Case '2' · seed 2 · +2", text.stdout)
        self.assertIn('seed 9 · 10 to 6', text.stdout)

    def test_one_arm_weights_cases_equally_and_follows_declines(self):
        self.one_arm('higher')
        with patch.object(integrity, 'verified_files', wraps=integrity.verified_files) as capture:
            report = self.single(follow=True)
        self.assertEqual(capture.call_count, 2)
        self.assertEqual([r['seed'] for r in report['runs']], [2, 9])
        self.assertEqual(report['metrics'][0]['comparisons'], [])
        change = report['paired_change']
        self.assertEqual(change['by_seed'], [-3., 1.])
        self.assertEqual(change['mean'], -1.)
        self.assertEqual(change['seed']['omit_one_range'], [-3., 1.])
        self.assertNotIn('sign_test', change)
        self.assertEqual(change['ranking']['case_details'][0]['by_seed'], [-6., 2.])
        self.assertEqual(change['ranking']['regressions'][0]['case'], '2')
        args = ('compare-saved-seeds', self.project, self.outputs, 'score', '--metrics', 'error', 'after',
                '--arms', 'arm', 'y', '--paired-change', 'within-arm', '--follow')
        result = run(*args, '--json', database=False)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout), report)
        text = run(*args, database=False).stdout
        self.assertIn('y · error to after · mean improvement -1', text)
        self.assertIn('1 improved · 1 worsened · 0 tied', text)
        self.assertIn("Case '2'", text)

    def test_one_arm_lower_is_better_and_checks_the_full_panel(self):
        self.one_arm()
        report = self.single(metric_pairs=[['error', 'after']], case_ids=['2'])
        change, = report['paired_changes']
        self.assertEqual(change['by_seed'], [3., -1.])
        self.assertEqual(change['ranking']['case_details'][0]['by_seed'], [-6., 2.])
        self.assertEqual(self.single(case_subset=dict(prefix='1', count=1))['paired_change']['mean'], 0.)
        with self.assertRaisesRegex(v1.Error, 'readings'):
            self.single(reading_limit=7)
        with self.assertRaises(v1.Error):
            self.single(case_ids=['absent'])
        for row in self.files:
            row['values'] = [v for v in row['values'] if not (
                v['metric'] == 'after' and v['case'] == '1' and v['group'] == dict(read='a', move='turn'))]
        self.save()
        with self.assertRaisesRegex(v1.Error, 'group labels'):
            self.single(case_subset=dict(prefix='2', count=1))

    def test_within_arm_follows_the_first_pair_and_keeps_raw_differences(self):
        self.one_arm('higher')
        doc = json.loads(self.definition.read_bytes())
        doc['metrics'].append(dict(doc['metrics'][1], id='reverse'))
        self.definition.write_text(json.dumps(doc))
        self.commit()
        for data in self.files:
            extra = [dict(v, metric='reverse', value=v['value']+(-8 if v['case'] == '1' else 4))
                     for v in data['values'] if v['metric'] == 'error']
            data['values'].extend(extra)
        self.save()
        report = v1.compare_saved_seed_metrics(
            self.project, self.outputs, 'score', ['error', 'after', 'reverse'], arms=['arm', 'y'],
            paired_change='within-arm', metric_pairs=[['error', 'after'], ['error', 'reverse']], follow=True)
        first, second = report['paired_changes']
        self.assertEqual(first['ranking']['regressions'][0]['case'], '2')
        self.assertEqual(second['ranking']['regressions'][0]['case'], '1')
        case, = second['ranking']['case_details']
        self.assertEqual((case['case'], case['regression_rank'], case['by_seed']), ('2', None, [4., 4.]))
        self.assertEqual(second['by_seed'], [-2., -2.])

    def test_single_arm_must_be_explicit_and_complete(self):
        self.change_fixture()
        with self.assertRaises(v1.Error):
            self.change('within-arm')
        with self.assertRaises(v1.Error):
            self.single()
        for mode in (None, 'independent-seeds', 'describe', 'by-arm'):
            with self.subTest(mode=mode), self.assertRaises(v1.Error):
                v1.compare_saved_seed_metrics(self.project, self.outputs, 'score', ['error', 'after'],
                                              arms=['arm', 'y'], paired_change=mode)

    def test_by_arm_change_is_opt_in_and_uses_one_read_per_run(self):
        self.change_fixture('higher')
        with patch.object(integrity, 'verified_files', wraps=integrity.verified_files) as capture:
            report = self.change('by-arm')
        self.assertEqual(capture.call_count, 4)
        change = report['paired_change']
        self.assertEqual(change['by_arm']['x']['by_seed'], [0., 0.])
        self.assertEqual(change['by_arm']['y'], dict(
            by_seed=[-3., 1.], mean=-1.,
            seed=dict(positive=1, negative=1, tied=0, omit_one_range=[-3., 1.])))
        self.assertEqual(self.change('by-arm', metric_pairs=[['error', 'after']])['paired_changes'], [change])
        args = ('compare-saved-seeds', self.project, self.outputs, 'score', '--metrics', 'error', 'after',
                '--arms', 'arm', 'x', 'y', '--paired-change', 'by-arm')
        result = run(*args, '--json', database=False)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout), report)
        text = run(*args, database=False).stdout
        self.assertIn('y · mean improvement -1', text)
        self.assertIn('1 improved · 1 worsened · 0 tied', text)
        self.assertNotIn('sign test', text)
        del change['by_arm']
        self.assertEqual(report, self.change())
        spec = v1.capabilities()['offline_evidence']['compare_saved_seed_metrics']
        self.assertIn('by-arm', spec['arguments']['properties']['paired_change']['enum'])

    def test_by_arm_pairs_before_rounding_even_when_both_arms_worsen(self):
        self.change_fixture()
        for data in self.files:
            delta = 3 if data['subject'] in ('arm-1', 'arm-2') else 1
            for row in data['values']:
                row['value'] = 1e18 if row['case'] == '1' else delta*int(row['metric'] == 'after')
        self.save()
        report = self.change('by-arm')
        self.assertEqual(report['metrics'][0]['levels'], report['metrics'][1]['levels'])
        change = report['paired_change']
        self.assertEqual(change['by_seed'], [1., 1.])
        self.assertEqual(change['by_arm']['x']['by_seed'], [-1.5, -1.5])
        self.assertEqual(change['by_arm']['y']['by_seed'], [-.5, -.5])

    def speed_panels(self, better='lower'):
        self.one_arm(better)
        doc = json.loads(self.definition.read_bytes())
        doc['cases']['count'] = 4
        self.definition.write_text(json.dumps(doc))
        self.commit()
        for data in self.files:
            original = data['values']
            data['values'] = [dict(row, case='base-'+row['case']) for row in original]
            data['values'] += [dict(row, case='fast-'+row['case'], value=row['value']+
                                    (4 if row['case'] == '1' and row['metric'] == 'after' else 0))
                               for row in reversed(original)]
        self.save()
        return dict(prefix='base-', paired_prefix='fast-', count=2)

    def test_paired_prefixes_match_by_suffix_before_averaging_cases(self):
        selection = self.speed_panels()
        with patch.object(integrity, 'verified_files', wraps=integrity.verified_files) as capture:
            report = self.single(case_subset=selection, follow=True)
        self.assertEqual(capture.call_count, 2)
        self.assertEqual(report['cases'], 2)
        self.assertEqual(report['case_subset'], dict(selection, declared_cases=4))
        change = report['paired_change']
        self.assertEqual(change['by_seed'], [3., -1.])
        paired = change.pop('paired_subset')
        self.assertEqual(paired['by_seed'], [1., -3.])
        self.assertEqual(paired['difference']['by_seed'], [-2., -2.])
        self.assertEqual(paired['opposite_indices'], [])
        report['case_subset'].pop('paired_prefix')
        self.assertEqual(report, self.single(case_subset=dict(prefix='base-', count=2), follow=True))
        with self.assertRaisesRegex(v1.Error, 'readings'):
            self.single(case_subset=selection, reading_limit=39)
        details = paired['difference']['ranking'].pop('case_details')
        self.assertEqual([row['case'] for row in details], ['base-1'])
        self.assertEqual(self.single(case_subset=selection, reading_limit=40)['paired_change']['paired_subset'], paired)

    def test_paired_prefixes_trace_lost_benefits_across_pairs(self):
        selection = self.speed_panels()
        doc = json.loads(self.definition.read_bytes())
        doc['metrics'].append(dict(doc['metrics'][1], id='alternate'))
        self.definition.write_text(json.dumps(doc))
        self.commit()
        for data in self.files:
            data['values'].extend([dict(r, metric='alternate', value=r['value']+
                                        {'fast-1': -1, 'fast-2': 5}.get(r['case'], 0))
                                   for r in data['values'] if r['metric'] == 'error'])
        self.save()
        report = v1.compare_saved_seed_metrics(
            self.project, self.outputs, 'score', ['error', 'after', 'alternate'], arms=['arm', 'y'],
            paired_change='within-arm', metric_pairs=[['error', 'after'], ['error', 'alternate']],
            case_subset=selection, follow=True, limit=1)
        first, other = [r['paired_subset']['difference']['ranking'] for r in report['paired_changes']]
        self.assertEqual(first['regressions'], [dict(case='base-1', paired_case='fast-1', mean=-4.,
                                                      worse=2, tied=0, better=0)])
        self.assertEqual(first['unanimous_regressions'], 1)
        self.assertEqual(other['regressions'][0]['case'], 'base-2')
        self.assertEqual(other['case_details'], [dict(case='base-1', paired_case='fast-1', regression_rank=None,
                                                       mean=1., by_seed=[1., 1.], baseline=[0., 0.], candidate=[1., 1.])])
        named = self.single(case_subset=selection, case_ids=['base-2', 'base-1'])
        kept, lost = named['paired_change']['paired_subset']['difference']['ranking']['case_details']
        self.assertEqual((kept['case'], kept['regression_rank'], kept['baseline'], kept['candidate']),
                         ('base-2', None, [6., -2.], [6., -2.]))
        self.assertEqual((lost['case'], lost['regression_rank'], lost['by_seed']), ('base-1', 1, [-4., -4.]))

    def test_paired_prefixes_preserve_hidden_declines_under_a_higher_direction(self):
        selection = self.speed_panels('higher')
        for data, loss in zip(self.files, (1, -1), strict=True):
            for row in data['values']:
                row['value'] = 1e18 if row['metric'] == 'after' else loss*float(row['case'] == 'fast-1')
        self.save()
        change = self.single(case_subset=selection, case_ids=['base-1'])['paired_change']['paired_subset']
        ranking = change['difference']['ranking']
        self.assertEqual(ranking['regressed_cases'], 0)
        case, = ranking['case_details']
        self.assertEqual(case['baseline'], case['candidate'])
        self.assertEqual(case['by_seed'], [1., -1.])
        self.assertEqual(ranking['seed_disagreement']['largest_hidden_loss'],
                         dict(case='base-1', paired_case='fast-1', mean=0., by_seed=[1., -1.]))
        followed = self.single(case_subset=selection, follow=True)['paired_change']
        self.assertNotIn('hidden_case_detail', followed['ranking'])
        self.assertEqual(followed['paired_subset']['difference']['ranking']['hidden_case_detail'], case)

    def test_paired_prefix_direction_cli_and_winner_changes(self):
        selection = self.speed_panels('higher')
        for data in self.files:
            for row in data['values']:
                if row['case'] == 'fast-1' and row['metric'] == 'after':
                    row['value'] += 4
        self.save()
        result = self.single(case_subset=selection, metric_pairs=[['error', 'after']])
        paired = result['paired_changes'][0]['paired_subset']
        self.assertEqual(paired['opposite_indices'], [0])
        self.assertEqual(paired['difference']['by_seed'], [4., 4.])
        args = ('compare-saved-seeds', self.project, self.outputs, 'score', '--metrics', 'error', 'after',
                '--arms', 'arm', 'y', '--paired-change', 'within-arm', '--pair', 'error', 'after')
        prefix = ('--case-prefix', 'base-', '2', '--paired-prefix', 'fast-')
        self.assertEqual(json.loads(run(*args, *prefix, '--json', database=False).stdout), result)
        text = run(*args, *prefix, database=False).stdout
        self.assertIn("Matched 'fast-'", text)
        self.assertIn('difference in improvement +4', text)
        self.assertIn('0 cases with less improvement', text)
        self.assertIn('Winner changed on seeds 2', text)
        for bad in (prefix[-2:], (*prefix, *prefix[-2:])):
            cmd = run(*args, *bad, '--json', database=False)
            self.assertEqual((cmd.returncode, cmd.stdout), (1, ''))

    def test_paired_prefix_difference_precedes_rounding_and_respects_ties(self):
        selection = self.speed_panels('higher')
        for data in self.files:
            for row in data['values']:
                row['value'] = 1e18 if row['metric'] == 'after' else float(row['case'].startswith('base-'))
        self.save()
        change = self.single(case_subset=selection)['paired_change']
        paired = change['paired_subset']
        self.assertEqual(change['mean'], paired['mean'])
        self.assertEqual(paired['difference']['mean'], 1.)
        for data in self.files:
            for row in data['values']:
                if row['case'].startswith('fast-'):
                    row['value'] = 0.
        self.save()
        self.assertFalse(self.single(case_subset=selection)['paired_change']['paired_subset']['opposite_indices'])

    def test_paired_prefix_refuses_ambiguous_or_unmatched_keys_and_other_modes(self):
        sel = self.speed_panels()
        for prefix in [False, None, '', 'base', 'base-', 'base-1', 'none-', 'fast-1', 'fast-\n']:
            with self.subTest(prefix=prefix), self.assertRaises(v1.Error):
                self.single(case_subset=dict(sel, paired_prefix=prefix))
        with self.assertRaisesRegex(v1.Error, 'within-arm'):
            self.change(case_subset=sel)
        for data in self.files:
            for row in data['values']:
                if row['case'] == 'fast-2':
                    row['case'] = 'fast-3'
        self.save()
        with self.assertRaisesRegex(v1.Error, 'suffix'):
            self.single(case_subset=sel)
        for data in self.files:
            for row in data['values']:
                if row['case'] == 'fast-3':
                    row['case'] = 'fast-2'
                    row['group'] = dict(read='a', move='turn')
        self.save()
        with self.assertRaisesRegex(v1.Error, 'group'):
            self.single(case_subset=sel)

    def test_case_subset_changes_denominators_and_paired_results_but_keeps_the_roster(self):
        self.change_fixture()
        before = self.change()
        second = dict(prefix='2', count=1)
        report = self.change(case_subset=second)
        self.assertNotIn('case_subset', before)
        self.assertEqual(report['runs'], before['runs'])
        self.assertEqual(report['cases'], 1)
        self.assertEqual(report['case_subset'], dict(second, declared_cases=2))
        self.assertEqual(report['paired_change']['by_seed'], [6., -2.])
        self.assertEqual(self.change(case_subset=dict(prefix='1', count=1))['paired_change']['by_seed'], [0., 0.])
        for metric in report['metrics']:
            self.assertEqual(metric['readings_per_run'], 1)
            self.assertTrue(all(r['case'] == '2' for r in metric['comparisons'][0]['regressions']))
        single = v1.compare_saved_seeds(self.project, self.outputs, 'score', 'error', arms=['arm', 'x', 'y'],
                                        case_subset=second)
        self.assertEqual(single['levels'], report['metrics'][0]['levels'])
        args = ('compare-saved-seeds', self.project, self.outputs, 'score', '--arms', 'arm', 'x', 'y',
                '--metrics', 'error', 'after', '--paired-change', 'describe', '--case-prefix', '2', '1')
        result = run(*args, '--json', database=False)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout), report)
        self.assertIn('1 of 2 cases', run(*args, database=False).stdout)
        for extra in [('2', '2'), ('2', 'bad'), ('2', '1', '--case-prefix', '1', '1')]:
            failed = run(*args[:-2], *extra, '--json', database=False)
            self.assertNotEqual(failed.returncode, 0)
            self.assertFalse(failed.stdout)

    def test_case_subset_cannot_hide_incomplete_readings_or_bypass_the_budget(self):
        self.change_fixture()
        for invalid in (False, {}, dict(prefix='', count=1), dict(prefix='2', count=True),
                        dict(prefix='1', count=1, typo=True), dict(prefix='no', count=1),
                        dict(prefix='2', count=0), dict(prefix='2', count=2), dict(prefix='1\n', count=1)):
            with self.subTest(invalid=invalid), self.assertRaises(v1.Error):
                self.change(case_subset=invalid)
        choose = dict(prefix='2', count=1)
        with patch.object(study_limits, 'MAX_ROWS', 39), self.assertRaises(v1.Error):
            self.change(case_subset=choose)
        for data in self.files:
            data['values'] = [r for r in data['values'] if not (r['metric'] == 'after' and r['case'] == '1'
                              and r['group'] == dict(read='a', move='stay'))]
        self.save()
        with self.assertRaisesRegex(v1.Error, 'group'):
            self.change(case_subset=choose)

    def test_paired_change_matches_cases_before_averaging_and_exposes_assumptions(self):
        self.change_fixture()
        with patch.object(integrity, 'verified_files', wraps=integrity.verified_files) as capture:
            report = self.change()
        self.assertEqual(capture.call_count, 4)
        change = report.pop('paired_change')
        self.assertEqual(report, self.change(None))
        self.assertEqual(change['by_seed'], [3., -1.])
        self.assertEqual(change['mean'], 1.)
        self.assertEqual(change['seed']['omit_one_range'], [-1., 3.])
        self.assertNotIn('sign_test', change)
        with self.assertRaises(v1.Error):
            self.change('independent-seeds')
        inventory = self.complete_copy()
        with self.assertRaisesRegex(v1.Error, 'across seeds'):
            self.change('independent-seeds')
        for r in inventory['products']:
            if r['reference'].startswith('recipes/'):
                tree = self.outputs/r['run_id']
                (tree/'payload').write_text(r['reference'])
                r['content_sha256'] = integrity.tree_digest(tree)
        self.manifest.write_text(json.dumps(inventory))
        tested = self.change('independent-seeds')
        self.assertEqual(tested['paired_change']['sign_test']['p_two_sided'], 1.)
        self.assertIn('verified_inputs', tested)
        spec = v1.capabilities()['offline_evidence']['compare_saved_seed_metrics']
        self.assertIn('paired_change', spec['optional_result_keys'])
        self.assertIn('independent-seeds', spec['arguments']['properties']['paired_change']['enum'])
        args = ('compare-saved-seeds', self.project, self.outputs, 'score', '--metrics', 'error', 'after',
                '--arms', 'arm', 'x', 'y', '--paired-change', 'independent-seeds')
        result = run(*args, '--json', database=False)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout), tested)
        text = run(*args, database=False).stdout
        self.assertIn('y improved more', text)
        self.assertIn('independent seed pairs', text)
        self.assertIn('two-sided p', text)
        (tree/'payload').write_text('damaged')
        with self.assertRaises(v1.Error):
            self.change('independent-seeds')

    def metric_pair_fixture(self):
        self.change_fixture()
        doc = json.loads(self.definition.read_bytes())
        doc['metrics'].extend([dict(doc['metrics'][0], id='repeat'),
                               dict(id='speed', title='Speed', units='m/s', better='higher')])
        self.definition.write_text(json.dumps(doc))
        self.commit()
        for data in self.files:
            rows = [r for r in data['values'] if r['metric'] == 'error']
            data['values'].extend(dict(r, metric='repeat') for r in rows)
            data['values'].extend(dict(r, metric='speed') for r in rows)
        self.save()
        return ['repeat', 'speed', 'error', 'after'], [('after', 'repeat'), ('error', 'after'), ('error', 'repeat')]

    def test_complete_sixteen_metric_panel_shares_checks_and_preserves_the_family(self):
        self.change_fixture()
        names = ['error', 'after'] + [f'repeat_{i}' for i in range(14)]
        pairs = [[names[0], key] for key in names[1:]] + [names[1:3]]
        doc = json.loads(self.definition.read_bytes())
        for name in names[2:]:
            doc['metrics'].append(dict(doc['metrics'][0], id=name))
            for data in self.files:
                rows = [dict(r, metric=name) for r in data['values'] if r['metric'] == 'error']
                data['values'].extend(rows)
        self.definition.write_text(json.dumps(doc))
        self.commit()
        self.save()
        with patch.object(integrity, 'verified_files', wraps=integrity.verified_files) as capture:
            joint = self.paired_metrics(names, paired_change='describe', metric_pairs=pairs)
        self.assertEqual(capture.call_count, 4)
        self.assertEqual([item['metric'] for item in joint['metrics']], names)
        self.assertEqual([[item['before'], item['after']] for item in joint['paired_changes']], pairs)
        args = ['compare-saved-seeds', self.project, self.outputs, 'score', '--arms', 'arm', 'x', 'y',
                '--metrics', *names, '--paired-change', 'describe']
        for pair in pairs:
            args.extend(['--pair', *pair])
        cli = run(*args, '--json', database=False)
        self.assertEqual(cli.returncode, 0, cli.stderr)
        self.assertEqual(json.loads(cli.stdout), joint)
        with self.assertRaisesRegex(v1.Error, '16 distinct metrics'):
            self.paired_metrics(names+['overflow'])
        with self.assertRaisesRegex(v1.Error, '16 metric pairs'):
            self.paired_metrics(names, paired_change='describe', metric_pairs=pairs+[names[2:4]])
        with self.assertRaises(v1.Error):
            self.paired_metrics(names, reading_limit=319)
        tests = [dict(p_two_sided=x) for x in [.001, .002, .004]+[None]*13]
        saved_conditions._adjust_holm(tests)
        self.assertEqual([row['p_holm'] for row in tests], [.016, .03, .056]+[None]*13)

    def test_metric_pairs_share_verification_and_preserve_standalone_results(self):
        metrics, pairs = self.metric_pair_fixture()
        options = dict(metric_pairs=pairs, paired_change='independent-seeds')
        inventory = self.complete_copy()
        with self.assertRaisesRegex(v1.Error, 'across seeds'):
            self.paired_metrics(metrics, **options)
        for product in inventory['products']:
            if product['reference'].startswith('recipes/'):
                tree = self.outputs/product['run_id']
                (tree/'payload').write_text(product['reference'])
                product['content_sha256'] = integrity.tree_digest(tree)
        self.manifest.write_text(json.dumps(inventory))
        with (patch.object(integrity, 'verified_files', wraps=integrity.verified_files) as capture,
              patch.object(saved_products, '_verify_run', wraps=saved_products._verify_run) as verify):
            result = self.paired_metrics(metrics, **options)
        self.assertEqual((capture.call_count, verify.call_count), (4, 5))
        args = ('compare-saved-seeds', self.project, self.outputs, 'score', '--metrics', *metrics,
                '--arms', 'arm', 'x', 'y', '--paired-change', 'independent-seeds',
                *(arg for pair in pairs for arg in ('--pair', *pair)))
        cli = run(*args, '--json', database=False)
        self.assertEqual(cli.returncode, 0, cli.stderr)
        self.assertEqual(json.loads(cli.stdout), result)
        text = run(*args, database=False).stdout
        self.assertEqual(text.count('Paired change ·'), 3)
        self.assertIn('Holm', text)
        changes = result.pop('paired_changes')
        self.assertEqual(result, self.paired_metrics(metrics, verify_inputs=True))
        self.assertEqual([c['by_seed'] for c in changes], [[-3., 1.], [3., -1.], [0., 0.]])
        for pair, change, expected in zip(pairs, changes, [1., 1., None], strict=True):
            self.assertEqual(change['sign_test'].pop('p_holm'), expected)
            self.assertEqual(change, self.paired_metrics(pair, paired_change='independent-seeds')['paired_change'])
        (tree/'payload').write_text('damaged')
        with self.assertRaises(v1.Error):
            self.paired_metrics(metrics, **options)

    def test_metric_pairs_reject_invalid_requests_and_fail_together(self):
        metrics, pairs = self.metric_pair_fixture()
        for invalid in ([], True, 'ab', [1], [['error']], [['error', 'error']], [['error', []]],
                        [['error', 'other']], pairs*3, [pairs[0], pairs[0][::-1]], pairs[:1]*2):
            with self.subTest(invalid=invalid), self.assertRaises(v1.Error):
                self.paired_metrics(metrics, metric_pairs=invalid, paired_change='describe')
        with self.assertRaises(v1.Error):
            self.paired_metrics(metrics, metric_pairs=pairs)
        report = self.paired_metrics(metrics, paired_change='describe', metric_pairs=pairs)
        self.assertTrue(all('sign_test' not in c for c in report['paired_changes']))
        self.assertNotIn('verified_inputs', report)
        failure = run('compare-saved-seeds', self.project, self.outputs, 'score', '--metrics', *metrics,
                      '--arms', 'arm', 'x', 'y', '--paired-change', 'describe', '--pair', *pairs[0],
                      '--pair', 'error', 'speed', '--json', database=False)
        self.assertNotEqual(failure.returncode, 0)
        self.assertIn('direction', failure.stderr)
        self.assertEqual(failure.stdout, '')
        for data in self.files:
            for row in data['values']:
                if row['metric'] == 'error':
                    row['group'] = dict(row['group'], read=row['group']['read'] + '-extra')
        self.save()
        with self.assertRaisesRegex(v1.Error, 'group'):
            self.paired_metrics(metrics, paired_change='describe', metric_pairs=pairs)

    def test_holm_adjustment_counts_ties_and_preserves_input_order(self):
        tests = [dict(p_two_sided=p) for p in (.04, None, .01, .012, .04, .8)]
        saved_conditions._adjust_holm(tests)
        self.assertEqual([test['p_holm'] for test in tests], [.16, None, .06, .06, .16, 1.])

    def test_paired_change_reverses_direction_and_rejects_misalignment(self):
        self.change_fixture('higher')
        self.assertEqual(self.change()['paired_change']['by_seed'], [-3., 1.])
        for bad in (False, True, 'automatic', []):
            with self.assertRaises(v1.Error):
                self.change(bad)
        with self.assertRaisesRegex(v1.Error, 'two metrics'):
            self.paired_metrics(['error'], paired_change='describe')
        with self.assertRaisesRegex(v1.Error, 'two arms'):
            v1.compare_saved_seed_metrics(self.project, self.outputs, 'score', ['error', 'after'],
                                          arms=('arm', 'x', 'y', 'z'), paired_change='describe')
        for data in self.files:
            for row in data['values']:
                if row['metric'] == 'after':
                    row['group'] = dict(row['group'], move=row['group']['move'] + '-new')
        self.save()
        self.change(None)
        with self.assertRaisesRegex(v1.Error, 'group'):
            self.change()

    def test_paired_change_cli_refuses_ambiguous_requests(self):
        args = ('compare-saved-seeds', self.project, self.outputs, 'score', '--arms', 'arm', 'x', 'y',
                '--paired-change', 'describe')
        for option in (('error',), ('--metrics', 'error', 'after', '--paired-change', 'independent-seeds')):
            failure = run(*args, *option, '--json', database=False)
            self.assertNotEqual(failure.returncode, 0)
            self.assertEqual(failure.stdout, '')
            self.assertIn('--paired-change', failure.stderr)

    def test_paired_change_refuses_mixed_units_or_directions(self):
        self.change_fixture(units='s')
        with self.assertRaisesRegex(v1.Error, 'units'):
            self.change()
        doc = json.loads(self.definition.read_bytes())
        del doc['metrics'][1]['units']
        doc['metrics'][1]['better'] = 'higher'
        self.definition.write_text(json.dumps(doc))
        self.commit()
        self.save()
        with self.assertRaisesRegex(v1.Error, 'direction'):
            self.change()

    def test_paired_change_preserves_small_changes_and_excludes_ties(self):
        self.change_fixture()
        for data in self.files:
            for row in data['values']:
                row['value'] = 1e18 if data['subject'] in ('arm-0', 'arm-3') else int(row['metric'] == 'after')
        self.save()
        self.assertEqual(self.change()['paired_change']['by_seed'], [1., 1.])
        test = saved_conditions._sign_test
        self.assertIsNone(test([0.]*32)['p_two_sided'])
        self.assertEqual(test([1.]*7+[-1.]+[0.]*24)['p_two_sided'], 18/256)
        self.assertEqual(test([1.]*32)['p_two_sided'], 2/2**32)

    def test_follow_cases_uses_only_the_requested_subset(self):
        self.with_second_metric()
        subset = dict(prefix='2', count=1)
        report = self.paired_metrics(limit=1, follow=True, case_subset=subset)
        self.assertEqual(report['cases'], 1)
        for metric in report['metrics']:
            detail, = metric['comparisons'][0]['case_details']
            self.assertEqual(detail['case'], '2')
        with self.assertRaisesRegex(v1.Error, 'No reading'):
            self.paired_metrics(limit=1, case_ids=['1'], case_subset=subset)

    def test_follow_cases_uses_primary_ids_and_preserves_group_means_and_ranks(self):
        self.with_second_metric()
        self.complete_copy()
        with (patch.object(integrity, 'verified_files', wraps=integrity.verified_files) as capture,
              patch.object(saved_products, '_verify_run', wraps=saved_products._verify_run) as verify,
              patch.object(saved_cases, 'benchmark_definition', wraps=saved_cases.benchmark_definition) as history):
            report = self.paired_metrics(limit=1, follow=True, verify_inputs=True)
        self.assertEqual((capture.call_count, verify.call_count, history.call_count), (4, 5, 1))
        self.assertEqual([r['seed'] for r in report['runs']], [2, 9])
        a, b = [metric['comparisons'][0] for metric in report['metrics']]
        self.assertEqual(a['case_details'], [dict(case='2', baseline=[200., 200.], candidate=[200.5, 202.25],
                                                   by_seed=[.5, 2.25], mean=1.375, regression_rank=1)])
        self.assertEqual(b['regressions'][0]['case'], '1')
        self.assertEqual(b['case_details'], [dict(case='2', baseline=[10., 10.], candidate=[8., 12.],
                                                   by_seed=[-2., 2.], mean=0., regression_rank=None)])
        self.assertNotIn('hidden_case_detail', b)
        swapped = self.paired_metrics(['seconds', 'error'], limit=1, follow=True)
        first, second = [metric['comparisons'][0] for metric in swapped['metrics']]
        self.assertEqual(first['hidden_case_detail'], b['case_details'][0])
        self.assertEqual(second['hidden_case_detail'], a['case_details'][0])
        self.assertEqual([r['case'] for r in second['case_details']], ['1'])
        args = ('compare-saved-seeds', self.project, self.outputs, 'score', '--metrics', 'error', 'seconds',
                '--arms', 'arm', 'x', 'y', '--limit', '1', '--follow', '--verify-inputs')
        answer = run(*args, '--json', database=False)
        self.assertEqual(answer.returncode, 0, answer.stderr)
        self.assertEqual(json.loads(answer.stdout), report)
        text = run(*args, database=False).stdout
        self.assertIn('seed 2', text)
        self.assertIn('seed 9', text)
        self.assertIn('arm=x 10', text)
        self.assertIn('arm=y 8', text)
        self.assertIn('no mean loss', text)
        for row in (a, b):
            del row['case_details']
        self.assertEqual(report, self.paired_metrics(limit=1, verify_inputs=True))

    def test_named_cases_can_be_below_limit_improved_or_tied(self):
        args = ('compare-saved-seeds', self.project, self.outputs, 'score', 'error',
                '--arms', 'arm', 'x', 'y', '--limit', '1', '--case', '1', '--case', '2', '--json')
        report = self.seeds(limit=1, case_ids=['1', '2'])
        self.assertEqual(json.loads(run(*args, database=False).stdout), report)
        first, second = report['comparisons'][0]['case_details']
        self.assertEqual((first['case'], second['case']), ('1', '2'))
        self.assertEqual((first['regression_rank'], second['regression_rank']), (2, 1))
        self.assertEqual(first['by_seed'], [.25, 2.])
        reverse = dict(arms=['arm', 'y', 'x'])
        self.assertEqual(self.seeds(**reverse, follow=True)['comparisons'][0]['case_details'], [])
        gain, = self.seeds(**reverse, case_ids=['1'])['comparisons'][0]['case_details']
        self.assertIsNone(gain['regression_rank'])
        self.assertEqual(gain['by_seed'], [-.25, -2.])
        for options in [('--case', 'absent'), ('--case', '2'), ('--follow',)]:
            failure = run(*args, *options, database=False)
            self.assertNotEqual(failure.returncode, 0)
            self.assertEqual(failure.stdout, '')

    def test_case_details_subtract_before_averaging_and_fail_closed(self):
        for data in self.files:
            for row in data['values']:
                if row['case'] == '1' and row['group']['read'] == 'a':
                    row['value'] = 1e25
        self.save()
        detail, = self.seeds(case_ids=['1'])['comparisons'][0]['case_details']
        self.assertEqual(detail['baseline'], detail['candidate'])
        self.assertEqual(detail['by_seed'], [.75, 2.5])
        for bad in ('1', [], [None], [[]], ['1', '1'], ['absent'], [str(i) for i in range(201)]):
            with self.subTest(bad=bad), self.assertRaises(v1.Error):
                self.seeds(case_ids=bad)
        for options in (dict(follow=1), dict(follow=True, case_ids=['1'])):
            with self.assertRaises(v1.Error):
                self.seeds(**options)
        self.complete_copy()
        (self.outputs/('a'*32)/'payload').write_text('changed')
        with self.assertRaises(v1.Error):
            self.seeds(follow=True, verify_inputs=True)

    def test_seed_metrics_join_cases_before_limit_and_check_each_output_once(self):
        self.with_second_metric()
        with patch.object(integrity, 'verified_files', wraps=integrity.verified_files) as capture:
            report = self.paired_metrics(limit=1)
        self.assertEqual(capture.call_count, 4)
        spec = v1.capabilities()['offline_evidence']['compare_saved_seed_metrics']
        self.assertEqual(report['format'], spec['result_format'])
        self.assertEqual(set(report), set(spec['result_keys']))
        self.assertFalse(report['fit_lineage_verified'])
        primary, second = report['metrics']
        self.assertEqual([primary['readings_per_run'], second['readings_per_run']], [8, 2])
        a, b = primary['comparisons'][0], second['comparisons'][0]
        self.assertEqual(a['regressed_cases'], 2)
        self.assertEqual(a['unanimous_regressions'], 2)
        self.assertEqual(a['regressions'][0]['case'], '2')
        self.assertEqual(b['regressions'][0]['case'], '1')
        self.assertEqual(b['unanimous_regressions'], 0)
        self.assertEqual(b['seed_disagreement'], dict(
            worse_on_any_seed=2, mixed_cases=2, losses_without_mean_regression=1,
            largest_hidden_loss=dict(case='2', mean=0, by_seed=[-2, 2])))
        selected = self.paired_metrics(case_ids=['2'])['metrics'][1]['comparisons'][0]
        self.assertEqual(selected['seed_disagreement'], b['seed_disagreement'])
        self.assertEqual(selected['case_details'][0]['by_seed'], [-2, 2])
        self.assertEqual(b['primary_overlap'], dict(worse=1, tied=1, better=0, unanimous_both=0))
        self.assertNotIn('primary_overlap', a)
        self.assertEqual(self.paired_metrics(['error'], limit=1)['metrics'], [primary])
        self.assertEqual(self.paired_metrics(['seconds', 'error'])['metrics'][1]['comparisons'][0]['primary_overlap'],
                         dict(worse=1, tied=0, better=0, unanimous_both=0))
        args = ('compare-saved-seeds', self.project, self.outputs, 'score', '--metrics', 'error', 'seconds',
                '--arms', 'arm', 'x', 'y', '--limit', '1')
        result = run(*args, '--json', database=False)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout), report)
        text = run(*args, database=False).stdout
        self.assertIn('every seed', text)
        self.assertEqual(text.count('Matched seeds ·'), 2)
        self.assertIn('Largest loss · seed 2 · -0.5', text)
        self.assertIn('Largest loss · seed 9 · +2.125', text)
        for invalid in [(*args, '--metrics', 'seconds'), (*args[:4], 'error', *args[4:])]:
            bad = run(*invalid, '--json', database=False)
            self.assertNotEqual(bad.returncode, 0)
            self.assertEqual(bad.stdout, '')
        (self.outputs/self.rows[0]['run_id']/'damage').touch()
        failed = run(*args, '--json', database=False)
        self.assertEqual((failed.returncode, failed.stdout), (1, ''))
        self.assertIn(self.rows[0]['run_id'], failed.stderr)
        self.assertIn(self.rows[0]['subject'], failed.stderr)

    def test_joint_budget_keeps_every_case_and_charges_each_group(self):
        self.with_second_metric()
        expected = self.paired_metrics(follow=True)
        with patch.object(study_limits, 'MAX_ROWS', 20):
            with self.assertRaisesRegex(v1.Error, 'readings'):
                self.paired_metrics(follow=True)
            with self.assertRaisesRegex(v1.Error, '39'):
                self.paired_metrics(reading_limit=39, follow=True)
            with patch.object(saved_cases, 'measurements', wraps=saved_cases.measurements) as reads:
                self.assertEqual(expected, self.paired_metrics(reading_limit=40, follow=True))
                self.assertEqual(reads.call_count, 4)
            subset = dict(prefix='1', count=1)
            with self.assertRaisesRegex(v1.Error, '39'):
                self.paired_metrics(reading_limit=39, case_subset=subset)
            self.assertEqual(self.paired_metrics(reading_limit=40, case_subset=subset)['cases'], 1)
            # Seed 9, candidate y is consumed last. Damage a case outside the requested subset.
            self.files[0]['values'][-1]['case'] = '3'
            self.save()
            with self.assertRaisesRegex(v1.Error, 'case|Case'):
                self.paired_metrics(reading_limit=40, case_subset=subset)

    def test_larger_total_does_not_remove_per_seed_or_byte_ceiling(self):
        self.with_second_metric()
        with patch.object(study_limits, 'MAX_ROWS', 19), self.assertRaisesRegex(v1.Error, '19.*seed'):
            self.paired_metrics(reading_limit=40)
        total = sum(p.stat().st_size for p in self.outputs.glob('*/values.json'))
        with patch.object(study_limits, 'MAX_BYTES', total):
            self.paired_metrics(reading_limit=40)
        with (patch.object(study_limits, 'MAX_BYTES', total-1),
              patch.object(saved_cases, 'measurements', wraps=saved_cases.measurements) as captures,
              self.assertRaises(v1.Error)):
            self.paired_metrics(reading_limit=40)
        self.assertEqual(captures.call_count, 4)
        with patch.object(saved_cases, 'measurements', wraps=saved_cases.measurements) as reads:
            with patch.object(study_limits, 'MAX_ROWS', 7), self.assertRaisesRegex(v1.Error, '8.*seed'):
                self.paired_metrics(reading_limit=40)
            with self.assertRaisesRegex(v1.Error, 'at least 16.*--reading-limit 16.*reading_limit=16'):
                self.paired_metrics(reading_limit=15)
            for bad in (True, 0, -1, 1.5, '40', 1_000_001):
                with self.subTest(bad=bad), self.assertRaisesRegex(v1.Error, 'reading_limit'):
                    self.paired_metrics(reading_limit=bad)
            reads.assert_not_called()

    def test_reading_limit_discovery_cli_and_joint_pairs(self):
        metrics, pairs = self.metric_pair_fixture()
        args = ('compare-saved-seeds', self.project, self.outputs, 'score', '--arms', 'arm', 'x', 'y')
        opts = ('--metrics', *metrics, '--paired-change', 'describe', '--pair', *pairs[0], '--pair', *pairs[1])
        expected = self.paired_metrics(metrics, paired_change='describe', metric_pairs=pairs[:2])
        result = run(*args, *opts, '--reading-limit', '1000000', '--json', database=False)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout), expected)
        for invalid in ((*args, *opts, '--reading-limit', '1'),
                        (*args, *opts, '--reading-limit', '1000000', '--reading-limit', '99'),
                        (*args[:4], 'error', *args[4:], '--reading-limit', '1000000')):
            result = run(*invalid, '--json', database=False)
            self.assertEqual((result.returncode, result.stdout), (1, ''), result.stderr)
            self.assertIn('--reading-limit', result.stderr)
        spec = v1.capabilities()['offline_evidence']['compare_saved_seed_metrics']
        prop = spec['arguments']['properties']['reading_limit']
        self.assertEqual((prop['type'], prop['minimum'], prop['maximum'], prop['default']),
                         ('integer', 1, 1_000_000, 200_000))

    def test_seed_metric_budget_checks_declared_minimum_before_parsing_then_counts_groups(self):
        self.with_second_metric()
        with patch.object(saved_cases, 'measurements', wraps=saved_cases.measurements) as reads:
            with patch.object(study_limits, 'MAX_ROWS', 15), self.assertRaises(v1.Error) as caught:
                self.paired_metrics(limit=1)
            self.assertEqual(caught.exception.code, 'invalid')
            self.assertIn('at least 16', str(caught.exception))
            self.assertIn('4 evaluations', str(caught.exception))
            self.assertIn('2 cases', str(caught.exception))
            self.assertIn('2 metrics', str(caught.exception))
            self.assertIn('15', str(caught.exception))
            reads.assert_not_called()
            with patch.object(study_limits, 'MAX_ROWS', 16), self.assertRaisesRegex(v1.Error, 'readings'):
                self.paired_metrics(limit=1)
            self.assertGreater(reads.call_count, 0)
            reads.reset_mock()
            with patch.object(study_limits, 'MAX_ROWS', 7), self.assertRaises(v1.Error) as single:
                self.paired_metrics(['error'])
            self.assertIn('at least 8 ', str(single.exception))
            self.assertNotIn('fewer metrics', str(single.exception))
            reads.assert_not_called()

    def test_seed_metrics_refuse_invalid_selection_incomplete_group_or_shifted_cases(self):
        self.with_second_metric()
        for metrics in (None, [], 'error', ['error', 'error'], [None], ['unknown'], list('abcdefghi')):
            with self.subTest(metrics=metrics), self.assertRaises(v1.Error):
                self.paired_metrics(metrics)
        with patch.object(study_limits, 'MAX_ROWS', 39), self.assertRaises(v1.Error):
            self.paired_metrics()
        with patch.object(study_limits, 'MAX_ROWS', 40):
            self.paired_metrics()
        for data in self.files:
            data['values'][-1]['case'] = '3'
        self.save()
        self.paired_metrics(['seconds'])
        with self.assertRaisesRegex(v1.Error, 'case|Case'):
            self.paired_metrics()
        for data in self.files:
            data['values'][-1]['case'] = '2'
        self.files[0]['values'][-1]['group']['move'] = 'stay'
        self.save()
        with self.assertRaisesRegex(v1.Error, 'group'):
            self.paired_metrics()

    def test_seed_metrics_distinguish_joint_losses_and_opposing_gains(self):
        self.with_second_metric()
        for index in (0, 3):
            for row in self.files[index]['values'][-2:]:
                row['value'] = 9 if row['case'] == '1' else 11
        self.save()
        report = self.paired_metrics(limit=1)
        self.assertEqual(report['metrics'][1]['comparisons'][0]['primary_overlap'],
                         dict(worse=1, tied=0, better=1, unanimous_both=1))
        before = saved_cases.measurements

        def change(*args, **kwargs):
            captured = before(*args, **kwargs)
            if args[1]['subject'] == 'arm-0':
                self.rows[0]['content_sha256'] = 'e'*64
                self.record()
            return captured

        with patch.object(saved_cases, 'measurements', change), self.assertRaisesRegex(v1.Error, 'identities changed'):
            self.paired_metrics()
