"""Controlled designs and real committed builds in a disposable CPU project."""
from decimal import Decimal
import json
from pathlib import Path
import unittest
from unittest.mock import patch

from test_tuldok_project_builds import BuildCase, REPOSITORY
from test_tuldok_project_cli import run
from tuldok_log import checkpoints
from tuldok_project import builds, dependencies, matrix, matrix_design, plan, precision, service, study_runs, v1, workspace
from tuldok_project.errors import ProjectError


def design():
    return dict(format='tuldok_matrix_v1', name='study', recipe='recipes/fit-a', validation='benchmarks/dev',
                final='benchmarks/test', metric='error', argument='{recipe}/weights.json', seeds=[2, 5],
                step_path='plan.0.steps', convention='dense', ceiling_flops='1311',
                arms=[dict(name='base', settings={}, flops_per_step=200, warmup_steps=1),
                      dict(name='wide', settings=dict(width=3, variant='wide'), flops_per_step='300', warmup_steps=2)])


def settings():
    return dict(seed=0, plan=[dict(steps=1)], width=2, variant='base')


class Designs(unittest.TestCase):
    def test_matrix_not_ready_points_to_first_pending_step_without_private_reasons(self):
        target = 'benchmarks/score'
        prefix = [dict(kind='environment', action='set-up'), dict(kind='recipe', action='built')]
        for state in ('failed', 'running', 'not-built', 'out-of-date', 'needs-work', 'cannot-rebuild'):
            pending = dict(kind='benchmark', action='build', reference=target, state=state,
                           reasons=['its output content changed since run 123456789abc private-path'])
            with self.subTest(state=state), self.assertRaises(ProjectError) as error:
                matrix._require_built(target, [*prefix, pending, {}])
            self.assertEqual(error.exception.references, [target])
            self.assertIn(state, str(error.exception))
            self.assertNotIn('private-path', str(error.exception))
            self.assertNotIn('123456789abc', str(error.exception))
        matrix._require_built(target, prefix)

    def test_losses_inside_a_case_are_paired_on_seed_and_exact_reading(self):
        keys = [('a', (('view', x),)) for x in ('r', 'l')] + [('b', ())]

        def panel(*values):
            return study_runs.Panel({}, dict(zip(keys, [(v, None) for v in values], strict=True)))

        base = panel(10, 10, 10)
        study = study_runs.Study(dict(metric=dict(better='lower')),
                                 [(base, panel(12, 6, 40)), (base, panel(7, 13, 50))])
        result = matrix._group_losses(study, [59, 17])
        self.assertEqual(result, dict(repeated=2, mixed=2, hidden=2, examples=[
            dict(case='a', seed=17, group='view=l', difference=3, mean=0, readings=2),
            dict(case='a', seed=59, group='view=r', difference=2, mean=-1, readings=2)]))
        study.benchmark['metric']['better'] = 'higher'
        self.assertEqual(matrix._group_losses(study, [59, 17]), dict(repeated=2, mixed=2, hidden=1, examples=[
            dict(case='a', seed=59, group='view=l', difference=-4, mean=-1, readings=2),
            dict(case='a', seed=17, group='view=r', difference=-3, mean=0, readings=2)]))

    def test_group_losses_rank_all_readings_before_limiting_navigation(self):
        keys = [(str(i), (('view', name),)) for i in range(7)
                for name in [*map(str, range(18)), 'é' * 511]]
        base = study_runs.Panel({}, {key: (0, None) for key in keys})
        def change(key):
            case, ((_, label),) = key
            if label == '0':
                return -50
            return int(case) + 1 if label == ('é' * 511 if case == '6' else '17') else 0
        candidate = study_runs.Panel({}, {key: (change(key), None) for key in reversed(keys)})
        study = study_runs.Study(dict(metric=dict(better='lower')), [(base, candidate)])
        result = matrix._group_losses(study, [17])
        self.assertEqual((result['hidden'], result['repeated']), (7, 7))
        self.assertEqual([r['case'] for r in result['examples']], list('65432'))
        self.assertIsNone(result['examples'][0]['group'])
        self.assertEqual(result['examples'][1]['group'], 'view=17')
        self.assertEqual(result['examples'][1]['mean'], -44 / 19)

    def test_fresh_study_budget_uses_pairs_and_respects_the_panel_limit(self):
        def pilot(values, **changes):
            rows = [dict(difference=value) for value in values]
            return dict(dict(unit='fit', status='estimated', units=len(rows), examples=rows, truncated=False,
                             pairs=[dict(keys=20000)] * len(rows)), **changes)

        cost = 2**62 + 1
        budget = precision.plan(pilot([2, 5]), cost, 3)
        self.assertEqual([row['pairs'] for row in budget['grid']], [2, 3, 4, 5])
        self.assertAlmostEqual(budget['grid'][0]['half_width'], 19.05930710426)
        self.assertEqual(budget['half_width_plan']['training_flops'], str(cost * 10))
        self.assertIsNone(budget['cautious_half_width_plan'])
        self.assertEqual(precision.plan(pilot([2, 5]), cost, budget['grid'][0]['cautious_half_width'])
                         ['cautious_half_width_plan']['pairs'], 2)
        for report in [pilot([1, 1]), pilot([1, 2], truncated=True), pilot([1, 2], unit='fit-source'),
                       pilot([1, 2], status='incomplete'), pilot([1, 2], status='descriptive'),
                       pilot([0, 5e-324]), pilot([-1.7e308, 1.7e308])]:
            self.assertIn('reason', precision.plan(report, cost))

    def test_half_width_only_applies_to_validation_reports(self):
        for value in [0, False, True, '0.5', -1, float('inf'), float('nan'), 10**400]:
            with self.assertRaisesRegex(ProjectError, 'target half width'):
                matrix.run(None, {}, report=True, target_half_width=value)
        for options in [{}, dict(save='review'), dict(report=True, finalist='wide')]:
            with self.assertRaisesRegex(ProjectError, 'target half width'):
                matrix.run(None, {}, target_half_width=1, **options)

    def sensitivity(self, pairs, mean):
        examples = [dict(baseline_seed=seed, difference=delta) for seed, delta in pairs]
        return matrix._seed_sensitivity(dict(estimate=dict(difference=mean), examples=examples))

    def test_omitted_means_against_the_three_saved_gpu_studies(self):
        folder = REPOSITORY / 'docs/plans/single-computer-ai-research'
        for key, protocol in [('l3', 'protocol'), ('i4', 'study'), ('s2', 'training')]:
            study = json.loads((folder / f'{key}-results.json').read_text(), parse_float=Decimal)
            seeds = study[protocol]['seeds']
            self.assertEqual(seeds, [17, 29, 43, 59])
            for stage in ['validation', 'test']:
                if key == 'l3':
                    panel = study['identical'][stage]
                    values, mean = panel['paired_differences']['mean'], panel['estimate']['difference']
                elif key == 'i4':
                    panel = study['panels'][stage]
                    values, mean = panel['differences'], panel['mean']
                else:
                    values, mean = study[stage]['scatter_minus_gather'], study[stage]['mean']
                self.assertLess(abs(sum(values) / 4 - mean), Decimal('1e-12'))
                pairs = zip(seeds, map(float, values), strict=True)
                result = self.sensitivity(pairs, float(mean))
                for value, row in zip(values, result['omissions'], strict=True):
                    expected = (sum(values) - value) / 3
                    self.assertLess(abs(Decimal(row['remaining_mean']) - expected), Decimal('1e-12'))
                    self.assertEqual(row['effect'], 'unchanged')

    def test_seed_omission_recomputes_the_mean_and_tracks_ties(self):
        result = self.sensitivity([(29, 5), (0, -2), (17, 2)], 5/3)
        self.assertEqual((result['lower'], result['tied'], result['higher']), (1, 0, 2))
        self.assertEqual(result['omissions'], [
            dict(seed=29, difference=5, remaining_mean=0, effect='tie'),
            dict(seed=0, difference=-2, remaining_mean=3.5, effect='unchanged'),
            dict(seed=17, difference=2, remaining_mean=1.5, effect='unchanged')])
        result = self.sensitivity([(11, -3), (12, 3), (9, 0)], 0)
        self.assertEqual([r['effect'] for r in result['omissions']], ['break_tie', 'break_tie', 'unchanged'])
        self.assertEqual(result['tied'], 1)
        reversal = self.sensitivity([(3, -1e16), (5, 1)], -5e15)
        self.assertEqual(reversal['omissions'][0]['remaining_mean'], 1)
        self.assertEqual(reversal['omissions'][0]['effect'], 'reversal')

    def test_all_64_seed_ids_survive_reordering(self):
        pairs = [(i, i - 31) for i in range(64)]
        for order in (pairs, pairs[::-1]):
            report = self.sensitivity(order, 0.5)
            self.assertEqual([r['seed'] for r in report['omissions']], [s for s, _ in order])
            for item in report['omissions']:
                self.assertEqual(item['remaining_mean'], (32 - (item['seed'] - 31)) / 63)

    def test_recovery_basis_is_explicit(self):
        for value in [None, False, 'auto', {}]:
            with self.subTest(value=value), self.assertRaises(ProjectError):
                matrix_design._validate(dict(design(), recovery=value))

    def test_uncertainty_declaration_requires_a_fit_axis_and_valid_group_keys(self):
        for value in [None, {}, 'fit', dict(unit='case'), dict(unit='within-fit'), dict(unit='fit-source'),
                      dict(unit='fit-source', group_by=['a', 'a']), dict(unit='fit-case', group_by=['a']),
                      dict(unit='fit', group_by=None), dict(unit='fit', extra=1),
                      dict(unit='fit', interval_method='auto'), dict(unit='fit-case', interval_method='paired-t')]:
            with self.subTest(value=value), self.assertRaises(ProjectError):
                matrix_design._validate(dict(design(), uncertainty=value))

    def test_regressions_follow_direction_and_average_groups_inside_seeds(self):
        keys = [('a', (('group', str(i)),)) for i in range(2)] + [('b', ())]
        def panel(*values):
            return study_runs.Panel({}, dict(zip(keys, [(v, None) for v in values], strict=True)))
        base = panel(10, 10, 10)
        study = study_runs.Study(dict(metric=dict(better='higher')),
                                 [(base, panel(8, 10, 20)), (base, panel(5, 7, 15))])
        self.assertEqual(matrix._regressions(study), dict(cases=2, worse=1, examples=[
            dict(case='a', difference=-2.5, paired_differences=[-1, -4])]))
        checked = matrix._regressions(study, include_groups=True)['examples'][0]
        self.assertEqual(checked, dict(case='a', difference=-2.5, paired_differences=[-1, -4],
                                      groups=['group=0', 'group=1'], group_count=2))
        study.benchmark['metric']['better'] = 'lower'
        self.assertEqual(matrix._regressions(study)['examples'][0]['case'], 'b')

    def test_hidden_losses_are_ranked_by_worst_seed_after_averaging_each_cases_views(self):
        changes = {'steady': [1, 1, 2], 'tied': [0, 0, 0], 'partial': [0, 1, 1],
                   'worse_mean': [-1, 2, 2], 'better_mean': [-9, 2, 5], 'flat_mean': [5, 1, -6],
                   'win': [-2, -1, -2], 'offset': [0, 0, 0]}
        keys = [(case, (('view', view),)) for case in changes for view in ['a', 'b']]
        control = study_runs.Panel({}, {key: (0, None) for key in keys})
        pairs = []
        for i in range(3):
            values = {key: (changes[key[0]][i] + (10 if key[1][0][1] == 'a' else -10), None) for key in keys}
            pairs.append((control, study_runs.Panel({}, values)))
        study = study_runs.Study(dict(metric=dict(better='lower')), pairs)
        self.assertNotIn('seed_agreement', matrix._regressions(study))
        result = matrix._regressions(study, include_groups=True)
        agreement = result['seed_agreement']
        self.assertEqual((result['worse'], agreement['worse_every_seed'], agreement['mixed'], agreement['hidden']),
                         (3, 1, 3, 2))
        self.assertEqual([(x['case'], x['worst_index']) for x in agreement['examples']],
                         [('better_mean', 2), ('flat_mean', 0)])
        self.assertEqual(agreement['examples'][0]['groups'], ['view=a', 'view=b'])
        self.assertEqual(agreement['examples'][1]['difference'], 0)
        study.benchmark['metric']['better'] = 'higher'
        agreement = matrix._regressions(study, include_groups=True)['seed_agreement']
        self.assertEqual([x['case'] for x in agreement['examples']], ['flat_mean', 'worse_mean'])
        self.assertEqual(agreement['worse_every_seed'], 1)

    def test_hidden_case_counts_include_omitted_cases_and_first_worst_pair_wins_ties(self):
        def panel(scale):
            return study_runs.Panel({}, {(str(i), ()): (scale * i, None) for i in range(1, 9)})
        pairs = [(panel(0), panel(scale)) for scale in [-2, 1, 1]]
        study = study_runs.Study(dict(metric=dict(better='lower')), pairs)
        result = matrix._regressions(study, include_groups=True)
        self.assertEqual(result['examples'], [])
        agreement = result['seed_agreement']
        self.assertEqual(agreement['hidden'], 8)
        self.assertEqual([(x['case'], x['worst_index']) for x in agreement['examples']],
                         [(str(i), 1) for i in range(8, 3, -1)])

    def test_inspection_limit_never_truncates_the_mean_or_a_measurement_key(self):
        names = ['é' * 511] + [str(i) for i in range(17)]
        keys = [('frame', (('view', name),)) for name in names]
        left = study_runs.Panel({}, {key: (0, None) for key in keys})
        right = study_runs.Panel({}, {key: (i, None) for i, key in enumerate(keys)})
        study = study_runs.Study(dict(metric=dict(better='lower')), [(left, right)])
        example, = matrix._regressions(study, include_groups=True)['examples']
        self.assertEqual(example['groups'], [f'view={i}' for i in range(16)])
        self.assertEqual((example['group_count'], example['difference']), (18, 8.5))

    def test_counts_and_rejections(self):
        for override in (dict(seeds=[1, True]), dict(seeds=[1, 1]), dict(seeds=[1]), dict(unexpected='field'),
                         dict(arms=[]), dict(step_path='seed'), dict(argument='{recipe}/{recipe}'),
                         dict(name='../../escape'), dict(arms=[{}] * 8, seeds=list(range(17)))):
            with self.subTest(override=override), self.assertRaises(ProjectError):
                matrix_design._validate(dict(design(), **override))
        template = dict(run=dict(settings=settings()))
        for override in (dict(ceiling_flops=1199), dict(ceiling_flops=True), dict(ceiling_flops='9'*40),
                         dict(convention=''), dict(step_path='plan.1.steps')):
            with self.subTest(override=override), self.assertRaises((ProjectError, ValueError)):
                matrix_design._arms(dict(design(), **override), template)
        for edits in ({}, {'seed': 2}, {'width': []}, {'missing': 1}, {'plan.0.steps': 1}, {'plan': 1}):
            choice = design()
            choice['arms'][1]['settings'] = edits
            with self.subTest(edits=edits), self.assertRaises(ProjectError):
                matrix_design._arms(choice, template)
        self.assertEqual(template['run']['settings'], settings())

