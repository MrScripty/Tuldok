"""Historical metadata can explain shared inputs without qualifying a replication."""
import json
from pathlib import Path
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

from test_tuldok_project_builds import BuildCase
from test_tuldok_project_cli import run
from tuldok_project import integrity, replay, run_lineage, v1


STEP = 'steps/gpu-one'
MODEL = 'recipes/fit-a'
DATA = 'datasets/numbers'


class Selection(TestCase):
    def test_selected_source_is_reuse_even_with_just_one_consumer(self):
        def record(run, *inputs):
            return dict(run_id=run, reference='steps/' + run, commit='rev', subject='', scratch=False,
                        state='succeeded', inputs={k: dict(run_id=k, reference='steps/' + k) for k in inputs})

        def check(*runs):
            files = [dict(run=r, target='steps/' + r, commit='rev', subject='', producer='cited-run')
                     for r in runs]
            return run_lineage.receipt_inputs(inspection, files)['shared_inputs']

        products = dict(a=record('a'), b=record('b', 'a'), c=record('c', 'b'))
        inspection = SimpleNamespace(project=None, products=products)
        for selected, depth in [(('a', 'b'), 1), (('c', 'a'), 2)]:
            result = check(*selected)
            self.assertEqual(result['state'], 'shared')
            self.assertEqual(result['without_inputs'], ['a'])
            self.assertEqual(result['shared'], [dict(run='a', reference='steps/a', selected=True,
                                                     consumers=[dict(run='b' if depth == 1 else 'c', depth=depth)])])
        shared = check('a', 'b', 'c', 'a')['shared']
        self.assertEqual(len(shared), 2)
        by_run = {r['run']: r for r in shared}
        self.assertEqual(by_run['a']['consumers'], [dict(run='b', depth=1), dict(run='c', depth=2)])
        self.assertEqual(by_run['b']['consumers'], [dict(run='c', depth=1)])
        del products['b']
        self.assertEqual(check('a', 'c')['state'], 'unavailable')
        self.assertEqual(check('a', 'c')['shared'], [])

    def test_unavailable_local_input_history_does_not_request_the_cited_side(self):
        file = dict(run='selected', target=STEP, subject='', commit='rev', producer='different-run',
                    original=dict(run='original', commit='old'))
        local = dict(run_id='selected', reference=STEP, subject='', commit='rev', scratch=False,
                     state='succeeded', inputs={'input': dict(run_id='missing', reference=MODEL)})
        for products, issue in [({}, 'local-producer'), ({STEP: local}, 'local-inputs')]:
            inspection = SimpleNamespace(project=None, products=products)
            with self.subTest(issue=issue), patch.object(run_lineage, '_read_missing') as read:
                row, = run_lineage.receipt_inputs(inspection, [file])['input_history']
                read.assert_not_called()
                self.assertEqual(row['state'], 'unavailable')
                self.assertEqual(row['history_issue'], issue)
                self.assertIn('Local', row['description'])
                self.assertEqual(row['shared'], [])
                self.assertEqual(row['target'], STEP)

    def test_only_distinct_producers_count_and_missing_evidence_cannot_suggest_independence(self):
        def record(run, *inputs):
            return dict(run_id=run, reference='steps/' + run, commit='rev', subject='', scratch=False,
                        state='succeeded', inputs={k: dict(run_id=k, reference='steps/' + k) for k in inputs})

        def output(run):
            return dict(run=run, target='steps/' + run, commit='rev', subject='', producer='cited-run')

        products = {'a': record('a'), 'b': record('b')}
        inspection = SimpleNamespace(project=None, products=products)
        files = [output('a'), output('a')]

        def check():
            return run_lineage.receipt_inputs(inspection, files)['shared_inputs']

        self.assertEqual(run_lineage.receipt_inputs(inspection, files), {})
        files.append(output('b'))
        self.assertEqual(check()['state'], 'no-input-runs')
        self.assertEqual(check()['without_inputs'], ['a', 'b'])
        products.update(a=record('a', 'source'), source=record('source'))
        self.assertEqual(check()['state'], 'no-overlap')
        products['b'] = record('b', 'source')
        shared, = check()['shared']
        self.assertEqual([c['run'] for c in shared['consumers']], ['a', 'b'])
        files.append(output('c'))
        products['c'] = record('c', 'missing')
        with patch.object(run_lineage, '_read_missing') as read:
            answer = check()
            read.assert_not_called()
        self.assertEqual(answer['state'], 'unavailable')
        self.assertEqual(answer['shared'], [])
        self.assertEqual(answer['without_inputs'], [])


