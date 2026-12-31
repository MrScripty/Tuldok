"""Building a plan (docs/plans/definition-first-projects/spec-m6.md, sections 4 to 6 and 8): runs, products, states.

Placeholders and the precedence of build states are tested as pure functions.
Everything else needs a database and runs only when TULDOK_DATABASE_URL names
a disposable cluster (spec-m1-m2.md, section 1). Each of those tests copies
tests/fixtures/tuldok_project/buildable into a temporary directory, gives it
a fresh project id, makes its code a Git repository of its own with one
commit, points TULDOK_PROJECT_HOME at a temporary directory, connects the
fixture's environment to the interpreter running the tests, and drops the
project's schema afterwards. The commands are the fixture's stand-in scripts:
they need only the standard library, finish in well under a second, and are
made to fail, stall, pause or leave out an output through BUILDABLE_*
variables passed as extra environment. No GPU is used: the two "GPU" steps
only declare gpu: true and sleep.
"""
from contextlib import ExitStack
import fcntl
import hashlib
import json
import os
import select
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from unittest import mock
import uuid

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from project_test_home import simulated_project_home  # noqa: E402
from tuldok_project import builds, charts, environments, graph, launcher, plan, snapshot, store  # noqa: E402
from tuldok_project.store import ProjectError  # noqa: E402

REPOSITORY = Path(__file__).resolve().parents[1]
FIXTURE = REPOSITORY / 'tests' / 'fixtures' / 'tuldok_project' / 'buildable'
DATABASE = os.environ.get('TULDOK_DATABASE_URL')
GIT = ['git', '-c', 'user.name=Tuldok Test', '-c', 'user.email=test@example.invalid', '-c', 'commit.gpgsign=false']
TARGETS = ('datasets/numbers', 'recipes/fit-a', 'benchmarks/score')


def _documents():
    return {f'{path.parent.name}/{path.stem}': json.loads(path.read_text(encoding='utf-8'))
            for path in sorted((FIXTURE / 'project').glob('*/*.json'))}


class Fill(unittest.TestCase):
    """builds.fill: the placeholder rules of documents.py, with values."""

    def test_names_and_literal_braces(self):
        self.assertEqual(builds.fill('--out={output} {{x}} {inputs.a}/f', {'output': '/o', 'inputs.a': '/a'}),
                         '--out=/o {x} /a/f')
        self.assertEqual(builds.fill('{{{output}}}', {'output': 'o'}), '{o}')
        self.assertEqual(builds.fill('plain', {}), 'plain')

    def test_an_unknown_name_and_a_stray_brace(self):
        with self.assertRaises(KeyError) as raised:
            builds.fill('{inputs.b}', {'output': 'o'})
        self.assertEqual(raised.exception.args[0], 'inputs.b')
        for text in ('{output', 'out}', '{a{b}'):
            with self.assertRaises(ValueError):
                builds.fill(text, {'output': 'o'})


class States(unittest.TestCase):
    """graph.states' local argument for build states, and the plan's built action (section 5)."""

    def setUp(self):
        self.documents = _documents()

    def test_build_states_override_by_their_precedence(self):
        self.documents['recipes/fit-b']['earlier_work'] = {'rebuild': 'needs-work', 'reason': 'Test.'}
        local = {'datasets/numbers': 'built', 'recipes/fit-a': 'out-of-date', 'steps/gpu-one': 'running',
                 'steps/gpu-two': 'failed', 'recipes/fit-b': 'failed', 'benchmarks/score': 'ready',
                 'environments/test-python': 'ready', 'charts/score-ranking': 'built'}
        states = graph.states(self.documents, local)
        self.assertEqual(states['datasets/numbers'], 'built')
        self.assertEqual(states['recipes/fit-a'], 'out-of-date')
        self.assertEqual(states['steps/gpu-one'], 'running')
        self.assertEqual(states['steps/gpu-two'], 'failed')
        self.assertEqual(states['recipes/fit-b'], 'needs-work')   # held wins over failed (no product)
        self.assertEqual(states['benchmarks/score'], 'not-built')  # not a build state: ignored
        self.assertEqual(states['environments/test-python'], 'ready')
        self.assertEqual(states['charts/score-ranking'], 'none')
        built = graph.states(self.documents, {'recipes/fit-b': 'built'})
        self.assertEqual(built['recipes/fit-b'], 'built')           # a current product wins over needs-work

    def test_a_built_definition_carries_nothing_to_what_uses_it(self):
        self.documents['datasets/numbers']['earlier_work'] = {'rebuild': 'no', 'reason': 'Test.'}
        held = graph.states(self.documents)
        self.assertEqual((held['datasets/numbers'], held['recipes/fit-a']), ('cannot-rebuild', 'cannot-rebuild'))
        there = graph.states(self.documents, {'datasets/numbers': 'built'})
        self.assertEqual((there['datasets/numbers'], there['recipes/fit-a']), ('built', 'not-built'))
        stale = graph.states(self.documents, {'datasets/numbers': 'out-of-date'})
        self.assertEqual((stale['datasets/numbers'], stale['recipes/fit-a']), ('out-of-date', 'cannot-rebuild'))
        # Nothing passes through a built definition either: fit-b starting from a built fit-a is not held by the dataset.
        self.documents['recipes/fit-b']['run']['inputs'] = {'start': 'recipes/fit-a'}
        self.assertEqual(graph.states(self.documents)['recipes/fit-b'], 'cannot-rebuild')
        through = graph.states(self.documents, {'recipes/fit-a': 'built'})
        self.assertEqual((through['recipes/fit-a'], through['recipes/fit-b']), ('built', 'not-built'))

    def test_the_built_action_is_not_work(self):
        local = {'environments/test-python': 'ready', 'datasets/numbers': 'built', 'recipes/fit-a': 'out-of-date'}
        made = plan.make_plan(self.documents, ['recipes/fit-a'], local=local,
                              built={'recipes/fit-a': {'causes': ['its code changed'], 'scratch': False},
                                     'datasets/numbers': {'causes': [], 'scratch': True}})
        actions = {step['reference']: (step['action'], step['reasons'], step['scratch']) for step in made['steps']}
        self.assertEqual(actions, {'environments/test-python': ('ready', [], False),
                                   'datasets/numbers': ('built', [], True),
                                   'recipes/fit-a': ('build', ['its code changed'], False)})
        self.assertEqual(made['counts'], {'build': 1, 'set-up': 0, 'blocked': 0, 'ready': 1, 'built': 1})


class NoGit(unittest.TestCase):

    def test_a_code_root_outside_git_cannot_establish_freshness(self):
        with tempfile.TemporaryDirectory() as directory:
            self.assertEqual(builds._changes(directory, {'a' * 40}), {'a' * 40: 'not-in-git'})


def _writable(root):
    for current, directories, _files in os.walk(root):
        for name in directories:
            path = os.path.join(current, name)
            if not os.path.islink(path):
                os.chmod(path, 0o755)
    if os.path.isdir(root):
        os.chmod(root, 0o755)


@unittest.skipUnless(DATABASE, 'TULDOK_DATABASE_URL is not set; database tests need a disposable cluster.')
class BuildCase(unittest.TestCase):
    """A fresh Git-committed copy of the buildable fixture, its environment connected."""

    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.temporary = Path(directory.name)
        self.home = self.temporary / 'home'
        self.addCleanup(_writable, self.home)  # runs before the directory is removed
        self.enterContext(simulated_project_home(self.home))
        shutil.copytree(FIXTURE, self.temporary / 'buildable')
        self.root = self.temporary / 'buildable'
        self.folder = self.root / 'project'
        self.code = self.root / 'code'
        self.project_id = uuid.uuid4().hex
        project_file = self.folder / 'tuldok.json'
        document = json.loads(project_file.read_text(encoding='utf-8'))
        document['id'] = self.project_id
        project_file.write_text(json.dumps(document, indent=2) + '\n', encoding='utf-8')
        self.git('init', '-q')
        self.commit('The fixture.')
        self.addCleanup(store.drop_project, self.project_id)
        with self.opened() as project:
            self.assertTrue(environments.connect(project, 'environments/test-python', sys.executable)['ok'])

    def git(self, *arguments):
        subprocess.run([*GIT, '-C', str(self.root), *arguments], check=True, capture_output=True, timeout=60)

    def commit(self, message):
        self.git('add', '-A')
        self.git('commit', '-q', '-m', message)

    def opened(self):
        return store.open_project(self.folder)

    def plan(self, *targets, every=False):
        with self.opened() as project:
            return plan.build_plan(project, list(targets), every=every)

    def build(self, *targets, extra_env=None, scratch=False, answer=True):
        with self.opened() as project:
            made = plan.build_plan(project, list(targets), working_files=scratch, extra_env=extra_env)
        self.asked = []

        def confirm(given):
            self.asked.append(given)
            return answer

        return builds.execute(self.folder, made, confirm=confirm, extra_env=extra_env, scratch=scratch)

    def states(self):
        with self.opened() as project:
            return {row['reference']: row['state'] for row in project.definitions()}

    def runs(self, reference=None):
        with self.opened() as project:
            return builds.runs(project, reference)

    def products(self, reference=None):
        with self.opened() as project:
            return builds.products(project, reference)

    def status(self):
        with self.opened() as project:
            return builds.status(project)

    def ran(self, done):
        return [(item['reference'], item['subject'], item['state']) for item in done['steps']]

    def edit(self, reference, change):
        with self.opened() as project:
            document = project.definition(reference)['document']
            change(document)
            project.set_definition(reference, json.dumps(document, indent=2) + '\n')
            project.save()

    def write_code(self, path, text):
        target = self.code / path
        target.write_text(text, encoding='utf-8')

    def build_all(self):
        done = self.build('benchmarks/score')
        self.assertTrue(done['ok'], done)
        return done