TRAIN = """import json, sys
from pathlib import Path
from tuldok_log import WorkMeter, TrainingCost
p = json.loads(Path(sys.argv[-3]).read_bytes())
cost = TrainingCost('dense', p['variant'], p['width'] * 100, p['width'] - 1)
meter = WorkMeter('matrix', 'examples', training=cost, precision='fp32')
for _ in range(p['plan'][0]['steps']):
    with meter.step() as step:
        step.compute(4)
Path(sys.argv[-1], 'weights.json').write_text(json.dumps(p))
meter.publish()
"""
INTERRUPTED = f"""import json, sys
from pathlib import Path
sys.path.insert(0, {str(REPOSITORY)!r})
from tuldok_log import Logger, PhaseSchedule, WorkMeter, TrainingCost, checkpoints
args = sys.argv
out = Path(args[args.index('--out')+1])
p = json.loads(Path(args[args.index('--settings')+1]).read_bytes())
start = 0
parent = None
if '--resume-from' in args:
    source = args[args.index('--resume-from')+1]
    start = int(args[args.index('--step')+1])
    parent = checkpoints.inspect_checkpoint(source, start)
    with checkpoints.open_checkpoint(source, start, identity=parent.identity, compatibility='test') as f:
        assert int(f.read()) == start
    report = dict(parent_run=parent.run_id, parent_checkpoint=parent.identity, restored_step=start, restore_seconds=0.01)
    (out/'continuation.json').write_text(json.dumps(report))
warmup = p['width'] - 1
cost = TrainingCost('dense', p['variant'], p['width'] * 100, 0 if start else warmup)
scheduled = False
requested = False
options = {{}}
if scheduled:
    policy = PhaseSchedule(2, offset=max(start, warmup) % 2, skip_last=True, keep_last=1)
    options = dict(schedule=dict(checkpoint=policy), measured_steps=warmup+p['plan'][0]['steps']-max(start, warmup))
meter = WorkMeter('matrix', 'examples', training=cost, precision='fp32', **options)
with Logger(out) as log:
    for n in range(max(start, warmup)+1, warmup+p['plan'][0]['steps']+1):
        with meter.step() as step:
            step.compute(4)
        log.log(n, loss=1/n)
        if requested and p['variant'] == 'base' and p['seed'] == 2 and n in (3, 5):
            checkpoints.publish(out, n, lambda f: f.write(str(n).encode()), compatibility='test',
                                parent=parent, window=meter.stop_window(n))
            sys.exit(7)
        if scheduled and meter.due('checkpoint'):
            prefix = meter.checkpoint_window()
            with meter.phase('checkpoint') as phase:
                saved = checkpoints.publish(out, n, lambda f: f.write(str(n).encode()), compatibility='test',
                                            parent=parent, window=prefix)
                phase.retain_total(saved.size)
        if not requested and p['variant'] == 'base' and p['seed'] == 2 and start < 4:
            if not scheduled and n == start+2:
                checkpoints.publish(out, n, lambda f: f.write(str(n).encode()), compatibility='test',
                                    parent=parent, window=meter.summary())
            if n == start+3:
                sys.exit(7)
(out/'weights.json').write_text(json.dumps(p))
meter.publish()
"""

SCORE = """import json, sys
from pathlib import Path
subject, name, benchmark, split, out = sys.argv[1:]
p = json.loads(Path(subject).read_bytes())
rows = [dict(case=f'{split}-{i}', metric='error', value=p['width'] * p['seed'] + i) for i in range(6)]
doc = dict(format='tuldok_results_v1', benchmark=benchmark, subject=name, commit='', produced='2026-12-01', values=rows)
Path(out, 'values.json').write_text(json.dumps(doc))
"""


