"""Ordinary code first run, with a real local interpreter and disposable profile."""
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

from test_tuldok_project_cli import DATABASE, run
from tuldok_project import builds, local, store, v1


@unittest.skipUnless(DATABASE, 'Use a disposable project database.')
class FirstTrial(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        home = patch.dict('os.environ', {local.HOME_VARIABLE: str(self.root / 'private')})
        home.start()
        self.addCleanup(home.stop)
        self.folder = self.root / 'project'
        self.addCleanup(self.drop)
        self.file = self.root / 'fit.py'
        self.file.write_text("""import os, pathlib, sys
assert os.environ['DATA'] == 'local-only'
pathlib.Path(sys.argv[1]).write_text('id,true,prediction\\n1095,4,9\\n')
print('one miss')
""")
        self.command = ['python', 'fit.py', '{output}/cases.csv']

    def drop(self):
        manifest = self.folder / 'tuldok.json'
        if manifest.exists():
            store.drop_project(json.loads(manifest.read_bytes())['id'])

    def trial(self, *args, **kw):
        return run('trial', '--cpu', sys.executable, '--use', 'jsonschema', '--output', 'cases=cases.csv',
                   '--env', 'DATA=local-only', *args, self.folder, 'control', '--', *self.command, **kw)

    def rows(self):
        with store.open_project(self.folder) as project:
            return builds.runs(project)

    def test_failed_trial_points_to_the_attempt_after_another_run(self):
        import shlex

        self.folder = self.root / "model's study"
        self.file.write_text("print('omitted prefix' + 'x' * 9000 + 'last message')\n"
                             "raise SystemExit('validation split is empty')\n")
        trial = self.trial('--yes')
        self.assertEqual(trial.returncode, 1, trial)
        failed, = self.rows()
        self.assertEqual(failed['state'], 'failed')
        self.assertNotIn('build --scratch', trial.stderr)
        command = shlex.split(trial.stderr.splitlines()[-1])
        self.assertEqual(command, ['tu', 'run', str(self.folder), failed['id'], '--logs'])

        self.file.write_text("import pathlib, sys\npathlib.Path(sys.argv[1]).write_text('ok')\n")
        later = run('trial', '--yes', '--output', 'cases=cases.csv', self.folder, 'fixed', '--', *self.command)
        self.assertEqual(later.returncode, 0, later)
        before = [(r['id'], r['state']) for r in self.rows()]
        self.assertEqual({state for _, state in before}, {'succeeded', 'failed'})
        inspection = run(*command[1:])
        self.assertEqual(inspection.returncode, 0, inspection.stderr)
        self.assertIn(failed['id'], inspection.stdout)
        self.assertIn('validation split is empty', inspection.stdout)
        self.assertIn('last message', inspection.stdout)
        self.assertNotIn('omitted prefix', inspection.stdout)
        plain = json.loads(run('run', self.folder, failed['id'], '--json').stdout)
        self.assertNotIn('logs', plain)
        detailed = json.loads(run(*command[1:], '--json').stdout)
        logs = detailed.pop('logs')
        self.assertEqual(detailed, plain)
        self.assertEqual(logs['stderr'], 'validation split is empty\n')
        self.assertEqual(len(logs['stdout']), 8192)
        self.assertGreater(logs['stdout_bytes'], 9000)
        self.assertEqual(logs['stderr_bytes'], len(logs['stderr']))
        self.assertEqual([(r['id'], r['state']) for r in self.rows()], before)

    def test_capture_trial_preserves_the_reviewed_command_and_runtime(self):
        v1.initialize(self.folder, 'first')
        self.file.write_text("""import json, pathlib, sys
import jsonschema
pathlib.Path(sys.argv[1]).write_text(json.dumps(sys.argv[2:]))
""")
        command = self.command + ['--seed', '19', '--', 'two words']
        result = run('capture', '--seconds', '13', '--interpreter', sys.executable, '--output', 'cases=cases.csv',
                     self.folder, 'base', '--', *command, database=False)
        self.assertEqual(result.returncode, 0, result.stderr)
        preview = json.loads(result.stdout)
        path = self.root / 'review.json'
        path.write_text(result.stdout)
        trial = run('trial', '--cpu', sys.executable, self.folder, '--from-preview', path, stdin='y\n')
        self.assertEqual(trial.returncode, 0, trial.stderr)
        self.assertIn(json.dumps(command), trial.stdout)
        self.assertIn('13 s', trial.stdout)
        self.assertIn('jsonschema', trial.stdout)
        output = next(line[6:] for line in trial.stdout.splitlines() if line.startswith('cases '))
        self.assertEqual(json.loads(Path(output).read_text()), command[3:])
        with store.open_project(self.folder) as project:
            self.assertEqual(project.definition_record('steps/base')['document'], preview['definition'])
        row, = self.rows()
        self.assertTrue(row['scratch'])
        again = run('trial', '--yes', self.folder, '--from-preview', path)
        self.assertNotEqual(again.returncode, 0)
        self.assertEqual(len(self.rows()), 1)

    def test_capture_trial_declines_and_rejects_overrides(self):
        v1.initialize(self.folder, 'first')
        args = [self.folder, '--from-preview', self.root / 'draft']
        draft = v1.capture_script(self.folder, 'base', self.command, interpreter=sys.executable,
                                  outputs={'cases': 'cases.csv'}, seconds=15)
        args[-1].write_text(json.dumps(draft))
        for override in (['other'], ['--seconds', '3'], ['--output', 'cases=out'], ['--stdlib'],
                         ['--use', 'jsonschema'], ['--source', 'fit.py'], ['--environment', 'other']):
            bad = run('trial', '--yes', '--from-preview', args[-1], self.folder, *override, database=False)
            self.assertEqual(bad.returncode, 2, bad.stderr)
            self.assertIn('--from-preview', bad.stderr)
        no = run('trial', '--cpu', sys.executable, *args, stdin='n\n')
        self.assertEqual(no.returncode, 1, no.stderr)
        self.assertIn('No run started', no.stderr)
        self.assertEqual(self.rows(), [])
        self.assertTrue((self.folder / 'steps/base.json').is_file())

    def test_trial_from_preview_checks_private_file_before_save(self):
        self.assertTrue(v1.capabilities()['local_trial']['from_preview'])
        v1.initialize(self.folder, 'first')
        self.file.write_text('import pathlib,sys\npathlib.Path(sys.argv[1]).write_bytes(pathlib.Path(sys.argv[2]).read_bytes())')
        data = self.root / 'private input.csv'
        data.write_bytes(b'one')
        selection = {'DATA': data.name}
        preview = v1.preview_script(self.folder, 'base', [*self.command, '{env.DATA}'], packages={},
                                    outputs={'cases': 'cases.csv'}, local_files=selection, for_save=True)
        options = dict(local_files=selection, interpreter=sys.executable, confirm=lambda _: True)
        data.write_bytes(b'two')
        with self.assertRaisesRegex(v1.Error, 'pin'):
            v1.trial_from_preview(self.folder, preview, **options)
        data.write_bytes(b'one')
        with self.assertRaisesRegex(v1.Error, 'DATA'):
            v1.trial_from_preview(self.folder, preview, extra_env={'DATA': 'override'}, **options)
        done = v1.trial_from_preview(self.folder, preview, **options)
        self.assertEqual(done['state'], 'succeeded', done)
        self.assertEqual(Path(done['outputs']['cases']).read_bytes(), b'one')
        self.assertNotIn(data.name, (self.folder / 'steps/base.json').read_text())

    def test_trial_from_preview_explains_inherited_limit_only_after_validation(self):
        v1.initialize(self.folder, 'first')
        args = ['trial', '--cpu', sys.executable, '--env', 'DATA=local-only', '--from-preview', '-', self.folder]
        refused = run(*args, stdin='{}')
        self.assertNotEqual(refused.returncode, 0)
        self.assertNotIn('Traceback', refused.stderr)
        self.assertNotIn('Wall limit', refused.stdout)
        draft = v1.capture_script(self.folder, 'base', self.command, interpreter=sys.executable,
                                  outputs={'cases': 'cases.csv'})
        done = run(*args, '--yes', stdin=json.dumps(draft))
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn('Wall limit 86400 s', done.stdout)
        self.assertIn('--seconds 60', done.stdout)
        self.assertNotIn('tu vary --help', done.stdout)

    def test_trial_from_preview_checks_receipt_then_current_sources(self):
        v1.initialize(self.folder, 'first')
        preview = v1.preview_script(self.folder, 'base', self.command, packages={},
                                    outputs={'cases': 'cases.csv'}, for_save=True)
        with self.assertRaisesRegex(v1.Error, 'changed'):
            v1.trial_from_preview(self.folder, dict(preview, target='steps/unseen'), confirm=self.fail)
        benchmark = v1.preview_script(self.folder, 'score', ['python', 'fit.py', '{subject.name}', '{output}'],
                                      packages={}, for_save=True, outputs={'results': 'values.json'},
                                      study={'subjects': [{'name': 'base'}],
                                             'metrics': [{'id': 'error', 'title': 'Error', 'better': 'lower'}]})
        with self.assertRaisesRegex(v1.Error, 'benchmark'):
            v1.trial_from_preview(self.folder, benchmark, confirm=self.fail)
        self.assertFalse((self.folder / 'benchmarks/score.json').exists())

        def edit(_):
            self.file.write_text('raise AssertionError("must never run")')
            return True

        with self.assertRaises(v1.Error) as refused:
            v1.trial_from_preview(self.folder, preview, interpreter=sys.executable, confirm=edit)
        self.assertEqual(refused.exception.code, 'stale')
        self.assertEqual(self.rows(), [])

    def test_first_trial_guide_matches_standalone_and_committed_predictions(self):
        import csv
        import os
        import shlex
        import subprocess

        repo = Path(__file__).resolve().parents[1]
        guide = (repo / 'docs/agent-quickstart.md').read_text()
        self.file.write_bytes((repo / 'examples/first-trial/fit.py').read_bytes())
        env = dict(os.environ, PYTHONPATH=str(repo), PYTHONDONTWRITEBYTECODE='1',
                   GIT_AUTHOR_NAME='Example', GIT_AUTHOR_EMAIL='example@localhost',
                   GIT_COMMITTER_NAME='Example', GIT_COMMITTER_EMAIL='example@localhost')

        def invoke(*command):
            done = subprocess.run(command, cwd=self.root, env=env, capture_output=True, input='y\n',
                                  text=True, timeout=60)
            self.assertEqual(done.returncode, 0, done.stderr + done.stdout)
            return done.stdout

        def example(line):
            self.assertIn('\n' + line + '\n', guide)
            args = [sys.executable if arg == '$CPU' else arg for arg in shlex.split(line)[1:]]
            return invoke(sys.executable, '-m', 'tuldok_project', *args)

        standalone = {}
        for name, options, labels in [('baseline', [], 'BAABA'), ('scaled', ['--scale'], 'ABABB')]:
            output = self.root / name
            output.mkdir()
            invoke(sys.executable, 'fit.py', output, *options)
            path = output / 'cases.csv'
            data = list(csv.DictReader(path.read_text().splitlines()))
            self.assertEqual(''.join(row['prediction'] for row in data), labels)
            self.assertEqual(''.join(row['truth'] for row in data), 'ABABA')
            standalone['steps/' + name] = path.read_bytes()

        self.assertIn('3/5 correct', example('tu trial --cpu "$CPU" --stdlib --seconds 60 --output cases=cases.csv '
                                            "project baseline -- python fit.py '{output}'"))
        self.assertIn('4/5 correct', example('tu vary project baseline scaled --append=--scale'))
        trial = json.loads(example('tu table project steps/scaled cases --compare steps/baseline cases '
                                   'case truth prediction prediction --outcome regressed'))
        self.assertTrue(trial['source']['scratch'])
        self.assertEqual(trial['rows'], [['5', 'A', 'A', 'B', 'regressed']])
        invoke('git', 'init', '-q')
        invoke('git', 'add', 'fit.py', 'project')
        invoke('git', 'commit', '-qm', 'Compare raw and scaled validation distances')
        checked = example('tu check-trials project steps/scaled --control steps/baseline --build --receipt replay.json')
        self.assertIn('File comparison matched', checked)
        command = ('tu resume project replay.json --table scaled cases --compare baseline cases '
                   'case truth prediction prediction --outcome regressed')
        resumed = example(command)
        self.assertIn('regressed', resumed)
        self.assertIn('--script alternative.py', resumed)
        self.assertIn('--module NAME.model', resumed)
        self.assertIn('tu table', resumed)
        result = json.loads(invoke(sys.executable, '-m', 'tuldok_project', *shlex.split(command)[1:], '--json'))
        self.assertEqual(result['table']['rows'], [['5', 'A', 'A', 'B', 'regressed']])
        for file in result['files']:
            self.assertEqual(Path(file['path']).read_bytes(), standalone[file['target']])
        self.assertEqual(result['plan']['counts']['build'], 0)
        self.assertEqual(len(self.rows()), 4)

    def test_managed_success_failure_producer_handoff_and_decline(self):
        """Compose ordinary fixed output, failed replacement and an honest next decision."""
        import os
        import subprocess

        repo = Path(__file__).resolve().parents[1]
        # Fixed authored rows, not a fitted model or scientific evaluation.
        self.file.write_text("""import argparse, pathlib
parser = argparse.ArgumentParser()
parser.add_argument('output', type=pathlib.Path)
parser.add_argument('--variant', action='store_true')
parser.add_argument('--fail', action='store_true')
args = parser.parse_args()
if args.fail:
    raise RuntimeError('composed acceptance diagnostic')
predictions = 'A,B' if args.variant else 'A,A'
rows = ['case,truth,prediction'] + [f'{i},{truth},{guess}' for i, truth, guess in
    zip(('1', '2'), ('A', 'B'), predictions.split(','))]
(args.output / 'cases.csv').write_text('\\n'.join(rows) + '\\n')
""")
        env = dict(os.environ, PYTHONPATH=str(repo), PYTHONDONTWRITEBYTECODE='1',
                   GIT_AUTHOR_NAME='Example', GIT_AUTHOR_EMAIL='example@localhost',
                   GIT_COMMITTER_NAME='Example', GIT_COMMITTER_EMAIL='example@localhost')

        def invoke(*command, status=0, stdin='y\n'):
            done = subprocess.run(command, cwd=self.root, env=env, input=stdin,
                                  capture_output=True, text=True, timeout=120)
            self.assertEqual(done.returncode, status, done.stdout + done.stderr)
            return done

        def tu(*command, **options):
            return invoke(sys.executable, '-m', 'tuldok_project', *map(str, command), **options)

        standalone = self.root / 'standalone'
        standalone.mkdir()
        invoke(sys.executable, 'fit.py', standalone)
        original = (standalone / 'cases.csv').read_bytes()
        tu('trial', '--cpu', sys.executable, '--stdlib', '--seconds', '30',
           '--output', 'cases=cases.csv', 'project', 'baseline', '--',
           'python', 'fit.py', '{output}')
        tu('vary', 'project', 'baseline', 'candidate', '--append=--variant')
        invoke('git', 'init', '-q')
        invoke('git', 'add', 'fit.py', 'project')
        invoke('git', 'commit', '-qm', 'Retain the two fixed-output attempts')
        tu('check-trials', 'project', 'steps/candidate', '--control', 'steps/baseline',
           '--build', '--receipt', 'replay.json')
        receipt = json.loads((self.root / 'replay.json').read_text())
        with v1.Project(self.folder) as client:
            before = client.table('steps/candidate', 'cases')
            baseline = client.table('steps/baseline', 'cases')
            # Use the selected output itself below; receipt iteration order is not authority.
            resumed = client.resume(receipt)
            baseline_files = [f for f in resumed['files'] if f['target'] == 'steps/baseline']
            self.assertEqual(len(baseline_files), 1)
            self.assertEqual(Path(baseline_files[0]['path']).read_bytes(), original)
            self.assertEqual(baseline_files[0]['producer'], 'cited-run')
            producer = before['source']['run']
            baseline_producer = baseline['source']['run']

        # Only the candidate command changes. The baseline source and definition stay fixed.
        path = self.folder / 'steps/candidate.json'
        definition = json.loads(path.read_bytes())
        definition['run']['command'].append('--fail')
        path.write_text(json.dumps(definition, indent=2) + '\n')
        invoke('git', 'add', 'project/steps/candidate.json', 'replay.json')
        invoke('git', 'commit', '-qm', 'Attempt a failing candidate without replacing its retained output')
        tu('build', 'project', 'steps/candidate', status=1)
        latest = json.loads(tu('runs', 'project', 'steps/candidate', '--json').stdout)[0]
        self.assertEqual(latest['state'], 'failed')
        self.assertNotEqual(latest['id'], producer)
        diagnostic = tu('progress', 'project', latest['id'])
        self.assertIn('composed acceptance diagnostic', diagnostic.stdout)
        count = len(self.rows())
        with v1.Project(self.folder) as client:
            retained = client.table('steps/candidate', 'cases')
            self.assertEqual(retained['source']['run'], producer)
            self.assertEqual(retained['rows'], before['rows'])
            self.assertTrue(retained['exploratory'])
            with self.assertRaises(v1.Error) as refused:
                client.table('steps/candidate', 'cases', columns=['case', 'truth', 'prediction'], review=True)
            self.assertEqual(refused.exception.code, 'not-ready')

            # Exercise Decision Review against the real retained product and later
            # failed attempt. The authored proposal is data, not a command or approval.
            proposal = 'Review the failed trial <b>without launching it</b>.'
            request_ids = {row['id'] for row in client.call('build_requests')['requests']}
            product_digest = retained['source']['file_sha256']
            review = client.decision_review('steps/candidate', output='cases', next_step=proposal,
                                            expected_producer=producer, expected_latest=latest['id'])
            served = client.call('decision_review', reference='steps/candidate', output='cases',
                                 next_step=proposal)
            cli_review = json.loads(tu('decision-review', 'project', 'steps/candidate', '--output', 'cases',
                                       '--next-step', proposal, '--expected-producer', producer,
                                       '--expected-latest', latest['id'], '--json').stdout)
            self.assertEqual(review, served)
            self.assertEqual(review, cli_review)
            self.assertEqual(review['format'], 'tuldok_decision_review_v1')
            self.assertEqual(review['retained']['producer']['run'], producer)
            self.assertEqual(review['retained']['producer']['commit'], retained['source']['commit'])
            self.assertEqual(review['retained']['output'], {'name': 'cases', 'verification': 'not-read'})
            self.assertEqual(review['latest_attempt']['run'], latest['id'])
            self.assertEqual(review['latest_attempt']['state'], 'failed')
            self.assertFalse(review['latest_attempt']['same_as_producer'])
            self.assertEqual(review['relation'], 'different-attempt')
            self.assertEqual(review['input_check']['state'], 'not-requested')
            self.assertFalse(review['scientific_verification'])
            self.assertEqual(review['proposed_next_step'], {'state': 'authored', 'text': proposal})
            self.assertNotIn('composed acceptance diagnostic', json.dumps(review))
            with self.assertRaises(v1.Error) as outdated:
                client.decision_review('steps/candidate', expected_latest=producer)
            self.assertEqual(outdated.exception.code, 'stale')
            self.assertEqual({row['id'] for row in client.call('build_requests')['requests']}, request_ids)
            self.assertEqual(client.table('steps/candidate', 'cases')['source']['file_sha256'], product_digest)
            self.assertEqual(len(self.rows()), count)

            # Do not re-label the old candidate as new evidence. The unaffected baseline
            # can still support an explicitly limited handoff and proposed next action.
            text = client.handoff(['steps/baseline'], study=dict(
                question='Which fixed variant should be investigated next?',
                outcome='The attempted candidate failed; its retained output is historical.',
                evidence='Only the unchanged baseline is selected for replay.',
                limitation='Two authored rows, no generalization or scientific claim.',
                next_experiment='Review and repair the candidate before approving another attempt.'))
            checked = client.resume(text)
            self.assertEqual(checked['state'], 'matched')
            self.assertEqual(checked['plan']['counts']['build'], 0)
            self.assertEqual({f['target'] for f in checked['files']}, {'steps/baseline'})
            self.assertEqual({f['run'] for f in checked['files']}, {baseline_producer})
            self.assertTrue(all(f['producer'] == 'cited-run' for f in checked['files']))
        reviews = []
        declined = v1.vary(self.folder, 'baseline', 'proposed', append=['--variant'],
                           confirm=lambda review: reviews.append(review) or False)
        self.assertEqual(declined['state'], 'declined')
        self.assertEqual(len(reviews), 1)
        self.assertEqual(len(self.rows()), count)
        with v1.Project(self.folder) as client:
            self.assertEqual(client.table('steps/candidate', 'cases')['source']['run'], producer)
        self.assertEqual((standalone / 'cases.csv').read_bytes(), original)

    def test_save_only_preserves_command_and_never_requests_execution(self):
        self.assertEqual(self.trial('--yes').returncode, 0)
        original = (self.folder / 'steps/control.json').read_bytes()
        args = ('vary', self.folder, 'control', 'frozen', '--append=--final')
        preview = json.loads(run(*args, '--preview').stdout)
        for invalid in [('--yes',), ('--env', 'DATA=local-only'), ('--preview',)]:
            self.assertEqual(run(*args, '--save-only', *invalid).returncode, 2)
        path = self.folder / 'steps/frozen.json'
        self.assertFalse(path.exists())
        saved = run(*args, '--save-only', '--review', preview['review'], stdin='')
        self.assertEqual(saved.returncode, 0, saved.stderr)
        self.assertEqual(json.loads(saved.stdout), preview)
        self.assertEqual(path.read_text(), preview['text'])
        self.assertEqual((self.folder / 'steps/control.json').read_bytes(), original)
        self.assertNotEqual(run(*args, '--save-only').returncode, 0)
        self.assertEqual(len(self.rows()), 1)

    def test_step_purpose_survives_review_save_and_decline(self):
        self.assertEqual(self.trial('--yes').returncode, 0)
        edit = dict(append=['--weight'], title='Closer examples', description='Will weighting recover 1279?')
        args = ('vary', self.folder, 'control', 'weighted', '--append=--weight',
                '--title', edit['title'], '--description', edit['description'])
        cli = run(*args, '--preview')
        self.assertEqual(cli.returncode, 0, cli.stderr)
        offer = v1.preview_variant(self.folder, 'control', 'weighted', **edit)
        self.assertEqual(json.loads(cli.stdout), offer)
        self.assertEqual(offer['target'], 'steps/weighted')
        self.assertTrue(v1.capabilities()['local_trial']['variant_metadata'])
        parent = json.loads((self.folder / 'steps/control.json').read_text())
        for key in ('title', 'description'):
            self.assertEqual(json.loads(offer['text'])[key], edit[key])
            self.assertEqual(offer['edits'][key], edit[key])
            self.assertIn(dict(field=key, before=parent.get(key), after=edit[key]), offer['changes'])
        with self.assertRaises(v1.Error) as refused:
            v1.save_variant(self.folder, proposal=dict(offer, edits=dict(offer['edits'], description='Other')))
        self.assertEqual(refused.exception.code, 'stale')
        self.assertFalse((self.folder / 'steps/weighted.json').exists())
        saved = run('vary', self.folder, '--from-preview', '-', '--save-only', stdin=cli.stdout)
        self.assertEqual(json.loads(saved.stdout), offer)
        self.assertEqual((self.folder / 'steps/weighted.json').read_text(), offer['text'])
        seen = []
        outcome = v1.vary(self.folder, 'control', 'alternative', **edit, extra_env={'DATA': 'local-only'},
                          confirm=lambda review: seen.append(review['variant']) or False)
        self.assertEqual(outcome['state'], 'declined')
        self.assertEqual(seen[0]['edits'], offer['edits'])
        self.assertEqual(len(self.rows()), 1)
        direct = run('vary', self.folder, 'control', 'local', '--append=--weight',
                     '--description', edit['description'], '--env', 'DATA=local-only', '--yes')
        self.assertEqual(direct.returncode, 0, direct.stderr)
        self.assertIn(edit['description'], direct.stdout)
        self.assertEqual(len(self.rows()), 2)

    def test_step_purpose_respects_command_and_metadata_constraints(self):
        self.assertEqual(self.trial('--yes').returncode, 0)

        def preview(**edits):
            return v1.preview_variant(self.folder, 'control', 'changed', append=['--x'], **edits)

        legacy = preview()
        self.assertNotIn('title', legacy['edits'])
        self.assertNotIn('description', legacy['edits'])
        self.assertEqual(json.loads(legacy['text'])['description'], 'Variant of steps/control.')
        self.assertEqual(json.loads(preview(description='')['text'])['description'], '')
        for bad in [dict(cases=3), dict(title=' '), dict(title=False), dict(description=4),
                    dict(title='a' * 201), dict(description='x' * 4001)]:
            with self.subTest(keys=list(bad)), self.assertRaises(v1.Error):
                preview(**bad)
        with self.assertRaises(v1.Error):
            v1.preview_variant(self.folder, 'control', 'changed', description='Only words')
        self.assertEqual(v1.save_variant(self.folder, proposal=legacy), legacy)

    def test_saved_variant_checks_the_same_proposal_without_running(self):
        self.assertEqual(self.trial('--yes').returncode, 0)
        proposal = v1.preview_variant(self.folder, 'control', 'other', append=['--final'])
        command = ('vary', self.folder, '--from-preview', '-', '--save-only')
        bad = dict(proposal, text=proposal['text'].replace('fit.py', 'other.py'))
        self.assertNotEqual(run(*command, stdin=json.dumps(bad)).returncode, 0)
        self.assertEqual(run(*command, '--yes', stdin=json.dumps(proposal)).returncode, 2)
        self.assertFalse((self.folder / 'steps/other.json').exists())
        self.assertEqual(json.loads(run(*command, stdin=json.dumps(proposal)).stdout), proposal)
        later = v1.preview_variant(self.folder, 'other', 'later', append=['--fixed'])
        with patch('tuldok_project.trials.execute', side_effect=AssertionError):
            self.assertEqual(v1.save_variant(self.folder, proposal=later), later)
        self.assertTrue(v1.capabilities()['local_trial']['save_variant'])
        old = v1.preview_variant(self.folder, 'other', 'stale', append=['--fixed'])
        parent = self.folder / 'steps/other.json'
        parent.write_text(parent.read_text().replace('--final', '--other'))
        with self.assertRaises(v1.Error) as refused:
            v1.save_variant(self.folder, proposal=old)
        self.assertEqual(refused.exception.code, 'stale')
        self.assertFalse((self.folder / 'steps/stale.json').exists())
        self.assertEqual(len(self.rows()), 1)

    def test_variant_run_from_file_and_python_rejects_edited_preview(self):
        self.assertEqual(self.trial('--yes').returncode, 0)
        args = ('vary', self.folder, 'control', 'second', '--output', 'cases=second.csv', '--append=--new')
        preview = run(*args, '--preview')
        self.assertEqual(preview.returncode, 0, preview.stderr)
        saved = self.root / 'private.json'
        saved.write_text(preview.stdout)
        proposal = json.loads(preview.stdout)
        command = ('vary', self.folder, '--from-preview', saved, '--env', 'DATA=local-only')
        bad_text = dict(proposal, text=proposal['text'].replace('fit.py', 'other.py'))
        saved.write_text(json.dumps(bad_text))
        self.assertNotEqual(run(*command, '--yes').returncode, 0)
        saved.write_text(preview.stdout)
        for options in (['--append=--other'], ['--review', ''], ['control', 'second'], ['--preview']):
            with self.subTest(options=options):
                self.assertEqual(run(*command, *options, stdin='').returncode, 2)
        for bad in (bad_text, {}, None, dict(proposal, edits={'append': ['--other']}), dict(proposal, changes=[])):
            with self.subTest(bad=bad), self.assertRaises(v1.Error):
                v1.vary(self.folder, proposal=bad, confirm=lambda _: True)
        self.assertFalse((self.folder / 'steps/second.json').exists())
        self.assertEqual(len(self.rows()), 1)
        done = run(*command, '--yes')
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual((self.folder / 'steps/second.json').read_text(), proposal['text'])
        self.assertNotEqual(run(*command, '--yes').returncode, 0)
        self.assertEqual(len(self.rows()), 2)
        extra = v1.preview_variant(self.folder, 'control', 'third', append=['--other'])
        refused = v1.vary(self.folder, proposal=extra, confirm=lambda _: False)
        self.assertEqual(refused['state'], 'declined')
        self.assertEqual(len(self.rows()), 2)

    def test_experiment_module_keeps_parent_sources_flags_and_rechecks_entry(self):
        self.command[1:1] = ['-B', '-X', 'dev']
        self.command.extend(['--mode', 'one'])
        self.assertEqual(self.trial('--yes').returncode, 0)
        parent = self.folder / 'steps/control.json'
        doc = json.loads(parent.read_text())
        del doc['run']['sources']
        parent.write_text(json.dumps(doc))
        original = parent.read_bytes()
        spec = v1.experiment(self.root, 'closer')
        name = spec['name']
        module = spec['command'][-1]
        entry = self.root / spec['model']
        entry.write_text("import fit\n")
        options = dict(module=module, replace={'one': 'two'}, outputs={'cases': 'next.csv'})
        preview = v1.preview_variant(self.folder, 'control', name, **options)
        self.assertTrue(v1.capabilities()['local_trial']['variant_module'])
        self.assertEqual(preview['edits']['module'], module)
        args = ('vary', self.folder, 'control', name, '--module', module, '--replace', 'one=two',
                '--output', 'cases=next.csv')
        self.assertEqual(json.loads(run(*args, '--preview').stdout), preview)
        expected = doc['run']
        expected['command'][4:] = ['-m', module, '{output}/next.csv', '--mode', 'two']
        expected['outputs']['cases']['path'] = 'next.csv'
        expected['sources'] = [spec['model'], 'fit.py']
        self.assertEqual(json.loads(preview['text'])['run'], expected)
        (entry.parent / '__init__.py').write_text('# new initializer')
        with self.assertRaises(v1.Error) as changed:
            v1.save_variant(self.folder, proposal=preview)
        self.assertEqual(changed.exception.code, 'stale')
        current = v1.preview_variant(self.folder, 'control', name, **options)
        self.assertEqual(json.loads(current['text'])['run']['sources'],
                         [name + '/__init__.py', spec['model'], 'fit.py'])
        self.assertEqual(len(self.rows()), 1)
        result = v1.vary(self.folder, proposal=current, confirm=lambda _: True, extra_env={'DATA': 'local-only'})
        self.assertEqual(result['state'], 'succeeded')
        self.assertEqual(parent.read_bytes(), original)
        (entry.parent / 'another.py').write_text('import fit')
        second = v1.save_variant(self.folder, name, 'third', module=name + '.another')
        third = json.loads(second['text'])['run']
        self.assertEqual(third['command'][4:6], ['-m', name + '.another'])
        self.assertCountEqual(third['sources'],
                              [name + '/__init__.py', name + '/another.py', spec['model'], 'fit.py'])

    def test_module_uses_declared_search_and_preserves_attached_flags(self):
        import zipfile

        self.assertEqual(self.trial('--yes').returncode, 0)
        parent = self.folder / 'steps/control.json'
        doc = json.loads(parent.read_text())
        package = self.root / 'lib' / 'new'
        package.mkdir(parents=True)
        (package / '__main__.py').write_text('import fit')
        doc['run']['command'][1:2] = ['-Bmfit']
        env = doc['run'].setdefault('env', {})
        env['PYTHONPATH'] = 'lib'
        parent.write_text(json.dumps(doc))
        preview = v1.preview_variant(self.folder, 'control', 'other', module='new')
        run = json.loads(preview['text'])['run']
        self.assertEqual(run['command'][1], '-Bmnew')
        self.assertEqual(run['sources'], ['lib/new/__main__.py', 'fit.py'])
        doc['run']['sources'] = ['lib']
        parent.write_text(json.dumps(doc))
        with self.assertRaisesRegex(v1.Error, 'outside'):
            v1.preview_variant(self.folder, 'control', 'other', module='new')
        with zipfile.ZipFile(self.root / 'code.zip', 'w') as archive:
            archive.writestr('alternative.py', 'pass')
        env['PYTHONPATH'] = 'code.zip'
        parent.write_text(json.dumps(doc))
        for module in ('alternative', 'missing'):
            with self.assertRaises(v1.Error):
                v1.preview_variant(self.folder, 'control', 'other', module=module)

    def test_module_rejects_unsafe_or_mixed_edits_and_accepts_decline(self):
        self.assertEqual(self.trial('--yes').returncode, 0)
        (self.root / 'new.py').write_text('raise RuntimeError("never import this")')
        (self.root / 'alias.py').symlink_to(self.root / 'new.py')
        for module in ('fit', 'sys', '.new', 'bad..entry', 'new.py', 'pkg/main', '-V', '', 42, 'alias'):
            with self.subTest(module=module), self.assertRaises(v1.Error):
                v1.save_variant(self.folder, 'control', 'other', module=module)
        with self.assertRaises(v1.Error):
            v1.save_variant(self.folder, 'control', 'other', module='new', script='other.py')
        preview = v1.preview_variant(self.folder, 'control', 'other', module='new')
        with self.assertRaises(v1.Error):
            v1.save_variant(self.folder, proposal=preview, module='new')
        frozen = json.dumps(preview)
        self.assertEqual(run('vary', self.folder, '--from-preview', '-', '--module', 'new',
                             '--save-only', stdin=frozen).returncode, 2)
        self.assertFalse((self.folder / 'steps/other.json').exists())
        declined = v1.vary(self.folder, 'control', 'other', module='new', confirm=lambda _: False)
        self.assertEqual(declined['state'], 'declined')
        self.assertEqual(len(self.rows()), 1)

    def test_variant_separate_script_keeps_parent_sources_and_exact_arguments(self):
        self.command[1:1] = ['-B', '-X', 'dev']
        self.command.extend(['fit.py', '--mode', 'one'])
        (self.root / 'helper.py').write_text('value = 7')
        self.assertEqual(self.trial('--source', 'helper.py', '--yes').returncode, 0)
        parent = self.folder / 'steps/control.json'
        original = parent.read_bytes()
        (self.root / 'second.py').write_text("import fit, helper\nprint('separate script')")
        options = dict(script='second.py', replace={'one': 'two'}, outputs={'cases': 'new.csv'})
        preview = v1.preview_variant(self.folder, 'control', 'second', **options)
        args = ('vary', self.folder, 'control', 'second', '--script', 'second.py',
                '--replace', 'one=two', '--output', 'cases=new.csv')
        result = run(*args, '--preview')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout), preview)
        expected = json.loads(original)['run']
        expected['command'][4:] = ['second.py', '{output}/new.csv', 'fit.py', '--mode', 'two']
        expected['sources'].insert(0, 'second.py')
        expected['outputs']['cases']['path'] = 'new.csv'
        self.assertEqual(json.loads(preview['text'])['run'], expected)
        self.assertEqual(preview['edits']['script'], 'second.py')
        self.assertTrue(v1.capabilities()['local_trial']['variant_script'])
        with self.assertRaises(v1.Error):
            v1.save_variant(self.folder, proposal=preview, script='second.py')
        bad = dict(preview, edits=dict(preview['edits'], script='other.py'))
        with self.assertRaises(v1.Error) as refused:
            v1.save_variant(self.folder, proposal=bad)
        self.assertEqual(refused.exception.code, 'stale')
        result = run('vary', self.folder, '--from-preview', '-', '--script', 'second.py',
                     '--save-only', stdin=json.dumps(preview))
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse((self.folder / 'steps/second.json').exists())
        reviews = []
        result = v1.vary(self.folder, 'control', 'second', review=preview['review'], **options,
                         confirm=lambda r: reviews.append(r) or True, extra_env={'DATA': 'local-only'})
        self.assertEqual(result['state'], 'succeeded')
        self.assertEqual(reviews[0]['sources'], sorted(expected['sources']))
        self.assertEqual(parent.read_bytes(), original)

    def test_variant_separate_script_checks_path_and_implicit_dependency(self):
        self.assertEqual(self.trial('--yes').returncode, 0)
        parent = self.folder / 'steps/control.json'
        doc = json.loads(parent.read_text())
        del doc['run']['sources']
        parent.write_text(json.dumps(doc))
        old = v1.preview_variant(self.folder, 'control', 'old', append=['--next'])
        self.assertEqual(set(old['edits']), {'replace', 'drop', 'append', 'outputs'})
        self.assertEqual(v1.save_variant(self.folder, proposal=old), old)
        for script in ('fit.py', '-X.py', '../a.py', '/a.py', 'a', '{env.DATA}.py', '', 1, 'foo\\bar.py'):
            with self.subTest(script=script), self.assertRaises(v1.Error) as error:
                v1.save_variant(self.folder, 'control', 'new', script=script)
            self.assertEqual(error.exception.code, 'invalid')
        (self.root / 'alt.py').write_text('import fit')
        result = run('vary', self.folder, 'control', 'new', '--script', 'alt.py', '--save-only')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(json.loads(result.stdout)['text'])['run']['sources'], ['alt.py', 'fit.py'])
        self.assertEqual(len(self.rows()), 1)
        (self.root / 'models').mkdir()
        (self.root / 'models/earlier.py').write_text('import fit')
        doc['run']['sources'] = ['models']
        parent.write_text(json.dumps(doc))
        with self.assertRaisesRegex(v1.Error, 'outside'):
            v1.preview_variant(self.folder, 'control', 'other', script='models/new.py')
        doc['run']['command'][1:2] = ['-m', 'fit']
        parent.write_text(json.dumps(doc))
        with self.assertRaises(v1.Error):
            v1.preview_variant(self.folder, 'control', 'another', script='alt.py')

    def test_variant_preview_and_execution_share_the_exact_parent(self):
        self.assertEqual(self.trial('--seconds', '19', '--yes').returncode, 0)
        parent = self.folder / 'steps/control.json'
        number = '0.00527777777777777777777777777777'
        parent.write_text(parent.read_text().replace(str(19 / 3600), number))
        original = parent.read_bytes()
        args = ('vary', self.folder, 'control', 'second', '--output', 'cases=second.csv', '--append=--new')
        preview = run(*args, '--preview')
        self.assertEqual(preview.returncode, 0, preview.stderr)
        result = json.loads(preview.stdout)
        edits = dict(outputs={'cases': 'second.csv'}, append=['--new'])
        self.assertEqual(v1.preview_variant(self.folder, 'steps/control', 'second', **edits), result)
        self.assertIn(number, result['text'])
        self.assertEqual(result['changes'][0], dict(index=2, before='{output}/cases.csv', after='{output}/second.csv'))
        self.assertFalse((self.folder / 'steps/second.json').exists())
        self.assertEqual(len(self.rows()), 1)
        done = run(*args, '--env', 'DATA=local-only', '--review', result['review'], '--yes')
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn('steps/control', done.stdout)
        self.assertIn('19 seconds', done.stdout)
        self.assertNotIn('local-only', done.stdout)
        self.assertEqual((self.folder / 'steps/second.json').read_text(), result['text'])
        self.assertEqual(parent.read_bytes(), original)
        self.assertNotEqual(run(*args, '--yes').returncode, 0)
        self.assertEqual(len(self.rows()), 2)

    def test_variant_pins_parent_and_preserves_other_inputs_and_outputs(self):
        self.assertEqual(self.trial('--yes').returncode, 0)
        (self.root / 'helper.py').write_text('value = 7')
        v1.script(self.folder, 'more', ['python', 'fit.py', '{output}/new.csv', 'base', '{inputs.rows}'],
                  inputs={'rows': ('steps/control', 'cases')}, sources=['helper.py'],
                  outputs={'cases': 'new.csv', 'audit': 'audit.txt'}, seconds=13)
        edit = dict(replace={'base': 'second'}, outputs={'cases': 'other.csv'})
        first = v1.preview_variant(self.folder, 'more', 'later', **edit)
        base = self.folder / 'steps/more.json'
        expected = json.loads(base.read_text())['run']
        expected['command'][2:4] = ['{output}/other.csv', 'second']
        expected['outputs']['cases']['path'] = 'other.csv'
        self.assertEqual(json.loads(first['text'])['run'], expected)
        self.assertEqual(set(first), set(v1.capabilities()['local_trial']['variant_keys']))
        base.write_text(base.read_text().replace('audit.txt', 'audit-v2.txt'))
        with self.assertRaises(v1.Error) as refused:
            v1.vary(self.folder, 'more', 'later', **edit, review=first['review'], confirm=lambda _: True)
        self.assertEqual(refused.exception.code, 'stale')
        self.assertFalse((self.folder / 'steps/later.json').exists())
        self.assertEqual(len(self.rows()), 1)

    def test_variant_review_matches_launcher_with_custom_limits(self):
        self.assertEqual(self.trial('--yes').returncode, 0)
        parent = self.folder / 'steps/control.json'
        doc = json.loads(parent.read_bytes())
        doc['run']['resources'].update(wall_hours=0.003125, disk_gb=0.125)
        parent.write_text(json.dumps(doc))
        reviews = []

        def accept(review):
            reviews.append(review)
            return True

        with patch.object(builds.launcher, 'run', wraps=builds.launcher.run) as launch:
            result = v1.vary(self.folder, 'control', 'second', append=['--new'], confirm=accept,
                             extra_env={'DATA': 'local-only'})
        self.assertEqual(result['state'], 'succeeded')
        launch.assert_called_once()
        actual = launch.call_args.kwargs['limits']
        self.assertEqual(actual, dict(wall_seconds=11.25, disk_bytes=125_000_000))
        review, = reviews
        self.assertEqual((review['seconds'], review['disk_gb']), (11.25, 0.125))
        step, = (s for s in review['plan']['steps'] if s['action'] == 'build')
        self.assertEqual(step['limits'], actual)

    def test_variant_keeps_data_identity_and_decline_never_launches(self):
        self.file.write_text('import pathlib, sys\npathlib.Path(sys.argv[3]).write_bytes(pathlib.Path(sys.argv[2]).read_bytes())')
        data = self.root / 'data'
        data.write_bytes(b'known')
        command = ['python', '-B', 'fit.py', 'base', '{env.DATA}', '{output}/base.csv', '--flag']
        v1.trial(self.folder, 'base', command, outputs={'rows': 'base.csv'}, seconds=29,
                 interpreter=sys.executable, use=['jsonschema'], extra_env={'DATA': str(data)}, confirm=lambda _: True)
        edit = dict(replace={'base': 'new'}, outputs={'rows': 'new.csv'}, drop=['--flag'])
        reviews = []
        def decline(review):
            reviews.append(review)
            return False
        result = v1.vary(self.folder, 'base', 'new', **edit, confirm=decline, extra_env={'DATA': str(data)})
        self.assertEqual(result['state'], 'declined')
        self.assertEqual(set(reviews[0]), set(v1.capabilities()['local_trial']['variant_review_keys']))
        self.assertEqual(reviews[0]['variant']['parent'], 'steps/base')
        self.assertNotIn(str(data), json.dumps(reviews))
        self.assertEqual(reviews[0]['seconds'], 29)
        old, new = [json.loads((self.folder / f'steps/{s}.json').read_bytes())['run'] for s in ('base', 'new')]
        old['command'][3:] = ['new', '{env.DATA}', '{output}/new.csv']
        old['outputs']['rows']['path'] = 'new.csv'
        self.assertEqual(old, new)
        data.write_bytes(b'changed')
        with self.assertRaises(v1.Error) as refused:
            v1.vary(self.folder, 'base', 'changed', **edit, extra_env={'DATA': str(data)}, confirm=lambda _: True)
        self.assertEqual(refused.exception.code, 'stale')
        self.assertEqual(len(self.rows()), 1)

    def test_variant_refuses_ambiguous_or_stale_changes(self):
        self.command += ['same', 'same', 'once']
        self.assertEqual(self.trial('--yes').returncode, 0)
        for edits in ({}, dict(drop=['same']), dict(replace={'missing': 'other'}), dict(drop=['fit.py']),
                      dict(append=['/private/path']), dict(append=['{env.NEW}']), dict(outputs={'bad': 'x'}),
                      dict(outputs={'cases': '../unsafe.csv'}), dict(replace={'once': 'x'}, drop=['once'])):
            with self.subTest(edits=edits), self.assertRaises(v1.Error):
                v1.preview_variant(self.folder, 'control', 'new', **edits)
        proposal = v1.preview_variant(self.folder, 'control', 'new', drop=['once'])
        with self.assertRaises(v1.Error) as stale:
            v1.vary(self.folder, 'control', 'new', append=['other'], confirm=lambda _: True, review=proposal['review'])
        self.assertEqual(stale.exception.code, 'stale')
        self.assertFalse((self.folder / 'steps/new.json').exists())
        def change(review):
            self.file.write_text('raise SystemExit(3)')
            return True
        with self.assertRaises(v1.Error) as stale:
            v1.vary(self.folder, 'control', 'new', drop=['once'], confirm=change, review=proposal['review'])
        self.assertEqual(stale.exception.code, 'stale')
        self.assertEqual(len(self.rows()), 1)

    def test_one_command_without_git_and_no_silent_repeat(self):
        result = self.trial('--yes')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('one miss', result.stdout)
        self.assertIn('tu check-trials', result.stdout)
        self.assertIn('--control', result.stdout)
        self.assertNotIn('--recover', result.stdout)
        self.assertIn('Exploratory', result.stdout)
        self.assertIn('steps/control', result.stdout)
        self.assertIn('cases.csv', result.stdout)
        self.assertNotIn('local-only', result.stdout)
        self.assertEqual(len(self.rows()), 1)
        self.assertTrue(self.rows()[0]['scratch'])
        for path in self.folder.rglob('*.json'):
            self.assertNotIn('local-only', path.read_text())
            self.assertNotIn(sys.executable, path.read_text())
        self.assertNotEqual(self.trial('--yes').returncode, 0)
        self.assertEqual(len(self.rows()), 1)

    def test_decline_saves_portable_definitions_without_executing(self):
        result = self.trial(stdin='')
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertIn('Standard input ended before confirmation', result.stderr)
        self.assertEqual(self.rows(), [])
        self.assertTrue((self.folder / 'steps/control.json').is_file())
        accepted = run('build', self.folder, 'steps/control', '--scratch', '--yes', '--env', 'DATA=local-only')
        self.assertEqual(accepted.returncode, 0, accepted.stderr)

    def test_python_review_sees_pins_limits_and_product_of_this_run(self):
        reviews = []
        def accept(review):
            reviews.append(review)
            return True

        answer = v1.trial(self.folder, 'control', self.command, outputs={'cases': 'cases.csv'},
                          interpreter=sys.executable, use=['jsonschema'], seconds=12,
                          extra_env={'DATA': 'local-only'}, confirm=accept)
        self.assertEqual(len(reviews), 1)
        spec = v1.capabilities()['local_trial']
        self.assertNotIn('trial', v1.capabilities()['operations'])
        self.assertEqual(set(answer), set(spec['result_keys']))
        self.assertEqual(set(reviews[0]), set(spec['review_keys']))
        self.assertEqual(set(answer['stdout']), set(spec['log_keys']))
        self.assertIn(answer['state'], spec['states'])
        self.assertIsNone(answer['problem'])
        self.assertGreater(answer['seconds'], 0)
        self.assertEqual(reviews[0]['seconds'], 12)
        self.assertEqual(reviews[0]['variables'], ['DATA'])
        self.assertEqual(reviews[0]['sources'], ['fit.py'])
        self.assertIn('jsonschema', reviews[0]['packages'])
        self.assertNotIn('local-only', json.dumps(reviews))
        self.assertEqual(answer['state'], 'succeeded')
        self.assertEqual(answer['run'], self.rows()[0]['id'])
        self.assertIn('1095,4,9', Path(answer['outputs']['cases']).read_text())
        self.assertIn('one miss', answer['stdout']['text'])

    def test_reviewed_import_is_in_the_plan_and_checked_at_approval(self):
        self.file.write_text('import helper\n' + self.file.read_text())
        helper = self.root / 'helper.py'
        helper.write_text('value = 1')
        review = v1.sources(self.root, self.command)
        path = self.root / 'private-review.json'
        path.write_text(json.dumps(review))
        result = self.trial('--sources-from', path, stdin='')
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertIn('helper.py', result.stdout)

        def edited(plan):
            self.assertEqual(plan['sources'], ['fit.py', 'helper.py'])
            helper.write_text('value = 2')
            return True

        with self.assertRaises(v1.Error) as refused:
            v1.trial(self.folder, 'variant', self.command, outputs={'cases': 'cases.csv'},
                     sources=review['sources'], confirm=edited)
        self.assertEqual(refused.exception.code, 'stale')
        self.assertEqual(self.rows(), [])

    def test_edited_source_at_approval_is_stale(self):
        def edited(_):
            self.file.write_text('raise RuntimeError("do not run")')
            return True

        with self.assertRaises(v1.Error) as refused:
            v1.trial(self.folder, 'control', self.command, outputs={'cases': 'cases.csv'},
                     interpreter=sys.executable, use=['jsonschema'], confirm=edited)
        self.assertEqual(refused.exception.code, 'stale')
        self.assertEqual(self.rows(), [])

    def test_argument_binds_only_the_explicit_file_and_never_records_the_path_in_git(self):
        data = self.root / 'personal {data}.csv'
        data.write_text('input')
        self.file.write_text("import pathlib,sys\npathlib.Path(sys.argv[2]).write_bytes(pathlib.Path(sys.argv[1]).read_bytes())")
        args = ['trial', '--cpu', sys.executable, '--use', 'jsonschema', '--output', 'cases=cases.csv',
                '--env', f'DATA={data}', self.folder, 'control', '--', 'python', '-B', 'fit.py',
                '{env.DATA}', '{output}/cases.csv']
        result = run(*args, stdin='y\n')
        self.assertEqual(result.returncode, 0, result.stderr)
        saved = (self.folder / 'steps/control.json').read_text()
        digest = hashlib.sha256(b'input').hexdigest()
        self.assertEqual(json.loads(saved)['run']['local_inputs'], {'DATA': 'file:' + digest})
        self.assertIn(digest, result.stdout)
        self.assertNotIn(str(data), saved + result.stdout)
        data.write_text('changed')
        again = run('build', self.folder, 'steps/control', '--scratch', '--yes', '--env', f'DATA={data}')
        self.assertNotEqual(again.returncode, 0)
        self.assertEqual(len(self.rows()), 1)

    def test_directory_argument_requires_same_tree_at_approval_and_on_acceptance(self):
        bank = self.root / 'training'
        bank.mkdir()
        case = bank / 'case'
        case.write_text('one')
        self.file.write_text("import pathlib,sys\np=pathlib.Path(sys.argv[1])/'case'\n"
                             "pathlib.Path(sys.argv[2]).write_bytes(p.read_bytes())\np.write_text('changed')")
        command = ['python', '-m', 'fit', '{env.DATA}', '{output}/cases.csv']
        options = dict(interpreter=sys.executable, use=['jsonschema'], extra_env={'DATA': str(bank)},
                       outputs={'cases': 'cases.csv'})

        def replace_input(review):
            self.assertNotIn(str(bank), json.dumps(review))
            case.write_text('two')
            return True

        with self.assertRaisesRegex(v1.Error, 'DATA'):
            v1.trial(self.folder, 'control', command, **options, confirm=replace_input)
        self.assertEqual(self.rows(), [])
        case.write_text('one')
        failed = run('build', self.folder, 'steps/control', '--scratch', '--yes', '--env', 'DATA=' + str(bank))
        self.assertEqual(failed.returncode, 1, failed.stderr)
        self.assertEqual(case.read_text(), 'changed')
        self.assertEqual(self.rows()[0]['state'], 'failed')
        self.assertIn('DATA', failed.stdout + failed.stderr)

    def test_no_ambient_binding_or_unsafe_path_or_program(self):
        link = self.root / 'link'
        link.symlink_to(self.file)
        cmd = ['python', 'fit.py', '{env.DATA}', '{output}/cases.csv']
        for command, values in [(cmd, {}), (cmd, {'DATA': 'relative'}), (cmd, {'DATA': str(link)}),
                                (['python', '{env.DATA}'], {'DATA': str(self.file)}),
                                (['python', '-m', '{env.DATA}'], {'DATA': str(self.file)}),
                                (['python', 'fit.py', 'x{env.DATA}'], {'DATA': str(self.file)})]:
            with self.subTest(command=command, values=values), patch.dict('os.environ', DATA=str(self.file)):
                with self.assertRaises(v1.Error):
                    v1.trial(self.folder, 'control', command, outputs={'cases': 'cases.csv'},
                             interpreter=sys.executable, use=['jsonschema'], extra_env=values,
                             confirm=lambda _: self.fail('invalid argument reached approval'))
        self.assertFalse((self.folder / 'steps/control.json').exists())

    def test_error_keeps_the_attempt_and_diagnostic(self):
        self.file.write_text('raise RuntimeError("diagnostic preserved")')
        result = self.trial('--yes')
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertIn('diagnostic preserved', result.stderr)
        self.assertEqual(self.rows()[0]['state'], 'failed')

    def test_unbuilt_prerequisite_requires_its_own_review(self):
        self.trial(stdin='n\n')
        with self.assertRaisesRegex(v1.Error, 'steps/control'):
            v1.trial(self.folder, 'variant', self.command, outputs={'cases': 'cases.csv'},
                     inputs={'earlier': ('steps/control', 'cases')}, confirm=lambda _: True)
        self.assertEqual(self.rows(), [])

    def test_missing_package_refused_before_writing_anything(self):
        with self.assertRaisesRegex(v1.Error, 'missing-study-package'):
            v1.trial(self.folder, 'control', self.command, outputs={'cases': 'cases.csv'},
                     interpreter=sys.executable, use=['missing-study-package'], confirm=lambda _: True)
        self.assertFalse(self.folder.exists())

    def test_connect_during_build_never_replaces_a_different_interpreter(self):
        self.trial(stdin='n\n')
        self.assertEqual(run('disconnect', self.folder, 'cpu').returncode, 0)
        command = ('build', self.folder, 'steps/control', '--scratch', '--connect')
        first = run(*command, 'cpu=' + sys.executable, stdin='')
        self.assertEqual(first.returncode, 1, first.stderr)
        self.assertIn('Nothing was built', first.stdout)
        other = self.root / 'other'
        other.symlink_to(sys.executable)
        refused = run(*command, 'cpu=' + str(other), '--yes')
        self.assertIn('already uses another', refused.stderr)
        self.assertEqual(self.rows(), [])
        accepted = run(*command, 'cpu=' + sys.executable, '--yes', '--env', 'DATA=local-only')
        self.assertEqual(accepted.returncode, 0, accepted.stderr)
        self.assertEqual(len(self.rows()), 1)

    def test_binding_change_before_execution_refuses_the_new_interpreter(self):
        from tuldok_project import environments, plan
        self.trial(stdin='')
        other = self.root / 'other'
        other.symlink_to(sys.executable)
        with store.open_project(self.folder) as project:
            runtime = environments.show(project, 'cpu')
            made = plan.review(project, ['steps/control'], working_files=True, runtime=runtime)
            environments.connect(project, 'cpu', str(other))
        with self.assertRaisesRegex(v1.Error, 'changed after review'):
            builds.execute(self.folder, made, confirm=lambda _: True, scratch=True)
        self.assertFalse(self.rows())
