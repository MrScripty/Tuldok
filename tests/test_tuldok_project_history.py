"""Compare an earlier build without moving the current products or measurements."""
import json
from pathlib import Path
from unittest.mock import patch

from test_tuldok_project_assessment import policy
from test_tuldok_project_builds import BuildCase
from test_tuldok_project_cli import run
from tuldok_project import builds, documents, integrity, replay, result_rows, v1


SCORE = 'benchmarks/score'
CONTROL, FINAL = 'steps/gpu-one', 'steps/gpu-two'


class History(BuildCase):
    def test_displaced_assessment_uses_the_verified_files_and_exact_input_chain(self):
        self.edit(SCORE, lambda d: d.update(assessment=policy()))
        self.commit('Declare error checks.')
        with patch.object(result_rows, 'check_values', wraps=result_rows.check_values) as check:
            earlier = self.build_all()['plan_id']
            self.assertEqual(check.call_count, 2)
        with self.opened() as project:
            project.save(publish_results='score')
        self.commit('Publish.')
        with v1.Project(self.folder) as client:
            rule = dict(benchmark='score', subject='zero', metric='error', above=1)
            receipt = client.evidence([SCORE], count_above=[rule])
            original = client.resume(receipt)
            self.assertEqual(original['count_checks'][0]['measured']['count'], 0)
        self.assertEqual(original['assessments'][0]['reproduction'], 'matched')
        score = self.code / 'score.py'
        common = self.code / 'common.py'
        before = score.read_text(), common.read_text()
        self.write_code('score.py', before[0].replace('abs(number - constant)', '1000.'))
        self.write_code('common.py', before[1] + '\n# Change all dependencies.\n')
        self.commit('Replace inputs and measurements.')
        later = self.build_all()['plan_id']
        with v1.Project(self.folder) as client:
            fresh = client.call('assess', benchmark='score')
        self.assertNotEqual(fresh['objectives'], original['assessments'][0]['objectives'])
        self.git('checkout', '--detach', 'HEAD~1')
        rows, products = self.runs(), self.products()
        with v1.Project(self.folder) as client:
            default = client.resume(receipt, observations=True)
            self.assertEqual(default['state'], 'needs-build')
            self.assertEqual(default['files'], [])
            raw = [Path(item['path']).read_bytes() for item in original['files']]
            with patch.object(builds, 'status', wraps=builds.status) as status, \
                    patch.object(documents, 'decode', wraps=documents.decode) as decode:
                result = client.resume(receipt, from_plans=[earlier], observations=True)
                status.assert_called_once()
                for text in raw:
                    self.assertEqual(sum(call.args[0] == text for call in decode.call_args_list), 1)
            self.assertEqual(result['receipt_check']['matched_observation_rows'], 24)
            self.assertNotIn('matched_observation_rows', default['receipt_check'])
            for item, raw_file in zip(result['files'], raw, strict=True):
                self.assertEqual(item.pop('values'), json.loads(raw_file)['values'])
            self.assertEqual(result['from_plans'], [earlier])
            self.assertNotIn('review', result['plan'])
            with self.assertRaisesRegex(v1.Error, 'cannot start'):
                client.submit(result['plan'], key='no-authority')
            self.assertEqual(result['plan']['counts']['build'], 0)
            for field in ('state', 'files', 'coverage', 'assessments', 'count_checks'):
                self.assertEqual(result[field], original[field])
            for plans in ([later], [earlier, later], ['f' * 32], [], [earlier, earlier]):
                with self.subTest(plans=plans), self.assertRaises(v1.Error):
                    client.resume(receipt, from_plans=plans)
            self.assertEqual(client.resume(receipt)['state'], 'needs-build')
        self.assertEqual(self.runs(), rows)
        self.assertEqual(self.products(), products)
        self.git('checkout', '-')
        with v1.Project(self.folder) as client:
            self.assertEqual(client.call('assess', benchmark='score')['objectives'], fresh['objectives'])
            with self.assertRaises(v1.Error):
                client.resume(receipt, from_plans=[earlier])

    def test_refuse_corrupt_producer_or_changed_dependencies_without_fallback(self):
        plan = self.build_all()['plan_id']
        with v1.Project(self.folder) as client:
            receipt = client.evidence([SCORE])
        with self.opened() as project:
            with project._connection.transaction(force_rollback=True):
                project._execute('SET TRANSACTION READ ONLY')
                with self.assertRaisesRegex(v1.Error, 'temporary tables'):
                    replay.resume(project, json.dumps(receipt), from_plans=[plan])
        for column, wrong in [('measurements_sha256', '0' * 64), ('measurement_identity', 'different')]:
            with self.subTest(column=column), self.opened() as project:
                with project._connection.transaction(force_rollback=True):
                    project._execute('UPDATE {schema}.runs SET ' + column + ' = %s WHERE subject = %s',
                                     (wrong, 'zero'))
                    with self.assertRaisesRegex(v1.Error, 'measure'):
                        replay.resume(project, json.dumps(receipt), from_plans=[plan])
                    self.assertIsNone(project._execute("SELECT to_regclass('pg_temp.result_values')").fetchone()[0])
        with v1.Project(self.folder) as client:
            self.assertEqual(client.resume(receipt, from_plans=[plan])['state'], 'matched')
        data = self.products('datasets/numbers')[0]
        target = Path(data['directory'], data['outputs']['data']['path'])
        target.write_bytes(b'x' * target.stat().st_size)
        with v1.Project(self.folder) as client, self.assertRaisesRegex(v1.Error, 'numbers'):
            client.resume(receipt, from_plans=[plan])

    def test_separate_panels_and_explicit_local_selection_only(self):
        self.write_code('hold.py', "import pathlib, sys\npathlib.Path(sys.argv[2], 'times.json').write_text('one')\n")
        self.commit('Deterministic output.')
        first, last = [self.build(target)['plan_id'] for target in (CONTROL, FINAL)]
        path = self.temporary / 'receipt.json'
        with v1.Project(self.folder) as client:
            saved = client.evidence([CONTROL], final=[FINAL])
            path.write_text(json.dumps(saved))
            with patch.object(integrity, 'verified_files', wraps=integrity.verified_files) as read:
                self.assertEqual(client.resume(saved, from_plans=[first])['coverage']['final'], 'omitted')
                read.assert_called_once()
            both = client.resume(saved, include_final=True, from_plans=[first, last])
            self.assertEqual(both['coverage'], dict(validation='matched', final='matched'))
            with self.assertRaises(v1.Error):
                client.resume(saved, include_final=True, from_plans=[first])
            with self.assertRaises(v1.Error):
                client.resume(saved, from_plans=[first, last])
            saved['runs'][CONTROL]['files']['times'] = '0' * 64
            self.assertEqual(client.resume(saved, from_plans=[first])['state'], 'different')
        args = ('resume', self.folder, path, '--from-plan', first)
        result = run(*args, '--include-final', '--from-plan', last, '--json')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout), both)
        self.assertNotEqual(run(*args, '--build', '--yes').returncode, 0)
        final = next(f for f in both['files'] if f['target'] == FINAL)
        Path(final['path']).write_text('two')
        self.assertNotEqual(run(*args, '--include-final', '--from-plan', last).returncode, 0)
        validation = run(*args)
        self.assertEqual(validation.returncode, 0, validation.stderr)
        self.assertIn('Historical comparison', validation.stdout)
        self.assertIn('Final omitted', validation.stdout)
        self.assertIn('Partial replay', validation.stdout)
        self.assertNotIn('--include-final', validation.stdout)
        self.assertEqual(len(self.runs()), 2)