class Managed(BuildCase):
    def setUp(self):
        super().setUp()
        self.write_code('settings/fit-a.json', json.dumps(settings()))
        self.write_code('train.py', TRAIN)
        self.write_code('score.py', SCORE)
        self.design = design()
        self.file = self.root / 'study.json'
        self.file.write_text(json.dumps(self.design))
        doc = json.loads((self.folder / 'benchmarks/score.json').read_bytes())
        doc.update(subjects=[], metrics=doc['metrics'][:1])
        for name, split in [('dev', 'validation'), ('test', 'test')]:
            doc['cases']['split'] = split
            doc['run']['command'] = ['python', 'score.py', '{subject}', '{subject.name}', '{benchmark.name}',
                                     split, '{output}']
            (self.folder / f'benchmarks/{name}.json').write_text(json.dumps(doc))
        self.commit('Two evaluation panels.')

    def matrix(self, **options):
        return v1.matrix(self.folder, self.design, **options)

    def inspect_panel(self, benchmark='study-validation', *, scopes=('inspect',), **changes):
        args = dict(benchmark=benchmark, design_text=self.file.read_text())
        return service.Service(self.folder).call('matrix_report', dict(args, **changes),
                                                 dict(kind='agent', scopes=scopes))

    def draft(self, review=None, *, scopes=('inspect', 'edit'), **changes):
        args = {'design_text': self.file.read_text(), **changes}
        if review is not None:
            args['review'] = review
        return service.Service(self.folder).call('preview_matrix' if review is None else 'keep_matrix',
                                                 args, dict(kind='agent', actor_id='research', scopes=scopes))

    def test_workspace_draft_preserves_the_review_and_only_stages_exact_new_files(self):
        self.write_code('settings/fit-a.json', json.dumps(dict(settings(), key='private-setting')))
        self.commit('Include a private value.')
        expected = self.matrix()
        preview = self.draft(scopes=('inspect',))
        self.assertNotIn('private-setting', json.dumps(preview))
        self.assertEqual(preview['setting_paths'], {'base': [], 'wide': ['width', 'variant']})
        self.assertEqual((preview['recipe'], preview['evaluator']), ('recipes/fit-a', 'benchmarks/dev'))
        for key in ('seeds', 'control', 'review', 'target', 'plans', 'training_flops', 'definitions'):
            self.assertEqual(preview[key], expected[key])
        with self.opened() as project:
            exact = matrix_design.expand(project, self.design).additions()
            self.assertFalse(any(project.status().values()))
        with self.assertRaises(ProjectError) as error:
            self.draft(preview['review'], scopes=('inspect',))
        self.assertEqual(error.exception.code, 'forbidden')
        for bad in [dict(design_text='{"a":1,"a":2}'), dict(design_text='é'*530000), dict(save=True)]:
            with self.assertRaises(ProjectError) as error:
                self.draft(**bad)
            self.assertEqual(error.exception.code, 'invalid')
        self.write_code('settings/fit-a.json', json.dumps(settings()))
        with self.assertRaisesRegex(ProjectError, 'review changed'):
            self.draft(preview['review'])
        self.write_code('settings/fit-a.json', json.dumps(dict(settings(), key='private-setting')))
        kept = self.draft(preview['review'])
        self.assertEqual(kept['target'], expected['target'])
        with self.opened() as project:
            self.assertFalse(builds.runs(project))
            link, = project.definition_record('recipes/study-wide-s2')['document']['compared_with']
            self.assertEqual(link['recipe'], 'recipes/study-base-s2')
            for ref, text in exact.items():
                row = project.definition_record(ref)
                self.assertTrue(row['unsaved'])
                self.assertEqual(row['text'], text)
                self.assertFalse((self.folder / (ref + '.json')).exists())
        with self.assertRaisesRegex(ProjectError, 'pending'):
            self.draft(preview['review'])

    def test_workspace_final_draft_verifies_selection_and_never_stages_fits(self):
        with self.assertRaises(ProjectError):
            self.draft(finalist='wide')
        target = self.build_matrix()
        with self.opened() as project:
            project.save()
        self.commit('Record validation.')
        preview = self.draft(finalist='wide')
        self.assertEqual(preview['evaluator'], 'benchmarks/test')
        self.assertEqual(preview['validation_runs'], self.inspect_panel()['runs'])
        self.assertEqual(preview['definitions'], ['benchmarks/study-final'])
        with self.assertRaises(ProjectError):
            self.draft(preview['review'], finalist='base')
        self.write_code('score.py', SCORE + '\n# Validation replay with identical scores.\n')
        self.commit('Revise the evaluator.')
        self.assertTrue(self.build(target, extra_env={'PYTHONPATH': str(REPOSITORY)})['ok'])
        with self.opened() as project:
            project.save()
            before = builds.runs(project)
        self.commit('Record new validation runs.')
        with self.assertRaisesRegex(ProjectError, 'review changed'):
            self.draft(preview['review'], finalist='wide')
        refreshed = self.draft(finalist='wide')
        self.assertNotEqual(preview['validation_runs'], refreshed['validation_runs'])
        self.draft(refreshed['review'], finalist='wide')
        with self.opened() as project:
            self.assertTrue(project.definition_record('benchmarks/study-final')['unsaved'])
            self.assertEqual(builds.runs(project), before)
            self.assertFalse((self.folder / 'benchmarks/study-final.json').exists())

    def test_report_is_inspect_only_and_keeps_the_declared_panel(self):
        with self.assertRaises(ProjectError) as error:
            self.inspect_panel(scopes=('edit',))
        self.assertEqual(error.exception.code, 'forbidden')
        for change in [dict(benchmark='other-validation'), dict(benchmark='study-final'), dict(finalist='wide'),
                       dict(design_text='{"a":1,"a":2}'), dict(design_text='[1]'), dict(design_text='not JSON'),
                       dict(design_text='é' * 530000), dict(save=True)]:
            with self.subTest(keys=list(change)), self.assertRaises(ProjectError) as error:
                self.inspect_panel(**change)
            self.assertEqual(error.exception.code, 'invalid')
        self.assertFalse((self.folder / 'benchmarks/study-validation.json').exists())

    def test_matrix_plan_returns_the_ordinary_review_and_never_launches(self):
        import tempfile
        target = self.save()
        with v1.Project(self.folder) as project:
            usual = project.plan(target)
        route = v1.capabilities()['matrix']['build_plan']
        self.assertEqual(route['result'], 'Project.plan')
        self.assertEqual(route['cli'], 'tu matrix --plan')
        checked = self.matrix(**{route['argument']: True})
        self.assertEqual(checked['targets'], [target])
        self.assertEqual(checked['review'], usual['review'])
        self.assertEqual(checked['steps'], usual['steps'])
        self.assertGreater(checked['counts']['build'], 0)
        with tempfile.TemporaryDirectory() as scratch:
            path = Path(scratch) / 'review.json'
            cli = run('matrix', self.folder, self.file, '--plan', '--save-review', path, '--json')
            self.assertEqual(cli.returncode, 0, cli.stderr)
            self.assertEqual(json.loads(cli.stdout)['review'], checked['review'])
            self.assertEqual(json.loads(path.read_bytes())['review'], checked['review'])
            plain = run('matrix', self.folder, self.file, '--plan')
            self.assertEqual(plain.returncode, 0, plain.stderr)
            self.assertIn(target, plain.stdout)
            bad = run('matrix', self.folder, self.file, '--save-review', Path(scratch) / 'bad')
            self.assertNotEqual(bad.returncode, 0)
            self.assertFalse((Path(scratch) / 'bad').exists())
        for other in [dict(report=True), dict(save='a' * 64), dict(target_half_width=1)]:
            with self.assertRaises(ProjectError):
                self.matrix(plan=True, **other)
        with self.assertRaises(ProjectError):
            self.matrix(plan=1)
        with self.assertRaises(ProjectError):
            self.matrix(plan=True, finalist='wide')
        self.assertFalse(self.runs())

    def test_matrix_plan_refuses_the_stale_identity_before_planning(self):
        from tuldok_project import documents
        target = self.save()
        for ref in [self.design['validation'], target]:
            path = self.folder / (ref + '.json')
            data = json.loads(path.read_bytes())
            data['run']['command'].insert(2, 'private-evaluator-value')
            path.write_text(documents.render_copy(data))
        self.commit('Change both commands without regenerating the panel.')
        with patch.object(plan, 'build_plan', side_effect=AssertionError('Too late')):
            for check in [lambda: self.matrix(plan=True), lambda: self.matrix(report=True), self.inspect_panel]:
                with self.assertRaises(ProjectError) as caught:
                    check()
                self.assertEqual(caught.exception.code, 'conflict')
                self.assertEqual(caught.exception.references, [target])
                self.assertIn('matrix identity', str(caught.exception))
                self.assertNotIn('private-evaluator-value', str(caught.exception))
        refused = run('matrix', self.folder, self.file, '--plan', '--json')
        self.assertEqual(refused.returncode, 1)
        self.assertFalse(refused.stdout)
        self.assertIn('matrix identity', refused.stderr)
        self.assertNotIn('private-evaluator-value', refused.stderr)
        self.assertFalse(self.runs())

    def test_matrix_plan_flags_new_validation_runs_without_reading_final_scores(self):
        target = self.build_matrix()
        with self.opened() as project:
            project.save()
        self.commit('Keep original validation.')
        final = self.save(finalist='wide')
        self.write_code('score.py', SCORE + '\n# Recheck validation on the same inputs.\n')
        self.commit('Re-evaluate validation.')
        self.assertTrue(self.build(target, extra_env={'PYTHONPATH': str(REPOSITORY)})['ok'])
        before = self.runs()
        result = self.matrix(plan=True, finalist='wide')
        self.assertEqual(result['targets'], [final])
        self.assertEqual(result['counts']['build'], 1)
        self.assertTrue(any('validation runs changed' in n for n in result['notes']))
        self.assertEqual(self.runs(), before)

    def test_matrix_plan_detects_unsaved_recipe_and_changed_final_panel(self):
        target = self.build_matrix()
        ref = 'recipes/study-wide-s2'
        with self.opened() as project:
            project.save()
        self.commit('Keep validation.')
        final = self.save(finalist='wide')
        before = self.runs()
        with v1.Project(self.folder) as project:
            usual = project.plan(final)
        self.assertEqual(self.matrix(plan=True, finalist='wide')['review'], usual['review'])
        self.edit(final, lambda doc: doc.update(title='Edited final panel'))
        self.commit('Change the final definition.')
        with self.assertRaises(ProjectError) as caught:
            self.matrix(plan=True, finalist='wide')
        self.assertEqual(caught.exception.references, [final])
        with self.opened() as project:
            document = project.definition(ref)['document']
            document['title'] = 'private-recipe-value'
            project.set_definition(ref, json.dumps(document))
        with self.assertRaises(ProjectError) as caught:
            self.matrix(plan=True)
        self.assertEqual(caught.exception.references, [ref, target])
        self.assertNotIn('private-recipe-value', str(caught.exception))
        self.assertEqual(self.runs(), before)

    def test_report_locates_changed_fit_without_rebuilding_or_leaking_paths(self):
        target = self.build_matrix()
        report = self.inspect_panel()
        name = 'study-base-s2'
        ref = 'recipes/' + name
        with self.opened() as project:
            product, = builds.products(project, ref)
        path = Path(product['directory']) / 'weights.json'
        raw = path.read_bytes()
        path.chmod(0o600)
        path.write_bytes(bytes([raw[0] ^ 1]) + raw[1:])
        for request in (self.inspect_panel, lambda: self.matrix(report=True)):
            with self.assertRaises(ProjectError) as error:
                request()
            self.assertEqual(error.exception.code, 'not-ready')
            self.assertEqual(error.exception.references, [ref, target])
            message = str(error.exception)
            self.assertIn(ref, message)
            self.assertIn(product['run_id'][:12], message)
            self.assertIn('output content changed', message)
            self.assertNotIn(str(self.root), message)
        cli = run('matrix', self.folder, self.file, '--report', '--json')
        self.assertNotEqual(cli.returncode, 0)
        self.assertFalse(cli.stdout)
        self.assertIn(message, cli.stderr)
        path.write_bytes(raw)
        self.assertEqual(self.inspect_panel(), report)

    def test_report_producers_cannot_be_substituted_after_rebuilding_the_evaluator(self):
        target = self.build_matrix()
        report = self.inspect_panel()
        item = report['regressions']['wide']['examples'][0]
        self.assertEqual(item['groups'], [''])
        pair = report['comparisons']['wide']['pairs'][1]
        subject, control = pair['candidate'], pair['baseline']
        selection = dict(benchmark='study-validation', case=item['case'], case_group=item['groups'][0],
                         metric=report['metric'], subject=subject['subject'], baseline=control['subject'],
                         run=subject['run'], baseline_run=control['run'])
        reader = service.Service(self.folder)
        actor = dict(kind='agent', scopes=['inspect'])
        result = reader.call('inspect_cases', selection, actor)
        row, = result['rows']
        self.assertEqual(row['value'] - row['baseline'], item['paired_differences'][1])
        self.write_code('score.py', SCORE + '\n# An evaluator edit with identical outputs.\n')
        self.commit('Revise the evaluator.')
        self.assertTrue(self.build(target, extra_env={'PYTHONPATH': str(REPOSITORY)})['ok'])
        fresh = self.inspect_panel()['comparisons']['wide']['pairs'][1]
        before = self.runs()
        for update in ({}, dict(run=fresh['candidate']['run']), dict(baseline_run=fresh['baseline']['run'])):
            with self.assertRaises(ProjectError) as exc:
                reader.call('inspect_cases', dict(selection, **update), actor)
            self.assertEqual(exc.exception.code, 'stale')
        self.assertEqual(self.runs(), before)

    def save(self, **options):
        preview = self.matrix(**options)
        self.matrix(**options, save=preview['review'])
        self.commit('Save reviewed definitions.')
        return preview['target']

    def build_matrix(self, **options):
        target = self.save(**options)
        done = self.build(target, extra_env={'PYTHONPATH': str(REPOSITORY)})
        self.assertTrue(done['ok'], self.ran(done))
        return target

    def test_saved_matrix_limits_remembered_design_paths_and_reads_evicted_designs(self):
        from tuldok_project import saved_matrix, snapshot
        names = [f'copy-{i}.json' for i in range(65)]
        for name in names:
            (self.root/name).write_bytes(self.file.read_bytes())
        self.commit('Keep the same validation design at several paths.')
        self.build_matrix()
        output = self.temporary/'saved'
        exported = run('products', self.folder, '--with-lineage', '--save-to', output, '--json')
        self.assertEqual(exported.returncode, 0, exported.stderr)

        def read(name, expected):
            with patch.object(snapshot, '_git', wraps=snapshot._git) as git:
                report = v1.compare_saved_matrix(self.folder, output, name)
            self.assertEqual(git.call_count, expected)
            self.assertEqual(report.pop('design_path'), name)
            return report

        with patch.dict(saved_matrix._paths, clear=True):
            first = read(names[0], 7)
            for name in names[1:]:
                self.assertEqual(read(name, 7), first)
            self.assertEqual(len(saved_matrix._paths), 64)
            self.assertEqual(read(names[-1], 3), first)
            self.assertEqual(read(names[0], 7), first)
            self.assertEqual(read(names[0], 3), first)

    def test_saved_matrix_uses_historical_design_and_refuses_changed_inputs(self):
        import hashlib
        import subprocess
        import sys
        from tuldok_project import folder, snapshot

        (self.root/'missing-template.json').write_text(json.dumps(dict(self.design, recipe='recipes/absent')))
        (self.root/'alias.json').symlink_to('study.json')
        (self.root/'oversize.json').write_bytes(self.file.read_bytes() + b' '*folder.DEFINITION_LIMIT)
        self.commit('Keep invalid design copies outside the project.')
        self.build_matrix()
        output = self.temporary/'saved'
        exported = run('products', self.folder, '--with-lineage', '--save-to', output, '--json')
        self.assertEqual(exported.returncode, 0, exported.stderr)
        inventory = output/'products.json'
        raw = inventory.read_bytes()
        pin = hashlib.sha256(raw).hexdigest()
        self.file.write_text('not the historical design')
        self.write_code('settings/fit-a.json', '{}')
        self.commit('Leave newer settings in the checkout.')
        command = ['compare-saved-seeds', str(self.folder), str(output), '--matrix', 'study.json']
        script = ("import sys; sys.modules['psycopg'] = None; from tuldok_project.__main__ import main; "
                  "status = main(sys.argv[1:]); assert 'tuldok_project.builds' not in sys.modules; sys.exit(status)")
        done = subprocess.run([sys.executable, '-c', script, *command, '--expect-inventory', pin, '--json'],
                              capture_output=True, text=True, timeout=60, cwd=REPOSITORY)
        self.assertEqual(done.returncode, 0, done.stderr)
        read = v1.compare_saved_matrix
        with patch.object(snapshot, '_git', wraps=snapshot._git) as git:
            report = read(self.folder, output, 'study.json', expect_inventory=pin)
        listings = [call.args for call in git.call_args_list if call.args[2] == 'ls-tree']
        panel = 'project/benchmarks/study-validation.json'
        self.assertEqual(sum(panel in args for args in listings), 1)
        self.assertTrue(any(panel in args and 'project/tuldok.json' in args
                            and 'project/recipes/fit-a.json' in args for args in listings))
        self.assertEqual(report, json.loads(done.stdout))
        self.assertEqual(len(git.call_args_list), 7)
        with patch.object(snapshot, '_git', wraps=snapshot._git) as repeat:
            again = read(self.folder, output, 'study.json', expect_inventory=pin)
        self.assertEqual(again, report)
        self.assertEqual([c.args[2] for c in repeat.call_args_list], ['rev-parse', 'ls-tree', 'cat-file'])
        paths = repeat.call_args_list[1].args
        for name in ('study.json', 'code/settings/fit-a.json', panel, 'project/recipes/fit-a.json', 'project/tuldok.json'):
            self.assertIn(name, paths)
        self.assertEqual(report['arms'], ['base', 'wide'])
        self.assertEqual(report['metric'], 'error')
        self.assertEqual(report['benchmark'], 'benchmarks/study-validation')
        self.assertEqual([row['seed'] for row in report['runs']], [2, 5])
        self.assertEqual(report['verified_inputs']['inventory_sha256'], pin)
        self.assertEqual(len(report['fit_inputs']['by_evaluation']), 4)
        self.assertEqual(report['status'], 'descriptive')
        self.assertAlmostEqual(report['comparisons'][0]['mean'], 3.5)
        self.assertEqual(report['comparisons'][0]['seed_disagreement']['worse_on_any_seed'],
                         report['comparisons'][0]['regressed_cases'])
        self.assertEqual(report, read(self.folder, output, 'study.json', benchmark='study-validation'))
        self.assertEqual(set(report), set(v1.capabilities()['offline_evidence']['compare_saved_matrix']['result_keys']))
        text = run(*command, database=False)
        self.assertEqual(text.returncode, 0, text.stderr)
        self.assertIn('wide minus base', text.stdout)
        for suffix in [('--arms', 'variant', 'base', 'wide'), ('--case', 'test-1'), ('--matrix', 'other.json'),
                       ('--reading-limit', '300000'), ('--seed-key', 'seed')]:
            self.assertNotEqual(run(*command, *suffix, database=False).returncode, 0)
        with self.assertRaisesRegex(v1.Error, 'project/recipes/absent.json as a regular file at '+report['commit']):
            read(self.folder, output, 'missing-template.json')
        for path in ('../study.json', '/study.json', 'missing.json', 'project/tuldok.json',
                     'alias.json', 'oversize.json'):
            with self.assertRaises(v1.Error):
                read(self.folder, output, path)
        for kwargs in (dict(expect_inventory='0'*64), dict(limit=0), dict(benchmark='test')):
            with self.assertRaises(v1.Error):
                read(self.folder, output, 'study.json', **kwargs)
        fit = next(iter(report['fit_inputs']['by_evaluation'].values()))
        (output/fit['run_id']/'weights.json').write_text('damaged')
        with self.assertRaises(v1.Error):
            read(self.folder, output, 'study.json')

    def test_saved_matrix_rechecks_git_modes_and_blob_contents_after_a_success(self):
        from tuldok_project import snapshot
        self.build_matrix()
        output = self.temporary/'saved'
        exported = run('products', self.folder, '--with-lineage', '--save-to', output, '--json')
        self.assertEqual(exported.returncode, 0, exported.stderr)
        args = self.folder, output, 'study.json'
        report = v1.compare_saved_matrix(*args)
        original = snapshot._git

        def changed(directory, purpose, *command, **options):
            raw = original(directory, purpose, *command, **options)
            if command[0] == 'ls-tree' and path:
                entry, = [line for line in raw.split(b'\0') if line.endswith(b'\t'+path)]
                return raw.replace(entry, b'120000'+entry[6:])
            if command[0] == 'cat-file' and not path:
                return raw.replace(b'tuldok_matrix_v1', b'tuldok_matrix_v2')
            return raw

        for path in (b'study.json', b'code/settings/fit-a.json', b'project/recipes/fit-a.json', None):
            with self.subTest(path=path), patch.object(snapshot, '_git', changed):
                with self.assertRaisesRegex(v1.Error, 'regular file' if path else 'do not match'):
                    v1.compare_saved_matrix(*args)
            self.assertEqual(v1.compare_saved_matrix(*args), report)

    def test_matrix_cases_use_design_order_and_keep_verified_evaluations_and_fits(self):
        from tuldok_project import integrity
        self.design['seeds'].reverse()
        self.file.write_text(json.dumps(self.design))
        self.build_matrix()
        output = self.temporary/'saved'
        exported = run('products', self.folder, '--with-lineage', '--save-to', output, '--json')
        self.assertEqual(exported.returncode, 0, exported.stderr)
        args = (self.folder, output, 'study.json')
        read = v1.compare_saved_matrix
        with patch.object(integrity, 'verified_files', wraps=integrity.verified_files) as checks:
            default = read(*args, limit=1)
            before = list(checks.call_args_list)
            checks.reset_mock()
            report = read(*args, limit=1, case_ids=['validation-4', 'validation-0'])
            self.assertEqual(checks.call_args_list, before)
            self.assertGreaterEqual(len(before), 4)
        command = ('compare-saved-seeds', self.folder, output, '--matrix', 'study.json', '--limit', '1',
                   '--case', 'validation-4', '--case', 'validation-0')
        result = run(*command, '--json', database=False)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout), report)
        text = run(*command, database=False)
        self.assertEqual(text.returncode, 0, text.stderr)
        self.assertIn('seed 5 · base 14 · wide 19 · difference +5', text.stdout)
        for row in report['runs']:
            for item in row['arms'].values():
                run_id = item['run_id']
                self.assertIn(run_id, text.stdout)
                self.assertIn(report['fit_inputs']['by_evaluation'][run_id]['run_id'], text.stdout)
        details = report['comparisons'][0].pop('case_details')
        self.assertEqual(default, report)
        self.assertEqual(details, [dict(case='validation-4', regression_rank=5, mean=3.5,
                                        baseline=[14, 8], candidate=[19, 10], by_seed=[5, 2]),
                                   dict(case='validation-0', regression_rank=1, mean=3.5,
                                        baseline=[10, 4], candidate=[15, 6], by_seed=[5, 2])])
        for ids in [[], 'validation-1', ['test-1'], ['validation-1']*2, [''], [None], list(map(str, range(201)))]:
            with self.subTest(ids=ids), self.assertRaises(v1.Error):
                read(*args, case_ids=ids)
        for flag in (True, 1, None):
            with self.subTest(flag=flag), self.assertRaises(v1.Error):
                read(*args, case_ids=['validation-0'], follow=flag)

    def test_matrix_follows_a_hidden_loss_without_any_mean_losses(self):
        self.write_code('score.py', SCORE.replace(" + i)", " + i - (8 if p['seed'] == 5 and p['width'] == 3 else 0))"))
        self.commit('The wide model improves on average and loses on seed 2.')
        self.build_matrix()
        output = self.temporary/'saved'
        exported = run('products', self.folder, '--with-lineage', '--save-to', output, '--json')
        self.assertEqual(exported.returncode, 0, exported.stderr)
        report = v1.compare_saved_matrix(self.folder, output, 'study.json', follow=True)
        row, = report['comparisons']
        self.assertEqual(row['case_details'], [])
        self.assertEqual(row['hidden_case_detail'], dict(case='validation-0', regression_rank=None,
                         baseline=[4., 10.], candidate=[6., 7.], by_seed=[2., -3.], mean=-.5))
        text = run('compare-saved-seeds', self.folder, output, '--matrix', 'study.json', '--follow', database=False)
        self.assertEqual(text.returncode, 0, text.stderr)
        self.assertIn('seed 5 · base 10 · wide 7 · difference -3', text.stdout)
        for record in report['runs']:
            for item in record['arms'].values():
                key = item['run_id']
                self.assertIn(key, text.stdout)
                self.assertIn(report['fit_inputs']['by_evaluation'][key]['run_id'], text.stdout)

    def test_saved_matrix_keeps_all_candidates_and_charges_the_complete_panel(self):
        self.design['arms'].append(dict(name='thin', settings=dict(width=1, variant='thin'), flops_per_step=100))
        self.design['seeds'].reverse()
        self.file.write_text(json.dumps(self.design))
        self.build_matrix()
        output = self.temporary/'saved'
        exported = run('products', self.folder, '--with-lineage', '--save-to', output, '--json')
        self.assertEqual(exported.returncode, 0, exported.stderr)
        report = v1.compare_saved_matrix(self.folder, output, 'study.json', limit=1)
        self.assertEqual(report['arms'], ['base', 'wide', 'thin'])
        self.assertEqual([row['seed'] for row in report['runs']], [5, 2])
        wide, thin = report['comparisons']
        self.assertEqual(wide['by_seed'], [5, 2])
        self.assertEqual(thin['by_seed'], [-5, -2])
        self.assertEqual((len(wide['regressions']), wide['regressed_cases'], thin['regressed_cases']), (1, 6, 0))
        detail = v1.compare_saved_matrix(self.folder, output, 'study.json', limit=1, follow=True)
        first, second = detail['comparisons']
        self.assertEqual(first['case_details'][0]['case'], wide['regressions'][0]['case'])
        self.assertEqual(len(first['case_details']), 1)
        self.assertEqual(second['case_details'], [])
        cli = run('compare-saved-seeds', self.folder, output, '--matrix', 'study.json',
                  '--limit', '1', '--follow', '--json', database=False)
        self.assertEqual(cli.returncode, 0, cli.stderr)
        self.assertEqual(json.loads(cli.stdout), detail)
        with patch.object(matrix_design.study_limits, 'MAX_ROWS', 35):
            with self.assertRaisesRegex(v1.Error, 'at least 36 readings'):
                v1.compare_saved_matrix(self.folder, output, 'study.json', limit=1)

    def test_saved_matrix_refuses_incomplete_or_relabelled_panels(self):
        import subprocess

        self.build_matrix()
        output = self.temporary/'saved'
        exported = run('products', self.folder, '--with-lineage', '--save-to', output, '--json')
        self.assertEqual(exported.returncode, 0, exported.stderr)
        path = output/'products.json'
        raw = path.read_bytes()

        def read():
            return v1.compare_saved_matrix(self.folder, output, 'study.json')

        data = json.loads(raw)
        item = next(r for r in data['products'] if r['subject'])
        data['products'].remove(item)
        del data['inputs'][item['run_id']]
        missing = self.temporary/'missing'
        (output/item['run_id']).rename(missing)
        path.write_text(json.dumps(data))
        with self.assertRaisesRegex(v1.Error, 'every subject'):
            read()
        missing.rename(output/item['run_id'])

        data = json.loads(raw)
        item = next(r for r in data['products'] if r['subject'])
        item['reference'] = 'benchmarks/second-validation'
        path.write_text(json.dumps(data))
        with self.assertRaisesRegex(v1.Error, 'explicitly'):
            read()
        data = json.loads(raw)
        del data['inputs']
        data['format'] = 'tuldok_saved_products_v1'
        path.write_text(json.dumps(data))
        with self.assertRaises(v1.Error):
            read()

        def repoint():
            commit = subprocess.check_output(['git', '-C', self.root, 'rev-parse', 'HEAD'], text=True).strip()
            data = json.loads(raw)
            for row in data['products']:
                if row['subject']:
                    row['commit'] = commit
            path.write_text(json.dumps(data))

        recipe = self.folder/'recipes/study-base-s2.json'
        recipe.write_bytes(recipe.read_bytes()+b' ')
        self.commit('Change one historical definition byte.')
        repoint()
        with self.assertRaisesRegex(v1.Error, 'recipes/study-base-s2 differs'):
            read()
        self.file.write_text(json.dumps(dict(self.design, arms=self.design['arms'][::-1])))
        self.commit('Change the declared control.')
        repoint()
        with self.assertRaisesRegex(v1.Error, 'validation definition differs'):
            read()
        (self.folder/'benchmarks/dev.json').write_text('{"kind":"benchmark","run":42}')
        self.commit('Supply a malformed historical template.')
        repoint()
        with self.assertRaisesRegex(v1.Error, 'Invalid historical template benchmarks/dev'):
            read()
        path.write_bytes(raw)
        self.assertEqual(read()['arms'], ['base', 'wide'])

    def recover_twice(self, trainer=INTERRUPTED, steps=(2, 4)):
        self.write_code('train.py', trainer)
        self.commit('Interrupt one fit twice.')
        target = self.save()
        ref = 'recipes/study-base-s2'
        done = self.build(ref)
        for step in steps:
            self.assertEqual(self.ran(done)[-1], (ref, '', 'failed'))
            row = self.runs(ref)[0]
            item = checkpoints.inspect_checkpoint(Path(row['directory'])/'output', step)
            choice = dict(run=row['id'], step=step, identity=item.identity)
            with self.opened() as project:
                made = plan.review(project, [ref], continuation=choice)
            done = builds.execute(self.folder, made, confirm=lambda _: True)
        self.assertTrue(done['ok'], done)
        self.assertTrue(self.build(target)['ok'])
        return ref

    def test_effective_updates_preserve_command_cost_and_reuse_all_four_fits(self):
        self.design['recovery'] = 'effective-updates'
        self.file.write_text(json.dumps(self.design))
        ref = self.recover_twice()
        validation = self.matrix(report=True)
        name = 'study-base-s2'
        fit = validation['fits'][name]
        cost = fit['recovery']
        self.assertEqual([a['steps'] for a in cost['attempts']], [1, 2, 2])
        self.assertEqual([a['warmup_steps'] for a in cost['attempts']], [1, 0, 0])
        self.assertEqual((cost['steps'], cost['units'], cost['logged_step_gap']), (5, 20, 2))
        self.assertEqual(cost['training']['total_flops'], '1200')
        self.assertEqual(fit['window']['training']['total_flops'], '400')
        self.assertAlmostEqual(cost['attempt_seconds'], sum(row['seconds'] for row in self.runs(ref)))
        self.assertIn('3 attempts', run('matrix', self.folder, self.file, '--report').stdout)
        self.assertNotIn('recovery', validation['fits']['study-base-s5'])
        pairs = [[validation['runs'][f'study-{arm}-s{seed}'] for arm in ('base', 'wide')] for seed in (2, 5)]
        args = ('uncertainty', self.folder, 'error', '--unit', 'fit', '--interval-method', 'paired-t',
                '--require-interval')
        bare = run(*args, '--pair', *pairs[0], '--pair', *pairs[1])
        self.assertEqual(bare.returncode, 3, bare.stderr)
        self.assertIn('checkpoint lineage', bare.stdout)
        options = dict(matrix_design=self.design, arm='wide', unit='fit', interval_method='paired-t')
        checked = v1.uncertainty(self.folder, 'error', **options)
        self.assertEqual(checked['estimate'], validation['comparisons']['wide']['estimate'])
        self.assertEqual(checked['pairs'][0]['baseline']['fit']['attempts'], [a['run'] for a in cost['attempts']])
        self.assertEqual(checked['matrix']['stage'], 'validation')
        self.assertEqual(checked['matrix']['primary_interval'], validation['comparisons']['wide']['interval'])
        self.assertEqual(checked['interval']['degrees_of_freedom'], 1)
        self.assertEqual(self.matrix(report=True), validation)
        with self.opened() as project:
            project.save()
        self.commit('Record validation outcomes.')
        target = self.save(finalist='wide')
        done = self.build(target)
        self.assertTrue(done['ok'])
        self.assertEqual([s['reference'] for s in done['steps']], [target] * 4)
        final = self.matrix(report=True, finalist='wide')
        self.assertEqual(final['fits'], validation['fits'])
        self.assertEqual(final['comparisons']['wide']['estimate']['difference'], 3.5)
        checked = v1.uncertainty(self.folder, 'error', final=True, **options)
        self.assertEqual(checked['matrix']['stage'], 'final')
        self.assertEqual(checked['pairs'], final['comparisons']['wide']['pairs'])
        self.assertTrue(any('bias' in warning for warning in checked['warnings']))
        cli = run(*args, '--matrix', self.file, '--arm', 'wide', '--final', '--json')
        self.assertEqual(cli.returncode, 0, cli.stderr)
        self.assertEqual(json.loads(cli.stdout), checked)
        self.assertEqual(self.build(target)['steps'], [])

    def test_secondary_interval_requires_an_unambiguous_design_and_primary_contrast(self):
        for options in [dict(arm='wide'), dict(final=True), dict(final=1), dict(matrix_design=self.design),
                        dict(matrix_design=self.design, arm='wide', pairs=[]),
                        dict(matrix_design=self.design, arm='base'), dict(matrix_design=self.design, arm='other')]:
            with self.subTest(options=options), self.assertRaises(ProjectError):
                v1.uncertainty(self.folder, 'error', unit='fit', **options)
        with self.assertRaisesRegex(ProjectError, 'metric'):
            v1.uncertainty(self.folder, 'wrong', matrix_design=self.design, arm='wide', unit='fit')
        with self.assertRaisesRegex(ProjectError, 'unit'):
            v1.uncertainty(self.folder, 'error', matrix_design=self.design, arm='wide', unit='fit-case')
        mixed = run('uncertainty', self.folder, 'error', '--unit', 'fit', '--matrix', self.file,
                    '--arm', 'wide', '--pair', 'a', 'b')
        self.assertEqual(mixed.returncode, 2)

    def test_secondary_metric_keeps_the_primary_cases_and_reports_both_directions(self):
        for name in ('dev', 'test'):
            path = self.folder / f'benchmarks/{name}.json'
            doc = json.loads(path.read_bytes())
            doc.update(summary=dict(group_by=['future']))
            for metric in ('response', 'shifted'):
                doc['metrics'].append(dict(id=metric, title=metric, better='lower'))
            path.write_text(json.dumps(doc))
        self.write_code('score.py', SCORE.replace('doc = dict', """
rows = [dict(row, group={'future': side}) for row in rows for side in ('continue', 'turn')]
for i in range(6):
    for metric in ('response', 'shifted'):
        if metric == 'shifted' and i == 0:
            continue
        rows.append(dict(case=f'{split}-{i}', metric=metric, value=100 - p['width'] * p['seed']))
doc = dict"""))
        self.commit('Record one response for each pair of futures.')
        self.build_matrix()
        options = dict(matrix_design=self.design, arm='wide', unit='fit', interval_method='paired-t')
        original = self.matrix(report=True)
        with patch.object(study_runs, 'MAX_ROWS', 71), self.assertRaisesRegex(ProjectError, 'measurement rows'):
            v1.uncertainty(self.folder, 'error', secondary_metric='response', **options)
        for metric, problem in [('error', 'different'), ('unknown', 'declared'), ('shifted', 'cases')]:
            with self.subTest(metric=metric), self.assertRaisesRegex(ProjectError, problem):
                v1.uncertainty(self.folder, 'error', secondary_metric=metric, **options)
        self.assertEqual(self.matrix(report=True), original)
        with self.opened() as project:
            project.save()
        self.commit('Save validation.')
        self.build_matrix(finalist='wide')
        primary = self.matrix(report=True, finalist='wide')
        check = v1.uncertainty(self.folder, 'error', secondary_metric='response', final=True, **options)
        self.assertEqual(check['benchmark']['metric']['id'], 'response')
        self.assertEqual(check['estimate']['difference'], -3.5)
        self.assertEqual(check['matrix']['primary_metric'], 'error')
        self.assertEqual(check['matrix']['primary_estimate'], primary['comparisons']['wide']['estimate'])
        self.assertEqual(check['matrix']['selection'], primary['selection'])
        self.assertEqual(check['pairs'][0]['paired'], 6)
        self.assertEqual(primary['comparisons']['wide']['pairs'][0]['paired'], 12)
        args = ('uncertainty', self.folder, 'error', '--matrix', self.file, '--arm', 'wide', '--final',
                '--unit', 'fit', '--secondary-metric', 'response', '--interval-method', 'paired-t')
        self.assertEqual(json.loads(run(*args, '--json').stdout), check)
        output = run(*args).stdout
        self.assertIn('Primary error', output)
        self.assertIn('Secondary response', output)
        self.assertIn('multiple comparisons', output)
        self.assertEqual(self.matrix(report=True, finalist='wide'), primary)
        with self.assertRaisesRegex(ProjectError, 'matrix'):
            v1.uncertainty(self.folder, 'error', pairs=[('a', 'b')], unit='fit', secondary_metric='response')

    def test_off_schedule_windows_count_only_completed_updates_and_reject_wrong_offset(self):
        self.design['recovery'] = 'effective-updates'
        trainer = INTERRUPTED.replace('scheduled = False', 'scheduled = True').replace(
            'requested = False', 'requested = True')
        self.recover_twice(trainer, steps=(3, 5))
        fit = self.matrix(report=True)['fits']['study-base-s2']
        cost = fit['recovery']
        self.assertEqual([a['steps'] for a in cost['attempts']], [2, 2, 1])
        self.assertEqual([a['warmup_steps'] for a in cost['attempts']], [1, 0, 0])
        self.assertEqual((cost['steps'], cost['units'], cost['logged_step_gap']), (5, 20, 0))
        self.assertEqual(cost['training']['total_flops'], '1200')
        self.assertEqual(fit['window']['phases']['checkpoint']['offset'], 1)
        with self.opened() as project:
            for field, value in [(['stop_step'], 7), (['phases', 'checkpoint', 'offset'], 0)]:
                with self.subTest(field=field), project._connection.transaction(force_rollback=True):
                    project._execute("UPDATE {schema}.runs SET restoration = "
                                     "jsonb_set(restoration, %s, %s::jsonb) WHERE id = %s",
                                     (['checkpoint_work', 'window', *field], json.dumps(value), fit['run']))
                    with self.assertRaises(ProjectError):
                        matrix.run(project, self.design, report=True)

    def test_scheduled_segments_require_one_global_cadence(self):
        self.design['recovery'] = 'effective-updates'
        ref = self.recover_twice(INTERRUPTED.replace('scheduled = False', 'scheduled = True'))
        fit = self.matrix(report=True)['fits']['study-base-s2']
        cost = fit['recovery']
        self.assertEqual([row['steps'] for row in cost['attempts']], [1, 2, 2])
        self.assertEqual(cost['training']['total_flops'], '1200')
        self.assertEqual(fit['window']['phases']['checkpoint']['count'], 0)
        second, last = [a['run'] for a in cost['attempts'][1:]]
        with self.opened() as project:
            for run, field, value in [(second, 'keep_last', 2), (second, 'offset', 0),
                                      (last, 'every', 3), (last, 'skip_last', False)]:
                with self.subTest(field=field), project._connection.transaction(force_rollback=True):
                    path = ['checkpoint_work', 'window', 'phases', 'checkpoint', field]
                    project._execute("UPDATE {schema}.runs SET restoration = "
                                     "jsonb_set(restoration, %s, %s::jsonb) WHERE id = %s",
                                     (path, json.dumps(value), run))
                    with self.assertRaises(ProjectError):
                        matrix.run(project, self.design, report=True)
        self.assertEqual(self.build(ref)['steps'], [])

    def test_earlier_boundary_cost_and_runtime_are_rechecked_before_selection(self):
        self.design['recovery'] = 'effective-updates'
        ref = self.recover_twice()
        fit = self.matrix(report=True)['fits']['study-base-s2']
        first, second, last = [a['run'] for a in fit['recovery']['attempts']]
        self.assertEqual(last, fit['run'])
        with self.opened() as project:
            for path, value in [
                    ('status', 'damaged'), ('checkpoint_work,identity', 'f'*64),
                    ('checkpoint_work,window,batch_size', 8), ('checkpoint_work,window,precision', 'bf16'),
                    ('checkpoint_work,window,steps', 2), ('checkpoint_work,window,training,total_flops', '2'),
                    ('checkpoint_work,window,training,variant', 'wide'), ('logged_step_gap', 0)]:
                with self.subTest(path=path), project._connection.transaction(force_rollback=True):
                    project._execute("UPDATE {schema}.runs SET restoration = "
                                     "jsonb_set(restoration, %s, %s::jsonb) WHERE id = %s",
                                     (path.split(','), json.dumps(value), second))
                    with self.assertRaises(ProjectError):
                        matrix.run(project, self.design, finalist='wide')
            with project._connection.transaction(force_rollback=True):
                project._execute("UPDATE {schema}.runs SET commit = %s WHERE id = %s", ('0'*40, first))
                with self.assertRaisesRegex(ProjectError, 'revision'):
                    matrix.run(project, self.design, report=True)
                with self.assertRaisesRegex(ProjectError, 'revision'):
                    matrix.sensitivity(project, self.design, 'error', 'wide', False, unit='fit',
                                       group_by=[], limit=20, interval_method='paired-t')
        self.assertEqual(self.build(ref)['steps'], [])

    def test_missing_checkpoint_cost_refuses_selection_without_invalidating_fit(self):
        self.design['recovery'] = 'effective-updates'
        ref = self.recover_twice(INTERRUPTED.replace('window=meter.summary()', 'window=None'))
        with self.assertRaisesRegex(ProjectError, 'meter.summary'):
            self.matrix(finalist='wide')
        self.assertEqual(self.build(ref)['steps'], [])

    def test_existing_design_requires_fresh_commands_even_with_measured_checkpoints(self):
        self.recover_twice()
        with self.assertRaisesRegex(ProjectError, 'uninterrupted'):
            self.matrix(report=True)

    def test_map_pairs_each_candidate_with_the_first_arm_at_its_own_seed(self):
        self.design['arms'][0].update(name='z', settings={'variant': 'private-value', 'width': 3})
        self.design['arms'].append(dict(name='a', settings={}, flops_per_step=200, warmup_steps=1))
        self.save()
        with self.opened() as project:
            view = workspace.project_map(project)
        expected = {f'recipes/study-{arm}-s{s}': f'recipes/study-z-s{s}' for s in (2, 5) for arm in ('a', 'wide')}
        links = {item['from']: item for item in view['comparisons'] if item['from'].startswith('recipes/study-')}
        self.assertEqual({key: row['to'] for key, row in links.items()}, expected)
        self.assertNotIn('private-value', json.dumps(links))
        wide = links['recipes/study-wide-s5']['explanation']
        self.assertIn('variant', wide)
        self.assertNotIn('width', wide)
        self.assertIn('width', links['recipes/study-a-s5']['explanation'])
        self.assertIn('wide 2', wide)
        self.assertIn('z 5', wide)
        for ref in set(expected) | set(expected.values()):
            parents = [(edge['to'], edge['kind']) for edge in view['edges'] if edge['from'] == ref]
            self.assertEqual(parents, [('recipes/fit-a', 'derived')])

    def test_comparison_labels_and_expanded_text_have_independent_limits(self):
        keys = [f'param{i}_' + 'x' * 180 for i in range(16)]
        self.write_code('settings/fit-a.json', json.dumps({**settings(), **dict.fromkeys(keys, 0)}))
        self.design['arms'][1]['settings'].update(dict.fromkeys(keys, 1))
        with self.opened() as project:
            expanded = matrix_design.expand(project, self.design)
        files = expanded.additions()
        label = json.loads(files['recipes/study-wide-s2'])['compared_with'][0]['explanation']
        self.assertEqual(len(label), 2000)
        self.assertTrue(label.endswith('…'))
        size = sum(len(text.encode()) for ref, text in files.items() if ref.startswith('recipes/'))
        with patch.object(matrix_design, 'MAX_TEXT', size - 1), self.assertRaisesRegex(ProjectError, '8 MiB'):
            expanded.additions()

    def test_report_checks_the_reviewed_control_even_when_fits_are_current(self):
        self.build_matrix()
        self.assertTrue(self.matrix(report=True)['complete'])
        fit = 'recipes/study-wide-s2'
        for change in [lambda doc: doc['compared_with'][0].update(recipe='recipes/study-base-s5'),
                       lambda doc: doc.pop('compared_with')]:
            self.edit(fit, change)
            self.commit('Edit the control relationship.')
            with self.assertRaisesRegex(ProjectError, 'differs from the matrix'):
                self.matrix(report=True)

    def test_old_panel_is_readable_without_loosening_the_definition_check(self):
        preview = self.matrix()
        with self.opened() as project:
            original = matrix_design.expand(project, self.design).additions()
            for ref, text in original.items():
                doc = json.loads(text)
                doc.pop('compared_with', None)
                if ref == preview['target']:
                    doc['description'] = f"Paired validation panel. Matrix {preview['matrix']}."
                original[ref] = json.dumps(doc, ensure_ascii=False, indent=2) + '\n'
            token = dependencies.fingerprint([project.project_id, preview['matrix'], original, None])
        with self.assertRaisesRegex(ProjectError, 'review changed'):
            self.matrix(save=token)
        with self.opened() as project:
            project.create_definitions(original)
            project.save()
        self.commit('Use the original validation format.')
        # Editing only the panel can change how old recipes would be rendered.
        # Report the panel first even when current recipes would carry Map links.
        target = preview['target']
        self.edit(target, lambda doc: doc.update(title='An edited legacy panel'))
        self.commit('Change only the legacy benchmark.')
        for request in [dict(plan=True), dict(report=True)]:
            with self.assertRaises(ProjectError) as caught:
                self.matrix(**request)
            self.assertEqual(caught.exception.references, [target])
        (self.folder / (target + '.json')).write_text(original[target])
        self.commit('Restore the exact legacy panel.')
        self.assertEqual(self.matrix(plan=True)['targets'], [preview['target']])
        self.assertTrue(self.build(preview['target'], extra_env={'PYTHONPATH': str(REPOSITORY)})['ok'])
        with self.opened() as project:
            project.save()
        self.commit('Save validation results before choosing a finalist.')
        before = self.products()
        self.assertTrue(self.matrix(report=True)['complete'])
        self.assertTrue(self.inspect_panel()['complete'])
        self.assertTrue(self.matrix(finalist='wide')['validation']['complete'])
        self.assertEqual(self.products(), before)
        self.edit('recipes/study-wide-s2', lambda doc: doc.update(title='Edited variant'))
        self.commit('Tamper with a legacy recipe.')
        with self.assertRaisesRegex(ProjectError, 'differs from the matrix'):
            self.matrix(report=True)

    def test_preview_transaction_stale_review_and_collision(self):
        with self.opened() as project:
            before = project.status()
        preview = self.matrix()
        self.assertEqual(preview['per_fit_flops'], '1200')
        self.assertEqual(preview['training_flops'], '4800')
        self.assertEqual([p['steps'] for p in preview['plans'].values()], [5, 2])
        with self.opened() as project:
            self.assertEqual(project.status(), before)
        self.assertFalse((self.folder / 'recipes/study-base-s2.json').exists())
        self.write_code('settings/fit-a.json', json.dumps(dict(settings(), other=True)))
        with self.assertRaisesRegex(ProjectError, 'review changed'):
            self.matrix(save=preview['review'])
        self.write_code('settings/fit-a.json', json.dumps(settings()))
        self.save()
        with self.assertRaisesRegex(ProjectError, 'already exists'):
            self.matrix()
        with self.assertRaisesRegex(ProjectError, 'build'):
            self.matrix(finalist='wide')
        for arm, steps in [('base', 5), ('wide', 2)]:
            for seed in [2, 5]:
                p = json.loads((self.folder / f'recipes/study-{arm}-s{seed}.json').read_bytes())['run']['settings']
                self.assertEqual((p['seed'], p['variant'], p['plan'][0]['steps']), (seed, arm, steps))

    def test_cli_validation_and_final_preserve_fit_ids_and_worse_arm(self):
        result = run('matrix', self.folder, self.file, '--json')
        self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
        token = json.loads(result.stdout)['review']
        saved = run('matrix', self.folder, self.file, '--save', token)
        self.assertEqual(saved.returncode, 0, saved.stderr + saved.stdout)
        self.commit('Validation.')
        target = 'benchmarks/study-validation'
        done = self.build(target, extra_env={'PYTHONPATH': str(REPOSITORY)})
        self.assertTrue(done['ok'], self.ran(done))
        report = run('matrix', self.folder, self.file, '--report', '--json')
        self.assertEqual(report.returncode, 0, report.stderr + report.stdout)
        validation = json.loads(report.stdout)
        checked = self.inspect_panel()
        self.assertEqual(checked.pop('format'), 'tuldok_matrix_panel_v1')
        self.assertTrue(checked.pop('has_final'))
        self.assertEqual(checked, {k: validation[k] for k in checked})
        self.assertEqual(checked['comparisons'], validation['comparisons'])
        self.assertEqual(checked['regressions'], validation['regressions'])
        self.assertEqual(checked['followup'], validation['followup'])
        priced = self.matrix(report=True, target_half_width=2)
        self.assertEqual(priced['comparisons'], validation['comparisons'])
        budget = priced['followup']['wide']
        self.assertEqual(budget['half_width_plan']['pairs'], 7)
        self.assertIsNone(budget['cautious_half_width_plan'])
        quote = run('matrix', self.folder, self.file, '--report', '--target-half-width', '2')
        self.assertEqual(quote.returncode, 0, quote.stderr)
        self.assertIn('7 fresh pairs · 14 fits · 16800 estimated training FLOPs', quote.stdout)
        self.assertIn('above target at the limit of 64 pairs', quote.stdout)
        lossy = self.file.read_text().replace('"width": 3', '"width": 3.0000000000000001')
        self.assertNotEqual(lossy, self.file.read_text())
        with self.assertRaises(ProjectError):
            self.inspect_panel(design_text=lossy)
        self.assertEqual(validation['comparisons']['wide']['estimate']['difference'], 3.5)
        omissions = validation['comparisons']['wide']['seed_sensitivity']['omissions']
        self.assertEqual([(r['seed'], r['remaining_mean']) for r in omissions], [(2, 5), (5, 2)])
        shown = run('matrix', self.folder, self.file, '--report')
        self.assertEqual(shown.returncode, 0, shown.stderr)
        self.assertIn('Difference +3.5 (13 minus 9.5)', shown.stdout)
        self.assertIn('Omitting one seed pair at a time', shown.stdout)
        self.assertIn('Seed 2 · difference +2 · without this pair +5', shown.stdout)
        self.assertIn('worsened on 6 of 6 cases', shown.stdout)
        self.assertIn('Cases worse on every seed · 6', shown.stdout)
        self.assertFalse((self.folder / 'benchmarks/study-final.json').exists())
        with self.opened() as project:
            project.save()
        self.commit('Keep the validation results.')
        final = self.build_matrix(finalist='wide')
        full = self.matrix(report=True, finalist='wide')
        self.assertNotIn('followup', full)
        self.assertNotIn('followup', full['validation'])
        self.assertEqual(full['validation'], {k: validation[k] for k in ('runs', 'fits', 'complete', 'comparisons', 'regressions')})
        self.assertTrue(full['selection']['same_runs'])
        panel = self.inspect_panel('study-final', finalist='wide')
        self.assertEqual(panel.pop('format'), 'tuldok_matrix_panel_v1')
        self.assertEqual(panel, {k: full[k] for k in panel})
        self.assertTrue(panel['selection']['same_runs'])
        self.assertNotIn('validation', panel)
        with self.assertRaises(ProjectError):
            self.inspect_panel('study-final', finalist='base')
        self.assertEqual(full['regressions']['wide']['worse'], 6)
        self.assertEqual(full['fits'], validation['fits'])
        self.assertTrue(full['complete'])
        self.assertEqual(self.plan(final)['counts']['build'], 0)
        self.assertFalse(set(full['runs'].values()) & set(validation['runs'].values()))

    def test_case_overlap_and_changed_definitions(self):
        self.write_code('score.py', SCORE.replace('{split}-', 'shared-'))
        self.commit('Identical case IDs on two panels.')
        self.build_matrix()
        with self.opened() as project:
            project.save()
        self.commit('Keep the results.')
        self.build_matrix(finalist='wide')
        with self.assertRaisesRegex(ProjectError, 'overlap'):
            self.matrix(report=True, finalist='wide')
        self.edit('recipes/study-wide-s5', lambda doc: doc.update(title='Different'))
        with self.assertRaisesRegex(ProjectError, 'differs from the matrix'):
            self.inspect_panel()
        with self.assertRaisesRegex(ProjectError, 'differs from the matrix'):
            self.matrix(report=True)

    def test_paired_t_choice_is_reviewed_and_preserved_through_final_evaluation(self):
        default = self.matrix()
        self.design['uncertainty'] = dict(unit='fit', interval_method='paired-t')
        self.file.write_text(json.dumps(self.design))
        with self.assertRaisesRegex(ProjectError, 'review changed'):
            self.matrix(save=default['review'])
        self.assertIn('paired-t', run('matrix', self.folder, self.file).stdout)
        self.build_matrix()
        cli = run('matrix', self.folder, self.file, '--report')
        self.assertEqual(cli.returncode, 0, cli.stderr)
        self.assertIn('paired t interval', cli.stdout)
        self.assertNotIn('bootstrap interval', cli.stdout)
        with self.opened() as project:
            project.save()
        self.commit('Save validation evidence.')
        self.build_matrix(finalist='wide')
        result = self.matrix(report=True, finalist='wide')
        for stage in [result, result['validation']]:
            comparison = stage['comparisons']['wide']
            self.assertEqual(comparison['estimate']['difference'], 3.5)
            self.assertEqual(comparison['interval']['degrees_of_freedom'], 1)
            self.assertAlmostEqual(comparison['interval']['standard_error'], 1.5)
        self.design['uncertainty'].pop('interval_method')
        with self.assertRaisesRegex(ProjectError, 'differs from the matrix'):
            self.matrix(report=True)

    def test_crossed_study_pins_analysis_through_preview_validation_and_final(self):
        fixed = self.matrix()
        self.design['uncertainty'] = dict(unit='fit-case')
        preview = self.matrix()
        self.assertNotEqual(fixed['matrix'], preview['matrix'])
        self.assertNotEqual(fixed['review'], preview['review'])
        with self.assertRaisesRegex(ProjectError, 'review changed'):
            self.matrix(save=fixed['review'])
        self.file.write_text(json.dumps(self.design))
        cli = run('matrix', self.folder, self.file)
        self.assertEqual(cli.returncode, 0, cli.stderr)
        self.assertIn('Uncertainty fit-case', cli.stdout)
        self.build_matrix()
        cli = run('matrix', self.folder, self.file, '--report')
        self.assertEqual(cli.returncode, 0, cli.stderr)
        self.assertIn('2 fit pairs × 6 cases', cli.stdout)
        self.assertNotIn('conditional on the cases', cli.stdout)
        self.design.pop('uncertainty')
        with self.assertRaisesRegex(ProjectError, 'differs from the matrix'):
            self.matrix(report=True)
        self.design['uncertainty'] = dict(unit='fit-case')
        with self.opened() as project:
            project.save()
        self.commit('Save validation evidence.')
        self.build_matrix(finalist='wide')
        full = self.matrix(report=True, finalist='wide')
        self.assertTrue(full['complete'])
        for stage in [full, full['validation']]:
            contrast = stage['comparisons']['wide']
            self.assertEqual(contrast['axes'], dict(fits=2, panel_unit='case', panel_units=6))
            self.assertEqual(contrast['seed_sensitivity']['higher'], 2)
            self.assertEqual(contrast['estimate']['difference'], 3.5)

    def test_default_plan_checks_both_panels_before_creating_recipes(self):
        for template, stage in [('dev', 'validation'), ('test', 'final')]:
            with self.subTest(stage=stage):
                self.edit('benchmarks/' + template, lambda doc: doc['cases'].update(count=50_001))
                with self.assertRaisesRegex(ProjectError, stage + '.*200,004.*200,000.*50,000'):
                    self.matrix()
                result = run('matrix', self.folder, self.file, '--json')
                self.assertEqual(result.returncode, 1, result.stdout)
                self.assertIn(stage, result.stderr)
                self.assertIn('200,004', result.stderr)
                self.assertFalse((self.folder / 'recipes/study-base-s2.json').exists())
                self.assertFalse(self.runs())
                self.edit('benchmarks/' + template, lambda doc: doc['cases'].update(count=6))

    def test_analysis_capacity_is_per_contrast_and_panel(self):
        self.design['arms'].append(dict(name='third', settings=dict(variant='third'), flops_per_step=200))
        for template in ('dev', 'test'):
            self.edit('benchmarks/' + template, lambda doc: doc['cases'].update(count=50_000))
        self.assertEqual(len(self.matrix()['subjects']), 6)
        self.design['uncertainty'] = dict(unit='fit')
        self.assertEqual(len(self.matrix()['subjects']), 6)
        self.design['seeds'].append(11)
        with self.assertRaisesRegex(ProjectError, '300,000.*33,333'):
            self.matrix()

    def test_legacy_validation_remains_readable_when_only_the_final_panel_is_too_large(self):
        self.edit('benchmarks/test', lambda doc: doc['cases'].update(count=50_001))
        # Expansion shares the offline bound. Temporarily recreate the older capacity.
        with patch.object(matrix_design.study_limits, 'MAX_ROWS', 200_004):
            self.build_matrix()
        with self.opened() as project:
            project.save()
        self.commit('Save the earlier validation results')
        before = self.products()
        self.assertTrue(self.matrix(report=True)['complete'])
        self.assertTrue(self.inspect_panel()['complete'])
        secondary = v1.uncertainty(self.folder, 'error', unit='fit', matrix_design=self.design, arm='wide')
        self.assertEqual(secondary['estimate']['difference'], 3.5)
        with self.assertRaisesRegex(ProjectError, 'final.*200,004'):
            self.matrix(finalist='wide')
        self.assertEqual(self.products(), before)
        self.assertFalse((self.folder / 'benchmarks/study-final.json').exists())

    def test_crossed_study_refuses_impossible_panel_sizes_before_training(self):
        self.design['uncertainty'] = dict(unit='fit-case')
        for count, message in [(1, 'at least two cases'), (20001, 'at most 20,000'), (19000, 'row analysis limit')]:
            self.design['seeds'] = list(range(6))
            self.edit('benchmarks/test', lambda doc: doc['cases'].update(count=count))
            with self.assertRaisesRegex(ProjectError, message):
                self.matrix()

    def test_grouped_study_requires_declared_and_disjoint_sources(self):
        groups = dict(unit='fit-source', group_by=['family'])
        self.design['uncertainty'] = groups
        for panel in ('dev', 'test'):
            with self.assertRaisesRegex(ProjectError, 'summary.group_by'):
                self.matrix()
            self.edit('benchmarks/' + panel, lambda doc: doc.update(summary=dict(group_by=['family'])))
        grouped = SCORE.replace("metric='error', value=", "metric='error', group=dict(family=str(i // 4)), value=")
        # For seed 2 the four-case source changes by +2 and the two-case source by -8.
        self.write_code('score.py', grouped.replace(" + i)", " + i - (10 if i >= 4 and p['seed'] == 2 "
                                                           "and p['variant'] == 'wide' else 0))"))
        self.commit('Different case IDs from the same two simulation families.')
        self.build_matrix()
        summary = self.matrix(report=True)
        self.assertEqual(summary['uncertainty'], groups)
        self.assertEqual(summary['comparisons']['wide']['axes'], dict(fits=2, panel_unit='source', panel_units=2))
        comparison = summary['comparisons']['wide']
        self.assertEqual(comparison['estimate']['difference'], 1)
        self.assertEqual(comparison['seed_sensitivity']['omissions'][1],
                         dict(seed=5, difference=5, remaining_mean=-3, effect='reversal'))
        with self.opened() as project:
            project.save()
        self.commit('Save the grouped results.')
        self.build_matrix(finalist='wide')
        with self.assertRaisesRegex(ProjectError, 'source IDs overlap'):
            self.matrix(report=True, finalist='wide')

    def test_condition_change_reuses_verified_matrix_and_keeps_primary(self):
        for panel in ('dev', 'test'):
            def conditions(doc):
                doc.update(summary=dict(group_by=['domain']))
                doc['metrics'].append(dict(id='response', title='Response', better='higher'))

            self.edit('benchmarks/' + panel, conditions)
        self.write_code('score.py', SCORE.replace('doc = dict(', """
rows = [dict(row, group=dict(domain=domain), value=row['value'] * factor)
        for row in rows for domain, factor in [('plain', 1), ('sharp', 5)]]
rows += [dict(row, metric='response', value=1000 - row['value']) for row in rows]
doc = dict("""))
        self.commit('Pair a plain and a sharp condition for each validation case.')
        self.build_matrix()
        primary = self.matrix(report=True)['comparisons']['wide']
        opts = dict(matrix_design=self.design, arm='wide', unit='fit', change=('domain', 'plain', 'sharp'))
        result = v1.uncertainty(self.folder, 'error', **opts)
        self.assertEqual(result['estimate']['difference'], 14)
        self.assertEqual(primary['estimate']['difference'], 10.5)
        self.assertEqual(result['matrix']['primary_interval'], primary['interval'])
        self.assertIn('Exploratory change', ' '.join(result['warnings']))
        args = ('uncertainty', self.folder, 'error', '--unit', 'fit', '--matrix', self.file, '--arm', 'wide',
                '--change', 'domain', 'plain', 'sharp', '--require-interval')
        shown = run(*args)
        self.assertEqual(shown.returncode, 0, shown.stderr)
        self.assertIn('sharp minus plain', shown.stdout)
        self.assertIn('candidate minus baseline', shown.stdout)
        self.assertEqual(result['condition_estimates']['before']['difference'], 3.5)
        self.assertEqual(result['condition_estimates']['after']['difference'], 17.5)
        self.assertIn('Candidate change minus baseline change: +14', shown.stdout)
        self.assertEqual(json.loads(run(*args, '--json').stdout), result)
        detailed = json.loads(run(*args, '--omit-one-fit', '--json').stdout)
        self.assertEqual(set(detailed.pop('fit_sensitivity')), {'before', 'after', 'change'})
        self.assertEqual(detailed, result)
        self.assertIn('Omitted seed', run(*args, '--omit-one-fit').stdout)
        other = v1.uncertainty(self.folder, 'error', secondary_metric='response', **opts)
        self.assertEqual(other['estimate']['difference'], -14)
        self.assertEqual(other['matrix']['primary_estimate'], primary['estimate'])
        combined = run(*args, '--secondary-metric', 'response', '--json')
        self.assertEqual(combined.returncode, 0, combined.stderr)
        self.assertEqual(json.loads(combined.stdout), other)
        self.assertEqual(self.matrix(report=True)['comparisons']['wide'], primary)

    def test_missing_work_and_invalid_selection(self):
        for choice in ('base', 'missing', '', []):
            with self.subTest(choice=choice), self.assertRaisesRegex(ProjectError, 'non-control'):
                self.matrix(finalist=choice)
        self.write_code('train.py', TRAIN.replace('meter.publish()', ''))
        self.commit('Missing work report.')
        self.build_matrix()
        with self.assertRaisesRegex(ProjectError, 'WorkMeter'):
            self.matrix(report=True)

    def test_math_threads_differ_between_complete_arms(self):
        target = self.save()
        common = dict(PYTHONPATH=str(REPOSITORY))
        control = self.build('recipes/study-base-s2', 'recipes/study-base-s5',
                             extra_env=dict(common, OMP_NUM_THREADS='1'))
        self.assertTrue(control['ok'], self.ran(control))
        remaining = self.build(target, extra_env=dict(common, OMP_NUM_THREADS='2'))
        self.assertTrue(remaining['ok'], self.ran(remaining))
        self.assertFalse(any('study-base' in ref for ref, _, _ in self.ran(remaining)))
        with self.opened() as project:
            project.save()
        self.commit('Keep results for thread audit.')
        for options in (dict(report=True), dict(finalist='wide')):
            with self.subTest(options=options), self.assertRaisesRegex(ProjectError, 'thread'):
                self.matrix(**options)

    def test_unequal_work_within_arm(self):
        self.write_code('train.py', TRAIN.replace('step.compute(4)', "step.compute(p['seed'])"))
        self.commit('Work units vary with seed.')
        self.build_matrix()
        with self.assertRaisesRegex(ProjectError, 'Work per seed'):
            self.matrix(report=True)

    def test_cli_lossy_settings_invalid_and_optional_final(self):
        raw = json.dumps(self.design).replace('"width": 3', '"width": 0.123456789123456789')
        cli = run('matrix', self.folder, '-', stdin=raw)
        self.assertNotEqual(cli.returncode, 0)
        self.assertNotIn('Traceback', cli.stderr)
        del self.design['final']
        self.assertEqual(self.matrix()['stage'], 'validation')
        with self.assertRaisesRegex(ProjectError, 'final benchmark'):
            self.matrix(finalist='wide')

    def test_late_collision_rolls_back_and_pending_draft_is_preserved(self):
        original = (self.folder / 'benchmarks/dev.json').read_bytes()
        collision = self.folder / 'benchmarks/study-validation.json'
        collision.write_bytes(original)
        for _ in range(2):
            with self.assertRaisesRegex(ProjectError, 'benchmarks/study-validation already exists'):
                self.matrix()
        self.assertEqual(collision.read_bytes(), original)
        collision.unlink()
        with self.opened() as project:
            template = project.definition_record('benchmarks/dev')['document']
            template['title'] = 'Unrelated draft'
            project.set_definition('benchmarks/other', json.dumps(template))
        with self.assertRaisesRegex(ProjectError, 'pending changes'):
            self.matrix()
        with self.opened() as project:
            self.assertTrue(project.definition_record('benchmarks/other')['unsaved'])

    def test_work_mismatch(self):
        self.write_code('train.py', TRAIN.replace('* 100', '* 99'))
        self.commit('Charge less work.')
        self.build_matrix()
        with self.assertRaisesRegex(ProjectError, 'TrainingCost'):
            self.matrix(report=True)

    def test_group_losses_are_report_only_and_leave_the_case_mean_intact(self):
        self.edit('benchmarks/dev', lambda doc: doc.update(summary=dict(group_by=['branch'])))
        self.write_code('score.py', SCORE + """
offset = -6 if p['variant'] == 'wide' and p['seed'] == 2 else 0
rows = [dict(row, group=dict(branch=branch), value=row['value'] + change)
        for row in rows for branch, change in [('turn', 0), ('continue', offset)]]
Path(out, 'values.json').write_text(json.dumps(dict(doc, values=rows)))
""")
        self.commit('One future improves and the other worsens.')
        self.build_matrix()
        report = self.matrix(report=True)
        self.assertEqual(report['comparisons']['wide']['estimate']['difference'], 2)
        groups = report['regressions']['wide']['group_losses']
        self.assertEqual((groups['mixed'], groups['hidden'], groups['repeated']), (6, 6, 12))
        self.assertEqual([r['case'] for r in groups['examples']], [f'validation-{i}' for i in range(5)])
        self.assertEqual(self.inspect_panel()['regressions'], report['regressions'])
        with self.opened() as project:
            project.save()
        self.commit('Save the validation scores before choosing a finalist.')
        self.assertNotIn('group_losses', self.matrix(finalist='wide')['validation']['regressions']['wide'])
        cli = run('matrix', self.folder, self.file, '--report')
        self.assertEqual(cli.returncode, 0, cli.stderr)
        self.assertIn("seed 2  'branch=turn'  +2  mean over 2 readings -1", cli.stdout)

    def test_descriptive_contrast_has_no_seed_check(self):
        self.design['uncertainty'] = dict(unit='fit', interval_method='paired-t')
        self.write_code('score.py', SCORE.replace(" * p['seed']", ""))
        self.commit('Every fit pair has the same difference.')
        self.build_matrix()
        comparison = self.matrix(report=True)['comparisons']['wide']
        self.assertEqual(comparison['status'], 'descriptive')
        self.assertNotIn('seed_sensitivity', comparison)

    def test_missing_case_prevents_selection(self):
        self.write_code('score.py', SCORE.replace('range(6)', 'range(5)'))
        self.commit('Absent observations.')
        self.build_matrix()
        result = self.matrix(report=True)
        self.assertFalse(result['complete'])
        self.assertIsNone(result['regressions']['wide'])
        panel = self.inspect_panel()
        self.assertFalse(panel['complete'])
        self.assertEqual(panel['comparisons'], result['comparisons'])
        self.assertIsNone(panel['comparisons']['wide']['interval'])
        self.assertNotIn('seed_sensitivity', panel['comparisons']['wide'])
        self.assertIsNone(panel['regressions']['wide'])
        self.assertEqual(run('matrix', self.folder, self.file, '--report').returncode, 3)
        with self.assertRaisesRegex(ProjectError, 'incomplete'):
            self.matrix(finalist='wide')
