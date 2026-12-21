"""A fresh product store replays only the selected part of a Git handoff."""
import hashlib
import json
import shlex
import sys
from pathlib import Path
from unittest.mock import patch

from test_tuldok_project_builds import BuildCase
from test_tuldok_project_cli import run
from tuldok_project import builds, case_notes, dependencies, integrity, replay, result_rows, snapshot, store, v1

CONTROL = 'steps/gpu-one'
FINAL = 'steps/gpu-two'


class Replay(BuildCase):
    def setUp(self):
        super().setUp()
        self.write_code('hold.py', """import pathlib, sys
pathlib.Path(sys.argv[2], 'times.json').write_text('case 1095')
""")
        self.commit('Write a deterministic file.')
        self.assertTrue(self.build(CONTROL, FINAL)['ok'])
        self.receipt = self.root / 'evidence.json'

    def handoff(self):
        result = run('evidence', self.folder, '--validation', CONTROL, '--final', FINAL)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertNotIn(str(self.root), result.stdout)
        self.assertIn(hashlib.sha256(b'case 1095').hexdigest(), result.stdout)
        self.receipt.write_text(result.stdout)
        self.commit('Record a small handoff.')
        return json.loads(result.stdout)

    def test_replay_binds_content_but_does_not_need_the_authors_machine(self):
        from tuldok_project import desktop_git
        original = self.temporary / 'private data'
        original.write_bytes(b'unchanged')
        pin = 'file:' + hashlib.sha256(original.read_bytes()).hexdigest()

        def declare(doc):
            doc['run']['command'].append('{env.DATA}')
            doc['run']['local_inputs'] = {'DATA': pin}

        self.edit(CONTROL, declare)
        self.commit('Bind a local argument by content.')
        self.assertTrue(self.build(CONTROL, extra_env={'DATA': str(original)})['ok'])
        original.unlink()
        with v1.Project(self.folder) as project, patch('tuldok_project.local_inputs._identity',
                                                       side_effect=AssertionError):
            study = dict(question='Ready?', outcome='Yes', evidence='One file',
                         limitation='One split', next_experiment='Repeat')
            saved = project.handoff([CONTROL], variables=['DATA'], study=study)
            self.assertEqual(saved.count('--env DATA="${DATA:?}"'), 1)
            self.assertIn('"DATA": "file"', saved)
            self.assertIn('Tuldok checks the file', saved)
            self.assertIn('Reviewed definition', saved)
            self.assertIn('`run.local_inputs.DATA` in `project/steps/gpu-one.json`', saved)
            self.assertNotIn(pin, saved)
            self.assertEqual(project.resume(saved)['plan']['prerequisites'], {'DATA': 'file'})
            self.assertNotIn(str(original), saved)
            again = project.resume(saved)
            self.assertEqual(again['state'], 'matched')
            self.assertNotIn('request_problem', again['plan'])
        self.assertIn('local input DATA', ' '.join(desktop_git.sharing_review(self.folder)[1]))
        self.receipt.write_text(saved)
        preview = run('resume', self.folder, self.receipt)
        self.assertEqual(preview.returncode, 0, preview.stderr)
        self.assertIn('Local input at build time · --env DATA=PATH · definition expects ' + pin, preview.stdout)
        review = self.temporary / 'preview.json'
        refused = run('plan', self.folder, CONTROL, '--env', 'DATA=' + str(original),
                      '--save-review', review)
        self.assertNotEqual(refused.returncode, 0)
        self.assertIn('build --env', refused.stderr)
        self.assertIn('--scratch', refused.stderr)
        self.assertNotIn(str(original), refused.stderr)
        self.assertFalse(review.exists())
        accepted = run('plan', self.folder, CONTROL, '--save-review', review)
        self.assertEqual(accepted.returncode, 0, accepted.stderr)
        self.assertTrue(review.is_file())
        self.assertNotIn(str(original), review.read_text())
        self.assertIn(CONTROL, preview.stdout)
        alternate = self.temporary / 'renamed'
        alternate.write_bytes(b'unchanged')
        args = ['resume', self.folder, self.receipt, '--build', '--yes', '--env', 'DATA=' + str(alternate)]
        again = run(*args)
        self.assertEqual(again.returncode, 0, again.stderr)
        alternate.write_bytes(b'different')
        self.assertNotEqual(run(*args).returncode, 0)
        self.assertEqual(len(self.runs()), 3)
        self.edit(CONTROL, lambda doc: doc['run']['local_inputs'].update(DATA='file:' + 'c' * 64))
        self.commit('Replace the expected data identity.')
        with v1.Project(self.folder) as client, self.assertRaises(v1.Error) as error:
            client.resume(saved)
        self.assertEqual(error.exception.code, 'stale')

    def test_shared_local_inputs_use_one_warning_and_one_preflight_per_binding(self):
        from tuldok_project import desktop_git, local_inputs
        data = self.temporary / 'private'
        data.write_bytes(b'first')
        pin = 'file:' + hashlib.sha256(data.read_bytes()).hexdigest()

        def declare(doc):
            doc['run']['command'].append('{env.DATA}')
            doc['run']['local_inputs'] = dict(DATA=pin)

        for ref in (CONTROL, FINAL):
            self.edit(ref, declare)
        self.commit('Both steps use the same file.')
        variables = dict(DATA=str(data))
        steps = self.plan(CONTROL, FINAL)['steps']
        with patch.object(local_inputs, '_identity', wraps=local_inputs._identity) as reads:
            local_inputs.verify_selection(steps, variables)
        reads.assert_called_once_with('DATA', str(data), checking_pin=True)
        warnings = [w for w in desktop_git.sharing_review(self.folder)[1] if 'local input DATA' in w]
        self.assertEqual(len(warnings), 1)
        self.assertTrue(all(ref in warnings[0] for ref in (CONTROL, FINAL)))
        self.assertTrue(self.build(CONTROL, extra_env=variables)['ok'])
        self.assertTrue(self.build(FINAL, extra_env=variables)['ok'])
        with v1.Project(self.folder) as client:
            note = client.handoff([CONTROL, FINAL])
            self.assertEqual(note.count('`run.local_inputs.DATA`'), 1)
            self.assertIn('`project/steps/gpu-one.json`, `project/steps/gpu-two.json`', note)
        data.write_bytes(b'second')
        pin = 'file:' + hashlib.sha256(data.read_bytes()).hexdigest()
        self.edit(FINAL, lambda doc: doc['run']['local_inputs'].update(DATA=pin))
        self.commit('The second step now needs another file.')
        self.assertTrue(self.build(FINAL, extra_env=variables)['ok'])
        warnings = [w for w in desktop_git.sharing_review(self.folder)[1] if 'local input DATA' in w]
        self.assertEqual(len(warnings), 2)
        with v1.Project(self.folder) as client:
            note = client.handoff([CONTROL, FINAL])
            self.assertIn('different pins', note)
            self.assertEqual(note.count('`run.local_inputs.DATA`'), 2)
            self.assertNotIn('--build', note)
            self.assertEqual(client.resume(note)['state'], 'matched')

    def test_handoff_uses_validation_prerequisites_even_when_final_inputs_conflict(self):
        from tuldok_project import environments, plan

        def bind(ref, name, data):
            pin = 'file:' + hashlib.sha256(data.read_bytes()).hexdigest()

            def declare(doc):
                doc['run']['command'].append('{env.' + name + '}')
                doc['run'].setdefault('local_inputs', {})[name] = pin

            self.edit(ref, declare)
            self.commit('Declare ' + name + ' for ' + ref)
            return pin

        source = self.temporary / 'private'
        source.write_bytes(b'validation')
        validation = bind(CONTROL, 'DATA', source)
        self.assertTrue(self.build(CONTROL, extra_env={'DATA': str(source)})['ok'])
        source.write_bytes(b'final')
        runtime = 'environments/final-python'
        with self.opened() as project:
            project.set_definition(runtime, project.definition('environments/test-python')['text'])
            project.save()
            self.assertTrue(environments.connect(project, runtime, sys.executable)['ok'])
        self.edit(FINAL, lambda doc: doc['run'].update(environment=runtime))
        final = bind(FINAL, 'HOLDOUT', source)
        supplied = dict(HOLDOUT=str(source))
        self.assertTrue(self.build(FINAL, extra_env=supplied)['ok'])
        cli = run('handoff', self.folder, '--validation', CONTROL, '--final', FINAL)
        self.assertEqual(cli.returncode, 0, cli.stderr)
        with v1.Project(self.folder) as client:
            first = client.handoff([CONTROL], final=[FINAL])
            self.assertEqual(first, cli.stdout)
            self.assertIn('--connect test-python="$CPU"', first)
            self.assertNotIn(runtime, first)
            self.assertNotIn('--env HOLDOUT', first)
            self.assertIn('--env DATA="${DATA:?}"', first)
        bind(FINAL, 'DATA', source)
        self.assertTrue(self.build(FINAL, extra_env=dict(supplied, DATA=str(source)))['ok'])
        source.unlink()
        with v1.Project(self.folder) as client, patch('tuldok_project.local_inputs._identity', side_effect=AssertionError), \
                patch.object(plan, 'review_comparison', wraps=plan.review_comparison) as review:
            note = client.handoff([CONTROL], final=[FINAL])
            self.assertEqual(review.call_count, 1)
            self.assertNotIn('--env HOLDOUT', note)
            self.assertNotIn('different pins', note)
            self.assertEqual(note.count('--env DATA="${DATA:?}"'), 1)
            self.assertIn('`run.local_inputs.DATA` in `project/steps/gpu-one.json`', note)
            self.assertNotIn(validation, note)
            self.assertNotIn(final, note)
            for include, expected in [(False, {CONTROL: {'DATA': validation}}),
                                      (True, {CONTROL: {'DATA': validation}, FINAL: {'DATA': final, 'HOLDOUT': final}})]:
                result = client.resume(note, include_final=include)
                self.assertEqual(result['state'], 'matched')
                self.assertEqual({s['reference']: s['local_inputs'] for s in result['plan']['steps']
                                  if s.get('local_inputs')}, expected)

    def test_new_handoff_commits_do_not_retain_execution_archives(self):
        from tuldok_project import local
        with v1.Project(self.folder) as session:
            receipt = session.evidence([CONTROL])
            home = Path(local.home(json.loads((self.folder / 'tuldok.json').read_text())['id']))
            durable = set((home / 'code').iterdir())
            self.assertTrue(durable)
            for n in range(3):
                self.write_code('unrelated.txt', str(n))
                self.commit('Only a handoff note changed.')
                result = session.resume(receipt)
                self.assertEqual(result['state'], 'matched')
                self.assertEqual(result['plan']['counts']['build'], 0)
                self.assertEqual(set((home / 'code').iterdir()), durable)
                self.assertEqual(len([p for p in (home / 'code-previews').iterdir() if p.is_dir()]), 1)
        self.assertEqual(len(self.runs()), 2)

    def test_build_uses_preview_once_and_keeps_its_own_snapshot(self):
        from tuldok_project import local
        home = Path(local.home(json.loads((self.folder / 'tuldok.json').read_text())['id']))
        self.write_code('hold.py', (self.code / 'hold.py').read_text() + '# changed method\n')
        self.commit('A new implementation needs a run.')
        with patch.object(snapshot, 'extract_code', wraps=snapshot.extract_code) as extract:
            self.assertTrue(self.build(CONTROL)['ok'])
            self.assertEqual(extract.call_count, 1)
        self.assertFalse(any(p.is_dir() for p in (home / 'code-previews').iterdir()))
        durable = set((home / 'code').iterdir())
        self.write_code('unrelated.txt', 'unrelated')
        self.commit('Trigger another preview.')
        self.assertEqual(self.plan(CONTROL)['counts']['build'], 0)
        self.assertEqual(set((home / 'code').iterdir()), durable)

    def test_one_inspection_per_decision(self):
        with v1.Project(self.folder) as session, patch.object(builds, 'status', wraps=builds.status) as status, \
                patch.object(snapshot, '_materialize', wraps=snapshot._materialize) as archives:
            with patch.object(dependencies, 'capture', wraps=dependencies.capture) as capture, \
                    patch.object(store.Project, '_documents', side_effect=AssertionError('Read the inspection')), \
                    patch.object(builds, 'Inspection', wraps=builds.Inspection) as inspections:
                receipt = session.evidence([CONTROL], final=[FINAL])
                self.assertEqual(capture.call_count, 2)
                inspections.assert_called_once()
            self.assertEqual((status.call_count, archives.call_count), (1, 1))
            self.assertEqual(session.resume(receipt)['state'], 'matched')
            self.assertEqual((status.call_count, archives.call_count), (2, 2))
            self.assertEqual(status.call_args.kwargs['reproduction_targets'], [CONTROL])
            self.write_code('hold.py', '# pending change')
            with self.assertRaisesRegex(v1.Error, 'not committed'):
                session.resume(receipt)
        self.assertEqual(len(self.runs()), 2)

    def test_receipt_uses_the_verified_bytes_even_if_a_file_changes_after_status(self):
        path = Path(self.products(CONTROL)[0]['directory'], 'times.json')
        before = hashlib.sha256(path.read_bytes()).hexdigest()
        status = builds.status

        def replace_after_check(*args, **kwargs):
            checked = status(*args, **kwargs)
            path.write_text('case 9999')
            return checked

        with v1.Project(self.folder) as client:
            with patch.object(builds, 'status', side_effect=replace_after_check):
                saved = client.evidence([CONTROL])
            self.assertEqual(saved['runs'][CONTROL]['files']['times'], before)
            damaged = client.resume(saved)
            self.assertEqual(damaged['state'], 'needs-build')
            self.assertEqual(damaged['plan']['counts']['build'], 1)
            self.assertEqual(damaged['files'], [])

    def test_replay_does_not_lookup_the_same_output_digest_twice(self):
        path = Path(self.products(CONTROL)[0]['directory'], 'times.json')
        with v1.Project(self.folder) as client, patch.object(integrity, 'file_digest', wraps=integrity.file_digest) as read:
            saved = client.evidence([CONTROL])
            self.assertEqual(sum(Path(c.args[0]) == path for c in read.call_args_list), 1)
            read.reset_mock()
            self.assertEqual(client.resume(saved)['state'], 'matched')
            self.assertEqual(sum(Path(c.args[0]) == path for c in read.call_args_list), 1)

    def test_checkout_changes_while_checks_are_running(self):
        original = builds.status

        def status_then_edit(*args, **kwargs):
            inspected = original(*args, **kwargs)
            self.write_code('hold.py', '# change during inspection')
            return inspected

        with v1.Project(self.folder) as session, patch.object(builds, 'status', side_effect=status_then_edit):
            with self.assertRaisesRegex(v1.Error, 'not committed'):
                session.evidence([CONTROL], final=[FINAL])
        self.assertEqual(len(self.runs()), 2)

    def test_only_final_depends_on_validation(self):
        self.edit(FINAL, lambda doc: doc['run'].update(inputs={'prior': {'from': CONTROL, 'output': 'times'}}))
        self.commit('Share the validation dependency.')
        self.assertTrue(self.build(FINAL)['ok'])
        with v1.Project(self.folder) as session:
            receipt = session.evidence([CONTROL], final=[FINAL])
            self.assertEqual(session.resume(receipt, include_final=True)['state'], 'matched')
        self.edit(FINAL, lambda doc: doc.update(title='A different final definition'))
        self.commit('Change only the final definition.')
        with v1.Project(self.folder) as session:
            self.assertEqual(session.resume(receipt)['state'], 'matched')
            with self.assertRaisesRegex(v1.Error, 'inputs changed'):
                session.resume(receipt, include_final=True)

    def test_receipt_matches_python_and_selects_validation_first(self):
        receipt = self.handoff()
        with v1.Project(self.folder) as session:
            self.assertEqual(receipt, session.evidence([CONTROL], final=[FINAL]))
            checked = session.resume(receipt)
            self.assertEqual(checked['state'], 'matched')
            self.assertEqual(checked['plan']['targets'], [CONTROL])
            self.assertEqual(checked['plan']['counts']['build'], 0)
            self.assertEqual(Path(checked['files'][0]['path']).read_text(), 'case 1095')
            item, = checked['files']
            selected = receipt['runs'][CONTROL]
            self.assertEqual(item['original'], dict(source='receipt', path=None, run=selected['run'],
                                                    commit=selected['commit']))
            self.assertEqual(item['commit'], selected['commit'])
            shown = run('resume', self.folder, self.receipt).stdout
            self.assertIn('Receipt run ' + selected['run'], shown)
            self.assertIn('Same SHA-256 ' + item['expected'], shown)
            self.assertNotIn(receipt['runs'][FINAL]['run'], shown)
            self.assertIn('Check the scientific claim separately', shown)
            self.assertEqual(len(session.resume(receipt, include_final=True)['files']), 2)
        self.assertEqual(len(self.runs()), 2)

    def test_receipt_identity_is_separate_from_matching_file_contents(self):
        saved = self.handoff()
        record = saved['runs'][CONTROL]
        with v1.Project(self.folder) as client:
            file, = client.resume(saved)['files']
            self.assertEqual(file['producer'], 'cited-run')
            self.assertIn('Cited run', run('resume', self.folder, self.receipt).stdout)
            record['commit'] = '0' * 40
            with self.assertRaisesRegex(v1.Error, 'commit'):
                client.resume(saved)
            record['run'] = 'a' * 32
            other, = client.resume(saved)['files']
            self.assertEqual(other['producer'], 'different-run')
            self.assertEqual(other['state'], 'matched')
            self.receipt.write_text(json.dumps(saved))
            text = run('resume', self.folder, self.receipt).stdout
            self.assertIn('Different run', text)
            self.assertIn('independent reproduction', text)
            record['files']['times'] = '0' * 64
            changed, = client.resume(saved)['files']
            self.assertEqual(changed['producer'], 'different-run')
            self.assertEqual(changed['state'], 'different')

    def test_whole_receipt_check_and_exact_read_only_next_command(self):
        saved = self.handoff()
        self.receipt = self.root / "Alice's study; echo bad.json"
        self.receipt.write_text(json.dumps(saved))
        self.commit('Keep a second receipt with punctuation.')
        args = ['resume', str(self.folder), str(self.receipt)]
        command = shlex.join(['tu', *args, '--include-final'])
        summary = run(*args, '--summary', database=False).stdout
        self.assertIn(command, summary.splitlines())
        self.assertIn('Closed input declines', summary)
        self.assertNotIn('input fingerprint matched', summary)
        with v1.Project(self.folder) as client:
            partial = client.resume(saved)
            self.assertEqual(client.resume(saved, table={'saved': 'if-present'}), partial)
            self.assertEqual(client.resume(saved, report=True), partial)
            self.assertEqual(client.resume(saved, report=True, include_final=True),
                             client.resume(saved, include_final=True))
            with self.assertRaises(v1.Error):
                client.resume(saved, table={'saved': 'if-present'}, include_final=True)
            self.assertEqual(partial['receipt_check'], dict(all_files_matched=False,
                                                           inputs_sha256=saved['validation_inputs']))
            self.assertTrue(client.resume(client.evidence([CONTROL]))['receipt_check']['all_files_matched'])
            wrong = json.loads(json.dumps(saved))
            wrong['runs'][FINAL]['files']['times'] = '0' * 64
            self.assertFalse(client.resume(wrong, include_final=True)['receipt_check']['all_files_matched'])
        selected = run(*args, '--build', '--yes').stdout
        self.assertIn('Partial replay', selected)
        self.assertIn(command, selected.splitlines())
        self.assertIn(saved['validation_inputs'], selected)
        self.assertEqual([line for line in selected.splitlines() if line.startswith('tu resume ')], [command])
        full = run(*shlex.split(command)[1:])
        self.assertEqual(full.returncode, 0, full.stderr)
        self.assertIn('All declared files matched', full.stdout)
        self.assertNotIn('Partial replay', full.stdout)
        checked = json.loads(run(*args, '--include-final', '--json').stdout)
        self.assertEqual(checked['receipt_check'], dict(all_files_matched=True, inputs_sha256=saved['all_inputs']))
        self.assertEqual(len(self.runs()), 2)

    def test_summary_and_replay_refuse_missing_or_unselected_citations(self):
        saved = self.handoff()
        runs = saved['runs']
        for bad in ({CONTROL: runs[CONTROL]}, {**runs, 'steps/extra': runs[FINAL]}):
            with self.subTest(keys=list(bad)):
                modified = dict(saved, runs=bad)
                self.receipt.write_text(json.dumps(modified))
                with self.assertRaises(v1.Error) as offline:
                    v1.read_receipt(self.folder, self.receipt)
                with v1.Project(self.folder) as client, self.assertRaises(v1.Error) as checked:
                    client.resume(modified)
                self.assertEqual(checked.exception.code, 'invalid')
                self.assertEqual(str(offline.exception), str(checked.exception))

    def test_coverage_distinguishes_omitted_absent_and_different_final(self):
        receipt = self.handoff()
        with v1.Project(self.folder) as client:
            selected = client.resume(receipt)
            self.assertEqual(selected['coverage'], dict(validation='matched', final='omitted'))
            self.assertEqual(client.resume(client.evidence([CONTROL]), include_final=True)['coverage'],
                             dict(validation='matched', final='undeclared'))
            self.assertEqual(client.resume(receipt, include_final=True)['coverage'],
                             dict(validation='matched', final='matched'))
            receipt['runs'][FINAL]['files']['times'] = '0' * 64
            changed = client.resume(receipt, include_final=True)
            self.assertEqual(changed['coverage'], dict(validation='matched', final='different'))
            self.assertEqual(changed['state'], 'different')
            receipt = client.evidence([CONTROL], final=[FINAL])
            receipt['runs'][CONTROL]['files']['times'] = '0' * 64
            self.assertEqual(client.resume(receipt, include_final=True)['coverage'],
                             dict(validation='different', final='matched'))
        args = ('resume', self.folder, self.receipt)
        self.assertEqual(json.loads(run(*args, '--json').stdout)['coverage'], selected['coverage'])
        self.assertIn('Final omitted', run(*args).stdout)
        self.assertIn('Final matched', run(*args, '--include-final').stdout)
        self.assertEqual(len(self.runs()), 2)

    def test_missing_product_decline_rebuild_and_no_repeat(self):
        self.handoff()
        for product in self.products():
            Path(product['directory'], 'times.json').write_bytes(b'case 1096')
        args = ('resume', self.folder, self.receipt)
        peek = run(*args, '--json')
        self.assertEqual(json.loads(peek.stdout)['state'], 'needs-build')
        self.assertEqual(json.loads(peek.stdout)['coverage'], dict(validation='unchecked', final='omitted'))
        both = run(*args, '--include-final', '--json')
        self.assertEqual(json.loads(both.stdout)['coverage'], dict(validation='unchecked', final='unchecked'))
        self.assertFalse(json.loads(both.stdout)['receipt_check']['all_files_matched'])
        preview = run(*args)
        self.assertIn('No files compared', preview.stdout)
        self.assertLess(preview.stdout.index('Closed input declines'), preview.stdout.index('command ['))
        self.assertEqual(preview.stdout.count('--yes'), 1)
        self.assertIn('tu experiment LABEL', preview.stdout)
        self.assertIn('--yes', preview.stdout)
        self.assertIn('authorized', preview.stdout)
        closed = run(*args, '--build', stdin='')
        self.assertEqual(closed.returncode, 1)
        self.assertIn('Standard input ended before confirmation', closed.stderr)
        self.assertIn('--yes', closed.stderr)
        self.assertIn('authorized', closed.stderr)
        declined = run(*args, '--build', stdin='n\n')
        self.assertEqual(declined.returncode, 1, declined.stderr)
        self.assertNotIn('Standard input ended', declined.stderr)
        self.assertNotIn('--yes', declined.stderr + declined.stdout)
        self.assertEqual(len(self.runs()), 2)
        first = run(*args, '--build', '--yes')
        self.assertEqual(first.returncode, 0, first.stderr)
        self.assertNotIn('No command was run', first.stdout)
        self.assertIn('File comparison matched', first.stdout)
        self.assertNotIn('Closed input declines', first.stdout)
        self.assertIn('tu experiment LABEL', first.stdout)
        self.assertEqual(len(self.runs(FINAL)), 1)
        for _ in range(2):
            repeat = run(*args, '--include-final', '--build', '--yes')
            self.assertEqual(repeat.returncode, 0, repeat.stderr)
        self.assertIn('No build needed for these 2 targets.', ' '.join(repeat.stdout.split()))
        self.assertIn('File comparison matched', repeat.stdout)
        self.assertNotIn('--yes', repeat.stdout)
        self.assertEqual(len(self.runs()), 4)

    def test_changed_source_refused_before_build(self):
        self.handoff()
        self.write_code('hold.py', 'raise AssertionError()')
        self.commit('A different experiment.')
        result = run('resume', self.folder, self.receipt, '--include-final', '--build', '--yes')
        self.assertIn('changed', result.stderr)
        self.assertEqual(len(self.runs()), 2)

    def test_mismatched_digest_and_malformed_receipt(self):
        receipt = self.handoff()
        with v1.Project(self.folder) as session:
            receipt['runs'][CONTROL]['files']['times'] = '0' * 64
            self.assertEqual(session.resume(receipt)['state'], 'different')
            receipt['final'] = [CONTROL]
            with self.assertRaises(v1.Error):
                session.resume(receipt)
        self.receipt.write_text('{"format":1,"format":1}')
        error = run('resume', self.folder, self.receipt, '--build', '--yes')
        self.assertEqual(error.returncode, 1)
        self.assertNotIn('Traceback', error.stderr)
        self.assertEqual(len(self.runs()), 2)

    def test_no_evidence_for_scratch_or_unbuilt_products(self):
        self.write_code('hold.py', (self.code / 'hold.py').read_text() + '# exploratory change\n')
        self.assertTrue(self.build(CONTROL, scratch=True)['ok'])
        self.commit('Select the exploratory method.')
        with v1.Project(self.folder) as session, self.assertRaisesRegex(v1.Error, 'recovery'):
            session.evidence([CONTROL])

    def test_handoff_and_preview_offer_the_same_independent_validation_paths(self):
        self.build_all()
        target = 'benchmarks/score'
        rule = dict(benchmark='score', subject='zero', metric='error', above=0)
        before = self.runs()
        with v1.Project(self.folder) as client:
            original = client.evidence([target], count_above=[rule])
            note = client.handoff([target], count_above=[rule])
            self.assertEqual(replay.read_handoff(original['project'], note)[0], original)
        self.assertLess(note.index('tu experiment LABEL'), note.index('<!-- tuldok-counts-v1 -->'))
        self.receipt.write_text(note)
        preview = run('resume', self.folder, self.receipt)
        self.assertEqual(preview.returncode, 0, preview.stderr)
        for text in (note, preview.stdout):
            self.assertEqual(text.count('tu experiment LABEL'), 1)
            self.assertIn('NAME/model.py', text)
            self.assertIn('NAME/test_model.py', text)
            self.assertIn('NAME/README.md', text)
            self.assertIn('tu vary PROJECT benchmarks/PARENT NAME --module NAME.model --preview', text)
            self.assertLess(text.index('Write the evaluator'), text.index('tu vary PROJECT'))
            self.assertIn('--description', text)
            self.assertIn("--replace 'OLD={benchmark.name}'", text)
            self.assertNotIn('--script alternative.py', text)
        self.assertEqual(self.runs(), before)
        self.assertFalse(list(self.code.glob('exp_*')))

    def test_record_and_recheck_a_count_without_published_criteria(self):
        self.build_all()
        target = 'benchmarks/score'
        rule = dict(benchmark='score', subject='zero', metric='error', above=0)
        count = dict(**rule, count=6, cases=6)
        with v1.Project(self.folder) as client:
            saved = client.evidence([CONTROL], final=[target], count_above=[rule])
            self.assertEqual(saved['counts'], [count])
            request = ('--validation', CONTROL, '--final', target, '--count-above', 'score', 'zero', 'error', '0')
            capture = run('evidence', self.folder, *request)
            self.assertEqual(capture.returncode, 0, capture.stderr)
            self.assertEqual(json.loads(capture.stdout), saved)
            self.assertEqual(run('evidence', self.folder, *request[:-1], 'inf').returncode, 1)
            drafted = run('handoff', self.folder, *request)
            self.assertEqual(drafted.returncode, 0, drafted.stderr)
            note = client.handoff([CONTROL], final=[target], count_above=[rule])
            self.assertEqual(drafted.stdout, note)
            self.assertLess(note.index('Validation alone'), note.index('### Inspect validation'))
            self.assertIn('| Final | `score` | `zero` | `error` | 0 | 6/6 |', note)
            self.assertIn('unrounded', note)
            self.assertIn('tu experiment LABEL', note)
            self.assertIn('--script alternative.py', note)
            self.assertNotIn('benchmarks/PARENT', note)
            self.assertIn('--json --observations', note)
            hint = run('build', self.folder, target).stdout
            self.assertIn('tu handoff --help', hint)
            self.assertIn('unrounded', hint)
            self.assertNotIn('tu handoff --help', run('build', self.folder, CONTROL).stdout)
            partial = client.resume(note)
            self.assertEqual(partial['count_checks'][0]['state'], 'omitted')
            self.assertNotIn('matched_observation_rows', partial['receipt_check'])
            start = note.index('<!-- tuldok-counts-v1 -->')
            end = note.index('<!-- /tuldok-counts-v1 -->') + len('<!-- /tuldok-counts-v1 -->')
            self.assertEqual(client.resume(note[:start] + note[end:])['state'], 'matched')
            for damaged in (note.replace('6/6', '5/6'), note + note[start:end],
                            note.replace('<!-- tuldok-counts-v1 -->', '')):
                with self.assertRaisesRegex(v1.Error, 'count table'):
                    client.resume(damaged)
            self.receipt.write_text(note.replace('6/6', '5/6'))
            self.assertEqual(run('resume', self.folder, self.receipt, '--summary').returncode, 1)
            good = client.resume(note, include_final=True)
            self.assertEqual(good['assessments'], [])
            self.assertEqual(good['receipt_check']['matched_observation_rows'], 24)
            check = dict(recorded=count, state='matched', measured=dict(count=6, cases=6))
            self.assertEqual(good['count_checks'], [check])
            self.receipt.write_text(json.dumps(saved))
            self.assertIn('6/6', run('resume', self.folder, self.receipt, '--summary').stdout)
            for change in (dict(count=5), dict(cases=7)):
                wrong = dict(saved, counts=[dict(count, **change)])
                result = client.resume(wrong, include_final=True)
                self.assertTrue(result['receipt_check']['all_files_matched'])
                self.assertEqual(result['count_checks'][0]['state'], 'different')
                self.receipt.write_text(json.dumps(wrong))
                cmd = run('resume', self.folder, self.receipt, '--include-final')
                self.assertEqual(cmd.returncode, 1, cmd.stderr)
                self.assertIn('measured 6/6', cmd.stdout)
            for invalid in ([rule, rule], [dict(rule, subject='unknown')], [dict(rule, metric='missing')],
                            [dict(rule, benchmark='absent')], [dict(rule, above=True)]):
                with self.assertRaises(v1.Error):
                    client.evidence([target], count_above=invalid)
            with self.assertRaises(v1.Error):
                client.resume(dict(saved, counts=[count, dict(count, count=5)]))
            saved['runs'][target + '#zero']['files']['results'] = '0' * 64
            unchecked = client.resume(saved, include_final=True)['count_checks'][0]
            self.assertEqual(unchecked, dict(recorded=count, state='unchecked', measured=None))

    def test_final_assessment_requires_explicit_selection(self):
        self.edit('benchmarks/score', lambda doc: doc.update(assessment={
            'tolerances': {'error': {'absolute': 0, 'relative': 0}}}))
        self.commit('A statistical check for final results only.')
        self.build_all()
        with v1.Project(self.folder) as session:
            saved = session.evidence([CONTROL], final=['benchmarks/score'])
            self.assertEqual(session.resume(saved)['assessments'], [])
            self.assertEqual(session.resume(saved, include_final=True)['assessments'],
                             [session.call('assess', benchmark='score')])

    def test_observations_travel_only_in_a_matched_local_inspection(self):
        self.build_all()
        before = self.runs()
        with v1.Project(self.folder) as session:
            receipt = session.evidence([CONTROL], final=['benchmarks/score'])
            self.receipt.write_text(json.dumps(receipt))
            ordinary = session.resume(receipt, include_final=True)
            self.assertFalse(any('values' in item for item in ordinary['files']))
            partial = session.resume(receipt, observations=True)
            self.assertEqual(partial['coverage']['final'], 'omitted')
            self.assertFalse(any('values' in item for item in partial['files']))
            with patch.object(store.Project, 'result_values', side_effect=AssertionError('second read')):
                report = session.resume(receipt, include_final=True, observations=True)
            expected = {}
            for item in report['files']:
                if item['comparison'] == 'bytes':
                    self.assertNotIn('values', item)
                else:
                    expected[item['subject']] = json.loads(Path(item['path']).read_bytes())['values']
                    self.assertEqual(item['values'], expected[item['subject']])
            self.assertEqual(set(expected), {'zero', 'fit-a'})
            for option in [dict(followup=1), dict(table={'saved': True})]:
                with self.assertRaises(v1.Error):
                    session.resume(receipt, observations=True, **option)
            size = sum(Path(f['path']).stat().st_size for f in report['files'] if f['subject'])
            with patch.object(replay, 'OBSERVATION_BYTES', size - 1):
                with self.assertRaisesRegex(v1.Error, 'without observations'):
                    session.resume(receipt, include_final=True, observations=True)
                self.assertEqual(session.resume(receipt, include_final=True)['state'], 'matched')
            receipt['runs']['benchmarks/score#zero']['files']['results'] = 'e' * 64
            mismatch = session.resume(receipt, include_final=True, observations=True)
            self.assertEqual(mismatch['state'], 'different')
            self.assertFalse(any('values' in item for item in mismatch['files']))
        args = ['resume', self.folder, self.receipt, '--observations']
        for options in [[], ['--build'], ['--summary', '--json']]:
            self.assertEqual(run(*args, *options).returncode, 2)
        got = run(*args, '--json', '--include-final')
        self.assertEqual(got.returncode, 0, got.stderr)
        files = json.loads(got.stdout)['files']
        self.assertEqual({f['subject']: f['values'] for f in files if f['subject']}, expected)
        self.assertEqual(self.runs(), before)

    def test_all_benchmark_subjects_including_control_are_required(self):
        self.build_all()
        with v1.Project(self.folder) as session:
            receipt = session.evidence(['benchmarks/score'])
            self.assertEqual(set(receipt['runs']), {'benchmarks/score#fit-a', 'benchmarks/score#zero'})
            result = session.resume(receipt)
            self.assertEqual(result['state'], 'matched')
            self.assertEqual(result['assessments'], [])
            self.assertEqual({row['subject'] for row in result['files']}, {'fit-a', 'zero'})
            self.assertEqual({row['producer'] for row in result['files']}, {'cited-run'})
            mixed = json.loads(json.dumps(receipt))
            mixed['runs']['benchmarks/score#zero']['run'] = '0' * 32
            checked = session.resume(mixed)
            self.assertEqual({r['subject']: r['producer'] for r in checked['files']},
                             {'fit-a': 'cited-run', 'zero': 'different-run'})
            row = result['files'][0]
            self.assertEqual(row['comparison'], 'observations')
            self.receipt.write_text(json.dumps(receipt))
            shown = run('resume', self.folder, self.receipt).stdout
            self.assertIn('Observations', shown)
            self.assertIn('excluding commit and produced', shown)
            self.assertNotIn('File bytes', shown)
            self.assertIn('24 observation rows matched', shown)
            self.assertIn('--json --observations', shown)
            changed = json.loads(json.dumps(receipt))
            changed['runs']['benchmarks/score#zero']['files'][row['name']] = 'e' * 64
            mismatch = session.resume(changed)
            self.assertEqual(mismatch['state'], 'different')
            self.assertNotIn('matched_observation_rows', mismatch['receipt_check'])
            values = json.loads(Path(row['path']).read_bytes())
            values.update(commit='a' * 40, produced='2020-01-01')
            revised = self.temporary / 'revised.json'
            revised.write_text(json.dumps(values, indent=4))
            self.assertEqual(replay._observations(result_rows.ValuesSource(revised.read_bytes())), row['sha256'])
            values['values'][0]['value'] += 0.000001
            revised.write_text(json.dumps(values))
            self.assertNotEqual(replay._observations(result_rows.ValuesSource(revised.read_bytes())), row['sha256'])
            extra = dict(receipt['runs'])
            extra['benchmarks/score#unused'] = extra['benchmarks/score#zero']
            with self.assertRaisesRegex(v1.Error, 'score#unused'):
                session.resume(dict(receipt, runs=extra))
            del receipt['runs']['benchmarks/score#zero']
            with self.assertRaisesRegex(v1.Error, 'score#zero'):
                session.resume(receipt)

    def test_redirect_a_matched_benchmark_without_reselecting_its_evidence(self):
        source = (self.code / 'score.py').read_text()
        self.write_code('score.py', source.replace('time.perf_counter() - started', '0.125'))
        self.commit('Use repeatable timing observations for a replacement producer.')
        self.build_all()
        before = self.runs()
        target = 'benchmarks/score'
        rule = dict(benchmark='score', subject='zero', metric='error', above=0.524071)
        fields = dict(question='Better?', outcome='One miss', evidence='Zero control', limitation='Small',
                      next_experiment='Try a third fit')
        changed = dict(fields, next_experiment='Review the labels first')
        with v1.Project(self.folder) as client:
            original = client.handoff([target], study=fields, count_above=[rule], variables=['BANK'])
            with patch.object(builds, 'Inspection', wraps=builds.Inspection) as reads:
                checked = client.resume(original, report=True)
                reads.assert_called_once()
            review = checked['study_review']
            self.assertEqual(review['validation'], [target])
            self.assertNotIn(str(self.root), json.dumps(review))
            self.assertEqual(client.resume(original)['study_review'], review)
            plans = list({row['plan_id'] for row in before if row['reference'] == target})
            self.assertNotIn('study_review', client.resume(original, from_plans=plans))
            self.assertNotIn('study_review', client.resume(client.handoff([CONTROL], study=fields)))
            self.assertNotIn('study_review', client.resume(client.handoff([target], final=[CONTROL])))
            with patch.object(builds, 'Inspection', wraps=builds.Inspection) as reads:
                text = client.handoff(review=review, study=changed)
                reads.assert_called_once()
            self.assertEqual(text, client.handoff([target], study=changed, count_above=[rule], variables=['BANK']))
            self.assertEqual(client.resume(text)['files'], checked['files'])
            integral = client.handoff([target], study=fields, count_above=[dict(rule, above=1.0)])
            browser = client.resume(integral)['study_review']
            browser['count_above'][0]['above'] = 1  # JSON.stringify(1.0)
            self.assertEqual(client.resume(client.handoff(review=browser, study=changed))['study_review'], browser)
            wrong = client.evidence([target], count_above=[rule])
            wrong['counts'][0]['cases'] += 1
            document = case_notes.study_intro(wrong, fields, '.', {}, 'validation-case.md')
            result = client.resume('\n'.join(document + [replay.block(replay.FENCE, wrong)]))
            self.assertEqual(result['count_checks'][0]['state'], 'different')
            self.assertNotIn('study_review', result)
            self.receipt.write_text(original)
            result = run('resume', self.folder, self.receipt, '--json')
            self.assertEqual(json.loads(result.stdout)['study_review'], review)
            private = self.temporary / 'review.json'
            private.write_text(json.dumps(review))
            opts = [word for key, val in changed.items() for word in ('--' + key.replace('_', '-'), val)]
            command = run('handoff', self.folder, '--review', private, *opts)
            self.assertEqual(command.returncode, 0, command.stderr)
            self.assertEqual(command.stdout, text)
            self.assertEqual(before, self.runs())
            for overrides in [dict(checksum='0' * 64), dict(variables=[]), dict(count_above=[]),
                              dict(project='0' * 32), dict(validation=[CONTROL])]:
                with self.subTest(overrides=overrides), self.assertRaises(v1.Error):
                    client.handoff(review=dict(review, **overrides), study=changed)
            for options in [dict(variables=['OTHER']), dict(count_above=[rule]), dict(final=[CONTROL])]:
                with self.assertRaises(v1.Error):
                    client.handoff(review=review, study=changed, **options)
            path = Path(checked['files'][0]['path'])
            path.write_bytes(b'broken')
            self.assertNotIn('study_review', client.resume(original))
            with self.assertRaises(v1.Error):
                client.handoff(review=review, study=changed)
            self.build_all()
            refreshed = client.resume(original, report=True)
            self.assertEqual(refreshed['state'], 'matched')
            self.assertNotEqual(review, refreshed['study_review'])
            with self.assertRaisesRegex(v1.Error, 'changed'):
                client.handoff(review=review, study=changed)

    def test_benchmark_receipt_cannot_substitute_later_measurements(self):
        self.build_all()
        ref = 'benchmarks/score'
        with v1.Project(self.folder) as session:
            saved = session.evidence([ref])
            path = Path(session.resume(saved)['files'][0]['path'])
            values = json.loads(path.read_bytes())
            values['values'][0]['value'] += 1
            status = builds.status

            def change_after_check(*args, **kwargs):
                checked = status(*args, **kwargs)
                path.write_text(json.dumps(values))
                return checked

            with patch.object(builds, 'status', side_effect=change_after_check):
                self.assertEqual(session.evidence([ref]), saved)
            self.assertEqual(session.resume(saved)['state'], 'needs-build')

    def test_validation_cannot_consume_a_final_step(self):
        self.edit(CONTROL, lambda doc: doc['run'].update(inputs={'leak': {'from': FINAL, 'output': 'times'}}))
        self.commit('Create an unsafe data dependency.')
        with v1.Project(self.folder) as session, self.assertRaisesRegex(v1.Error, 'depends on a final'):
            session.evidence([CONTROL], final=[FINAL])

    def test_share_one_reviewable_file_across_callers(self):
        result = run('handoff', self.folder, '--validation', CONTROL, '--final', FINAL, '--variable', 'DATA')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertNotIn(str(self.root), result.stdout)
        self.assertIn('tu resume project HANDOFF.md --build --connect test-python="$CPU"', result.stdout)
        self.assertIn('--env DATA="${DATA:?}"', result.stdout)
        commands = [shlex.split(line) for line in result.stdout.splitlines() if line.startswith('tu resume ')]
        self.assertEqual(commands[0], ['tu', 'resume', 'project', 'HANDOFF.md'])
        self.assertEqual(commands[1], [*commands[0], '--build', '--connect', 'test-python=$CPU',
                                       '--env', 'DATA=${DATA:?}'])
        self.assertEqual(commands[2:], [[*commands[0], '--include-final']])
        self.assertNotIn('--include-final', commands[1])
        for ref in (CONTROL, FINAL, 'environments/test-python'):
            self.assertIn(f'`project/{ref}.json`', result.stdout)
        self.assertIn('before staging', result.stdout)
        self.assertIn('missed objective', result.stdout)
        self.assertIn('Closed input declines', result.stdout)
        self.assertNotIn('--yes', result.stdout)
        doc = '# No improvement\n\nRevisit controls.\n\n' + result.stdout
        path = self.root / 'HANDOFF.md'
        path.write_text(doc)
        self.commit('Explain the result and attach replay instructions.')
        with v1.Project(self.folder) as session:
            self.assertEqual(session.handoff([CONTROL], final=[FINAL], variables=['DATA']), result.stdout)
            checked = session.resume(doc)
            self.assertEqual(checked['plan']['targets'], [CONTROL])
            self.assertEqual(checked['state'], 'matched')
            self.assertEqual(session.resume(doc, include_final=True)['state'], 'matched')
            self.assertIn(checked['files'][0]['run'], doc)
        self.assertEqual(run('resume', self.folder, path, '--build', '--yes').returncode, 0)
        self.assertEqual(len(self.runs()), 2)

    def test_validation_study_uses_one_receipt_for_discovery_and_replay(self):
        from tuldok_project import desktop_git, folder
        study = dict(question='Did it improve?', outcome='One miss.', evidence='See prior.md',
                     limitation='One split.', next_experiment='Check other inputs.')
        args = ['handoff', self.folder, '--validation', CONTROL, '--variable', 'DATA']
        for name, value in study.items():
            args.extend(['--' + name.replace('_', '-'), value])
        result = run(*args)
        self.assertEqual(result.returncode, 0, result.stderr)
        note = result.stdout
        self.assertEqual(note.count(replay.FENCE), 1)
        self.assertIn('tu resume project project/notes/validation-case.md', note)
        self.assertNotIn('HANDOFF.md', note)
        self.assertNotIn(str(self.root), note)
        path = self.folder / 'notes/validation-case.md'
        path.parent.mkdir(exist_ok=True)
        path.write_text(note)
        self.commit('Save a decision for ordinary JSON outputs.')
        with v1.Project(self.folder) as client:
            self.assertEqual(client.handoff([CONTROL], variables=['DATA'], study=study), note)
            with patch.object(folder, 'read_note', wraps=folder.read_note) as reads, \
                    patch.object(builds, 'Inspection', side_effect=AssertionError):
                record = client.saved_case()
                reads.assert_called_once()
            self.assertIsNone(record['decision'])
            found = record['study']
            self.assertEqual(found['state'], 'unchecked')
            self.assertEqual(found['validation'], [CONTROL])
            self.assertEqual(found['prerequisites'], dict(DATA='author'))
            summary = run('saved-case', self.folder, '--summary', database=False).stdout
            self.assertIn('DATA', summary)
            self.assertIn('Tuldok has no digest', summary)
            self.assertIn('File comparison only', summary)
            self.assertNotIn('--view', summary)
            self.assertIn('local input DATA', ' '.join(desktop_git.sharing_review(self.folder)[1]))
            self.assertEqual(client.resume(note)['plan']['prerequisites'], found['prerequisites'])
            self.assertNotIn('comparison', found)
            self.assertEqual({k: found[k] for k in study}, study)
            self.assertEqual(record, v1.read_decision(self.folder))
            self.assertTrue(all(x in summary for x in study.values()))
            self.assertNotIn('--build', summary)
            preview = shlex.split(summary.splitlines()[-1])
            self.assertEqual(preview, ['tu', 'resume', str(self.folder), str(path)])
            self.assertIn('File comparison matched', run(*preview[1:]).stdout)
            with patch.object(integrity, 'verified_files', wraps=integrity.verified_files) as reads:
                checked = client.saved_case(check=found['checksum'])['study']
                self.assertEqual(reads.call_count, 1)
            self.assertEqual(checked['state'], 'unchecked')
            self.assertEqual(checked['comparison']['state'], 'matched')
            self.assertEqual(checked['comparison']['files'], client.resume(note)['files'])
            self.assertTrue(any('omits cited revisions' in w for w in
                                desktop_git.sharing_review(self.folder, current_only=True)[1]))
            with self.assertRaises(v1.Error):
                client.saved_case(check=found['checksum'], followup=1)
            changed = client.handoff([CONTROL], study=dict(study, outcome='Updated.'))
            path.write_text(changed)
            with patch.object(builds, 'Inspection', side_effect=AssertionError), self.assertRaises(v1.Error) as stale:
                client.saved_case(check=found['checksum'])
            self.assertEqual(stale.exception.code, 'stale')
            path.write_text(note)
            Path(self.products(CONTROL)[0]['directory'], 'times.json').write_text('damaged')
            self.assertEqual(client.saved_case(check=found['checksum'])['study']['comparison']['state'], 'needs-build')
        self.assertEqual(len(self.runs()), 2)

    def test_prerequisites_cannot_override_the_plan_or_be_injected_into_commands(self):
        from tuldok_project import case_notes
        study = dict(question='Ready?', outcome='Yes', evidence='One file',
                     limitation='One split', next_experiment='Repeat')
        with v1.Project(self.folder) as client:
            plain = client.handoff([CONTROL], study=study)
            note = client.handoff([CONTROL], variables=['DATA', 'DATA'], study=study)
            self.assertNotIn('prerequisites', client.resume(plain)['plan'])
            self.assertNotIn('run.local_inputs', note)
            self.assertEqual(note.count('--env DATA="${DATA:?}"'), 1)
            receipt = client.evidence([CONTROL])
            parent = case_notes._entry(receipt, study)['checksum']

            def attach(content):
                return plain + replay.block(case_notes.INPUT_FENCE, case_notes._entry(parent, content))

            for bad in [note.replace('"author"', '"file"'), attach({'variables': {'DATA=x': 'author'}}),
                        attach({'variables': {'DATA': 'unsafe'}}), attach({'variables': {}, 'note': 'unknown'}),
                        note + replay.block(case_notes.INPUT_FENCE, {})]:
                with self.assertRaises(v1.Error):
                    client.resume(bad)
            with self.assertRaisesRegex(v1.Error, 'prerequisites'):
                client.resume(attach({'variables': {'DATA': 'file'}}))
            path = self.folder / 'notes/validation-case.md'
            path.parent.mkdir(exist_ok=True)
            path.write_text(note)
            checksum = client.saved_case()['study']['checksum']
            path.write_text(plain)
            with self.assertRaisesRegex(v1.Error, 'changed'):
                client.saved_case(check=checksum)

    def test_study_refuses_final_work_mixed_notes_and_substituted_text(self):
        study = dict(question='Test?', outcome='One observation', evidence='See prior.md',
                     limitation='Small', next_experiment='Repeat')
        with v1.Project(self.folder) as client:
            with self.assertRaises(v1.Error):
                client.handoff([CONTROL], final=[FINAL], study=study)
            with self.assertRaises(v1.Error):
                client.handoff([CONTROL], study=dict(study, outcome='  '))
            note = client.handoff([CONTROL], study=study)
            path = self.folder / 'notes/validation-case.md'
            path.parent.mkdir(exist_ok=True)
            for wrong in [note.replace('One observation', 'Rewritten'), note + note,
                          note + replay.block('```tuldok-case-v1', {}), note + replay.block('```tuldok-followup-v1', {})]:
                path.write_text(wrong)
                with self.assertRaises(v1.Error):
                    client.saved_case()
                with self.assertRaises(v1.Error):
                    client.resume(wrong)
            with self.assertRaises(v1.Error):
                client.open_case_note(note)
            path.write_text('Mention ```tuldok-study-v1 in prose without a valid decision.')
            with self.assertRaises(v1.Error):
                client.saved_case()
        self.assertEqual(len(self.runs()), 2)

    def test_handoff_paths_stay_relative_to_the_git_root(self):
        with self.opened() as project:
            capture = replay.capture_evidence(project, [CONTROL], [])
            for prefix, argument, path in [('', '.', 'steps/'), ('lab/study', 'lab/study', 'lab/study/steps/'),
                                           ('unusual $(exit)', '"$PROJECT"', '$PROJECT/steps/')]:
                with self.subTest(prefix=prefix), patch.object(replay, 'capture_evidence', return_value=capture), \
                        patch.object(snapshot, '_repository', return_value=(str(self.root), prefix)):
                    note = replay.handoff(project, [CONTROL], [])['markdown']
                    self.assertEqual(note.count(f'tu resume {argument} HANDOFF.md'), 2)
                    self.assertIn(f'`{path}gpu-one.json`', note)
                    self.assertNotIn('$(exit)', note)
                    self.assertNotIn('--include-final', note)
                    study = dict(question='What?', outcome='Same.', evidence='See table.',
                                 limitation='One run.', next_experiment='Repeat.')
                    handoff = replay.handoff(project, [CONTROL], [], study=study)['markdown']
                    self.assertIn(f'tu resume {argument} {argument}/notes/validation-case.md', handoff)
                    self.assertNotIn('$(exit)', handoff)

    def test_staged_handoff_requires_commit_and_keeps_the_old_receipt_valid(self):
        with v1.Project(self.folder) as session:
            text = session.handoff([CONTROL])
        path = self.code / 'HANDOFF.md'
        path.write_text(text)
        self.git('add', 'code/HANDOFF.md')
        with v1.Project(self.folder) as session, self.assertRaisesRegex(v1.Error, 'commit') as caught:
            session.resume(text)
        self.assertEqual(caught.exception.code, 'dirty')
        self.assertEqual(caught.exception.files, ['HANDOFF.md'])
        refused = run('resume', self.folder, path, '--build', '--yes')
        self.assertEqual(refused.returncode, 1)
        self.assertIn(str(caught.exception), refused.stderr)
        self.assertNotIn('scratch', refused.stderr)
        self.commit('Save a reviewed note.')
        self.assertEqual(run('resume', self.folder, path).returncode, 0)
        self.assertEqual(len(self.runs()), 2)

    def test_prose_cannot_enable_final_or_run_commands(self):
        marker = self.root / 'unexpected'
        with v1.Project(self.folder) as session:
            note = session.handoff([CONTROL], final=[FINAL])
            doc = f'--include-final --yes\n```sh\ntouch {marker}\n```\n' + note
            self.assertEqual(session.resume(doc)['plan']['targets'], [CONTROL])
            for malformed in (note + note, note.split('```tuldok-replay-v1')[0], note.rsplit('```', 1)[0]):
                with self.assertRaises(v1.Error):
                    session.resume(malformed)
            with self.assertRaises(v1.Error):
                session.handoff([CONTROL], variables=['DATA=$(id)'])
            with self.assertRaises(v1.Error):
                session.resume('é' * (128 * 1024) + note)
            with self.assertRaises(v1.Error):
                session.resume(note.replace('tuldok_replay_v1', 'unknown_format'))
        self.assertFalse(marker.exists())
        self.assertEqual(len(self.runs()), 2)

    def test_owner_connects_without_replacing_a_binding(self):
        from tuldok_project import environments
        self.handoff()
        with self.opened() as project:
            environments.disconnect(project, 'environments/test-python')
        cmd = ('resume', self.folder, self.receipt, '--connect', 'test-python=' + sys.executable)
        rejected = run(*cmd, '--env', 'DATA=private-input')
        self.assertEqual(rejected.returncode, 2)
        self.assertIn('preview', rejected.stderr)
        self.assertNotIn('private-input', rejected.stderr)
        malformed = self.root / 'bad.md'
        malformed.write_text('# No receipt')
        self.assertEqual(run('resume', self.folder, malformed, '--connect', cmd[-1], '--build').returncode, 1)
        with self.opened() as project:
            self.assertIsNone(environments.show(project, 'test-python')['interpreter'])
        self.assertEqual(run(*cmd, '--build', '--yes').returncode, 0)
        conflict = run(*cmd[:-1], 'test-python=/another/python', '--build', '--yes')
        self.assertIn('another interpreter', conflict.stderr)
        self.assertEqual(len(self.runs()), 2)
