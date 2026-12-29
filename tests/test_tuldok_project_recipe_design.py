"""A declared design identifies comparison controls. Run inputs remain the researcher's."""
import copy
import itertools
import unittest

from tuldok_project import v1


def recipe(seed, **levels):
    return dict(format='tuldok_definition_v1', kind='recipe', title='Fit', description='Keep this note.',
                run=dict(command=['python', 'train.py', '{settings}', '{output}'], environment='environments/python',
                         settings=dict(seed=seed, **levels), inputs={'base': {'from': 'recipes/init', 'output': 'model'}},
                         outputs={'model': {'path': 'weights.pt', 'role': 'weights'}}))


class RecipeDesign(unittest.TestCase):
    def test_ordered_controls_within_seed_keep_all_other_declared_levels(self):
        data = {f'recipes/r{s}-{t}-{a}': recipe(s, stream=t, arch=a, extra='private')
                for s, t, a in itertools.product([17, 29], [17, 29], ['base', 'gate'])}
        before = copy.deepcopy(data)
        calls = []

        def controls(seed):
            calls.append(seed)
            return dict(stream=seed, arch='base')

        kinds = dict(arch='architecture', stream='training-policy')
        linked = v1.recipe_design(data, controls, change=kinds)
        self.assertCountEqual(calls, [17, 29])
        self.assertEqual(data, before)
        self.assertEqual(linked, v1.recipe_design(dict(reversed(data.items())), controls, change=kinds))
        self.assertEqual(linked, v1.recipe_design(linked, controls, change=kinds))
        for ref, doc in linked.items():
            self.assertEqual(doc['run'], data[ref]['run'])
            self.assertEqual(doc['description'], 'Keep this note.')
        for seed in (17, 29):
            self.assertNotIn('derived_from', linked[f'recipes/r{seed}-{seed}-base'])
        child = linked['recipes/r29-17-gate']
        self.assertEqual(linked['recipes/r29-17-base']['change'], 'training-policy')
        self.assertEqual(child['change'], 'architecture')
        self.assertEqual(child['derived_from'], 'recipes/r29-17-base')
        self.assertEqual([c['recipe'] for c in child['compared_with']], ['recipes/r29-29-gate', 'recipes/r29-17-base'])
        for row in child['compared_with']:
            for label in ['private', 'base', 'gate']:
                self.assertNotIn(label, row['explanation'])
        child['run']['settings']['extra'] = 2
        self.assertEqual(data, before)

    def test_partial_grid_uses_only_declared_factors_and_typed_levels(self):
        data = {'recipes/base': recipe(4, layer=1, norm=False), 'recipes/new': recipe(4, layer=True, norm=False),
                'recipes/float': recipe(4, layer=1.0, norm=False), 'recipes/norm': recipe(4, layer=1, norm=True)}
        result = v1.recipe_design(data, dict(norm=False, layer=1), show_values=True)
        for key in ('new', 'float', 'norm'):
            self.assertEqual(result['recipes/'+key]['derived_from'], 'recipes/base')
        self.assertEqual(result['recipes/norm']['compared_with'][0]['explanation'], 'Vary norm from False to True at seed 4.')

    def test_missing_and_conflicting_links_fail_before_returning_any_edits(self):
        data = {'recipes/base': recipe(9, width=4), 'recipes/test': recipe(9, width=8)}
        for ref in data:
            for key, value in [('derived_from', 'recipes/other'), ('compared_with', []), ('change', 'component')]:
                conflicting = copy.deepcopy(data)
                conflicting[ref][key] = value
                with self.subTest(ref=ref, field=key), self.assertRaisesRegex(v1.Error, 'existing'):
                    v1.recipe_design(conflicting, dict(width=4))
        for more, message in [(recipe(9, width=4), 'same'), (recipe(2, width=8), 'Missing width control'),
                              (recipe(1), 'width'), (recipe(True, width=4), 'seed')]:
            with self.subTest(error=message), self.assertRaisesRegex(v1.Error, message):
                v1.recipe_design(dict(data, **{'recipes/new': more}), dict(width=4))
        self.assertNotIn('derived_from', data['recipes/test'])

    def test_discovery_and_output_validation(self):
        feature = v1.capabilities()['recipe_design']
        self.assertFalse(feature['requires_database'])
        self.assertIs(getattr(v1, feature['python']), v1.recipe_design)
        data = {'recipes/base': recipe(1, note='a'), 'recipes/child': recipe(1, note='b'*2001)}
        self.assertIn('derived_from', v1.recipe_design(data, dict(note='a'))['recipes/child'])
        with self.assertRaisesRegex(v1.Error, 'compared_with'):
            v1.recipe_design(data, dict(note='a'), show_values=True)

    def test_invalid_declarations(self):
        data = {'recipes/base': recipe(2, width=4), 'recipes/test': recipe(7, width=4)}
        for spec in [None, {}, [], {'seed': 1}, {'width': float('inf')}, {'width': {}},
                     lambda seed: {'width': 4} if seed == 2 else {'arch': 'arch'}]:
            with self.subTest(spec=spec), self.assertRaises(v1.Error):
                v1.recipe_design(data, spec)
        for invalid in [{}, {'steps/a': recipe(9, width=4)}, {'recipes/a': None}, {'recipes/a': {'kind': 'recipe'}}]:
            with self.assertRaises(v1.Error):
                v1.recipe_design(invalid, dict(width=4))
        for options in [dict(change='sweep-trial'), dict(show_values=1), dict(change={}),
                        dict(change={'width': 'refinement', 'other': 'architecture'})]:
            with self.assertRaises(v1.Error):
                v1.recipe_design(data, dict(width=4), **options)