class ExactSettings(BuildCase):
    ref = 'recipes/fit-b'
    first, second = '0.123456789123456789', '0.123456789123456788'

    def setUp(self):
        super().setUp()
        self.path = self.folder / (self.ref + '.json')
        self.text = self.path.read_text().replace('"scale": 0.5', '"scale": ' + self.first +
                                                ', "other": [-0, 1.00, 1e-70, 1e+20, "1.00", 9007199254740993]')
        self.path.write_text(self.text)
        self.write_code('train.py', """from pathlib import Path
import sys
settings = Path(sys.argv[sys.argv.index('--settings') + 1])
Path(sys.argv[-1], 'weights.json').write_bytes(settings.read_bytes())
""")
        self.commit('Observe the exact settings the command received.')

    def test_command_and_run_record_receive_saved_settings(self):
        self.assertTrue(self.build(self.ref)['ok'])
        result = self.products(self.ref)[0]
        actual = Path(result['directory'], 'weights.json').read_text()
        with self.opened() as project:
            record = builds.run_details(project, result['run_id'])
        self.assertEqual(record['settings'], actual)
        self.assertEqual(json.loads(actual, parse_int=str, parse_float=str),
                         json.loads(self.text, parse_int=str, parse_float=str)['run']['settings'])
        self.assertIn('"1.00"', actual)
        self.assertEqual(self.plan(self.ref)['counts']['build'], 0)

    def test_plans_share_exact_versions_and_survive_unsaved_edits(self):
        first = self.build(self.ref)
        again = self.build(self.ref)
        self.assertTrue(first['ok'] and again['ok'])
        with self.opened() as project:
            changed = self.text.replace(self.first, self.second)
            project.set_definition(self.ref, changed)
            for plan_id in (first['plan_id'], again['plan_id']):
                self.assertEqual(project.plan_definition(plan_id, self.ref), self.text)
                self.assertIsNone(project.plan_definition(plan_id, 'recipes/unrelated'))
            self.assertIsNone(project.plan_definition('0' * 32, self.ref))
            rows = project._execute('SELECT count(*) FROM {schema}.definition_versions WHERE text = %s',
                                    (self.text,)).fetchone()
            self.assertEqual(rows, (1,))
        later = self.build(self.ref)
        self.assertTrue(later['ok'])
        with self.opened() as project:
            project.revert_definition(self.ref)
            self.assertEqual(project.plan_definition(later['plan_id'], self.ref), changed)
            self.assertEqual(project.plan_definition(first['plan_id'], self.ref), self.text)

    def test_legacy_rounded_product_is_preserved_but_not_reused(self):
        self.assertTrue(self.build(self.ref)['ok'])
        run = self.runs(self.ref)[0]['id']
        with self.opened() as project:
            recorded = builds.run_details(project, run)
            proof, = project._execute('SELECT dependencies FROM {schema}.runs WHERE id = %s', (run,)).fetchone()
            self.assertEqual(proof['settings_sha256'], hashlib.sha256(recorded['settings'].encode()).hexdigest())
            project._execute("""UPDATE {schema}.runs SET settings = %s, dependencies = dependencies - 'settings_sha256'
                                 WHERE id = %s""", (json.dumps(json.loads(recorded['settings'])), run))
        self.assertEqual(self.plan(self.ref)['counts']['build'], 1)
        self.assertEqual(self.products(self.ref)[0]['run_id'], run)
        self.assertTrue(self.build(self.ref)['ok'])
        self.assertEqual(len(self.runs(self.ref)), 2)
        self.assertEqual(self.plan(self.ref)['counts']['build'], 0)

    def test_saved_text_and_stored_document_must_agree(self):
        self.assertTrue(self.build('datasets/numbers')['ok'])
        made = self.plan(self.ref)
        with self.opened() as project:
            project._execute("""UPDATE {schema}.definitions SET document = jsonb_set(document, ARRAY['run','settings','scale'], '4')
                                 WHERE directory = 'recipes' AND name = 'fit-b'""")
        with self.assertRaises(ProjectError) as stale:
            builds.execute(self.folder, made, confirm=lambda _: True)
        self.assertEqual(stale.exception.code, 'stale')
        self.assertFalse(self.runs(self.ref))

    def test_decimal_edit_after_approval_stops_before_launch(self):
        from tuldok_project import build_requests

        self.assertTrue(self.build('datasets/numbers')['ok'])
        made = self.plan(self.ref)
        with self.opened() as project:
            covered = build_requests.covers(project, made, [self.ref], every=False, scratch=False)
        self.path.write_text(self.text.replace(self.first, self.second))
        with self.assertRaises(ProjectError) as stale:
            builds.execute(self.folder, made, confirm=lambda _: True, expect=covered)
        self.assertEqual(stale.exception.code, 'stale')
        self.assertFalse(self.runs(self.ref))

    def test_distinct_decimals_invalidate_only_their_consumers(self):
        self.assertEqual(float(self.first), float(self.second))
        for scratch in (False, True):
            with self.subTest(scratch=scratch):
                self.assertTrue(self.build(self.ref, scratch=scratch)['ok'])
                self.assertEqual(self.plan(self.ref)['counts']['build'], 0)
                self.first, self.second = self.second, self.first
                self.text = self.text.replace(self.second, self.first)
                self.path.write_text(self.text)
                self.commit('Change only the last decimal place.')
                self.assertEqual(self.plan('datasets/numbers')['counts']['build'], 0)
                self.assertEqual(self.plan(self.ref)['counts']['build'], 1)


