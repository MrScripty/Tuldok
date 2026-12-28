"""Temporal freeze policies against independent overlap and boundary oracles."""
from collections import Counter
import json
from pathlib import Path
import random
import struct
import tempfile
import unittest

from test_tuldok_project_steps import _records, _row
from tuldok_project import annotations, freeze_groups, steps, temporal

INTERVAL = dict(start='meta.begin', end='meta.stop', unit='frame', gap=2)
CLOCK = dict(INTERVAL, validation_from=10, test_from=20)
SOURCE = dict(INTERVAL, source='meta.episode')


def clip(name, start, end, episode='movie', **extra):
    return dict(id=name, kind='text', text=name, meta=dict(episode=episode, begin=start, stop=end)) | extra


def write_source(folder, rows):
    product = folder / 'raw'
    product.mkdir()
    (product / 'records.jsonl').write_text(''.join(json.dumps(row) + '\n' for row in rows))
    accepted = folder / 'quality.jsonl'
    accepted.write_bytes(annotations.write([_row(r['id'], 'accepted', 'good') for r in rows]))


def freeze(folder, spec, **settings):
    output = folder / 'output'
    output.mkdir()
    messages = []
    counts = steps.freeze_records(dict(seed=17, temporal=spec, **settings), output, records=folder / 'raw',
                                  tasks=[dict(reference='annotations/quality', task='class', vocabulary=['good'],
                                              lines=str(folder / 'quality.jsonl'))], out=messages.append)
    return counts, messages


