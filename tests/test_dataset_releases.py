import random
import unittest
from dataset_releases import allocate, connected_components
from tuldok_project import freeze_groups
from workbench import WorkbenchError


def row(identifier, groups=None, split='unassigned', kind='text', content=None, pixels=None):
    return dict(id=identifier,groups=groups or [identifier],parents=[],source_split=split,kind=kind,
                content_hash=content or identifier,pixel_hash=pixels,source_available=True,book_id='',session_id=identifier)


class AllocationTests(unittest.TestCase):
    def test_component_closure_against_pairwise_oracle(self):
        rng = random.Random(1943)
        for _ in range(80):
            rows = [row(str(i), groups=[str(rng.randrange(40)) for _ in range(rng.randrange(1, 4))],
                        content=str(rng.randrange(50))) for i in range(20)]
            for record in rows:
                if rng.random() < .25:
                    record['parents'] = [str(rng.randrange(20))]
            expected = {}
            for a in rows:
                expected[a['id']] = {b['id'] for b in rows if (
                    a['content_hash'] == b['content_hash'] or set(a['groups']).intersection(b['groups'])
                    or a['id'] in b['parents'] or b['id'] in a['parents'])}
            for key in expected:
                for family in expected.values():
                    if key in family:
                        family.update(expected[key])
            roots = connected_components(rows)
            for key, family in expected.items():
                self.assertEqual(family, {k for k in roots if roots[k] == roots[key]})

    def test_project_and_catalog_agree_for_the_same_weighted_sources(self):
        rows = [row(str(i), groups=[str(i // 2)]) for i in range(12)]
        rows[3]['groups'].append('0')
        rows[5]['content_hash'] = rows[6]['content_hash']
        universe = {r['id']: dict(id=r['id'], hash=r['content_hash'], meta={'group': r['groups']}) for r in rows}
        selected = [r for r in rows if r['id'] != '3']
        for seed in range(12):
            shares = dict(test=25, validation=25, train=50)
            catalog, report = allocate(selected, rows, shares, seed)
            result = freeze_groups.assign(universe, [universe[r['id']] for r in selected],
                                          dict(seed=seed, shares=shares, group_by=['meta.group']))
            self.assertEqual(catalog, result.splits)
            self.assertEqual(report['independent_components'], result.report['selected_groups'])

    def test_existing_splits_preserved_and_zero_weight_rejected(self):
        rows=[row('a',split='test'),row('b'),row('c')]
        result, report=allocate(rows,rows,dict(train=80,validation=10,test=10),42)
        self.assertEqual(result['a'],'test'); self.assertEqual(set(result.values()),{'train','validation','test'})
        with self.assertRaises(WorkbenchError):allocate(rows,rows,dict(train=100,validation=0,test=0),42)

    def test_conflicting_selected_component_rejected_unrelated_not_blocking(self):
        a=row('a',['same'],split='train');b=row('b',['same'],split='test');c=row('c')
        with self.assertRaises(WorkbenchError):allocate([a],[a,b,c],dict(train=50,validation=0,test=50),42)
        assigned,_=allocate([c],[a,b,c],dict(train=100,validation=0,test=0),42)
        self.assertEqual(assigned,{'c':'train'})

    def test_decoded_duplicates_and_legacy_groups_connected(self):
        a=row('a',kind='image',pixels='same');b=row('b',kind='image',pixels='same')
        with self.assertRaises(WorkbenchError):allocate([a,b],[a,b],dict(train=50,validation=0,test=50),42)
        b['pixel_hash']='different'; a['book_id']=b['book_id']='book-one'
        with self.assertRaises(WorkbenchError):allocate([a,b],[a,b],dict(train=50,validation=0,test=50),42)

    def test_invalid_ratios_and_seed(self):
        rows=[row('a')]
        for ratios in ({'train':True,'validation':0,'test':99}, {'train':100}, {'train':99,'validation':0,'test':0}):
            with self.assertRaises(WorkbenchError):allocate(rows,rows,ratios,42)
        for seed in (-1,True,2**32):
            with self.assertRaises(WorkbenchError):allocate(rows,rows,dict(train=100,validation=0,test=0),seed)
