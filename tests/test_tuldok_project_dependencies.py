"""Independent delivered-code and incremental research checks with real commits and empty stores."""
import hashlib
import json
import os
import random
import select
import shutil
import subprocess
import sys
import time
import zipfile
from pathlib import Path
from unittest import mock

import test_tuldok_project_builds as fixture
import test_tuldok_project_steps as steps
from tuldok_project import annotations, assessment, builds, environments, local, plan, snapshot, store, sweeps

NUMBERS = 'datasets/numbers'
FIT = 'recipes/fit-a'
SCORE = 'benchmarks/score'
GRID = 'sweeps/grid'
SCALED = 'datasets/scaled'
RAW = 'datasets/raw'
FROZEN = 'datasets/frozen'


def numbers(seed):
    rand = random.Random(seed)
    return [round(rand.uniform(-1, 1), 6) for _ in range(6)]


class Research(fixture.BuildCase):

    def define(self, ref, doc):
        path = self.folder / (ref + '.json')
        path.parent.mkdir(exist_ok=True)
        path.write_text(json.dumps(doc) + '\n')

    def read(self, ref):
        return json.loads((self.folder / (ref + '.json')).read_text())

    def output(self, ref, name, subject=''):
        product = next(p for p in self.products(ref) if p['subject'] == subject)
        return json.loads((Path(product['directory']) / name).read_text())

    def fresh(self, revision):
        store.drop_project(self.project_id)
        home = self.temporary / ('clean-' + revision)
        self.addCleanup(fixture._writable, home)
        os.environ[local.HOME_VARIABLE] = str(home)
        clone = self.temporary / revision
        subprocess.run(['git', 'clone', '-q', '--no-local', self.root, clone], check=True)
        subprocess.run(['git', '-C', clone, 'checkout', '-q', revision], check=True)
        self.assertEqual(snapshot.head(clone), revision)
        self.folder = clone / 'project'
        with self.opened() as project:
            self.assertEqual(builds.runs(project), [])
            self.assertTrue(environments.connect(project, 'environments/test-python', sys.executable)['ok'])

    def test_local_search_override_cannot_change_a_managed_module(self):
        (self.code / 'src').mkdir()
        self.edit(NUMBERS, lambda d: d['run'].update(command=['python', '-m', 'generator', '{output}'],
                                                    env={'PYTHONPATH': 'src'}, sources=[]))
        for path, value in [('generator.py', 123), ('src/generator.py', 456)]:
            self.write_code(path, 'import json,pathlib,sys\n'
                            f'pathlib.Path(sys.argv[1],"numbers.json").write_text(json.dumps({{"numbers":[{value}]*6}}))')
        self.commit('Declare ordinary Python search order')
        self.assertFalse(self.build(NUMBERS, extra_env={'PYTHONSAFEPATH': '1'})['ok'])
        self.assertIn('run.env', self.runs(NUMBERS)[0]['problem'])
        self.assertTrue(self.build(NUMBERS)['ok'])
        self.assertEqual(self.output(NUMBERS, 'numbers.json')['numbers'], [123] * 6)
        with self.opened() as p:
            p._execute("UPDATE {schema}.runs SET env = env || jsonb_build_object('PYTHONSAFEPATH', '1')")
        self.assertEqual(self.plan(NUMBERS)['counts']['build'], 1)
        self.assertTrue(self.build(NUMBERS)['ok'])
        self.assertEqual(self.plan(NUMBERS)['counts']['build'], 0)

    def repair(self, reference, update, expected, *, recover, upgrade):
        self.edit(SCORE, lambda d: d.update(assessment={'tolerances': {'error': {'absolute': 0, 'relative': 0}}}))
        self.commit('Declare the score tolerance')
        self.build_all()
        with self.opened() as p:
            p.save(publish_results='score')
        self.commit('Publish the study')
        file = self.folder / 'results/score.csv'
        original = file.read_bytes()
        with self.opened() as p:
            self.assertEqual(assessment.assess(p, 'score')['reproduction'], 'matched')
            runs = {r['id'] for r in builds.runs(p)}
            control = builds.products(p, SCORE)
            p._execute('UPDATE {schema}.runs SET ' + update + ' WHERE reference=%s', (reference,))
            if upgrade:
                p._execute('ALTER TABLE {schema}.runs DROP COLUMN measurement_identity')
        with self.opened() as p:
            if upgrade:
                identity, = p._execute("SELECT measurement_identity FROM {schema}.runs "
                                       "WHERE reference=%s AND subject='fit-a'", (SCORE,)).fetchone()
                self.assertIsNone(identity)
            info = builds.status(p)[reference]
            self.assertEqual(info['state'], 'out-of-date', info)
            self.assertIn('evidence', ' '.join(info['causes']))
            self.assertEqual(assessment.assess(p, 'score')['reproduction'], 'pending')
            with self.assertRaises(store.ProjectError):
                p.save(publish_results='score')
            for mode in (False, True):
                self.assertEqual(plan.build_plan(p, [SCORE], recover=mode)['counts']['build'], len(expected))
            made = plan.build_plan(p, [SCORE], recover=recover)
        builds.execute(self.folder, made, confirm=lambda _: False)
        self.assertEqual({r['id'] for r in self.runs()}, runs)
        done = builds.execute(self.folder, made, confirm=lambda _: True)
        self.assertEqual(self.ran(done), [(ref, 'fit-a' if ref == SCORE else '', 'succeeded') for ref in expected])
        with self.opened() as p:
            for mode in (False, True):
                self.assertEqual(plan.build_plan(p, [SCORE], recover=mode)['counts']['build'], 0)
            self.assertEqual(assessment.assess(p, 'score')['reproduction'], 'matched')
            self.assertTrue(runs < {r['id'] for r in builds.runs(p)})
            self.assertIn(next(item for item in control if item['subject'] == 'zero'), builds.products(p, SCORE))
        self.assertEqual(file.read_bytes(), original)

    def test_missing_output_on_a_recipe_link_rebuilds_the_recipe_once(self):
        self.repair(FIT, "inputs = inputs #- ARRAY['data','output']", [FIT, SCORE], recover=False, upgrade=True)

    def test_malformed_input_link_can_be_recovered_on_a_current_project(self):
        self.repair(FIT, "inputs = jsonb_set(inputs, ARRAY['data'], 'true')", [FIT, SCORE],
                    recover=True, upgrade=False)

    def test_missing_annotation_hash_is_repairable_during_upgrade(self):
        self.prepare_study()
        self.repair(FROZEN, "annotations = annotations #- ARRAY['annotations/quality','sha256']",
                    [FROZEN, SCALED, FIT, SCORE], recover=True, upgrade=True)

    def test_changed_line_file_after_a_working_freeze_refuses_acceptance(self):
        self.check_freeze_edit(refresh=False)

    def test_refresh_cannot_hide_a_changed_line_file_from_the_working_freeze(self):
        self.check_freeze_edit(refresh=True)

    def check_freeze_edit(self, *, refresh):
        self.prepare_study()
        self.build(RAW, scratch=True)
        launch = builds.launcher.run

        def change_labels(*args, **kwargs):
            outcome = launch(*args, **kwargs)
            self.label('bad')
            if refresh:
                with self.opened():
                    pass
            return outcome

        with mock.patch.object(builds.launcher, 'run', change_labels):
            done = self.build(FROZEN, scratch=True)
        self.assertEqual(done['steps'][0]['state'], 'failed', done)
        self.assertIn('annotations/quality.jsonl', done['steps'][0]['problem'])
        self.assertFalse(self.products(FROZEN))

    def test_wrong_annotation_filename_cannot_hide_behind_a_known_blob(self):
        self.prepare_study()
        self.repair(FROZEN, "annotations = jsonb_set(annotations, ARRAY['annotations/quality','file'], "
                    "to_jsonb('annotations/other.jsonl'::text))",
                    [FROZEN, SCALED, FIT, SCORE], recover=False, upgrade=False)

    def test_bad_annotation_digest_requires_rebuilding_the_freeze(self):
        self.prepare_study()
        self.repair(FROZEN, "annotations = jsonb_set(annotations, ARRAY['annotations/quality','sha256'], "
                    "to_jsonb(repeat('0', 64)))", [FROZEN, SCALED, FIT, SCORE], recover=False, upgrade=False)

    def test_upgrade_cannot_restore_a_wrong_annotation_digest(self):
        self.prepare_study()
        self.repair(FROZEN, "annotations = jsonb_set(annotations, ARRAY['annotations/quality','sha256'], "
                    "to_jsonb(repeat('0', 64)))", [FROZEN, SCALED, FIT, SCORE], recover=True, upgrade=True)

    def test_unavailable_producing_commit_cannot_restore_a_frozen_label(self):
        self.prepare_study()
        self.repair(FROZEN, "commit = repeat('0', 40)", [FROZEN, SCALED, FIT, SCORE], recover=True, upgrade=True)

    def test_false_absence_cannot_replace_a_frozen_label(self):
        self.prepare_study()
        self.repair(FROZEN, "annotations = jsonb_build_object('annotations/quality', jsonb_build_object("
                    "'file', 'annotations/quality.jsonl', 'blob', NULL, 'sha256', NULL))",
                    [FROZEN, SCALED, FIT, SCORE], recover=True, upgrade=True)

    def test_new_blob_cannot_hide_a_label_edit(self):
        self.check_label_edit(replace_digest=False)

    def test_new_blob_and_digest_cannot_replace_the_producing_revision(self):
        self.check_label_edit(replace_digest=True)

    def check_label_edit(self, *, replace_digest):
        self.prepare_study()
        self.edit(SCORE, lambda d: d.update(assessment={'tolerances': {'error': {'absolute': 0, 'relative': 0}}}))
        self.commit('Assess the fit')
        self.build_all()
        with self.opened() as p:
            p.save(publish_results='score')
        self.commit('Publish the fit')
        original = (self.folder / 'results/score.csv').read_bytes()
        self.assertEqual(self.plan(SCORE)['counts']['build'], 0)
        self.label('bad')
        self.commit('Change the label')
        revision = snapshot.head(self.root)
        path = 'annotations/quality.jsonl'
        blob = subprocess.check_output(['git', '-C', self.root, 'rev-parse', 'HEAD:project/' + path], text=True).strip()
        with self.opened() as p:
            record, = p._execute('SELECT annotations FROM {schema}.runs WHERE reference=%s', (FROZEN,)).fetchone()
            record['annotations/quality']['blob'] = blob
            if replace_digest:
                record['annotations/quality']['sha256'] = hashlib.sha256((self.folder / path).read_bytes()).hexdigest()
            p._execute('UPDATE {schema}.runs SET annotations=%s WHERE reference=%s', (json.dumps(record), FROZEN))
            self.assertIn(path + ' disagrees with commit', ' '.join(builds.status(p)[FROZEN]['causes']))
            self.assertEqual(assessment.assess(p, 'score')['reproduction'], 'pending')
            with self.assertRaises(store.ProjectError):
                p.save(publish_results='score')
            for mode in (False, True):
                self.assertEqual(plan.build_plan(p, [SCORE], recover=mode)['counts']['build'], 4)
        for clean in (False, True):
            if clean:
                self.fresh(revision)
            done = self.build_all()
            if not clean:
                self.assertEqual(self.ran(done), [(ref, 'fit-a' if ref == SCORE else '', 'succeeded')
                                                  for ref in (FROZEN, SCALED, FIT, SCORE)])
            self.assertEqual(self.output(FIT, 'weights.json')['constant'], 0.276341)
            self.assertEqual((self.folder / 'results/score.csv').read_bytes(), original)
            with self.opened() as p:
                report = assessment.assess(p, 'score')
                self.assertEqual(report['reproduction'], 'unavailable')
                self.assertEqual([(m['comparisons'], m['mismatches']) for m in report['metrics']], [(12, 6)])
                for mode in (False, True):
                    self.assertEqual(plan.build_plan(p, [SCORE], recover=mode)['counts']['build'], 0)

    def test_safe_path_module_edit_invalidates_the_published_experiment(self):
        (self.code / 'src').mkdir()
        self.edit(SCORE, lambda d: d.update(assessment={'tolerances': {'error': {'absolute': 0, 'relative': 0}}}))
        self.edit(NUMBERS, lambda d: d['run'].update(command=['python', '-P', '-m', 'generator', '{output}'],
                                                    env={'PYTHONPATH': 'src'}, sources=[]))

        def generate(name, value):
            self.write_code(name, 'import json,pathlib,sys\n'
                            f'pathlib.Path(sys.argv[1],"numbers.json").write_text(json.dumps({{"numbers":[{value}]*6}}))')
            self.commit(f'Generate {value} in {name}')

        def verify(values, constant, verdict, differences):
            self.assertEqual(self.output(NUMBERS, 'numbers.json')['numbers'], [values] * 6)
            self.assertEqual(self.output(FIT, 'weights.json')['constant'], constant)
            with self.opened() as p:
                report = assessment.assess(p, 'score')
            self.assertEqual(report['reproduction'], verdict)
            self.assertEqual([(r['comparisons'], r['mismatches']) for r in report['metrics']], [(12, differences)])
            self.assertEqual(self.plan(SCORE)['counts']['build'], 0)

        generate('generator.py', 777)
        generate('src/generator.py', 123)
        self.build_all()
        with self.opened() as p:
            p.save(publish_results='score')
        self.commit('Publish the original study')
        verify(123, 115.3125, 'matched', 0)
        generate('generator.py', 888)
        verify(123, 115.3125, 'matched', 0)
        generate('src/generator.py', 456)
        with self.opened() as p:
            self.assertEqual(assessment.assess(p, 'score')['reproduction'], 'pending')
        for clean in (False, True):
            if clean:
                self.fresh(snapshot.head(self.root))
            self.assertEqual(len(self.build_all()['steps']), 4)
            verify(456, 427.5, 'unavailable', 12)

    def test_zip_subdirectory_edit_rebuilds_without_explicit_sources(self):
        archive = self.code / 'lib.zip'
        doc = self.read(NUMBERS)
        doc['run'].update(command=['python', '-m', 'make-data', '{output}'], sources=[],
                          env={'PYTHONPATH': 'lib.zip/modules'})
        self.define(NUMBERS, doc)

        def change(value):
            with zipfile.ZipFile(archive, 'w') as z:
                z.writestr('modules/make-data.py', 'import pathlib,json,sys\n'
                           f'pathlib.Path(sys.argv[1],"numbers.json").write_text(json.dumps({{"numbers":[{value}]*6}}))')
            self.commit(f'Generate {value} from inside an archive')

        def verify(expected):
            self.assertEqual(self.plan(NUMBERS)['counts']['build'], 1)
            self.assertTrue(self.build(NUMBERS)['ok'])
            self.assertEqual(self.output(NUMBERS, 'numbers.json')['numbers'], [expected] * 6)
            self.assertEqual(self.plan(NUMBERS)['counts']['build'], 0)

        change(123)
        verify(123)
        change(456)
        verify(456)
        self.fresh(snapshot.head(self.root))
        verify(456)

    def test_direct(self):
        self.delivered('direct')

    def test_linked(self):
        self.delivered('linked')

    def test_redirected(self):
        self.delivered('redirected')

    def test_substituted(self):
        self.delivered('substituted')

    def test_generator_seed_from_relative_archive_date(self):
        script = self.code / 'make_data.py'
        script.write_text(script.read_text().replace("settings['seed']", "'$Format:%ar$'"))
        self.commit('Use a literal seed')
        self.assertTrue(self.build(NUMBERS)['ok'])
        self.assertEqual(self.output(NUMBERS, 'numbers.json')['numbers'], numbers('$Format:%ar$'))
        (self.root / '.gitattributes').write_text('code/make_data.py export-subst\n')
        with mock.patch.dict(os.environ, GIT_AUTHOR_DATE='2020-01-01T00:00:00Z',
                             GIT_COMMITTER_DATE='2020-01-01T00:00:00Z'):
            self.commit('Use the commit clock for substitution')
        rev = snapshot.head(self.root)
        for target in ('incremental', 'clean'):
            if target == 'clean':
                self.fresh(rev)
            self.assertEqual(self.plan(NUMBERS)['counts']['build'], 1)
            self.assertTrue(self.build(NUMBERS)['ok'])
            self.assertEqual(self.output(NUMBERS, 'numbers.json')['numbers'], numbers('0 seconds ago'))
            self.assertEqual(self.build(NUMBERS)['steps'], [])

    def delivered(self, mode):
        src = self.code
        if mode == 'linked':
            src = self.code / 'src'
            src.mkdir()
            (self.code / 'scripts').symlink_to('src')
            for file in ('make_data.py', 'common.py'):
                shutil.copyfile(self.code / file, src / file)
            doc = self.read(NUMBERS)
            doc['run']['command'][1] = 'scripts/make_data.py'
            doc['run']['sources'] = ['scripts/make_data.py', 'scripts/common.py']
            self.define(NUMBERS, doc)
        if mode == 'redirected':
            self.code.rename(self.root / 'first')
            src = self.root / 'second'
            shutil.copytree(self.root / 'first', src)
            self.code.symlink_to('first')
        script = src / 'make_data.py'
        original = script.read_text()
        changed = original.replace("settings['seed']", "settings['seed'] + 1")
        if mode == 'redirected':
            script.write_text(changed)
        if mode == 'substituted':
            script.write_text(original.replace("settings['seed']", "'$Format:%H$'"))
        (self.root / 'description').write_text('initial')
        self.commit('Initial selection')
        self.assertEqual(len(self.build_all()['steps']), 4)
        initial = numbers('$Format:%H$' if mode == 'substituted' else 3)
        self.assertEqual(self.output(NUMBERS, 'numbers.json')['numbers'], initial)
        if mode == 'redirected':
            self.code.unlink()
            self.code.symlink_to('second')
        elif mode == 'substituted':
            (self.root / '.gitattributes').write_text('code/make_data.py export-subst\n')
        else:
            script.write_text(changed)
        revisions = {}
        for i in range(2 if mode == 'substituted' else 1):
            (self.root / 'description').write_text(str(i))
            self.commit('Change delivered command')
            rev = snapshot.head(self.root)
            for ref in (NUMBERS, FIT, SCORE):
                self.assertEqual(self.status()[ref]['state'], 'out-of-date')
            self.assertEqual(len(self.build_all()['steps']), 4)
            observed = self.output(NUMBERS, 'numbers.json')['numbers']
            self.assertEqual(observed, numbers(rev if mode == 'substituted' else 4))
            self.assertNotEqual(observed, initial)
            revisions[rev] = observed
            self.assertEqual(self.plan(SCORE)['counts']['build'], 0)
        for rev, expected in revisions.items():
            self.fresh(rev)
            self.assertTrue(self.build(NUMBERS)['ok'])
            self.assertEqual(self.output(NUMBERS, 'numbers.json')['numbers'], expected)
            self.assertEqual(self.build(NUMBERS)['steps'], [])

    def test_cli_change_while_reviewing_a_plan_requires_another_confirmation(self):
        command = [sys.executable, '-m', 'tuldok_project', 'build', str(self.folder), NUMBERS]
        with subprocess.Popen(command, cwd=fixture.REPOSITORY, stdin=subprocess.PIPE,
                              stdout=subprocess.PIPE, stderr=subprocess.STDOUT) as process:
            try:
                shown = b''
                deadline = time.monotonic() + 60
                while b'Build this? [y/N]' not in shown:
                    self.assertTrue(select.select([process.stdout], [], [], max(0, deadline - time.monotonic()))[0])
                    chunk = os.read(process.stdout.fileno(), 4096)
                    self.assertTrue(chunk, shown)
                    shown += chunk
                self.write_code('make_data.py', (self.code / 'make_data.py').read_text() + '# new revision\n')
                self.commit('Change the reviewed command')
                answer, _ = process.communicate(b'y\n', timeout=60)
            finally:
                if process.poll() is None:
                    process.kill()
        self.assertNotEqual(process.returncode, 0, answer)
        self.assertFalse(self.products(NUMBERS))
        approved = subprocess.run([*command, '--yes'], cwd=fixture.REPOSITORY, capture_output=True, timeout=60)
        self.assertEqual(approved.returncode, 0, approved.stderr)
        self.assertEqual(self.output(NUMBERS, 'numbers.json')['numbers'], numbers(3))
        self.assertEqual(self.plan(NUMBERS)['counts']['build'], 0)

    def test_cli_binds_every_external_import_before_the_first_job(self):
        for flag in ([], ['--yes']):
            with self.subTest(flag=flag):
                paths = {}
                for key in ('alpha', 'zeta'):
                    key += 'auto' if flag else 'prompt'
                    src = self.root.parent / key
                    src.mkdir()
                    ref = 'datasets/' + key
                    paths[ref] = src / 'selected.txt'
                    paths[ref].write_text('before')
                    self.define(ref, steps._import_definition({'source': str(src), 'pattern': '**/*.txt', 'lines': True}))
                self.commit('Approve two independent imports')
                with mock.patch.object(builds.steps_module, 'external_import_digest', side_effect=AssertionError):
                    with self.opened() as project:
                        reviewed = plan.build_plan(project, list(paths))
                    self.assertFalse(builds.execute(self.folder, reviewed, confirm=lambda _: False)['confirmed'])
                argv = [sys.executable, '-m', 'tuldok_project', 'build', str(self.folder), *paths]
                with subprocess.Popen(argv + flag, cwd=fixture.REPOSITORY, stdin=subprocess.PIPE,
                                      stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True) as child:
                    child.stdin.write('y\n')
                    child.stdin.close()
                    changed = None
                    output = []
                    for line in child.stdout:
                        output.append(line)
                        if 'start  datasets/' in line and not changed:
                            changed = next(ref for ref in paths if ref not in line)
                            paths[changed].write_text('edited')
                    self.assertNotEqual(child.wait(timeout=60), 0, output)
                self.assertIsNotNone(changed)
                self.assertIn('external source', ''.join(output))
                self.assertFalse(self.products(changed))
                self.assertEqual(len(self.build(changed)['steps']), 1)
                self.assertEqual(self.build(changed)['steps'], [])

    def recorder_step(self):
        ref = 'steps/recorder'
        self.write_code('recorder.py', 'from pathlib import Path\nimport sys\n'
                        'Path(sys.argv[1], "recorder").write_text("ready")\n')
        self.write_code('analysis.py', '# original\n')
        self.define(ref, {'format': 'tuldok_definition_v1', 'kind': 'step', 'title': 'Recorder',
                          'run': {'environment': 'environments/test-python',
                                  'command': ['python', 'recorder.py', '{output}'],
                                  'sources': ['recorder.py'],
                                  'outputs': {'probe': {'path': 'recorder', 'role': 'file'}}}})
        self.commit('Declare recorder and independent analysis')
        return ref

    def edit_after_launch(self, path, *, commit):
        run = builds.launcher.run

        def edit(*args, **kwargs):
            outcome = run(*args, **kwargs)
            self.write_code(path, '# revised\n')
            if commit:
                self.commit('Revise ' + path)
            return outcome

        return mock.patch.object(builds.launcher, 'run', edit)

    def test_recorder_keeps_approved_revision_when_analysis_advances(self):
        ref = self.recorder_step()
        approved = snapshot.head(self.code)
        with self.edit_after_launch('analysis.py', commit=True):
            result = self.build(ref)
        self.assertTrue(result['ok'], result)
        self.assertNotEqual(snapshot.head(self.code), approved)
        self.assertEqual(self.runs(ref)[0]['commit'], approved)
        self.assertEqual(self.plan(ref)['counts']['build'], 0)
        self.assertEqual(self.build(ref)['steps'], [])

    def test_recorder_survives_unrelated_dirty_analysis(self):
        ref = self.recorder_step()
        with self.edit_after_launch('analysis.py', commit=False):
            result = self.build(ref)
        self.assertTrue(result['ok'], result)
        self.assertEqual(self.plan(ref)['counts']['build'], 0)

    def test_recorder_rejects_changed_input_during_execution(self):
        ref = self.recorder_step()
        with self.edit_after_launch('recorder.py', commit=True):
            result = self.build(ref)
        self.assertFalse(result['ok'])
        self.assertIn('recorder.py', result['steps'][0]['problem'])
        self.assertFalse(self.products(ref))

    def test_recorder_rejects_dirty_declared_input_during_execution(self):
        ref = self.recorder_step()
        with self.edit_after_launch('recorder.py', commit=False):
            result = self.build(ref)
        self.assertFalse(result['ok'])
        self.assertIn('recorder.py', result['steps'][0]['problem'])
        self.assertFalse(self.products(ref))

    def test_recorder_without_source_declaration_requires_unchanged_checkout(self):
        ref = self.recorder_step()
        self.edit(ref, lambda doc: doc['run'].pop('sources'))
        self.commit('Use inferred entry point alone')
        with self.edit_after_launch('analysis.py', commit=True):
            result = self.build(ref)
        self.assertFalse(result['ok'])
        self.assertIn('commit', result['steps'][0]['problem'])
        self.assertFalse(self.products(ref))

    def test_recorder_never_starts_on_unapproved_unrelated_commit(self):
        ref = self.recorder_step()

        def advance(event, item):
            if event == 'start':
                self.write_code('analysis.py', '# revised\n')
                self.commit('Advance HEAD before launch')

        with mock.patch.object(builds.launcher, 'run') as launch:
            done = builds.execute(self.folder, self.plan(ref), confirm=lambda _: True, on_event=advance)
        launch.assert_not_called()
        self.assertFalse(done['ok'])
        self.assertIn('commit', done['steps'][0]['problem'])
        self.assertFalse(self.products(ref))

    def test_recorder_does_not_authorize_next_command_on_later_commit(self):
        ref = self.recorder_step()
        follow = 'steps/analyze'
        self.define(follow, {'format': 'tuldok_definition_v1', 'kind': 'step', 'title': 'Analyze',
                             'run': {'environment': 'environments/test-python',
                                     'command': ['python', 'analysis.py', '{inputs.probe}', '{output}'],
                                     'inputs': {'probe': {'from': ref, 'output': 'probe'}},
                                     'outputs': {'result': {'path': 'result', 'role': 'file'}}}})
        self.commit('Analyze the recorder output')
        with self.edit_after_launch('analysis.py', commit=True):
            result = self.build(follow)
        self.assertEqual(self.ran(result), [(ref, '', 'succeeded'), (follow, '', 'failed')])
        self.assertIn('commit', result['steps'][1]['problem'])
        self.assertFalse(self.products(follow))
        self.assertEqual(self.plan(follow)['counts']['build'], 1)

    def test_changed_after_confirmation_or_before_acceptance(self):
        script = self.code / 'make_data.py'
        original = script.read_text()

        def edit(event, item):
            if event == 'start':
                script.write_text(original + '# changed\n')

        with mock.patch.object(builds.launcher, 'run') as launch:
            done = builds.execute(self.folder, self.plan(NUMBERS), confirm=lambda _: True, on_event=edit)
            self.assertFalse(done['ok'])
            self.assertIn('make_data.py', done['steps'][0]['problem'])
            launch.assert_not_called()
        script.write_text(original)
        run = builds.launcher.run

        def change_before_acceptance(*args, **kwargs):
            outcome = run(*args, **kwargs)
            edit('start', None)
            return outcome

        with mock.patch.object(builds.launcher, 'run', change_before_acceptance):
            self.assertFalse(self.build(NUMBERS)['ok'])
        self.assertFalse(self.products(NUMBERS))

    def test_inline_estimate_rechecks_the_actual_settings_before_cleanup(self):
        self.build(NUMBERS)
        recipe = self.read(FIT)
        del recipe['run']['settings_file']
        recipe['run']['settings'] = {'steps': 2, 'scale': 1}
        self.define(FIT, recipe)
        self.commit('Inline settings')
        self.assertEqual(builds.estimate(self.folder, [FIT])['steps'][0]['result'], 'measured')
        script = self.code / 'estimate.py'
        script.write_text(script.read_text() + "\nopen(arguments.settings, 'w').write('changed')\n")
        self.commit('Estimator alters its settings')
        rejected = builds.estimate(self.folder, [FIT])['steps'][0]
        self.assertEqual(rejected['result'], 'failed')
        self.assertIn('settings', rejected['reason'])
        with self.opened() as project:
            self.assertNotIn(FIT, builds.stored_estimates(project))
        self.assertEqual(list((self.home / self.project_id / builds.ESTIMATES).iterdir()), [])

    def test_custom_step_and_linked_requirements(self):
        ref = 'steps/average'
        self.write_code('sum.py', """from pathlib import Path
import json, sys
data = json.loads(Path(sys.argv[1]).read_text())['numbers']
(Path(sys.argv[2]) / 'sum').write_text(str(sum(data)))
""")
        self.define(ref, {'format': 'tuldok_definition_v1', 'kind': 'step', 'title': 'Sum',
                          'run': {'environment': 'environments/test-python',
                                  'command': ['python', '-u', 'sum.py', '{inputs.data}', '{output}'],
                                  'inputs': {'data': {'from': NUMBERS, 'output': 'data'}},
                                  'outputs': {'sum': {'path': 'sum', 'role': 'file'}}}})
        env = self.read('environments/test-python')
        env['install'] = {'requirements': 'lock.txt'}
        self.define('environments/test-python', env)
        self.write_code('pinned.txt', 'jsonschema==4.26.0\n')
        (self.code / 'lock.txt').symlink_to('pinned.txt')
        self.commit('Custom processing command')
        self.assertEqual(len(self.build(ref)['steps']), 2)
        self.assertEqual(self.build(ref)['steps'], [])
        script = self.code / 'sum.py'
        script.write_text(script.read_text().replace('sum(data)', 'sum(data)/len(data)'))
        self.commit('Compute the mean')
        self.assertEqual(self.ran(self.build(ref)), [(ref, '', 'succeeded')])
        self.assertAlmostEqual(float((Path(self.products(ref)[0]['directory']) / 'sum').read_text()), sum(numbers(3))/6)
        self.write_code('pinned.txt', '# new environment revision\njsonschema==4.26.0\n')
        self.commit('Revise requirements')
        self.assertEqual(self.plan(ref)['counts']['build'], 2)
        self.assertEqual([s['reference'] for s in self.build(ref)['steps']], [NUMBERS, ref])
        self.assertEqual(self.build(ref)['steps'], [])

    def test_estimator_entry_point_has_its_own_scope(self):
        self.assertTrue(self.build(NUMBERS)['ok'])
        self.assertEqual(builds.estimate(self.folder, [FIT])['steps'][0]['result'], 'measured')
        self.assertTrue(self.build(FIT)['ok'])
        with self.opened() as project:
            self.assertIn(FIT, builds.stored_estimates(project))
        self.write_code('estimate.py', 'print(1)\n')
        self.commit('Change estimate only')
        with self.opened() as project:
            self.assertNotIn(FIT, builds.stored_estimates(project))
        self.assertEqual(self.build(FIT)['steps'], [])
        recipe = self.read(FIT)
        recipe['run']['estimate']['command'].append('--extra')
        self.define(FIT, recipe)
        self.commit('Only the estimate command changes')
        self.assertEqual(self.build(FIT)['steps'], [])

    def prepare_study(self):
        (self.code / 'control').mkdir()
        self.write_code('control/raw.txt', 'control')
        self.define(RAW, steps._import_definition({'source': 'control', 'pattern': '*.txt'}))
        self.define(FROZEN, steps._freeze_definition(['annotations/quality']))
        self.define('annotations/quality', {'format': 'tuldok_definition_v1', 'kind': 'annotation',
                                            'title': 'Quality', 'dataset': RAW, 'task': 'class',
                                            'vocabulary': ['good', 'bad']})
        self.label('good')
        self.write_code('multiplier.py', 'factor = 2\n')
        (self.code / 'helper.py').symlink_to('multiplier.py')
        self.write_code('scale.py', """import json, sys, helper
from pathlib import Path
values = json.loads(Path(sys.argv[1]).read_text())['numbers']
label = json.loads((Path(sys.argv[2]) / 'records.jsonl').read_text())['annotations']['quality']['value']
factor = helper.factor if label == 'good' else -helper.factor
(Path(sys.argv[3]) / 'numbers.json').write_text(json.dumps({'numbers': [v * factor for v in values]}))
""")
        self.define(SCALED, {'format': 'tuldok_definition_v1', 'kind': 'dataset', 'title': 'Transform',
                             'run': {'command': ['python', 'scale.py', '{inputs.data}', '{inputs.labels}', '{output}'],
                                     'environment': 'environments/test-python', 'sources': ['scale.py', 'helper.py'],
                                     'inputs': {'data': {'from': NUMBERS, 'output': 'data'}, 'labels': FROZEN},
                                     'outputs': {'data': {'path': 'numbers.json', 'role': 'data'}}}})
        self.write_code('mean.py', 'import json\ndef initial():\n    return json.load(open("mean.json"))["start"]\n')
        self.write_code('mean.json', '{"start": 0}')
        self.define('models/mean', {'format': 'tuldok_definition_v1', 'kind': 'model', 'title': 'Mean',
                                    'entry': 'mean:initial', 'sources': ['mean.py'], 'config_file': 'mean.json'})
        train = (self.code / 'train.py').read_text().replace('guess = 0.0', 'import mean\nguess = mean.initial()')
        self.write_code('train.py', train + """
from tuldok_log import Logger
with Logger(arguments.out) as log:
    log.log(1, loss=abs(guess - sum(numbers) / len(numbers)))
""")
        recipe = self.read(FIT)
        recipe['model'] = 'models/mean'
        del recipe['run']['settings_file']
        recipe['run'].update(settings={'steps': 2, 'scale': 2}, env={'PYTHONPATH': str(fixture.REPOSITORY)})
        recipe['run']['inputs']['data']['from'] = SCALED
        self.define(FIT, recipe)
        self.define(GRID, {'format': 'tuldok_definition_v1', 'kind': 'sweep', 'title': 'Grid', 'recipe': FIT,
                           'parameters': [{'path': 'scale', 'values': [1, 3]}], 'strategy': {'kind': 'grid'},
                           'objectives': [{'metric': 'loss', 'better': 'lower'}], 'budget': {'trials': 2}})
        self.commit('Study with independent control')

    def label(self, value):
        row = steps._row('raw.txt', 'accepted', value, hashlib.sha256(b'control').hexdigest())
        (self.folder / 'annotations/quality.jsonl').write_bytes(annotations.write([row]))

    def study(self, factor, start, count, seed, expected, trials=2):
        before = {(p['reference'], p['subject']): p['run_id'] for p in self.products()}
        plan = self.plan(SCORE)
        jobs = {step['reference'] for step in plan['steps'] if step['action'] == 'build'}
        self.assertEqual(jobs, expected)
        states = self.status()
        for ref in expected:
            if ref in states:
                self.assertEqual(states[ref]['state'], 'out-of-date', states[ref])
        done = self.build_all()
        self.assertEqual({item['reference'] for item in done['steps']}, expected)
        self.assertEqual(len(done['steps']), len(expected) + int(NUMBERS in expected))
        self.assertEqual(self.plan(GRID)['counts']['build'], int(bool(trials)))
        grid = self.build(GRID)
        self.assertTrue(grid['ok'], grid)
        self.assertEqual(len(grid['steps']), trials)
        changed = {(item['reference'], item['subject']) for item in done['steps'] + grid['steps']}
        for product in self.products():
            key = product['reference'], product['subject']
            self.assertEqual(key in changed, before.get(key) != product['run_id'], key)
        values = numbers(seed)
        data = self.output(SCALED, 'numbers.json')['numbers']
        self.assertEqual(data, [factor * v for v in values])
        avg = sum(data) / 6
        with self.opened() as project:
            run = sweeps.show(project, GRID)
        self.assertEqual(run['state'], 'built')
        weights = []
        for scale, ref in [(2, FIT)] + [(t['values']['scale'], t['reference']) for t in run['trials']]:
            guess = self.output(ref, 'weights.json')['constant']
            self.assertAlmostEqual(guess, avg + (start - avg) * (1 - scale / 4) ** count)
            weights.append(guess)
        self.assertEqual(len(weights), 3)
        errors = []
        for subject, weight in [('fit-a', weights[0]), ('zero', 0)]:
            rows = self.output(SCORE, 'values.json', subject)['values']
            actual = [row['value'] for row in rows if row['metric'] == 'error']
            self.assertEqual(actual, [abs(v - weight) for v in values])
            errors.append(actual)
        for target in (SCORE, GRID):
            self.assertEqual(self.plan(target)['counts']['build'], 0)
            self.assertEqual(self.build(target)['steps'], [])
        return data, weights, errors

    def test_selective_rebuilds_match_independent_clones(self):
        self.prepare_study()
        all_jobs = {NUMBERS, RAW, FROZEN, SCALED, FIT, SCORE}
        model = {FIT, SCORE}
        transform = model | {SCALED}
        checks = []

        def observe(inputs, jobs):
            checks.append((snapshot.head(self.root), inputs, self.study(*inputs, jobs)))

        observe((2, 0, 2, 3), all_jobs)
        self.write_code('multiplier.py', 'factor = 3\n')
        self.commit('Linked helper')
        observe((3, 0, 2, 3), transform)
        self.write_code('mean.json', '{"start": 1}')
        self.commit('Model configuration')
        observe((3, 1, 2, 3), model)
        recipe = self.read(FIT)
        recipe['run']['settings']['steps'] = 3
        self.define(FIT, recipe)
        self.commit('Training settings')
        observe((3, 1, 3, 3), model)
        self.label('bad')
        self.commit('Annotation only')
        observe((-3, 1, 3, 3), transform | {FROZEN})
        doc = self.read(NUMBERS)
        doc['run']['settings']['seed'] = 4
        self.define(NUMBERS, doc)
        self.commit('Generator seed')
        observe((-3, 1, 3, 4), transform | {NUMBERS})
        implementation = self.code / 'mean.py'
        implementation.write_text(implementation.read_text().replace('return json.load', 'return 1 + json.load'))
        self.commit('Model implementation only')
        observe((-3, 2, 3, 4), model)
        product = Path(self.products(SCALED)[0]['directory']) / 'numbers.json'
        product.write_bytes(b'0' * product.stat().st_size)
        self.assertEqual(self.study(-3, 2, 3, 4, transform), checks[-1][-1])
        with self.opened() as project:
            trial = sweeps.show(project, GRID)['trials'][0]['reference']
        (Path(self.products(trial)[0]['directory']) / 'weights.json').unlink()
        self.assertEqual(self.study(-3, 2, 3, 4, set(), trials=1), checks[-1][-1])
        for rev, inputs, outputs in checks:
            self.fresh(rev)
            self.assertEqual(self.study(*inputs, all_jobs), outputs)
