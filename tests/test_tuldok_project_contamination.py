"""Cross-run training and benchmark checks with independent content and phrase oracles."""
import json
import os
from pathlib import Path
import random
import tempfile
import unittest
from unittest.mock import patch

from tuldok_project import contamination, folder, integrity
from tuldok_project.errors import ProjectError


def text(identifier, passage, **extra):
    return dict(id=identifier, kind='text', text=passage, **extra)


class Contamination(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)

    def product(self, records, files=None):
        root = Path(tempfile.mkdtemp(dir=self.root))
        for name, data in (files or {}).items():
            place = root / name
            place.parent.mkdir(parents=True, exist_ok=True)
            place.write_bytes(data)
        with (root / 'records.jsonl').open('wb') as listing:
            for record in records:
                line = record if isinstance(record, bytes) else json.dumps(record).encode()
                listing.write(line + b'\n')
        return dict(id=root.name, directory=str(root), reference='datasets/examples',
                    content_sha256=integrity.tree_digest(root))

    def test_real_bytes_transcript_text_file_and_renamed_sources(self):
        left = self.product([dict(id='speech', kind='audio', path='original', text='Secret transcript'),
                             dict(id='essay', kind='text', path='file')],
                            {'original': b'\x00\x01', 'file': 'Straße\nＬＥＭＯＮ'.encode()})
        right = self.product([dict(id='renamed', kind='file', path='new'),
                              text('words', 'Secret transcript'), text('translation', '  STRASSE    lemon '),
                              text('essay', 'reused ID, unrelated body')], {'new': b'\x00\x01'})
        result = contamination.compare(left, right)
        self.assertEqual(result['matched'], 3)
        self.assertEqual(result['by_reason'], {'content': 2, 'normalized_text': 2})
        self.assertEqual(result['examples'], [
            dict(benchmark='renamed', training_by_reason=dict(content='speech')),
            dict(benchmark='translation', training_by_reason=dict(normalized_text='essay')),
            dict(benchmark='words', training_by_reason=dict(content='speech', normalized_text='speech'))])
        self.assertEqual(result['benchmark']['with_text'], 3)
        self.assertEqual(result['independence'], 'unknown')
        self.assertNotIn('Secret', json.dumps(result))
        self.assertNotIn(str(self.root), json.dumps(result))

    def test_source_namespaces_unselected_bridges_and_conflicting_local_ids(self):
        left = self.product([text('a', 'first', split='train', speaker='José', video='aa'),
                             text('unused', 'bridge', split='dev', speaker=['Jose\u0301', 'other'], video='bb')])
        right = self.product([text('a', 'new', split='test', speaker='aa', video='José'),
                              text('b', 'held', split='test', speaker='third', video='bb'),
                              text('c', 'example', split='test', speaker='Jose\u0301', video='zz'),
                              text('unused', 'first', split='dev', speaker='last', video='xx')])
        filters = dict(train_split='train', benchmark_split='test')
        result = contamination.compare(left, right, group_by=['meta.video', 'meta.speaker'], **filters)
        self.assertEqual(result['examples'], [
            dict(benchmark='b', training_by_reason={'connected': 'a'}),
            dict(benchmark='c', training_by_reason={'meta.speaker': 'a'})])
        self.assertEqual(result['training']['records'], 2)
        self.assertEqual(result['training']['selected'], 1)
        self.assertEqual(result['benchmark']['selected'], 3)
        self.assertEqual(contamination.compare(left, right, **filters)['status'], 'no_match')
        with self.assertRaisesRegex(ProjectError, 'unused'):
            missing = self.product([text('a', 'abc', split='train', speaker='a'), text('unused', 'abc')])
            contamination.compare(missing, right, group_by=['meta.speaker'], **filters)

    def test_both_partitions_of_one_run_and_empty_selection(self):
        data = self.product([text('a', 'duplicate', split='train'), text('b', 'duplicate', split='test'),
                             text('c', 'disjoint', split='validation')])
        report = contamination.compare(data, data, train_split='train', benchmark_split='test')
        self.assertEqual(report['matched'], 1)
        self.assertEqual(report['examples'][0]['training_by_reason']['content'], 'a')
        report = contamination.compare(data, data, train_split='train', benchmark_split='validation')
        self.assertEqual((report['matched'], report['status'], report['independence']), (0, 'no_match', 'unknown'))
        with self.assertRaisesRegex(ProjectError, 'No records selected'):
            contamination.compare(data, data, train_split='typo')
        with self.assertRaisesRegex(ProjectError, 'No records selected'):
            contamination.compare(data, self.product([]))

    def test_phrases_are_direct_and_never_join_separate_records(self):
        left = self.product([text('x', 'blue red brown sky'), text('y', 'grass blue red green')])
        right = self.product([text('a', 'sky grass'), text('b', 'brown\tSKY here'),
                              text('c', 'sky here'), text('d', 'blue red'), text('e', 'blue')])
        self.assertEqual(contamination.compare(left, right)['matched'], 0)
        result = contamination.compare(left, right, phrase_words=2)
        self.assertEqual(result['benchmark']['with_phrase'], 4)
        self.assertEqual(result['examples'], [dict(benchmark=name, training_by_reason={'phrase': 'x'})
                                              for name in ('b', 'd')])
        with self.assertRaisesRegex(ProjectError, 'No selected text'):
            contamination.compare(left, right, phrase_words=4)

    def test_phrase_details_union_across_training_sources_and_separate_passages(self):
        train = [text('z', 'one two three', split='train'),
                 text('a', 'Straße four three FOUR', split='train', path='body'),
                 text('0', 'one two three four', split='dev')]
        exam = self.product([text('b', 'two three'),
                             text('a', 'one two three four Straße four', path='part'),
                             text('c', 'four new'),
                             text('d', 'one')], {'part': b'new two three'})
        for order in (train, train[::-1]):
            source = self.product(order, {'body': b'x NEW two three'})
            args = dict(train_split='train', phrase_words=2, limit=1)
            original = contamination.compare(source, exam, **args)
            report = contamination.compare(source, exam, phrase_details=True, **args)
            self.assertTrue(report['truncated'])
            self.assertEqual(report.pop('phrase_coverage'), dict(words=14, covered_words=11, matched_windows=7))
            hit, = report['examples']
            self.assertEqual(hit['training_by_reason']['phrase'], 'a')
            self.assertEqual(hit.pop('phrase_detail'), dict(
                words=9, covered_words=9, matched_windows=6,
                benchmark=dict(passage='inline', start=1),
                training=dict(passage='file', start=2)))
            self.assertEqual(report, original)

    def test_phrase_positions_survive_chunk_boundaries_and_unicode(self):
        source = self.product([text('z', 'X ｙ STRASSE y strasse')])
        case = self.product([text('c', 'short', path='part')], {'part': ('a '*2047+'Y Straße').encode()})
        report = contamination.compare(source, case, phrase_words=2, phrase_details=True)
        hit, = report['examples']
        self.assertEqual(hit['phrase_detail'], dict(
            words=2050, covered_words=2, matched_windows=1,
            benchmark=dict(passage='file', start=2047), training=dict(passage='inline', start=1)))
        self.assertNotIn('strasse', json.dumps(report).lower())
        self.assertNotIn(str(self.root), json.dumps(report))

    def test_phrase_details_require_explicit_width_and_allow_no_match(self):
        a, b = self.product([text('y', 'secret content')]), self.product([text('b', 'held out text')])
        for invalid in [dict(phrase_details=True), dict(phrase_words=2, phrase_details=1)]:
            with self.assertRaises(ProjectError):
                contamination.compare(a, b, **invalid)
        report = contamination.compare(a, b, phrase_words=2, phrase_details=True)
        self.assertEqual(report['phrase_coverage'], dict(words=3, covered_words=0, matched_windows=0))
        self.assertEqual(report['status'], 'no_match')

    def test_phrase_witnesses_match_pairwise_search(self):
        rng = random.Random(791)
        rows = [text(f'x{i}', ' '.join(rng.choices('abcdef', k=10))) for i in range(100)]
        left, right = self.product(rows[:40]), self.product(rows[40:])
        for width in range(2, 11):
            with self.subTest(width=width):
                def phrases(row):
                    words = row['text'].split()
                    return {tuple(words[i:i + width]) for i in range(11 - width)}
                expected = {}
                for case in rows[40:]:
                    shared = [row['id'] for row in rows[:40] if phrases(row) & phrases(case)]
                    if shared:
                        expected[case['id']] = min(shared)
                result = contamination.compare(left, right, phrase_words=width, limit=100)
                self.assertEqual({case['benchmark']: case['training_by_reason']['phrase']
                                  for case in result['examples']}, expected)

    def test_counts_and_witnesses_are_stable_with_repeated_matches_and_reordered_data(self):
        groups = [text(f'x{number:03}', 'same words') for number in range(300)]
        for rows in (groups, groups[::-1]):
            data = self.product(rows)
            report = contamination.compare(data, data, limit=2, phrase_words=2)
            self.assertEqual(report['matched'], 300)
            self.assertEqual(report['by_reason'], {'content': 300, 'normalized_text': 300, 'phrase': 300})
            self.assertTrue(report['truncated'])
            self.assertEqual(report['examples'], [
                dict(benchmark=name, training_by_reason=dict(content='x000', normalized_text='x000', phrase='x000'))
                for name in ('x000', 'x001')])

    def test_damaged_unverified_and_malformed_inputs_never_return_no_match(self):
        data = self.product([text('ok', 'two words')])
        for rows in ([text('same', 'hi'), text('same', 'hello')], [b'{"id":"a","id":"b"}'],
                     [b'\xff'], [b'x' * 65536], [text('fake', 'text', sha256='a' * 64)],
                     [dict(id='z', path='absent', kind='file')], [dict(id='z', path='../x', kind='file')],
                     [dict(id='z', path='a.zip!item', kind='file')], [dict(id='z', path='bad', kind='text')]):
            with self.subTest(row=str(rows[0])[:40]), self.assertRaises(ProjectError):
                contamination.compare(data, self.product(rows, {'bad': b'\xff'}))
        with self.assertRaises(ProjectError):
            contamination.compare(data, dict(data, content_sha256=None))
        for option in (dict(limit=False), dict(phrase_words=1), dict(phrase_words=65), dict(group_by='meta.group'),
                       dict(group_by=['meta.x', 'meta.x']), dict(train_split='../../'), dict(benchmark_split=1)):
            with self.subTest(option=option), self.assertRaises(ProjectError):
                contamination.compare(data, data, **option)

    def test_budget_refusal_and_duplicate_file_reads(self):
        data = self.product([text('a', 'one two three')])
        for name in ('MAX_LINKS', 'MAX_RECORDS', 'MAX_PHRASES', 'LIST_BYTES'):
            with patch.object(contamination, name, 0), self.assertRaises(ProjectError):
                contamination.compare(data, data, phrase_words=2)
        for path in ('b', 'a'):
            files = self.product([dict(id='x', kind='text', path='a'), dict(id='y', kind='text', path=path)],
                                 {'a': b'1234', 'b': b'5678'})
            with patch.object(contamination, 'TOTAL_TEXT_BYTES', 7), self.assertRaises(ProjectError):
                contamination.compare(data, files)
            with patch.object(contamination, 'TOTAL_TEXT_BYTES', 8):
                self.assertEqual(contamination.compare(data, files)['status'], 'no_match')

    def test_corpus_limits_count_references_and_unselected_bytes_but_only_selected_phrases(self):
        body = b'blue water sky ' + b' ' * ((1 << 19) - 15)
        records = [dict(id=split, path='a/b', kind='text', split=split, text='small blue sky')
                   for split in ('train', 'dev')]
        training = self.product(records, {'a/b': body})
        exam = self.product([text('q', 'blue water sky')])
        report = contamination.compare(training, exam, train_split='train', corpus_mib=1, phrase_words=2)
        side = report['training']
        self.assertEqual((side['manifest_bytes'], side['file_text_bytes'], side['phrase_windows']),
                         ((Path(training['directory']) / 'records.jsonl').stat().st_size, 1 << 20, 4))
        self.assertEqual(report['benchmark']['phrase_windows'], 2)
        self.assertEqual(report['examples'][0]['training_by_reason'], dict(phrase='train', normalized_text='train'))
        self.assertEqual(report['corpus_mib'], 1)
        oversized = self.product(records, {'a/b': body + b'!'})
        with self.assertRaisesRegex(ProjectError, 'training.*text'):
            contamination.compare(oversized, exam, train_split='train', corpus_mib=1)
        for invalid in (True, 0, -1, 1.25, 4097, '1'):
            with self.subTest(invalid=invalid), self.assertRaises(ProjectError):
                contamination.compare(training, exam, corpus_mib=invalid)

    def test_manifest_at_limit_includes_blank_lines_and_no_final_newline(self):
        product = self.product([])
        path = Path(product['directory']) / 'records.jsonl'
        last = json.dumps(text('last', 'end of file')).encode()
        path.write_bytes((b' ' * 1023 + b'\n') * 1023 + last.ljust(1024))
        product['content_sha256'] = integrity.tree_digest(path.parent)
        report = contamination.compare(product, product, corpus_mib=1)
        self.assertEqual(report['training']['manifest_bytes'], 1 << 20)
        self.assertEqual(report['matched'], 1)
        path.write_bytes(path.read_bytes() + b' ')
        product['content_sha256'] = integrity.tree_digest(path.parent)
        with self.assertRaisesRegex(ProjectError, 'benchmark.*records.jsonl'):
            contamination.compare(product, product, corpus_mib=1)

    def test_long_passage_windows_are_not_lost_or_repeated_at_buffer_boundaries(self):
        words = [str(i) for i in range(6000)]
        training = self.product([text('row', ' '.join(words))])
        for width in (2, 3, 64):
            cases = [text(str(i), ' '.join(words[i:i + width])) for i in (0, 2047, 2048, 4095, 6000 - width)]
            result = contamination.compare(training, self.product(cases), phrase_words=width)
            self.assertEqual(result['training']['phrase_windows'], 6001 - width)
            self.assertEqual(result['by_reason'], dict(phrase=5))

    def test_oversized_unselected_file_and_damaged_unselected_utf8_still_refuse(self):
        records = [text('selected', 'clean', split='train'), dict(id='held', path='body', kind='text', split='dev')]
        exam = self.product([text('q', 'disjoint')])
        for raw in (b'x' * ((1 << 20) + 1), b'\xff'):
            with self.assertRaises(ProjectError):
                contamination.compare(self.product(records, {'body': raw}), exam, train_split='train', corpus_mib=128)

    def test_replacement_between_verified_walks_and_nonregular_files(self):
        data = self.product([dict(id='x', kind='text', path='a')], {'a': b'1234'})
        path = Path(data['directory']) / 'a'
        verify = integrity.verified_files

        def changed(*args, **kwargs):
            result = verify(*args, **kwargs)
            path.write_bytes(b'5678')
            return result

        with patch.object(integrity, 'verified_files', side_effect=changed), self.assertRaises(ProjectError):
            contamination.compare(data, data)
        path.unlink()
        path.symlink_to('records.jsonl')
        with self.assertRaises(ProjectError):
            contamination.compare(data, data)
        path.unlink()
        os.mkfifo(path)
        with self.assertRaises(ProjectError):
            contamination.compare(data, data)

    def test_same_size_manifest_substitution_on_second_pass_cannot_publish_a_match(self):
        training = self.product([text('a', 'original')])
        exam = self.product([text('b', 'modified')])
        index = contamination._payloads

        def change(root, *args):
            files = index(root, *args)
            if root == str(training['directory']):
                path = Path(root) / 'records.jsonl'
                path.write_bytes(path.read_bytes().replace(b'original', b'modified'))
            return files

        with patch.object(contamination, '_payloads', change), self.assertRaisesRegex(ProjectError, 'changed'):
            contamination.compare(training, exam)

    def test_text_read_rechecks_digest_and_refuses_links_after_the_tree_walk(self):
        exam = self.product([text('q', 'other')])
        read = folder.read_relative
        for mode in ('bytes', 'link', 'parent', 'fifo'):
            data = self.product([dict(id='x', kind='text', path='sub/a')], {'sub/a': b'first'})
            path = Path(data['directory']) / 'sub/a'

            def change(root, relative, limit):
                if mode == 'bytes':
                    path.write_bytes(b'other')
                elif mode == 'parent':
                    target = path.parent.rename(path.parent.with_name('saved'))
                    path.parent.symlink_to(target)
                else:
                    target = path.rename(path.with_name('saved'))
                    if mode == 'link':
                        path.symlink_to(target)
                    else:
                        os.mkfifo(path)
                return read(root, relative, limit)

            with self.subTest(mode=mode), patch.object(folder, 'read_relative', change), self.assertRaises(ProjectError):
                contamination.compare(data, exam)

    def test_distinct_payload_path_budget_and_long_source_labels(self):
        label = 'long' * 12000
        left = self.product([dict(id=k, kind='file', path='abc', meta=dict(source=label)) for k in 'ab'],
                            {'abc': b'train'})
        right = self.product([text('q', 'test', source=label)])
        with patch.object(contamination, 'MAX_PATH_BYTES', 3):
            result = contamination.compare(left, right, group_by=['meta.source'])
        self.assertEqual(result['examples'], [dict(benchmark='q', training_by_reason={'meta.source': 'a'})])
        self.assertNotIn(label, json.dumps(result))
        with patch.object(contamination, 'MAX_PATH_BYTES', 2), self.assertRaisesRegex(ProjectError, 'paths'):
            contamination.compare(left, right)

    def test_fifty_thousand_training_records_with_planted_excerpts(self):
        training = self.product(text(f'row{i}', f'prefix key{i} sample{i} value{i} suffix') for i in range(50_000))
        benchmark = self.product(text(f'q{i:05}', f'key{i} sample{i} value{i}' if i % 10 == 0 else f'fresh question {i}')
                                 for i in range(5000))
        report = contamination.compare(training, benchmark, phrase_words=3, limit=500)
        self.assertEqual(report['by_reason'], {'phrase': 500})
        self.assertEqual(report['examples'], [dict(benchmark=f'q{i:05}', training_by_reason={'phrase': f'row{i}'})
                                              for i in range(0, 5000, 10)])
        self.assertFalse(report['truncated'])

    def test_stream_more_than_a_million_distinct_training_phrases(self):
        def passage(offset):
            return ' '.join(str(i) for i in range(offset, offset + 1024))

        training = self.product(text(f'doc{i}', passage(1024 * i)) for i in range(1000))
        benchmark = self.product([text('last', '1023997 1023998 1023999'), text('boundary', '1023 1024 1025')])
        with patch.object(contamination, 'MAX_PHRASES', 2):
            result = contamination.compare(training, benchmark, phrase_words=3)
        self.assertEqual(result['examples'], [dict(benchmark='last', training_by_reason={'phrase': 'doc999'})])