class FullBuild(BuildCase):

    def test_a_full_build_from_nothing(self):
        before = self.states()
        self.assertEqual({reference: before[reference] for reference in TARGETS},
                         {reference: 'not-built' for reference in TARGETS})
        with mock.patch.object(environments, 'probe', wraps=environments.probe) as probe:
            done = self.build('benchmarks/score')
        self.assertEqual(probe.call_count, 1)  # the environment is checked once per build
        self.assertTrue(done['ok'])
        self.assertEqual(len(self.asked), 1)
        self.assertEqual(self.ran(done), [('datasets/numbers', '', 'succeeded'), ('recipes/fit-a', '', 'succeeded'),
                                          ('benchmarks/score', 'fit-a', 'succeeded'),
                                          ('benchmarks/score', 'zero', 'succeeded')])
        after = self.states()
        self.assertEqual({reference: after[reference] for reference in TARGETS},
                         {reference: 'built' for reference in TARGETS})
        self.assertEqual(after['recipes/fit-b'], 'not-built')

        products = {(item['reference'], item['subject']): item for item in self.products()}
        self.assertEqual(sorted(products), [('benchmarks/score', 'fit-a'), ('benchmarks/score', 'zero'),
                                            ('datasets/numbers', ''), ('recipes/fit-a', '')])
        for item in products.values():
            self.assertFalse(item['scratch'])
            self.assertEqual(item['directory'], os.path.join(self.home, self.project_id, 'runs', item['run_id'], 'output'))
            for output in item['outputs'].values():
                self.assertEqual(output['bytes'], os.path.getsize(os.path.join(item['directory'], output['path'])))
        self.assertEqual(products['recipes/fit-a', '']['outputs'],
                         {'weights': {'path': 'weights.json', 'role': 'weights',
                                      'bytes': products['recipes/fit-a', '']['outputs']['weights']['bytes']}})

        runs = {(row['reference'], row['subject']): row for row in self.runs()}
        commit = subprocess.run(['git', '-C', str(self.root), 'rev-parse', 'HEAD'], capture_output=True,
                                text=True, check=True).stdout.strip()
        data, fit = runs['datasets/numbers', ''], runs['recipes/fit-a', '']
        self.assertEqual((fit['commit'], fit['scratch'], fit['owner_pid']), (commit, False, os.getpid()))
        self.assertEqual(fit['argv'][0], sys.executable)
        self.assertEqual(fit['inputs'], {'data': {'reference': 'datasets/numbers', 'run_id': data['id'],
                                                  'output': 'data'}})
        self.assertEqual(fit['argv'][1:5], ['train.py', '--data',
                                            os.path.join(products['datasets/numbers', '']['directory'], 'numbers.json'),
                                            '--settings'])
        suffix = hashlib.sha256(b'code\0').hexdigest()[:12]
        snapshot_root = os.path.join(self.home, self.project_id, 'code', f'{commit}-{suffix}', 'code')
        self.assertEqual(fit['argv'][5], os.path.join(snapshot_root, 'settings/fit-a.json'))
        self.assertEqual(fit['environment']['interpreter'], sys.executable)
        self.assertEqual(runs['benchmarks/score', 'fit-a']['inputs']['{recipe}']['run_id'], fit['id'])
        self.assertIn(os.path.join(products['recipes/fit-a', '']['directory'], 'weights.json'),
                      runs['benchmarks/score', 'fit-a']['argv'])
        self.assertIn('constant:0', runs['benchmarks/score', 'zero']['argv'])
        with self.opened() as project:
            env = project._execute('SELECT env, settings FROM {schema}.runs WHERE id = %s', (data['id'],)).fetchone()
        self.assertEqual(env[0]['CUDA_VISIBLE_DEVICES'], '')
        self.assertEqual((env[0]['PYTHONDONTWRITEBYTECODE'], env[0]['PYTHONUNBUFFERED']), ('1', '1'))
        self.assertEqual(env[0]['BUILDABLE_LABEL'], f'numbers in {products["datasets/numbers", ""]["directory"]}')
        self.assertEqual(env[0]['TULDOK_SNAPSHOT_COMMIT'], commit)
        self.assertTrue(set(env[0]) <= {*builds.PASSED_VARIABLES, 'PYTHONDONTWRITEBYTECODE', 'PYTHONUNBUFFERED',
                                        'TULDOK_SNAPSHOT_COMMIT',
                                        'CUDA_VISIBLE_DEVICES', 'BUILDABLE_LABEL'})
        settings_path = os.path.join(data['directory'], 'settings.json')
        self.assertEqual(json.loads(Path(settings_path).read_text()), {'count': 6, 'seed': 3})
        self.assertEqual(env[1], Path(settings_path).read_text())
        self.assertFalse(os.access(snapshot_root, os.W_OK))
        event = launcher.progress(fit['directory'])['event']
        self.assertEqual((event['stage'], event['completed'], event['total']), ('fit', 4, 4))

        with self.opened() as project:
            summaries = project.result_summaries('score', metric='error')
            self.assertEqual(sorted({(item.row.subject, item.origin, item.row.count) for item in summaries}),
                             [('fit-a', 'values', 6), ('zero', 'values', 6)])
            data_chart = charts.chart_data(project, 'charts/score-ranking')
        points = data_chart['series'][0]['points']
        self.assertEqual(sorted(point['subject'] for point in points), ['fit-a', 'zero'])
        self.assertEqual(data_chart['missing'], [])

    def test_targeted_checks_leave_an_unrelated_dataset_unread(self):
        self.build_all()
        data = Path(self.products('datasets/numbers')[0]['directory'], 'numbers.json')
        data.write_bytes(b'x' * data.stat().st_size)
        opened = []
        original = os.open

        def record(path, *args, **kwargs):
            if path == str(data):
                opened.append(path)
            return original(path, *args, **kwargs)

        with mock.patch('os.open', record):
            self.assertEqual(self.plan('steps/gpu-one')['counts']['build'], 1)
            with self.opened() as project:
                project.definition('steps/gpu-one')
            self.assertEqual(opened, [])
            self.assertEqual(self.plan('charts/score-ranking')['counts']['build'], 3)
            self.assertEqual(opened, [str(data)])
        self.assertEqual(self.status()['datasets/numbers']['state'], 'out-of-date')

    def test_a_second_build_runs_nothing(self):
        self.build_all()
        count = len(self.runs())
        made = self.plan('benchmarks/score')
        self.assertEqual(made['counts']['build'], 0)
        self.assertEqual({step['reference']: step['action'] for step in made['steps']},
                         {'environments/test-python': 'ready', 'datasets/numbers': 'built',
                          'recipes/fit-a': 'built', 'benchmarks/score': 'built'})
        with mock.patch.object(environments, 'probe', wraps=environments.probe) as probe:
            done = self.build('benchmarks/score')
        self.assertEqual(probe.call_count, 0)
        self.assertTrue(done['ok'])
        self.assertEqual(done['steps'], [])
        self.assertEqual(done['skipped'], list(TARGETS))
        self.assertEqual(len(self.runs()), count)

    def test_a_product_made_current_replaces_the_earlier_one(self):
        self.build_all()
        first = {item['reference']: item['run_id'] for item in self.products()}
        self.edit('datasets/numbers', lambda document: document['run']['settings'].update(count=5))
        self.build('datasets/numbers')
        with self.opened() as project:
            rows = project._execute("SELECT run_id, current FROM {schema}.products "
                                    "WHERE reference = 'datasets/numbers'").fetchall()
        self.assertEqual(len(rows), 2)
        self.assertEqual(dict(rows)[first['datasets/numbers']], False)
        self.assertTrue(os.path.isdir(self.runs('datasets/numbers')[1]['directory']))  # nothing deleted


