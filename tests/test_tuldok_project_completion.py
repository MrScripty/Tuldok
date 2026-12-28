"""A running command owns a result even if an unrelated draft cannot be imported."""
from contextlib import contextmanager
from pathlib import Path
from unittest import mock

from test_tuldok_project_build_requests import AGENT, RequestCase
from tuldok_project import build_requests, builds, store

DATA = 'datasets/numbers'
FIT = 'recipes/fit-a'
SCORE = 'benchmarks/score'


class Completion(RequestCase):
    def run_across_edit(self, reference, edit):
        script = {DATA: 'make_data', FIT: 'train', SCORE: 'score'}[reference]
        unrelated = 'score.py' if reference == FIT else 'next_experiment.py'
        if reference == SCORE:
            self.edit(SCORE, lambda doc: doc.update(subjects=doc['subjects'][:1]))
        if reference != FIT:
            self.write_code(unrelated, '# initial draft\n')
        self.edit(reference, lambda doc: doc['run'].update(env={'BUILDABLE_HOLD': f'{script}:{self.hold}'}))
        self.commit('Pause the selected command')
        if reference != DATA:
            self.build(DATA if reference == FIT else FIT)
        served = self.service()
        asked = self.call(served, 'request_build', {'targets': [reference]}, actor=AGENT)
        self.call(served, 'approve_build', {'request': asked['id']})
        self.wait_until(lambda: (self.hold / 'started').exists())
        try:
            before, = self.runs(reference)
            self.write_code(unrelated, '# revised draft\n')
            if edit == 'stage':
                self.git('add', 'code/' + unrelated)
            elif edit == 'commit':
                self.commit('Revise an unrelated script')
        finally:
            (self.hold / 'release').touch()
        done = self.wait_for(asked['id'])
        self.assertEqual(done['state'], 'succeeded', done['problem'])
        after, = self.runs(reference)
        self.assertEqual(after['commit'], before['commit'])
        self.assertEqual(self.products(reference)[0]['run_id'], before['id'])
        self.assertEqual(self.plan(reference)['counts']['build'], 0)
        self.assertEqual((self.code / unrelated).read_text(), '# revised draft\n')
        if reference == SCORE:
            with self.opened() as project:
                result, = project.result_summaries('score', metric='error')
                self.assertEqual((result.row.subject, result.row.count, result.origin), ('fit-a', 6, 'values'))

    def test_fit_survives_unrelated_dirty_file(self):
        self.run_across_edit(FIT, 'dirty')

    def test_fit_survives_unrelated_staged_file(self):
        self.run_across_edit(FIT, 'stage')

    def test_fit_survives_unrelated_commit(self):
        self.run_across_edit(FIT, 'commit')

    def test_dataset_survives_unrelated_dirty_file(self):
        self.run_across_edit(DATA, 'dirty')

    def test_dataset_survives_unrelated_staged_file(self):
        self.run_across_edit(DATA, 'stage')

    def test_dataset_survives_unrelated_commit(self):
        self.run_across_edit(DATA, 'commit')

    def test_evaluation_survives_unrelated_dirty_file(self):
        self.run_across_edit(SCORE, 'dirty')

    def test_evaluation_survives_unrelated_staged_file(self):
        self.run_across_edit(SCORE, 'stage')

    def test_evaluation_survives_unrelated_commit(self):
        self.run_across_edit(SCORE, 'commit')

    def test_next_subject_requires_fresh_approval_after_an_unrelated_edit(self):
        self.write_code('next_experiment.py', '# initial draft\n')
        self.commit('Prepare next experiment')
        self.build(FIT)
        with self.during_command(self.code / 'next_experiment.py') as ran:
            done = self.build(SCORE)
            ran.assert_called_once()
            self.assertFalse(done['ok'])
            self.assertIn('next_experiment.py', done['steps'][-1]['problem'])
        self.assertEqual([item['subject'] for item in self.products(SCORE)], ['fit-a'])
        self.assertEqual(self.ran(self.build(SCORE)), [(SCORE, 'zero', 'succeeded')])

    def test_evaluation_refuses_changed_inputs_and_keeps_previous_scores(self):
        self.build(SCORE)
        previous = [item['run_id'] for item in self.products(SCORE)]
        script = self.code / 'score.py'
        script.write_text(script.read_text() + '\n# revised evaluator\n')
        self.commit('Revise the evaluator')
        for name in ('score.py', 'common.py', 'train.py'):
            with self.subTest(name=name), self.during_command(self.code / name):
                done = self.build(SCORE)
                self.assertFalse(done['ok'])
                self.assertIn(name, done['steps'][0]['problem'])
                self.assertEqual([item['run_id'] for item in self.products(SCORE)], previous)

    def test_dataset_refuses_changed_sources(self):
        for name in ('make_data.py', 'common.py'):
            with self.subTest(name=name), self.during_command(self.code / name):
                done = self.build(DATA)
                self.assertFalse(done['ok'])
                self.assertIn(name, done['steps'][0]['problem'])
                self.assertFalse(self.products(DATA))

    def test_dataset_without_declared_sources_still_requires_clean_checkout(self):
        self.edit(DATA, lambda doc: doc['run'].pop('sources'))
        self.commit('Omit dataset sources')
        with self.during_command(self.code / 'score.py'):
            done = self.build(DATA)
            self.assertFalse(done['ok'])
            self.assertIn('score.py', done['steps'][0]['problem'])
            self.assertFalse(self.products(DATA))

    def test_fit_refuses_changed_training_code_or_settings(self):
        self.build(DATA)
        for name in ('train.py', 'settings/fit-a.json'):
            with self.subTest(name=name), self.during_command(self.code / name):
                done = self.build(FIT)
                self.assertFalse(done['ok'])
                self.assertIn(name, done['steps'][0]['problem'])
                self.assertFalse(self.products(FIT))

    def test_fit_refuses_damaged_execution_archive(self):
        self.build(DATA)
        self.check_damaged_archive(FIT, 'train.py')

    def test_evaluation_rechecks_executed_archive_after_unrelated_commit(self):
        self.build(FIT)
        self.check_damaged_archive(SCORE, 'score.py', advance=True)

    def check_damaged_archive(self, reference, script, *, advance=False):
        launch = builds.launcher.run

        def damage(*args, **kwargs):
            outcome = launch(*args, **kwargs)
            if advance:
                self.write_code('next_experiment.py', '# unrelated draft\n')
                self.commit('Begin a different experiment')
            source = Path(kwargs['cwd']) / script
            source.chmod(0o600)
            source.write_text('# damaged\n')
            return outcome

        with mock.patch.object(builds.launcher, 'run', side_effect=damage) as ran:
            done = self.build(reference)
            ran.assert_called_once()
        self.assertFalse(done['ok'])
        self.assertIn('cached code changed', done['steps'][0]['problem'])
        self.assertFalse(self.products(reference))

    def test_fit_cannot_start_on_an_unapproved_commit(self):
        self.build(DATA)

        def advance(event, item):
            if event == 'start':
                self.write_code('score.py', '# revised\n')
                self.commit('Advance HEAD before training')

        with mock.patch.object(builds.launcher, 'run') as launch:
            done = builds.execute(self.folder, self.plan(FIT), confirm=lambda _: True, on_event=advance)
        launch.assert_not_called()
        self.assertIn('commit', done['steps'][0]['problem'])
        self.assertFalse(self.products(FIT))

    @contextmanager
    def during_command(self, path, *, remove=False, interrupt=False):
        launch = builds.launcher.run
        saved = path.read_bytes() if path.exists() else None

        def edit(*args, **kwargs):
            outcome = launch(*args, **kwargs)
            if remove:
                path.unlink()
            else:
                path.write_text('{')
            if interrupt:
                raise KeyboardInterrupt
            return outcome

        try:
            with mock.patch.object(builds.launcher, 'run', side_effect=edit) as ran:
                yield ran
        finally:
            if saved is None:
                path.unlink(missing_ok=True)
            else:
                path.write_bytes(saved)

    def test_acceptance_never_rescans_the_whole_folder(self):
        launch = builds.launcher.run
        with mock.patch.object(store, '_disk_listing', wraps=store._disk_listing) as listing:
            def command(*args, **kwargs):
                self.assertTrue(listing.called)
                listing.reset_mock()
                return launch(*args, **kwargs)

            with mock.patch.object(builds.launcher, 'run', command):
                done = self.build(DATA)
            self.assertTrue(done['ok'], done)
            listing.assert_not_called()

    def test_a_broken_existing_draft_cannot_discard_a_completed_command(self):
        path = self.folder / 'benchmarks/score.json'
        with self.during_command(path):
            done = self.build(DATA)
            self.assertTrue(done['ok'], done)
            self.assertEqual(path.read_text(), '{')
            with self.assertRaises(store.ProjectError):
                self.plan(DATA)
        self.assertEqual(self.products(DATA)[0]['run_id'], done['steps'][0]['run_id'])
        self.assertEqual(self.build(DATA)['steps'], [])

    def test_the_next_command_still_requires_a_valid_folder(self):
        with self.during_command(self.folder / 'benchmarks/draft.json') as ran:
            with self.assertRaises(store.ProjectError) as error:
                self.build(FIT)
            self.assertEqual(error.exception.code, 'invalid')
            ran.assert_called_once()
        self.assertEqual(self.runs(DATA)[0]['state'], 'succeeded')
        self.assertEqual(self.runs(FIT), [])
        self.assertEqual([r['reference'] for r in self.build(FIT)['steps']], [FIT])

    def test_changed_or_missing_selected_files_fail_without_leaving_an_orphan(self):
        for name in ('tuldok', DATA, 'environments/test-python'):
            with self.subTest(name=name), self.during_command(self.folder / (name + '.json'), remove=name == DATA):
                done = self.build(DATA)
                self.assertEqual(done['steps'][0]['state'], 'failed', done)
                self.assertIn(name, done['steps'][0]['problem'])
        self.assertEqual([r['state'] for r in self.runs(DATA)], ['failed'] * 3)
        self.assertFalse(self.products(DATA))

    def test_changed_transitive_input_stops_acceptance_and_preserves_previous_work(self):
        self.build(FIT)
        original = self.products(FIT)[0]['run_id']
        self.write_code('train.py', (self.code / 'train.py').read_text() + '\n# revised\n')
        self.commit('Change training code')
        with self.during_command(self.folder / (DATA + '.json')):
            done = self.build(FIT)
            self.assertEqual(done['steps'][0]['state'], 'failed', done)
            self.assertIn(DATA, done['steps'][0]['problem'])
        self.assertEqual(self.products(FIT)[0]['run_id'], original)

    def test_changed_results_file_cannot_be_overwritten_by_a_finishing_benchmark(self):
        self.build(FIT)
        path = self.folder / 'results/score.csv'
        path.parent.mkdir(exist_ok=True)
        with self.during_command(path):
            done = self.build('benchmarks/score')
            self.assertEqual(done['steps'][0]['state'], 'failed', done)
            self.assertIn('results/score.csv', done['steps'][0]['problem'])
            self.assertEqual(path.read_text(), '{')
        self.assertFalse(self.products('benchmarks/score'))

    def test_a_failed_command_keeps_its_exit_status_despite_an_invalid_draft(self):
        self.write_code('train.py', 'raise SystemExit(17)\n')
        self.commit('Fail training')
        self.build(DATA)
        with self.during_command(self.folder / 'benchmarks/draft.json'):
            done = self.build(FIT)
            self.assertEqual(done['steps'][0]['state'], 'failed', done)
        run, = self.runs(FIT)
        self.assertEqual(run['exit_status'], 17)
        self.assertFalse(self.products(FIT))

    def test_interrupted_command_is_recorded_before_the_folder_is_repaired(self):
        with self.during_command(self.folder / 'benchmarks/draft.json', interrupt=True):
            with self.assertRaises(KeyboardInterrupt):
                self.build(DATA)
        row, = self.runs(DATA)
        self.assertEqual(row['state'], 'unknown')
        self.assertIn('interrupted', row['problem'])
        self.assertFalse(self.products(DATA))

    def test_worker_closes_the_approved_request_while_a_new_draft_is_invalid(self):
        self.hold_numbers()
        self.commit('Hold the command')
        served = self.service()
        asked = self.call(served, 'request_build', {'targets': [DATA]}, actor=AGENT)
        self.call(served, 'approve_build', {'request': asked['id']})
        self.wait_until(lambda: (self.hold / 'started').exists())
        draft = self.folder / 'benchmarks/draft.json'
        draft.write_text('{')
        try:
            (self.hold / 'release').touch()
            self.wait_until(lambda: not build_requests.waiting(served.dsn, served.schema))
            self.assertEqual(draft.read_text(), '{')
        finally:
            draft.unlink()
        closed = self.shown(asked['id'])
        self.assertEqual(closed['state'], 'succeeded', closed)
        self.assertEqual([r['id'] for r in closed['runs']], [self.products(DATA)[0]['run_id']])