class Windows(unittest.TestCase):
    def run_freeze(self, rows, spec=CLOCK, **settings):
        root = tempfile.TemporaryDirectory()
        self.addCleanup(root.cleanup)
        folder = Path(root.name)
        write_source(folder, rows)
        counts, messages = freeze(folder, spec, **settings)
        output = folder / 'output'
        report = json.loads((output / 'split-report.json').read_bytes())
        records = _records(output)
        self.assertEqual(len(records), counts['included'])
        self.assertEqual(counts['temporal_excluded'], report['excluded_windows'])
        self.assertEqual(report['eligible_before_exclusions'], len(records) + counts['temporal_excluded'])
        self.assertEqual(Counter(r['split'] for r in records), Counter(report['records_by_split']))
        return output, report, {r['id']: r['split'] for r in records}, messages

    def test_close_clips_link_across_unselected_windows_and_other_fields(self):
        rows = [clip('a', 0, 10, 'café'), clip('b', 5, 15, 'cafe\u0301'), clip('d', 16, 19, 'café'),
                clip('e', 21, 24, 'café'), clip('f', 0, 10, 'other')]
        for r in rows:
            r['meta']['session'] = 'shared' if r['id'] in ('d', 'f') else r['id']
        kwargs = dict(shares={'train': 1, 'test': 1}, records=['a', 'd', 'e', 'f'], group_by=['meta.session'])
        output, report, splits, messages = self.run_freeze(rows, SOURCE, **kwargs)
        self.assertEqual(splits['a'], splits['d'])
        self.assertEqual(splits['a'], splits['f'])
        self.assertNotEqual(splits['a'], splits['e'])
        self.assertEqual(report['policy'], temporal.WINDOW_POLICY)
        self.assertEqual(report['linked_unselected_records'], 1)
        self.assertEqual(report['selected_sources'], 2)
        self.assertEqual(report['sources_in_multiple_splits'], 1)
        self.assertTrue(any('multiple splits: 1' in line for line in messages))
        self.assertFalse((output / 'split-exclusions.jsonl').exists())
        reverse = self.run_freeze(rows[::-1], SOURCE, **kwargs)[0]
        for path in output.iterdir():
            self.assertEqual(path.read_bytes(), (reverse / path.name).read_bytes())
        rows[1]['split'] = 'test'
        rows[-1]['split'] = 'train'
        with self.assertRaisesRegex(steps.StepError, 'conflicting'):
            self.run_freeze(rows, SOURCE, **kwargs)

    def test_overlap_cannot_fill_two_splits_and_touching_windows_need_zero_gap(self):
        rows = [clip('a', 0, 10), clip('b', 5, 15)]
        for start, gap in [(5, 0), (10, 1), (11, 2)]:
            rows[1]['meta']['begin'] = start
            with self.assertRaisesRegex(steps.StepError, 'independent'):
                self.run_freeze(rows, dict(SOURCE, gap=gap), shares={'train': 1, 'test': 1})
        rows[1]['meta']['begin'] = 10
        result = self.run_freeze(rows, dict(SOURCE, gap=0), shares={'train': 1, 'test': 1})
        self.assertEqual(set(result[2].values()), {'train', 'test'})

    def test_every_component_matches_pairwise_closure_including_nested_intervals(self):
        rng = random.Random(1707)
        for repeat in range(100):
            spec = dict(SOURCE, gap=repeat % 4)
            rows = [clip('long', 0, 100), clip('inner', 1, 3), clip('tail', 90, 105)]
            for i in range(40):
                begin = rng.randrange(-15, 65)
                rows.append(clip(str(i), begin, begin + rng.randrange(1, 14), str(rng.randrange(3))))
            rng.shuffle(rows)
            universe = {r['id']: dict(r, hash=r['id']) for r in rows}
            result = freeze_groups.assign(universe, rows, dict(seed=17, shares={'all': 1}, temporal=spec))
            expected = {}
            for a in rows:
                x = a['meta']
                for b in rows:
                    y = b['meta']
                    if (x['episode'] == y['episode'] and max(x['begin'], y['begin']) <
                            min(x['stop'], y['stop']) + spec['gap']):
                        expected.setdefault(a['id'], set()).add(b['id'])
            for key in expected:
                for family in expected.values():
                    if key in family:
                        family.update(expected[key])
            for key, family in expected.items():
                self.assertEqual(family, {k for k, group in result.groups.items() if group == result.groups[key]})

    def test_forward_holdout_purges_target_overlap_and_gaps_and_preserves_ids(self):
        rows = [clip('train', -5, 8), clip('across', 5, 12), clip('early', 8, 10),
                clip('val', 10, 18), clip('late', 18, 20), clip('leak', 17, 21),
                clip('test', 20, 30), clip('ignored', 7, 11)]
        settings = dict(records=[r['id'] for r in rows[:-1]])
        output, report, splits, messages = self.run_freeze(rows, **settings)
        self.assertEqual(splits, {'train': 'train', 'val': 'validation', 'test': 'test'})
        self.assertEqual(report['policy'], temporal.TIME_POLICY)
        self.assertEqual(report['bounds_by_split']['train'], {'first_start': -5, 'last_end': 8})
        self.assertEqual(report['excluded_windows'], 4)
        self.assertIsNone(report['shares'])
        self.assertTrue(any('4 eligible windows' in line for line in messages))
        omitted = [json.loads(line) for line in (output / 'split-exclusions.jsonl').read_text().splitlines()]
        self.assertEqual([(r['id'], r['reason']) for r in omitted],
                         [('across', 'crosses-validation'), ('early', 'gap-before-validation'),
                          ('late', 'gap-before-test'), ('leak', 'crosses-test')])
        reverse = self.run_freeze(rows[::-1], **settings)[0]
        for path in output.iterdir():
            self.assertEqual(path.read_bytes(), (reverse / path.name).read_bytes())

    def test_no_split_is_silently_lost_or_reassigned(self):
        rows = [clip('a', 0, 3), clip('b', 10, 20), clip('c', 20, 22)]
        with self.assertRaisesRegex(steps.StepError, 'validation'):
            self.run_freeze(rows)
        two = dict(INTERVAL, test_from=20, gap=0)
        output, _, splits, _ = self.run_freeze(rows, two)
        self.assertEqual(splits, {'a': 'train', 'b': 'train', 'c': 'test'})
        self.assertEqual((output / 'split-exclusions.jsonl').read_bytes(), b'')
        with self.assertRaisesRegex(steps.StepError, 'cross temporal'):
            self.run_freeze(rows, two, group_by=['meta.episode'])
        with self.assertRaisesRegex(steps.StepError, 'cross temporal'):
            self.run_freeze([*rows, clip('copy', 21, 24, text='a')], two)
        with self.assertRaisesRegex(steps.StepError, 'existing split'):
            self.run_freeze([*rows, clip('bad', 4, 10, split='test')], two, records=['a', 'c'])

    def test_excluded_bridge_still_connects_selected_sources_across_time(self):
        rows = [clip('a', 1, 6, 'first'), clip('bridge', 6, 12, ['first', 'second']),
                clip('b', 10, 13, 'third'), clip('c', 21, 30, 'second')]
        for selection in ({}, dict(records=['a', 'b', 'c'])):
            with self.assertRaisesRegex(steps.StepError, 'cross temporal'):
                self.run_freeze(rows, CLOCK, group_by=['meta.episode'], **selection)

    def test_binary_windows_hold_out_every_target_frame_and_gap(self):
        # Six observed positions and a four-frame rollout from one trajectory.
        frames = [struct.pack('<ff', 0.75 * tick, 100 - 0.01 * tick**2) for tick in range(100)]
        rows = [dict(id=f'clip-{i}', kind='file', path=f'{i}.bin', meta=dict(begin=i, stop=i + 10))
                for i in range(91)]
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            write_source(folder, rows)
            for i, row in enumerate(rows):
                (folder / 'raw' / row['path']).write_bytes(b''.join(frames[i:i + 10]))
            counts, _ = freeze(folder, dict(CLOCK, validation_from=50, test_from=75, gap=3))
            self.assertEqual(counts['temporal_excluded'], 24)
            output = folder / 'output'
            seen = {name: set() for name in ('train', 'validation', 'test')}
            for row in _records(output):
                content = (output / row['path']).read_bytes()
                self.assertEqual(len(content), 80)
                for offset in range(0, len(content), 8):
                    seen[row['split']].add(content[offset:offset+8])
            self.assertEqual(seen, dict(train=set(frames[:47]), validation=set(frames[50:72]), test=set(frames[75:])))

    def test_all_integer_edges_match_the_allowed_tick_sets(self):
        rows = [clip(f'w{start}_{end}', start, end) for start in range(-9, 12) for end in range(start + 1, 13)]
        for gap in range(4):
            allowed = {'train': set(range(-9, -gap)), 'validation': set(range(0, 6 - gap)),
                       'test': set(range(6, 12))}
            spec = dict(CLOCK, validation_from=0, test_from=6, gap=gap)
            _, _, observed, _ = self.run_freeze(rows, spec)
            expected = {r['id']: name for r in rows for name, ticks in allowed.items()
                        if set(range(r['meta']['begin'], r['meta']['stop'])) <= ticks}
            self.assertEqual(observed, expected)

    def test_bad_unselected_metadata_cannot_bypass_the_check(self):
        rows = [clip('a', 0, 1), clip('b', 20, 21)]
        for bad in [dict(begin=None), dict(stop=True), dict(begin=1.0), dict(stop=temporal.MAX_TICK + 1),
                    dict(begin=9), dict(stop=2), dict(episode=[]), dict(episode=' x'), dict(episode=None)]:
            hidden = clip('hidden', 2, 6)
            hidden['meta'].update(bad)
            with self.subTest(bad=bad), self.assertRaisesRegex(steps.StepError, 'hidden'):
                self.run_freeze([*rows, hidden], SOURCE, shares={'train': 1, 'test': 1}, records=['a', 'b'])

    def test_twenty_thousand_windows_against_per_frame_ownership(self):
        rows = []
        for episode in range(20):
            for block in range(250):
                for offset in (0, 4, 9, 13):
                    start = 24 * block + offset
                    rows.append(clip(f'e{episode}-t{start}', start, start + 4, f'run{episode}'))
        random.Random(17).shuffle(rows)
        output, report, _, _ = self.run_freeze(rows, SOURCE, shares={'train': 8, 'validation': 1, 'test': 1})
        self.assertEqual(report['selected_groups'], 5000)
        self.assertEqual(report['records_by_split'], dict(train=16000, validation=2000, test=2000))
        ownership = {}
        for row in _records(output):
            interval = row['meta']
            for tick in range(interval['begin'], interval['stop'] + 2):
                owner = ownership.setdefault((interval['episode'], tick), row['split'])
                self.assertEqual(owner, row['split'])
        self.assertEqual(len(ownership), 5000 * 19)
        chronological = dict(CLOCK, validation_from=3600, test_from=4800)
        output, report, _, _ = self.run_freeze(rows, chronological)
        self.assertEqual(report['records_by_split'], dict(train=12000, validation=4000, test=4000))
        for row in _records(output):
            minimum, maximum = {'train': (0, 3598), 'validation': (3600, 4798), 'test': (4800, 6000)}[row['split']]
            self.assertTrue(minimum <= row['meta']['begin'] < row['meta']['stop'] <= maximum)