class OutOfDate(BuildCase):
    """The four causes of section 5, each with the plan's reasons and a rebuild of only what is needed."""

    def step(self, made, reference):
        return next(step for step in made['steps'] if step['reference'] == reference)

    def rebuild(self, expected):
        count = len(self.runs())
        done = self.build('benchmarks/score')
        self.assertTrue(done['ok'], done)
        self.assertEqual(self.ran(done), expected)
        self.assertEqual(len(self.runs()), count + len(expected))
        states = self.states()
        self.assertEqual({reference: states[reference] for reference in TARGETS},
                         {reference: 'built' for reference in TARGETS})

    def test_the_definition_changed(self):
        self.build_all()
        self.edit('recipes/fit-a', lambda document: document.update(description='Now described.'))
        states = self.states()
        self.assertEqual((states['datasets/numbers'], states['recipes/fit-a'], states['benchmarks/score']),
                         ('built', 'out-of-date', 'out-of-date'))
        made = self.plan('benchmarks/score')
        fit = self.step(made, 'recipes/fit-a')
        self.assertEqual(fit['action'], 'build')
        self.assertEqual(len(fit['reasons']), 1)
        self.assertTrue(fit['reasons'][0].startswith('its definition changed since run'))
        self.assertEqual(self.step(made, 'benchmarks/score')['reasons'],
                         ['subject fit-a: the recipe recipes/fit-a of its subject is out of date'])
        self.assertEqual(self.step(made, 'datasets/numbers')['action'], 'built')
        self.rebuild([('recipes/fit-a', '', 'succeeded'), ('benchmarks/score', 'fit-a', 'succeeded')])

    def test_lost_weights_and_truncated_subject_rebuild_only_their_consumers(self):
        self.build_all()
        weights = Path(self.products('recipes/fit-a')[0]['directory']) / 'weights.json'
        weights.rename(weights.with_suffix('.lost'))
        self.assertIn('weights.json', self.status()['recipes/fit-a']['causes'][0])
        self.rebuild([('recipes/fit-a', '', 'succeeded'), ('benchmarks/score', 'fit-a', 'succeeded')])
        zero = next(p for p in self.products('benchmarks/score') if p['subject'] == 'zero')
        (Path(zero['directory']) / 'values.json').write_bytes(b'{}')
        self.assertEqual(self.plan('benchmarks/score')['steps'][-1]['subjects']['run'], ['zero'])
        self.rebuild([('benchmarks/score', 'zero', 'succeeded')])

    def test_only_a_changed_subject_needs_rescoring(self):
        self.build_all()
        self.edit('benchmarks/score', lambda doc: doc['subjects'][1].update(argument='constant:1'))
        self.rebuild([('benchmarks/score', 'zero', 'succeeded')])

    def test_changed_runtime_requirements_invalidate_products(self):
        self.build_all()
        self.edit('environments/test-python', lambda doc: doc['packages'].update(jsonschema='0.0.0'))
        self.assertIn('environments/test-python', self.status()['datasets/numbers']['causes'][0])
        self.assertEqual(self.states()['environments/test-python'], 'failing')
        with self.opened() as project:
            self.assertFalse(environments.show(project, 'environments/test-python')['ok'])
        self.assertEqual(self.plan('benchmarks/score')['counts']['build'], 3)

    def test_equal_size_change_after_planning_stops_the_consumer(self):
        self.build('datasets/numbers')
        made = self.plan('recipes/fit-a')
        path = Path(self.products('datasets/numbers')[0]['directory'], 'numbers.json')
        path.write_bytes(path.read_bytes().replace(b'0.', b'1.', 1))
        done = builds.execute(self.folder, made, confirm=lambda _: True)
        self.assertFalse(done['ok'])
        self.assertIn('Cannot use datasets/numbers', done['steps'][0]['problem'])
        self.assertIn('content', done['steps'][0]['problem'])

    def test_a_directory_only_product_binds_relative_paths_and_bytes(self):
        self.edit('recipes/fit-a', lambda doc: doc['run']['inputs'].update(data='datasets/numbers'))
        self.edit('benchmarks/score', lambda doc: doc['run']['inputs'].update(data='datasets/numbers'))
        self.edit('datasets/numbers', lambda doc: doc['run'].pop('outputs'))
        self.commit('Expose the entire dataset directory.')
        self.build('datasets/numbers')
        path = Path(self.products('datasets/numbers')[0]['directory'], 'numbers.json')
        self.assertEqual(self.status()['datasets/numbers']['state'], 'built')
        path.rename(path.with_name('changed.json'))
        self.assertEqual(self.status()['datasets/numbers']['state'], 'out-of-date')
        self.assertIn('content', self.status()['datasets/numbers']['causes'][0])

    def test_product_lost_after_planning_stops_the_consumer_before_launch(self):
        self.build('datasets/numbers')
        made = self.plan('recipes/fit-a')
        root = Path(self.products('datasets/numbers')[0]['directory'])
        root.rename(root.with_name('unavailable'))
        done = builds.execute(self.folder, made, confirm=lambda _: True)
        self.assertFalse(done['ok'])
        self.assertIn('Cannot use datasets/numbers', done['steps'][0]['problem'])
        self.assertEqual(self.plan('recipes/fit-a')['counts']['build'], 2)

    def test_the_settings_file_changed(self):
        self.build_all()
        self.write_code('settings/fit-a.json', '{"steps": 2, "scale": 1.0}\n')
        self.commit('Fewer steps.')
        reasons = self.step(self.plan('benchmarks/score'), 'recipes/fit-a')['reasons']
        self.assertEqual(len(reasons), 1)
        self.assertTrue(reasons[0].startswith('its settings file settings/fit-a.json changed since run'), reasons)
        self.rebuild([('recipes/fit-a', '', 'succeeded'), ('benchmarks/score', 'fit-a', 'succeeded')])
        fit = self.runs('recipes/fit-a')[0]
        self.assertEqual(launcher.progress(fit['directory'])['event']['total'], 2)

    def test_an_input_was_rebuilt(self):
        self.build_all()
        self.edit('datasets/numbers', lambda document: document['run']['settings'].update(count=4))
        self.assertEqual(self.states()['recipes/fit-a'], 'out-of-date')
        self.assertEqual(self.step(self.plan('recipes/fit-a'), 'recipes/fit-a')['reasons'],
                         ['its input data (datasets/numbers) is out of date'])
        done = self.build('datasets/numbers')
        self.assertEqual(self.ran(done), [('datasets/numbers', '', 'succeeded')])
        made = self.plan('benchmarks/score')
        new_run = self.runs('datasets/numbers')[0]['id']
        self.assertEqual(self.step(made, 'recipes/fit-a')['reasons'],
                         [f'its input data (datasets/numbers) was rebuilt since (now run {new_run[:12]})'])
        score = self.step(made, 'benchmarks/score')['reasons']
        self.assertIn(f'subject zero: its input data (datasets/numbers) was rebuilt since (now run {new_run[:12]})',
                      score)
        self.rebuild([('recipes/fit-a', '', 'succeeded'), ('benchmarks/score', 'fit-a', 'succeeded'),
                      ('benchmarks/score', 'zero', 'succeeded')])

    def test_an_input_has_no_current_product(self):
        self.build_all()
        with self.opened() as project:
            project._execute("UPDATE {schema}.products SET current = false WHERE reference = 'datasets/numbers'")
            self.assertEqual(builds.status(project)['recipes/fit-a']['causes'],
                             ['its input data (datasets/numbers) has no current product'])

    def test_the_code_changed(self):
        self.build_all()
        self.write_code('train.py', (self.code / 'train.py').read_text() + '# changed\n')
        self.commit('Change training.')
        with mock.patch.object(snapshot, 'changed_since', wraps=snapshot.changed_since) as changed:
            states = self.states()
        self.assertEqual(changed.call_count, 1)  # one distinct commit among the current products
        self.assertEqual((states['datasets/numbers'], states['recipes/fit-a'], states['benchmarks/score']),
                         ('built', 'out-of-date', 'out-of-date'))
        made = self.plan('benchmarks/score')
        reasons = self.step(made, 'recipes/fit-a')['reasons']
        self.assertEqual(len(reasons), 1)
        self.assertTrue(reasons[0].startswith('its code changed since commit') and reasons[0].endswith(': train.py'))
        self.rebuild([('recipes/fit-a', '', 'succeeded'), ('benchmarks/score', 'fit-a', 'succeeded')])
        # Two commits now among the current products: one call each.
        with mock.patch.object(snapshot, 'changed_since', wraps=snapshot.changed_since) as changed:
            self.states()
        self.assertEqual(changed.call_count, 2)

    def test_an_uncommitted_change_counts_too(self):
        self.build_all()
        self.write_code('make_data.py', (self.code / 'make_data.py').read_text() + '# changed\n')
        self.assertEqual(self.states()['datasets/numbers'], 'out-of-date')


class Scratch(BuildCase):
    def test_only_a_managed_archive_can_supply_the_snapshot_commit(self):
        script = self.code / 'train.py'
        self.write_code('train.py', script.read_text() + """
import os
print('revision=' + os.environ.get('TULDOK_SNAPSHOT_COMMIT', 'scratch'))
""")
        self.commit('Report the revision seen by a child.')
        for scratch in (False, True):
            self.write_code('train.py', script.read_text() + '# new revision\n')
            if not scratch:
                self.commit('Build a clean archive.')
            done = self.build('recipes/fit-a', scratch=scratch, extra_env={'TULDOK_SNAPSHOT_COMMIT': 'forged'})
            self.assertTrue(done['ok'], done)
            run = self.runs('recipes/fit-a')[0]
            self.assertEqual(run['scratch'], scratch)
            log = (Path(run['directory']) / 'stdout.log').read_text()
            self.assertIn('revision=' + ('scratch' if scratch else run['commit']), log.splitlines())


    def test_hidden_edit_refuses_a_new_fit_and_invalidates_the_old_one(self):
        ref = 'recipes/fit-a'
        self.git('update-index', '--assume-unchanged', 'code/train.py')
        original = (self.code / 'train.py').read_text()
        self.write_code('train.py', original + '# hidden training change\n')
        with self.assertRaises(ProjectError) as raised:
            self.build(ref)
        self.assertEqual((raised.exception.code, raised.exception.files), ('dirty', ['train.py']))
        self.assertFalse(self.runs())
        self.write_code('train.py', original)
        self.assertTrue(self.build(ref)['ok'])
        self.write_code('train.py', original + '# a second edit\n')
        self.assertEqual(self.states()[ref], 'out-of-date')
        self.write_code('train.py', original)
        self.assertEqual(self.states()[ref], 'built')
        self.assertEqual(len(self.runs(ref)), 1)

    def test_a_dirty_tree_is_refused_without_scratch(self):
        self.write_code('train.py', (self.code / 'train.py').read_text() + '# not committed\n')
        with self.assertRaises(ProjectError) as raised:
            self.build('recipes/fit-a')
        self.assertEqual((raised.exception.code, raised.exception.files), ('dirty', ['train.py']))
        self.assertEqual(self.asked, [])
        self.assertEqual(self.runs(), [])

    def test_a_scratch_build_on_a_dirty_tree_is_marked(self):
        self.write_code('train.py', (self.code / 'train.py').read_text() + '# not committed\n')
        done = self.build('recipes/fit-a', scratch=True)
        self.assertTrue(done['ok'], done)
        self.assertEqual(self.states()['recipes/fit-a'], 'built')
        self.assertTrue(all(item['scratch'] for item in self.products()))
        fit = self.runs('recipes/fit-a')[0]
        self.assertTrue(fit['scratch'])
        self.assertTrue(fit['argv'][5].startswith(str(self.code)))  # the code root in place
        made = self.plan('recipes/fit-a')
        self.assertEqual({step['reference']: (step['action'], step['scratch']) for step in made['steps']},
                         {'environments/test-python': ('ready', False), 'datasets/numbers': ('built', True),
                          'recipes/fit-a': ('built', True)})
        self.commit('Now committed.')
        self.write_code('train.py', (self.code / 'train.py').read_text() + '# more\n')
        self.commit('And changed again.')
        self.assertEqual(self.states()['recipes/fit-a'], 'built')  # never out of date because of code


