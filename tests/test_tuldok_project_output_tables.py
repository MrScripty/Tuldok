"""Inspect an ordinary script's predictions without creating a benchmark."""
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

from test_tuldok_project_cli import DATABASE, run
from tuldok_project import builds, integrity, store, v1


@unittest.skipUnless(DATABASE, 'Use a disposable project database.')
class OutputTables(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.folder = self.root / 'project'
        self.addCleanup(self.drop)
        self.current = self.trial('change', 'id,label,new,old\n01,A,B,A\n1,B,B,C\n2,C,C,C\n3,Q,X,Y\n4,X,X,Y\n')
        self.args = dict(run=self.current['run'], output='cases', key='id', truth='label',
                         prediction='new', baseline='old')

    def drop(self):
        manifest = self.folder / 'tuldok.json'
        if manifest.exists():
            store.drop_project(json.loads(manifest.read_text())['id'])

    def trial(self, name, content):
        script = self.root / (name + '.py')
        script.write_text(f'import sys\nfrom pathlib import Path\nPath(sys.argv[1]).write_text({content!r})\n')
        result = v1.trial(self.folder, name, ['python', script.name, '{output}/rows.csv'], outputs={'cases': 'rows.csv'},
                          interpreter=sys.executable, use=['psycopg'], confirm=lambda review: True)
        self.assertEqual(result['state'], 'succeeded', result)
        return result

    def test_reordered_and_unpaired_rows_in_cli_and_python(self):
        control = self.trial('control', 'id,label,old\n1,B,C\n2,C,C\n3,Q,Y\n01,A,A\n5,X,X\n')
        compare = dict(self.args, run=control['run'])
        with v1.Project(self.folder) as client:
            with (patch.object(client._service, '_open', wraps=client._service._open) as opened,
                  patch.object(builds, 'reap_orphans', side_effect=AssertionError)):
                result = client.table(self.current['run'], 'cases', compare=compare)
            self.assertEqual(opened.call_count, 1)
            self.assertEqual(result['counts'], dict(improved=1, regressed=1, both_correct=1, both_wrong=1, unpaired=2))
            self.assertEqual(result['total'], 6)
            self.assertEqual(result['summary']['matched'], 4)
            self.assertEqual(result['summary']['baseline_rate'], 0.5)
            self.assertEqual(result['summary']['selected_rate'], 0.5)
            self.assertEqual(result['rows'][0], ['01', 'A', 'A', 'B', 'regressed'])
            self.assertEqual(result['rows'][-1], ['5', 'X', 'X', None, 'unpaired'])
            self.assertTrue(result['source']['scratch'])
            with self.assertRaisesRegex(v1.Error, 'current validation runs'):
                client.table(self.current['run'], 'cases', compare=compare, review=True)
            self.assertEqual(result['baseline']['run'], control['run'])
            for key, trial in (('source', self.current), ('baseline', control)):
                expected = hashlib.sha256(Path(trial['outputs']['cases']).read_bytes()).hexdigest()
                self.assertEqual(result[key]['file_sha256'], expected)
                self.assertNotEqual(result[key]['content_sha256'], expected)
            self.assertTrue(result['exploratory'])
            detail = client.table(self.current['run'], 'cases', compare=compare, outcome='regressed')
            self.assertEqual(detail['rows'], result['rows'][:1])
            self.assertEqual(detail['counts'], result['counts'])
            self.assertEqual(len(client.call('runs')['runs']), 2)
        answer = run('table', self.folder, self.current['run'], 'cases', '--compare', control['run'],
                     'cases', 'id', 'label', 'new', 'old', '--outcome', 'regressed')
        self.assertEqual(answer.returncode, 0, answer.stderr)
        self.assertEqual(json.loads(answer.stdout), detail)
        named = run('table', self.folder, 'steps/change', 'cases', '--compare', 'steps/control',
                    'cases', 'id', 'label', 'new', 'old', '--outcome', 'regressed')
        self.assertEqual(named.returncode, 0, named.stderr)
        self.assertEqual(json.loads(named.stdout), detail)

    def test_current_step_uses_one_product_without_listing_or_promoting_a_trial(self):
        selector = 'steps/change'
        with v1.Project(self.folder) as client:
            expected = client.table(self.current['run'], 'cases', compare=self.args)
            with (patch.object(builds, 'find_run', side_effect=AssertionError),
                  patch.object(builds, 'reap_orphans', side_effect=AssertionError),
                  patch.object(integrity, 'verified_files', wraps=integrity.verified_files) as reads):
                page = client.table(selector, 'cases', compare=dict(self.args, run=selector))
                reads.assert_called_once()
            self.assertEqual(page, expected)
            with self.assertRaisesRegex(v1.Error, 'current validation runs'):
                client.table(selector, 'cases', columns=['id'], review=True)
            with self.assertRaises(store.ProjectError) as denied:
                client._service.call('output_table', dict(run=selector, output='cases'), dict(kind='agent', scopes=[]))
            self.assertEqual(denied.exception.code, 'forbidden')
            Path(self.current['outputs']['cases']).unlink()
            with self.assertRaises(v1.Error) as damaged:
                client.table(selector, 'cases')
            self.assertEqual(damaged.exception.code, 'stale')

    def test_filter_single_csv_before_paging_without_pairing_repeated_ids(self):
        trial = self.trial('repeats', 'id,truth,first,last\n01,A,A,A\n1,A,X,Y\n01,A,X,A\n01,A,X,\n01, A,B,C\n')
        key = trial['run']
        rules = [dict(column='truth', value='A'), dict(column='id', value='01'),
                 dict(column='first', different_from='last')]
        with v1.Project(self.folder) as client:
            with patch.object(integrity, 'verified_files', wraps=integrity.verified_files) as read:
                first = client.table(key, 'cases', where=rules, limit=1)
                read.assert_called_once()
            self.assertEqual(first['rows'], [['01', 'A', 'X', 'A']])
            self.assertEqual((first['source']['rows'], first['total'], first['next']), (5, 2, 1))
            self.assertIsNone(first['counts'])
            second = client.table(key, 'cases', where=rules, limit=1, offset=1)
            self.assertEqual(second['rows'], [['01', 'A', 'X', '']])
            self.assertEqual((second['previous'], second['next']), (0, None))
            self.assertEqual(client.table(key, 'cases', where=[dict(column='last', value='')])['rows'], second['rows'])
            empty = client.table(key, 'cases', where=[dict(column='id', value='001')])
            self.assertEqual((empty['rows'], empty['total'], empty['next']), ([], 0, None))
            for invalid in [[], rules * 10, [dict(column='id', value=1)], [dict(column='bad', value='')],
                            [dict(column='id', different_from='bad')], [dict(column='id', different_from='id')],
                            [dict(column='id', value='', different_from='last')]]:
                with self.subTest(invalid=invalid), self.assertRaises(v1.Error):
                    client.table(key, 'cases', where=invalid)
            for option in [dict(compare=self.args), dict(review=True), dict(case='01'), dict(outcome='improved')]:
                with self.subTest(option=option), self.assertRaises(v1.Error):
                    client.table(self.current['run'], 'cases', where=[dict(column='id', value='1')], **option)
            with self.assertRaisesRegex(v1.Error, 'unique case ID'):
                client.table(key, 'cases', compare=dict(run=key, output='cases', key='id', truth='truth',
                                                        prediction='first', baseline='last'))
            raw = Path(trial['outputs']['cases'])
            raw.chmod(0o600)
            raw.write_bytes(raw.read_bytes().replace(b'A,A,A', b'A,B,B'))
            with self.assertRaises(v1.Error) as damaged:
                client.table(key, 'cases', where=rules)
            self.assertEqual(damaged.exception.code, 'stale')
        cli = run('table', self.folder, self.current['run'], 'cases', '--where', 'label', 'X',
                  '--where', 'id', '4', '--different', 'new', 'old')
        self.assertEqual(cli.returncode, 0, cli.stderr)
        self.assertEqual(json.loads(cli.stdout)['rows'], [['4', 'X', 'X', 'Y']])

    def test_one_example_preserves_headers_and_full_comparison(self):
        key = self.current['run']
        with v1.Project(self.folder) as client:
            full = client.table(key, 'cases')
            one = client.table(key, 'cases', limit=1)
            self.assertEqual(one, dict(full, rows=full['rows'][:1], next=1))
            self.assertEqual(json.loads(run('table', self.folder, key, 'cases', '--limit', '1').stdout), one)
            pair = client.table(key, 'cases', compare=self.args)
            for start in (0, 2, 4):
                with patch.object(integrity, 'verified_files', wraps=integrity.verified_files) as reads:
                    part = client.table(key, 'cases', compare=self.args, limit=2, offset=start)
                    reads.assert_called_once()
                self.assertEqual(part, dict(pair, rows=pair['rows'][start:start+2], offset=start,
                                            previous=start-2 if start else None, next=start+2 if start < 4 else None))
            for bad in (0, -1, 21, True):
                with self.assertRaises(v1.Error):
                    client.table(key, 'cases', limit=bad)
            malformed = self.trial('badrow', 'item,label\nA,X\nB\n')
            with self.assertRaises(v1.Error):
                client.table(malformed['run'], 'cases', limit=1)

    def test_preview_page_same_run_reuse_permission_and_damage(self):
        with v1.Project(self.folder) as client:
            key = self.current['run']
            self.assertEqual(client.call('run', run=key)['csv_outputs'], ['cases'])
            self.assertEqual(client.call('products')['products'][0]['csv_outputs'], ['cases'])
            preview = client.table(key, 'cases', offset=1)
            self.assertEqual(preview['columns'], ['id', 'label', 'new', 'old'])
            self.assertEqual(preview['rows'][0][0], '1')
            self.assertIsNone(preview['counts'])
            with patch.object(integrity, 'verified_files', wraps=integrity.verified_files) as read:
                result = client.table(key, 'cases', compare=self.args, case='01')
                self.assertEqual(read.call_count, 1)
            self.assertEqual(result['rows'], [['01', 'A', 'A', 'B', 'regressed']])
            with self.assertRaises(store.ProjectError) as denied:
                client._service.call('output_table', dict(run=key, output='cases'), dict(kind='agent', scopes=[]))
            self.assertEqual(denied.exception.code, 'forbidden')
            with self.assertRaises(v1.Error) as missing:
                client.table(key, 'other')
            self.assertEqual(missing.exception.code, 'not-found')
            file = Path(self.current['outputs']['cases'])
            file.chmod(0o600)
            file.write_bytes(file.read_bytes().replace(b'01,A,B', b'01,A,A'))
            with self.assertRaises(v1.Error) as changed:
                client.table(key, 'cases')
            self.assertEqual(changed.exception.code, 'stale')
            file.unlink()
            with self.assertRaises(v1.Error) as missing:
                client.table(key, 'cases')
            self.assertEqual(missing.exception.code, 'stale')

    def test_mismatched_labels_duplicate_keys_and_ambiguous_columns_refuse(self):
        for index, (text, message) in enumerate([
                ('id,label,old\n01,B,A\n', 'reference'), ('id,label,old\n01,A,A\n01,A,B\n', 'unique'),
                ('id,label,label\n01,A,A\n', 'header')]):
            other = self.trial('other' + str(index), text)
            with v1.Project(self.folder) as client, self.assertRaisesRegex(v1.Error, message):
                client.table(self.current['run'], 'cases', compare=dict(self.args, run=other['run']))

    def test_no_shared_ids_cannot_claim_perfect_rates(self):
        other = self.trial('different', 'id,label,old\n9,A,A\n')
        with v1.Project(self.folder) as client:
            result = client.table(self.current['run'], 'cases', compare=dict(self.args, run=other['run']))
        self.assertEqual(result['counts']['unpaired'], 6)
        self.assertEqual(result['summary']['matched'], 0)
        self.assertIsNone(result['summary']['selected_rate'])
        self.assertIsNone(result['summary']['baseline_rate'])


class Files(unittest.TestCase):
    def test_verified_capture_checks_the_whole_product_and_reads_selected_bytes_once(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            chosen = root / 'file.csv'
            chosen.write_bytes(b'x,y\n123,abc\n')
            extra = root / 'other'
            extra.write_bytes(b'1')
            expected = integrity.tree_digest(root)
            with patch.object(integrity, '_digest', wraps=integrity._digest) as read:
                result = integrity.verified_files(root, expected, ['file.csv'], limit=1024)
                self.assertEqual(read.call_count, 1)
            self.assertEqual(result['file.csv'], chosen.read_bytes())
            with self.assertRaises(ValueError):
                integrity.verified_files(root, expected, ['file.csv'], limit=2)
            extra.write_bytes(b'2')
            with self.assertRaises(OSError):
                integrity.verified_files(root, expected, ['file.csv'], limit=1024)
            chosen.unlink()
            chosen.symlink_to(extra)
            with self.assertRaises(OSError):
                integrity.verified_files(root, expected, ['file.csv'], limit=1024)

    def test_bounds_and_malformed_records(self):
        from tuldok_project import output_tables
        for raw in [b'c,d\n1\n', b'c,d\n1,\xff', b'c\n"unfinished', b'c\n' + b'0'*1025,
                    b'c\n' + b'x\n'*20001, b'c\n\0', b'c,,d', b'']:
            with self.subTest(length=len(raw)), self.assertRaises(store.ProjectError):
                output_tables._parse(raw)
        self.assertEqual(output_tables._parse(b'\xef\xbb\xbfcase,label\r\n01,"a,b"\r\n'),
                         (['case', 'label'], [['01', 'a,b']]))


class VariantText(unittest.TestCase):
    def test_only_command_changes_even_with_nested_names_and_exact_number_tokens(self):
        from tuldok_project.variants import copy_step
        raw = r'''{
          "format": "tuldok_definition_v1",
          "kind": "step", "title": "parent", "description": "old evidence",
          "generation": "original",
          "run": {"settings":{"command":["other"],"n":9007199254740993,"k":0.10000000000000001},
                  "env":{"Q":"\"command\": []"},"command":["python", "", "a\rb", " space "],
                  "resources":{"wall_hours":1.0000e-4}}
        }'''
        command = [*json.loads(raw)['run']['command'], '--test']
        text = copy_step(raw, json.loads(raw), 'child', 'new question', command)
        expected = json.loads(raw)
        expected.update(title='child', description='new question')
        expected['run']['command'] = command
        self.assertEqual(json.loads(text), expected)
        for token in ['9007199254740993', '0.10000000000000001', '1.0000e-4']:
            self.assertIn(token, text)