class SharedInputs(BuildCase):
    def setUp(self):
        super().setUp()
        self.write_code('hold.py', """import pathlib, sys
pathlib.Path(sys.argv[2], 'times.json').write_bytes(pathlib.Path(sys.argv[3]).read_bytes())
""")

        def consume(doc):
            doc['run']['inputs'] = {'fit': {'from': MODEL, 'output': 'weights'}}
            doc['run']['command'].append('{inputs.fit}')

        self.edit(STEP, consume)
        self.commit('Read the fitted model in a validation command.')
        self.first = self.build(STEP)['plan_id']
        self.client = self.enterContext(v1.Project(self.folder))
        self.receipt = self.client.evidence([STEP])
        self.cited = self.receipt['runs'][STEP]['run']
        self.training = self.products(DATA)[0]['run_id']
        self.model = self.products(MODEL)[0]['run_id']

    def rebuild(self, ref, name):
        Path(self.products(ref)[0]['directory'], name).unlink()
        made = self.build(STEP)
        self.assertTrue(made['ok'], made)
        self.assertNotEqual(self.products(STEP)[0]['run_id'], self.cited)
        return made['plan_id']

    def test_selected_producers_share_inputs_without_querying_or_walking_twice(self):
        score = 'benchmarks/score'
        self.assertTrue(self.build(score)['ok'])
        receipt = self.client.evidence([STEP, score])
        self.rebuild(STEP, 'times.json')
        walked = []
        walk = run_lineage._walk

        def count(project, records, chains, **kwargs):
            walked.extend(c.root for c in chains)
            return walk(project, records, chains, **kwargs)

        with patch.object(run_lineage, '_walk', count), \
                patch.object(run_lineage, '_read_missing', wraps=run_lineage._read_missing) as read:
            checked = self.client.resume(receipt)
        read.assert_called_once()
        self.assertEqual(read.call_args.args[1], {self.cited})
        subject = {f['subject']: f['run'] for f in checked['files']}
        self.assertCountEqual(walked, [self.cited, *subject.values()])
        self.assertEqual(checked['input_history'][0]['cited_run'], self.cited)
        shared = checked['shared_inputs']
        self.assertEqual(shared['state'], 'shared')
        self.assertFalse(shared['without_inputs'])
        by_run = {item['run']: {c['run']: c['depth'] for c in item['consumers']} for item in shared['shared']}
        self.assertEqual(by_run, {
            self.model: {subject['']: 1, subject['fit-a']: 1},
            self.training: {subject['']: 2, subject['fit-a']: 1, subject['zero']: 1}})
        self.assertNotIn(str(self.root), json.dumps(shared))
        path = self.temporary / 'receipt.json'
        path.write_text(json.dumps(receipt))
        shown = run('resume', self.folder, path)
        self.assertEqual(shown.returncode, 0, shown.stderr)
        self.assertIn('Inputs across selected runs', shown.stdout)
        self.assertIn(self.model, shown.stdout)
        with patch.object(run_lineage, 'MAX_RUNS', 2), patch.object(run_lineage, '_read_missing') as read:
            limited = self.client.resume(receipt)
            read.assert_not_called()
        self.assertEqual(limited['shared_inputs']['state'], 'truncated')
        self.assertEqual(limited['shared_inputs']['shared'], [])
        self.assertEqual(limited['state'], 'matched')

    def test_shared_inputs_only_consider_selected_completed_outputs(self):
        score = 'benchmarks/score'
        self.assertTrue(self.build(score)['ok'])
        receipt = self.client.evidence([STEP], final=[score])
        with patch.object(run_lineage, '_walk') as walk:
            self.assertNotIn('shared_inputs', self.client.resume(receipt))
            walk.assert_not_called()
        with patch.object(run_lineage, '_read_missing') as read:
            result = self.client.resume(receipt, include_final=True)
            read.assert_not_called()
        self.assertEqual(result['shared_inputs']['state'], 'shared')
        Path(self.products(STEP)[0]['directory'], 'times.json').unlink()
        pending = self.client.resume(receipt, include_final=True)
        self.assertEqual(pending['state'], 'needs-build')
        self.assertNotIn('shared_inputs', pending)

    def test_direct_and_transitive_inputs_survive_identical_rebuilds(self):
        with patch.object(run_lineage, '_read_missing') as read:
            self.assertFalse(self.client.resume(self.receipt).get('input_history'))
            read.assert_not_called()
        self.rebuild(STEP, 'times.json')
        before = self.runs()
        with patch.object(integrity, 'verified_files', wraps=integrity.verified_files) as verified, \
                patch.object(integrity, 'tree_digest', wraps=integrity.tree_digest) as trees, \
                patch.object(run_lineage, '_read_missing', wraps=run_lineage._read_missing) as read:
            same = self.client.resume(self.receipt)
        read.assert_called_once()
        self.assertEqual(read.call_args.args[1], {self.cited})
        verified.assert_called_once()
        paths = [str(c.args[0]) for c in trees.call_args_list]
        for ref in (MODEL, DATA):
            self.assertEqual(paths.count(self.products(ref)[0]['directory']), 1, paths)
        self.assertFalse(any(self.cited in path for path in paths))
        self.assertEqual(self.runs(), before)
        self.assertEqual(same['state'], 'matched')
        comparison, = same['input_history']
        self.assertEqual(comparison['state'], 'shared')
        self.assertNotIn('history_issue', comparison)
        self.assertEqual(comparison['cited_run'], self.cited)
        self.assertEqual(comparison['run'], same['files'][0]['run'])
        self.assertEqual(comparison['shared'], [
            dict(reference=MODEL, run=self.model, selected_depth=1, cited_depth=1),
            dict(reference=DATA, run=self.training, selected_depth=2, cited_depth=2)])
        self.assertNotIn(str(self.root), json.dumps(comparison))
        path = self.temporary / 'receipt.json'
        path.write_text(json.dumps(self.receipt))
        shown = run('resume', self.folder, path)
        self.assertEqual(shown.returncode, 0, shown.stderr)
        self.assertIn('Shared input runs', shown.stdout)
        self.assertIn(self.training, shown.stdout)
        self.rebuild(MODEL, 'weights.json')
        rebuilt = self.client.resume(self.receipt)
        self.assertEqual(rebuilt['state'], 'matched')
        self.assertEqual(rebuilt['input_history'][0]['shared'], comparison['shared'][1:])
        self.rebuild(DATA, 'numbers.json')
        separate = self.client.resume(self.receipt)
        self.assertEqual(separate['state'], 'matched')
        self.assertEqual(separate['input_history'][0]['state'], 'no-overlap')
        self.assertEqual(separate['input_history'][0]['shared'], [])

    def test_truncated_selection_never_reports_partial_overlap_or_fetches_history(self):
        self.rebuild(STEP, 'times.json')
        with patch.object(run_lineage, 'MAX_RUNS', 2), patch.object(run_lineage, '_read_missing') as read:
            result = self.client.resume(self.receipt)
            read.assert_not_called()
        self.assertEqual(result['state'], 'matched')
        row, = result['input_history']
        self.assertEqual(row['state'], 'truncated')
        self.assertEqual(row['shared'], [])

    def test_no_recorded_inputs_is_distinct_from_disjoint_runs(self):
        ref = 'steps/gpu-two'
        self.write_code('hold.py', """import pathlib, sys
pathlib.Path(sys.argv[2], 'times.json').write_text('{}')
""")
        self.commit('Run a step without any input products.')
        self.assertTrue(self.build(ref)['ok'])
        receipt = self.client.evidence([ref])
        Path(self.products(ref)[0]['directory'], 'times.json').unlink()
        self.assertTrue(self.build(ref)['ok'])
        result = self.client.resume(receipt)
        self.assertEqual(result['state'], 'matched')
        row, = result['input_history']
        self.assertEqual(row['state'], 'no-input-runs')
        self.assertEqual(row['shared'], [])

    def test_missing_or_inconsistent_citation_never_implies_separate_work(self):
        self.rebuild(MODEL, 'weights.json')
        foreign = json.loads(json.dumps(self.receipt))
        foreign['runs'][STEP]['run'] = 'f' * 32
        with patch.object(run_lineage, '_read_missing', wraps=run_lineage._read_missing) as read:
            missing, = self.client.resume(foreign)['input_history']
            read.assert_called_once()
        self.assertEqual(missing['state'], 'unavailable')
        self.assertEqual(missing['history_issue'], 'cited-producer')
        self.assertIn('Cited run', missing['description'])
        self.assertEqual(missing['shared'], [])
        path = self.temporary / 'other-workspace.json'
        path.write_text(json.dumps(foreign))
        shown = run('resume', self.folder, path)
        self.assertEqual(shown.returncode, 0, shown.stderr)
        self.assertIn(missing['description'], shown.stdout)
        with self.opened() as project:
            for clause in ("state = 'adopted'", 'scratch = true', "inputs = '{}'::jsonb",
                           "inputs = jsonb_set(inputs, '{data,run_id}', to_jsonb('missing'::text))"):
                with self.subTest(clause=clause), project._connection.transaction(force_rollback=True):
                    project._execute('UPDATE {schema}.runs SET ' + clause.replace('{', '{{').replace('}', '}}')
                                     + ' WHERE id = %s', (self.model,))
                    result = replay.resume(project, json.dumps(self.receipt))
                    self.assertEqual(result['state'], 'matched')
                    row, = result['input_history']
                    self.assertEqual(row['state'], 'unavailable')
                    self.assertEqual(row['history_issue'], 'cited-inputs')
                    self.assertIn('Cited input', row['description'])
                    self.assertEqual(row['shared'], [])

    def test_historical_target_uses_the_selected_inputs_even_when_current_inputs_change(self):
        plan = self.rebuild(STEP, 'times.json')
        data = Path(self.products(DATA)[0]['directory'], 'numbers.json')
        original = data.read_bytes()
        self.rebuild(DATA, 'numbers.json')
        with self.assertRaisesRegex(v1.Error, 'numbers'):
            self.client.resume(self.receipt, from_plans=[plan])
        data.write_bytes(original)
        result = self.client.resume(self.receipt, from_plans=[plan])
        self.assertEqual(result['state'], 'matched')
        self.assertEqual(result['input_history'][0]['shared'][1]['run'], self.training)
        self.assertNotIn('review', result['plan'])