class Failures(BuildCase):
    """A step that does not succeed stops the build; later steps are not run."""

    def assert_stopped_at_fit(self, done, state):
        self.assertFalse(done['ok'])
        self.assertEqual(self.ran(done), [('datasets/numbers', '', 'succeeded'), ('recipes/fit-a', '', state)])
        self.assertEqual(self.runs('benchmarks/score'), [])
        states = self.states()
        self.assertEqual((states['datasets/numbers'], states['recipes/fit-a'], states['benchmarks/score']),
                         ('built', 'failed', 'not-built'))
        self.assertEqual(self.products('recipes/fit-a'), [])
        return self.runs('recipes/fit-a')[0]

    def test_a_failing_command(self):
        done = self.build('benchmarks/score', extra_env={'BUILDABLE_FAIL': 'train'})
        run = self.assert_stopped_at_fit(done, 'failed')
        self.assertEqual(run['exit_status'], 3)
        self.assertIn('exited with status 3', run['problem'])
        self.assertIn('failing as asked', Path(run['directory'], 'stderr.log').read_text())
        reasons = next(step for step in self.plan('benchmarks/score')['steps']
                       if step['reference'] == 'recipes/fit-a')['reasons']
        self.assertTrue(reasons[0].startswith(f'its last run {run["id"][:12]} ended failed'), reasons)
        done = self.build('benchmarks/score')  # the cause gone, the rest is built
        self.assertTrue(done['ok'])
        self.assertEqual([item['reference'] for item in done['steps']],
                         ['recipes/fit-a', 'benchmarks/score', 'benchmarks/score'])

    def test_a_timed_out_command(self):
        self.edit('recipes/fit-a', lambda document: document['run'].update(resources={'wall_hours': 0.0003}))
        started = time.monotonic()
        done = self.build('benchmarks/score', extra_env={'BUILDABLE_STALL': 'train'})
        self.assertLess(time.monotonic() - started, 20)
        run = self.assert_stopped_at_fit(done, 'timed-out')
        self.assertIn('wall-time limit', run['problem'])

    def test_a_missing_output(self):
        done = self.build('benchmarks/score', extra_env={'BUILDABLE_SKIP_OUTPUT': 'train'})
        run = self.assert_stopped_at_fit(done, 'failed')
        self.assertEqual(run['problem'], 'The declared output weights (weights.json) was not written.')
        self.assertEqual(run['exit_status'], 0)

    def test_a_refused_results_file(self):
        done = self.build('benchmarks/score', extra_env={'BUILDABLE_BAD_RESULTS': '1'})
        self.assertFalse(done['ok'])
        self.assertEqual(self.ran(done)[-1], ('benchmarks/score', 'fit-a', 'failed'))
        self.assertEqual(len(done['steps']), 3)  # the subject zero was not run
        run = self.runs('benchmarks/score')[0]
        self.assertTrue(run['problem'].startswith('The results file values.json was refused: /values/0/metric:'),
                        run['problem'])
        self.assertEqual(self.products('benchmarks/score'), [])
        self.assertEqual(self.states()['benchmarks/score'], 'failed')
        with self.opened() as project:
            self.assertEqual(project.result_summaries('score'), [])

    def test_an_environment_that_is_not_ready(self):
        with self.opened() as project:
            environments.disconnect(project, 'environments/test-python')
        with self.assertRaises(ProjectError) as raised:
            self.build('benchmarks/score')
        self.assertEqual(raised.exception.code, 'not-ready')
        self.assertIn('set it up or connect an interpreter', str(raised.exception))
        self.assertEqual(self.runs(), [])

    def test_a_missing_program_fails_before_anything_runs(self):
        self.edit('datasets/numbers', lambda document: document['run'].update(
            command=['no-such-program-tuldok', '{output}']))
        done = self.build('benchmarks/score')
        self.assertEqual(self.ran(done), [('datasets/numbers', '', 'failed')])
        run = self.runs()[0]
        self.assertEqual(run['problem'], 'The program no-such-program-tuldok was not found on PATH.')
        self.assertIsNone(run['started_at'])
        self.assertFalse(os.path.exists(run['directory']))

    def test_a_blocked_target_is_refused_before_asking(self):
        self.edit('recipes/fit-a', lambda document: document.update(
            earlier_work={'rebuild': 'needs-work', 'reason': 'Its command needs a change.'}))
        with self.assertRaises(ProjectError) as raised:
            self.build('recipes/fit-a')
        self.assertEqual(raised.exception.code, 'blocked')
        self.assertEqual(self.asked, [])
        self.assertEqual(self.runs(), [])

    def test_a_refused_confirmation_runs_nothing(self):
        done = self.build('benchmarks/score', answer=False)
        self.assertEqual((done['confirmed'], done['ok'], done['steps']), (False, False, []))
        self.assertEqual(self.runs(), [])
        with self.opened() as project:
            self.assertEqual(project._execute('SELECT count(*) FROM {schema}.definition_versions').fetchone(), (0,))


def reused_pid():
    """Simulate a different start time for a PID that still answers signal zero."""
    name, record = Path('/proc/self/stat').read_bytes().rsplit(b') ', 1)
    fields = record.split()
    fields[19] = str(int(fields[19]) + 1).encode()
    return mock.patch.object(launcher, '_proc_file', return_value=name + b') ' + b' '.join(fields))


class Ownership(BuildCase):
    """The project lock while a command runs, the GPU lock, orphans, removal."""

    def cli(self, *arguments, **options):
        environment = dict(os.environ, PYTHONDONTWRITEBYTECODE='1')
        return subprocess.Popen([sys.executable, '-m', 'tuldok_project', *map(str, arguments)], cwd=REPOSITORY,
                                env={**environment, **options.pop('env', {})}, stdout=subprocess.PIPE,
                                stderr=subprocess.PIPE, text=True, **options)

    def test_the_project_is_not_held_while_a_command_runs(self):
        hold = self.temporary / 'hold'
        hold.mkdir()
        child = self.cli('build', self.folder, 'datasets/numbers', '--yes', '--env', f'BUILDABLE_HOLD=make_data:{hold}')
        try:
            deadline = time.monotonic() + 30
            while not (hold / 'started').exists():
                self.assertIsNone(child.poll(), child.stderr.read() if child.poll() is not None else '')
                self.assertLess(time.monotonic(), deadline)
                time.sleep(0.05)
            with self.opened() as project:  # a second connection opens it while the command runs
                rows = builds.runs(project)
                self.assertEqual([(row['state'], row['owner_pid']) for row in rows], [('running', child.pid)])
                self.assertEqual({row['reference']: row['state'] for row in project.definitions()}['datasets/numbers'],
                                 'running')
                self.assertEqual(plan.build_plan(project, ['datasets/numbers'])['steps'][1]['state'], 'running')
        finally:
            (hold / 'release').touch()
            stdout, stderr = child.communicate(timeout=60)
        self.assertEqual(child.returncode, 0, stderr)
        self.assertEqual(self.states()['datasets/numbers'], 'built')

    def test_gpu_steps_take_turns(self):
        first = self.cli('build', self.folder, 'steps/gpu-one', '--yes', env={'CUDA_VISIBLE_DEVICES': '7',
                                                                              'BUILDABLE_HOLD_SECONDS': '1.0'})
        try:
            line = ''
            while not line.startswith('start'):
                line = first.stdout.readline()
                self.assertTrue(line, first.stderr.read() if first.poll() is not None else 'no start line')
            second = self.cli('build', self.folder, 'steps/gpu-two', '--yes', env={'BUILDABLE_HOLD_SECONDS': '0.2'})
            outputs = [process.communicate(timeout=60) for process in (second,)]
        finally:
            rest = first.communicate(timeout=60)
        self.assertEqual(first.returncode, 0, rest[1])
        self.assertEqual(second.returncode, 0, outputs[0][1])
        times = {}
        for item in self.products():
            times[item['reference']] = json.loads(Path(item['directory'], 'times.json').read_text())
        self.assertGreaterEqual(times['steps/gpu-two']['started'], times['steps/gpu-one']['ended'])
        self.assertEqual(times['steps/gpu-one']['cuda_visible_devices'], '7')  # left as the caller has it
        self.assertTrue((self.home / builds.GPU_LOCK).exists())

    def test_gpu_reservation_survives_builder_exit_until_custodian_finishes(self):
        hold = self.temporary / 'shutdown'
        hold.mkdir()
        self.write_code('hold.py', f"""
from pathlib import Path
import signal, time
hold = Path({str(hold)!r})
lock = Path({str(self.home / builds.GPU_LOCK)!r})
if any(fd.resolve() == lock or fd.resolve().name.startswith('socket:[') for fd in Path('/proc/self/fd').iterdir()):
    (hold / 'leaked').touch()
signal.signal(signal.SIGTERM, lambda *_: (hold / 'stopping').touch())
(hold / 'ready').touch()
deadline = time.monotonic() + 40
while not (hold / 'release').exists() and time.monotonic() < deadline:
    time.sleep(0.02)
(hold / 'finished').touch()
""")
        self.commit('Stay alive while the custodian stops this CPU stand-in.')
        child = self.cli('build', self.folder, 'steps/gpu-one', '--yes', env={'CUDA_VISIBLE_DEVICES': ''})
        try:
            deadline = time.monotonic() + 30
            while not (hold / 'ready').exists():
                self.assertIsNone(child.poll())
                self.assertLess(time.monotonic(), deadline)
                time.sleep(0.02)
            self.assertFalse((hold / 'leaked').exists())
            child.kill()
            child.wait(timeout=10)
            deadline = time.monotonic() + 5
            while not (hold / 'stopping').exists():
                self.assertLess(time.monotonic(), deadline)
                time.sleep(0.02)
            with self.assertRaisesRegex(ProjectError, 'GPU is busy'), builds.gpu_slot(True):
                pass
            with mock.patch.dict(os.environ, TULDOK_PROJECT_HOME=str(self.temporary / 'second')):
                with self.assertRaisesRegex(ProjectError, 'GPU is busy'), builds.gpu_slot(True):
                    pass
            self.assertFalse((hold / 'finished').exists())
        finally:
            (hold / 'release').touch()
            child.communicate(timeout=30)
        deadline = time.monotonic() + 10
        while True:
            try:
                with builds.gpu_slot(True):
                    self.assertTrue((hold / 'finished').exists())
                    break
            except ProjectError as error:
                self.assertEqual(error.code, 'busy')
                self.assertLess(time.monotonic(), deadline)
                time.sleep(0.02)

        with mock.patch.dict(os.environ, TULDOK_PROJECT_HOME=str(self.temporary / 'second')), builds.gpu_slot(True):
            pass

    def test_cancel_while_waiting_for_the_gpu_starts_no_command(self):
        self._cancel_gpu_wait(other_home=False)

    def test_cancel_while_waiting_for_another_profile_starts_no_command(self):
        self._cancel_gpu_wait(other_home=True)

    def _cancel_gpu_wait(self, *, other_home):
        self.home.mkdir(exist_ok=True)
        child = None
        try:
            with ExitStack() as held:
                if other_home:
                    with mock.patch.dict(os.environ, TULDOK_PROJECT_HOME=str(self.temporary / 'second')):
                        held.enter_context(builds.gpu_slot(True))
                else:
                    slot = held.enter_context((self.home / builds.GPU_LOCK).open('a'))
                    fcntl.flock(slot, fcntl.LOCK_EX)
                child = self.cli('build', self.folder, 'steps/gpu-one', '--yes', env={'CUDA_VISIBLE_DEVICES': ''})
                deadline, output = time.monotonic() + 30, b''
                while True:
                    wait = max(0, deadline - time.monotonic())
                    self.assertTrue(select.select([child.stdout], [], [], wait)[0], output)
                    chunk = os.read(child.stdout.fileno(), 4096)
                    self.assertTrue(chunk, output)
                    output += chunk
                    start = next((s for s in output.split(b'\n')[:-1] if s.startswith(b'start ')), None)
                    if start:
                        run = start.split()[-1].decode()
                        break
                directory = self.runs('steps/gpu-one')[0]['directory']
                marker = Path(directory, 'waiting-for-gpu')
                while not marker.exists() and time.monotonic() < deadline:
                    time.sleep(0.02)
                self.assertTrue(marker.exists())
                self.assertTrue(next(builds.follow(self.folder, run))['run']['waiting_for_gpu'])
                read = self.cli('progress', self.folder, run, '--json')
                progress, errors = read.communicate(timeout=10)
                self.assertEqual(read.returncode, 0, errors)
                self.assertTrue(json.loads(progress)['waiting_for_gpu'])
                self.assertIsNone(json.loads(progress)['event'])
                with self.opened() as project:
                    builds.cancel(project, run)
                child.communicate(timeout=5)
                self.assertFalse(marker.exists())
                self.assertNotIn('waiting_for_gpu', next(builds.follow(self.folder, run))['run'])
                row = self.runs('steps/gpu-one')[0]
                self.assertEqual(row['state'], 'cancelled')
                self.assertIn('No command started', row['problem'])
                self.assertFalse(Path(row['directory'], 'stdout.log').exists())
                self.assertFalse(self.products('steps/gpu-one'))
        finally:
            if child and child.poll() is None:
                child.communicate(timeout=30)

    def test_profile_wait_retries_after_release_and_allows_cpu_work(self):
        cancel = self.temporary / 'cancel'
        marker = self.temporary / builds.GPU_WAIT
        with ExitStack() as held:
            with mock.patch.dict(os.environ, TULDOK_PROJECT_HOME=str(self.temporary / 'second')):
                held.enter_context(builds.gpu_slot(True))
            with builds.gpu_slot(False) as cpu:
                self.assertIsNone(cpu)

            def release(_):
                self.assertTrue(marker.exists())
                held.close()

            with mock.patch.object(builds.time, 'sleep', side_effect=release) as wait:
                with builds.gpu_slot(True, cancel_file=str(cancel)):
                    self.assertFalse(marker.exists())
                    wait.assert_called_once()

    def test_reservation_setup_failure_never_allows_a_gpu_launch(self):
        with mock.patch('socket.socket.bind', side_effect=PermissionError('denied')):
            with self.assertRaises(PermissionError), builds.gpu_slot(True):
                self.fail('reservation failed')
        with builds.gpu_slot(True):
            pass

    def test_estimation_respects_an_occupied_slot_but_cpu_work_continues(self):
        self.home.mkdir(exist_ok=True)
        self.edit('recipes/fit-a', lambda d: d['run'].update(resources={'gpu': True}))
        self.commit('Reserve the GPU for the stand-in.')
        with (self.home / builds.GPU_LOCK).open('a') as slot:
            fcntl.flock(slot, fcntl.LOCK_EX)
            self.assertTrue(self.build('datasets/numbers')['ok'])
            with mock.patch.object(launcher, 'run', wraps=launcher.run) as run:
                blocked = builds.estimate(self.folder, ['recipes/fit-a'])['steps'][-1]
                self.assertEqual(blocked['result'], 'failed')
                self.assertIn('GPU is busy', blocked['reason'])
                run.assert_not_called()
        self.assertEqual(builds.estimate(self.folder, ['recipes/fit-a'])['steps'][-1]['result'], 'measured')

    def test_undeclared_steps_cannot_unmask_cuda_with_an_environment_override(self):
        target = 'datasets/numbers'
        override = {'CUDA_VISIBLE_DEVICES': 'fixture-only'}
        with mock.patch.object(launcher, 'run', wraps=launcher.run) as run:
            result = self.build(target, extra_env=override)
            self.assertIn('CUDA_VISIBLE_DEVICES', result['steps'][0]['problem'] or '')
            self.edit(target, lambda d: d['run'].update(env=override))
            self.commit('Try to override the CPU mask in a definition.')
            result = self.build(target)
            self.assertIn('CUDA_VISIBLE_DEVICES', result['steps'][0]['problem'] or '')
            run.assert_not_called()

    def test_a_gpu_step_cannot_replace_the_callers_explicit_device_selection(self):
        for mask in ('', '-1', 'GPU-fixture'):
            with self.subTest(mask=mask), mock.patch.dict(os.environ, {'CUDA_VISIBLE_DEVICES': mask}), \
                    mock.patch.object(launcher, 'run', wraps=launcher.run) as run:
                result = self.build('steps/gpu-one', extra_env={'CUDA_VISIBLE_DEVICES': 'other-fixture'})
                run.assert_not_called()
                self.assertIn('CUDA_VISIBLE_DEVICES', result['steps'][0]['problem'])

    def test_pid_reuse_does_not_keep_an_interrupted_run_alive(self):
        self.assertFalse(self.build('datasets/numbers', extra_env={'BUILDABLE_FAIL': 'make_data'})['ok'])
        with self.opened() as project:
            run, = builds.runs(project)
            project._execute("UPDATE {schema}.runs SET state = 'running', finished_at = NULL")
            for error in (PermissionError(), OSError('unavailable')):
                with mock.patch.object(launcher, '_proc_file', side_effect=error):
                    self.assertTrue(builds.run_details(project, run['id'])['builder_alive'])
            with reused_pid():
                details = builds.run_details(project, run['id'])
            self.assertEqual(details['state'], 'unknown')
            self.assertFalse(details['builder_alive'])
            self.assertNotIn('owner_start_ticks', details)

    def test_reopen_upgrades_older_ownership_records_without_guessing_start_times(self):
        self.assertTrue(self.build('datasets/numbers')['ok'])
        tables = ('runs', 'build_requests', 'sweep_runs')
        with self.opened() as project:
            run, = builds.runs(project)
            for table in tables:
                project._execute('ALTER TABLE {schema}.' + table + ' DROP COLUMN owner_start_ticks')
        with self.opened() as project:
            for table in tables:
                project._execute('SELECT owner_start_ticks FROM {schema}.' + table)
            self.assertIsNone(project._execute('SELECT owner_start_ticks FROM {schema}.runs').fetchone()[0])
            self.assertEqual(builds.runs(project), [run])

    def test_an_orphaned_running_row_becomes_unknown(self):
        gone = subprocess.Popen([sys.executable, '-c', 'pass'])
        gone.wait()
        with self.opened() as project:
            for run_id, pid, boot in (('a' * 32, gone.pid, builds.boot_id()), ('b' * 32, os.getpid(), 'another-boot'),
                                      ('c' * 32, os.getpid(), builds.boot_id())):
                project._execute('''INSERT INTO {schema}.runs (id, reference, plan_id, state, scratch, commit,
                                        definition, inputs, argv, env, directory, owner_pid, owner_boot, queued_at)
                                    VALUES (%s, 'steps/gpu-one', 'p', 'running', false, '', '{{}}', '{{}}', '[]',
                                            '{{}}', '/nowhere', %s, %s, now())''', (run_id, pid, boot))
        rows = {row['id']: row for row in self.runs()}
        self.assertEqual(rows['a' * 32]['state'], 'unknown')
        self.assertEqual(rows['b' * 32]['state'], 'unknown')
        self.assertIn('is gone', rows['a' * 32]['problem'])
        self.assertEqual(rows['c' * 32]['state'], 'running')  # this process is alive: left alone
        with self.opened() as project:
            project._execute("UPDATE {schema}.runs SET owner_pid = %s WHERE id = %s", (gone.pid, 'c' * 32))
        self.assertEqual(self.states()['steps/gpu-one'], 'failed')
        self.assertEqual(self.runs()[0]['state'], 'unknown')

    def test_undo_removal_after_reopen_restores_the_same_checked_product(self):
        ref = 'steps/gpu-one'
        self.assertTrue(self.build(ref, extra_env={'BUILDABLE_HOLD_SECONDS': '0'})['ok'])
        runs, products = self.runs(), self.products()
        self.assertEqual(len(runs), 1)
        self.assertEqual(self.plan(ref)['counts']['build'], 0)
        with self.opened() as project:
            project.remove_definition(ref)
        for listing in (self.runs, self.products):
            self.assertEqual(listing(), [])
            self.assertEqual(listing(ref), [])
            self.assertEqual(listing('gpu-one'), [])
        with self.opened() as project:
            self.assertTrue(project.definition_record(ref)['removed'])
            project.revert_definition(ref)
        self.assertEqual(self.runs(), runs)
        self.assertEqual(self.products(), products)
        self.assertEqual(self.plan(ref)['counts']['build'], 0)
        self.assertTrue(self.build(ref)['ok'])
        self.assertEqual(self.runs(), runs)
        output = products[0]['outputs']['times']['path']
        Path(products[0]['directory'], output).write_text('damaged')
        self.assertEqual(self.plan(ref)['counts']['build'], 1)

    def test_conflicting_save_and_changed_source_do_not_destroy_or_reuse_history(self):
        ref = 'steps/gpu-one'
        self.assertTrue(self.build(ref, extra_env={'BUILDABLE_HOLD_SECONDS': '0'})['ok'])
        original = self.runs()
        step = self.folder / (ref + '.json')
        content = step.read_bytes()
        with self.opened() as project:
            project.remove_definition(ref)
            step.write_bytes(content + b' ')
            with self.assertRaises(ProjectError) as refused:
                project.save()
            self.assertEqual(refused.exception.code, 'changed-on-disk')
            step.write_bytes(content)
            project.revert_definition(ref)
        self.write_code('hold.py', 'raise AssertionError()')
        self.commit('Change the implementation.')
        self.assertEqual(self.runs(), original)
        self.assertEqual(self.plan(ref)['counts']['build'], 1)

    def test_interrupted_removal_rolls_back_history_with_the_definition(self):
        ref = 'steps/gpu-one'
        self.assertTrue(self.build(ref, extra_env={'BUILDABLE_HOLD_SECONDS': '0'})['ok'])
        original = self.runs()
        step = self.folder / (ref + '.json')
        content = step.read_bytes()
        forget = builds.forget_history

        def interrupt(*args):
            forget(*args)
            raise RuntimeError('interrupted')

        with self.opened() as project:
            project.remove_definition(ref)
            with mock.patch.object(builds, 'forget_history', side_effect=interrupt), self.assertRaises(RuntimeError):
                project.save()
            self.assertTrue(project.definition_record(ref)['removed'])
            self.assertFalse(step.exists())
        # Restore the exact file after the interrupted disk change, then undo.
        step.write_bytes(content)
        with self.opened() as project:
            project.revert_definition(ref)
        self.assertEqual(self.runs(), original)
        self.assertEqual(self.plan(ref)['counts']['build'], 0)

    def test_shared_versions_survive_until_the_last_reference_is_deleted(self):
        first, second = 'steps/gpu-one', 'steps/gpu-two'
        text = (self.folder / (first + '.json')).read_text()
        (self.folder / (second + '.json')).write_text(text)
        self.commit('Use one identical step at two references.')
        made = self.build(first, second, extra_env={'BUILDABLE_HOLD_SECONDS': '0'})
        self.assertTrue(made['ok'])
        with self.opened() as project:
            for ref in (first, second):
                project.remove_definition(ref)
                self.assertEqual(project.plan_definition(made['plan_id'], ref), text)
                project.save()
                self.assertIsNone(project.plan_definition(made['plan_id'], ref))
                remaining = project._execute('SELECT count(*) FROM {schema}.definition_versions WHERE text = %s',
                                             (text,)).fetchone()
                self.assertEqual(remaining, (1 if ref == first else 0,))

    def test_saved_deletion_forgets_history_even_if_the_same_name_is_recreated(self):
        ref = 'steps/gpu-one'
        self.assertTrue(self.build(ref, extra_env={'BUILDABLE_HOLD_SECONDS': '0'})['ok'])
        step = self.folder / (ref + '.json')
        content = step.read_bytes()
        directory = Path(self.products(ref)[0]['directory'])
        with self.opened() as project:
            project.remove_definition(ref)
            self.assertEqual(project.save()['deleted'], [ref])
        self.assertFalse(step.exists())
        self.assertTrue(directory.is_dir())
        step.write_bytes(content)
        self.assertEqual(self.runs(), [])
        self.assertEqual(self.products(), [])
        self.assertEqual(self.plan(ref)['counts']['build'], 1)

    def test_removing_a_definition_removes_its_records_not_its_files(self):
        done = self.build('recipes/fit-b', 'steps/gpu-two', extra_env={'BUILDABLE_HOLD_SECONDS': '0'})
        self.assertTrue(done['ok'], done)
        directory = self.products('recipes/fit-b')[0]['directory']
        with self.opened() as project:
            project.remove_definition('recipes/fit-b')
        self.assertEqual(self.runs('recipes/fit-b'), [])
        self.assertEqual(self.products('recipes/fit-b'), [])
        self.assertTrue(os.path.isdir(directory))
        (self.folder / 'steps' / 'gpu-two.json').unlink()  # removed on disk, then opened
        self.assertEqual(self.runs('steps/gpu-two'), [])
        self.assertEqual(self.products('steps/gpu-two'), [])
        self.assertEqual([item['reference'] for item in self.products()], ['datasets/numbers'])


class Commands(BuildCase):
    """build, runs and products on the command line."""

    def run_cli(self, *arguments, stdin=''):
        environment = dict(os.environ, PYTHONDONTWRITEBYTECODE='1')
        return subprocess.run([sys.executable, '-m', 'tuldok_project', *map(str, arguments)], cwd=REPOSITORY,
                              env=environment, input=stdin, capture_output=True, text=True, timeout=120)

    def test_listings_share_name_resolution_and_keep_qualified_queries_direct(self):
        from tuldok_project import v1

        self.assertTrue(self.build('steps/gpu-one', extra_env={'BUILDABLE_HOLD_SECONDS': '0'})['ok'])
        for operation, listing in [('runs', builds.runs), ('products', builds.products)]:
            with self.subTest(operation=operation), self.opened() as project:
                with mock.patch.object(project, '_execute', wraps=project._execute) as query:
                    rows = listing(project, 'steps/gpu-one')
                    self.assertEqual(query.call_count, 1)
                    self.assertEqual(len(rows), 1)
                    query.reset_mock()
                    self.assertEqual(listing(project), rows)
                    self.assertEqual(query.call_count, 1)
                    query.reset_mock()
                    self.assertEqual(listing(project, 'gpu-one'), rows)
                    self.assertEqual(query.call_count, 2)
                    self.assertEqual(listing(project, 'missing'), [])
            cli = self.run_cli(operation, self.folder, 'gpu-one', '--json')
            qualified = self.run_cli(operation, self.folder, 'steps/gpu-one', '--json')
            self.assertEqual(cli.returncode, 0, cli.stderr)
            self.assertEqual(json.loads(cli.stdout), json.loads(qualified.stdout))
            with v1.Project(self.folder) as client:
                self.assertEqual(client.call(operation, reference='gpu-one'),
                                 client.call(operation, reference='steps/gpu-one'))

    def test_listings_refuse_ambiguity_before_limit_and_respect_removal(self):
        self.assertTrue(self.build('steps/gpu-one', extra_env={'BUILDABLE_HOLD_SECONDS': '0'})['ok'])
        shutil.copy(self.folder / 'recipes/fit-a.json', self.folder / 'recipes/gpu-one.json')
        self.commit('Reuse the name in another kind.')
        with self.opened() as project:
            for listing, options in [(builds.runs, {'limit': 1}), (builds.products, {})]:
                with self.assertRaises(ProjectError) as error:
                    listing(project, 'gpu-one', **options)
                self.assertEqual(error.exception.code, 'ambiguous')
                self.assertEqual(error.exception.references, ['recipes/gpu-one', 'steps/gpu-one'])
            self.assertEqual(len(builds.runs(project, 'steps/gpu-one')), 1)
            self.assertEqual(builds.runs(project, 'recipes/gpu-one'), [])
        for operation in ['runs', 'products']:
            cli = self.run_cli(operation, self.folder, 'gpu-one')
            self.assertNotEqual(cli.returncode, 0)
            for ref in ['recipes/gpu-one', 'steps/gpu-one']:
                self.assertIn(ref, cli.stderr)
        (self.folder / 'steps/gpu-one.json').unlink()
        self.commit('Retire the step.')
        for listing in (self.runs, self.products):
            self.assertEqual(listing('steps/gpu-one'), [])
            self.assertEqual(listing('gpu-one'), listing('recipes/gpu-one'))

    def test_build_runs_and_products(self):
        refused = self.run_cli('build', self.folder, 'benchmarks/score', stdin='n\n')
        self.assertEqual(refused.returncode, 1)
        self.assertTrue(refused.stdout.endswith('Build this? [y/N] \nNothing was built.\n'), refused.stdout)
        self.assertEqual(self.runs(), [])

        done = self.run_cli('build', self.folder, 'benchmarks/score', stdin='y\n')
        self.assertEqual(done.returncode, 0, done.stderr)
        lines = done.stdout.splitlines()
        self.assertEqual(lines[0], '3 steps to build, 0 to set up, 0 blocked, 1 ready: benchmarks/score can be')
        starts = [line.split() for line in lines if line.startswith('start')]
        ends = [line.split() for line in lines if line.startswith('end')]
        self.assertEqual([row[1:3] for row in starts], [['datasets/numbers', 'run'], ['recipes/fit-a', 'run'],
                                                        ['benchmarks/score', 'fit-a'], ['benchmarks/score', 'zero']])
        self.assertEqual([row[-3] for row in ends], ['succeeded'] * 4)
        self.assertNotIn('tu handoff', refused.stdout)
        self.assertIn('tu handoff --help', done.stdout)
        self.assertEqual(lines[-1], 'Done: 4 runs succeeded, 0 already built.')

        again = self.run_cli('build', self.folder, 'benchmarks/score')  # nothing to do: no question asked
        self.assertEqual(again.returncode, 0, again.stderr)
        self.assertIn('0 steps to build, 0 to set up, 0 blocked, 1 ready, 3 built', again.stdout)
        self.assertIn('No build needed for benchmarks/score.', ' '.join(again.stdout.split()))
        self.assertNotIn('can be built', again.stdout)
        self.assertEqual(again.stdout.splitlines()[-1], 'Nothing was run: everything asked for is built.')

        runs = self.run_cli('runs', self.folder)
        self.assertEqual(runs.returncode, 0, runs.stderr)
        table = runs.stdout.splitlines()
        self.assertEqual(table[0].split(), ['run', 'reference', 'subject', 'state', 'started', 'seconds', 'revision'])
        full = self.runs()
        self.assertEqual({line.split()[0]: line.split()[-1] for line in table[1:]},
                         {row['id']: row['commit'][:12] for row in full})
        with self.opened() as project:
            brief = builds.runs(project, summary=True)
        self.assertEqual([row['id'] for row in brief], [line.split()[0] for line in table[1:]])
        self.assertFalse(any('inputs' in row or 'argv' in row or 'environment' in row for row in brief))
        self.assertEqual(len(table), 5)
        self.assertEqual(table[-1].split()[1:4], ['datasets/numbers', '-', 'succeeded'])
        listed = json.loads(self.run_cli('runs', self.folder, 'recipes/fit-a', '--json').stdout)
        self.assertEqual([(row['reference'], row['state']) for row in listed], [('recipes/fit-a', 'succeeded')])

        products = self.run_cli('products', self.folder)
        self.assertEqual(products.returncode, 0, products.stderr)
        table = products.stdout.splitlines()
        self.assertEqual(table[0].split(), ['reference', 'subject', 'run', 'size', 'scratch', 'directory'])
        self.assertEqual([row.split()[:2] for row in table[1:]], [['benchmarks/score', 'fit-a'],
                                                                  ['benchmarks/score', 'zero'],
                                                                  ['datasets/numbers', '-'], ['recipes/fit-a', '-']])
        listed = json.loads(self.run_cli('products', self.folder, 'benchmarks/score', '--json').stdout)
        self.assertEqual([row['subject'] for row in listed], ['fit-a', 'zero'])
        self.assertFalse(any(row['scratch'] for row in listed))

    def test_scratch_benchmark_does_not_offer_committed_evidence(self):
        done = self.run_cli('build', self.folder, 'benchmarks/score', '--scratch', '--yes')
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertNotIn('tu handoff', done.stdout)

    def test_scratch_run_lists_working_code_even_when_there_is_a_head_commit(self):
        self.write_code('train.py', (self.code / 'train.py').read_text() + '# modified\n')
        self.assertTrue(self.build('recipes/fit-a', scratch=True)['ok'])
        recent, = self.runs('recipes/fit-a')
        self.assertTrue(recent['commit'])
        rows = self.run_cli('runs', self.folder, 'recipes/fit-a').stdout.splitlines()
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[1].split()[-1], 'scratch')
        detail = self.run_cli('run', self.folder, recent['id']).stdout
        self.assertIn('scratch run', detail)
        self.assertIn(recent['commit'][:12], detail)

    def test_refusals_on_the_command_line(self):
        self.write_code('train.py', (self.code / 'train.py').read_text() + '# not committed\n')
        dirty = self.run_cli('build', self.folder, 'recipes/fit-a', '--yes')
        self.assertEqual(dirty.returncode, 1)
        self.assertIn('changes that are not committed', dirty.stderr)
        self.assertIn('changed  train.py', dirty.stderr)
        scratch = self.run_cli('build', self.folder, 'recipes/fit-a', '--yes', '--scratch')
        self.assertEqual(scratch.returncode, 0, scratch.stderr)
        self.assertIn('scratch', self.run_cli('products', self.folder, 'recipes/fit-a').stdout.splitlines()[1])
        failed = self.run_cli('build', self.folder, 'benchmarks/score', '--yes', '--scratch',
                              '--env', 'BUILDABLE_FAIL=score')
        self.assertEqual(failed.returncode, 1)
        self.assertEqual(failed.stdout.splitlines()[-1],
                         'Stopped: benchmarks/score did not succeed; later steps were not run.')
        usage = self.run_cli('build', self.folder, 'recipes/fit-a', '--env', 'not a pair')
        self.assertEqual(usage.returncode, 2)
        none = self.run_cli('build', self.folder)
        self.assertEqual(none.returncode, 2)


if __name__ == '__main__':
    unittest.main()
