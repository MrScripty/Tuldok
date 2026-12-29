"""Full verification with bounded single-CSV pages."""
import hashlib
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from test_tuldok_project_cli import DATABASE, run
from tuldok_project import integrity, output_tables, step_outputs, store, v1


class Preview(unittest.TestCase):
    def setUp(self):
        root = self.enterContext(tempfile.TemporaryDirectory())
        self.path = Path(root)/'trace.csv'
        self.product = dict(id='run', reference='steps/trace', directory=root, current=False,
                            scratch=False, adopted=False, commit='revision')

    def select(self, data):
        self.path.write_bytes(data)
        self.product['content_sha256'] = integrity.tree_digest(self.path.parent)
        return [(self.product, 'scores', self.path.name)]

    def test_repeated_keys_multiline_and_last_filtered_page(self):
        raw = b'\xef\xbb\xbfcase,x,y\r\n' + b'01,"a\r\nb",x\r\n02,a,a\r\n'*100000
        selected = self.select(raw)
        args = dict(where=[dict(column='case', value='01'), dict(column='x', different_from='y')],
                    offset=99999, limit=1)
        with patch.object(integrity, 'verified_files', wraps=integrity.verified_files) as walk:
            answer = output_tables.inspect(selected, args)
            walk.assert_called_once()
        self.assertEqual(answer['source']['rows'], 200000)
        self.assertFalse(answer['source']['current'])
        self.assertEqual(answer['source']['file_sha256'], hashlib.sha256(raw).hexdigest())
        self.assertEqual((answer['total'], answer['previous'], answer['next']), (100000, 99998, None))
        self.assertEqual(answer['rows'], [['01', 'a\r\nb', 'x']])
        (self.path.parent/'sibling').write_bytes(b'new')
        with self.assertRaisesRegex(store.ProjectError, 'Cannot verify'):
            output_tables.inspect(selected, args)

    def test_quote_expansion_and_multiline_record_budgets(self):
        heading = ','.join(map(str, range(64)))+'\r\n'
        largest = ','.join(['"'+('""'*1024)+'"']*64)+'\r\n'
        result = output_tables.inspect(self.select((heading+largest).encode()), {})
        self.assertEqual(result['rows'], [['"'*1024]*64])
        for bad in [b','*140000, b'"\n",'*40000]:
            with self.assertRaisesRegex(store.ProjectError, 'cell lengths'):
                output_tables.inspect(self.select(b'key\nok\n'+bad), dict(limit=1))

    def test_receipt_capture_only_raises_the_ceiling_for_manual_pages(self):
        from tuldok_project import replay
        target = 'steps/trace'
        spec = dict(target=target, output='scores')
        self.assertEqual(replay.table_capture([target], spec).limit, output_tables.PREVIEW_BYTES)
        self.assertEqual(replay.table_capture([target], dict(spec, columns=['key'])).limit, step_outputs.BYTES)
        compare = dict(target=target, output='scores', key='key', truth='x', prediction='y', baseline='y')
        self.assertEqual(replay.table_capture([target], dict(spec, compare=compare)).limit, step_outputs.BYTES)

    def test_budgets_and_late_invalid_rows(self):
        raw = b'case\n' + b'0\n'*250000
        page = output_tables.inspect(self.select(raw), dict(limit=1))
        self.assertEqual((len(page['rows']), page['total'], page['next']), (1, 250000, 1))
        for suffix in (b'0\n', b'\xff', b'bad,row', b'"unterminated', b'x'*1025, b'\x00'):
            data = raw+suffix if suffix == b'0\n' else raw[:-2]+suffix
            with self.subTest(suffix=suffix[:8]), self.assertRaises(store.ProjectError) as error:
                output_tables.inspect(self.select(data), dict(limit=1, where=[dict(column='case', value='0')]))
            self.assertEqual(error.exception.code, 'unsupported' if suffix == b'0\n' else 'invalid')
        with patch.object(output_tables, 'PREVIEW_BYTES', 12):
            with self.assertRaisesRegex(store.ProjectError, 'larger than'):
                output_tables.inspect(self.select(b'case\n'+b'a\n'*4), {})

    def test_paired_and_saved_column_views_still_use_smaller_limits(self):
        selected = self.select(b'key,x,y\n'+b'a,b,c\n'*20001)
        for options in [dict(columns=['key']), dict(compare=dict(key='key', truth='x', prediction='y', baseline='y'))]:
            with self.assertRaisesRegex(store.ProjectError, '20,000'):
                output_tables.inspect(selected, options)
        with self.assertRaisesRegex(store.ProjectError, '2 MiB'):
            output_tables.inspect(self.select(b'c\n'+b'x'*step_outputs.BYTES), dict(columns=['c']))


@unittest.skipUnless(DATABASE, 'Use a disposable project database.')
class TraceProject(unittest.TestCase):
    def test_cli_and_python_show_the_same_large_trial_output(self):
        import json
        import sys
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        folder = root/'project'
        (root/'write.py').write_text("""import sys
from pathlib import Path
Path(sys.argv[1]).write_text('id,value\\n' + ('01,'+'a'*100+'\\n')*24000 + '02,last\\n')
""")
        try:
            trial = v1.trial(folder, 'trace', ['python', 'write.py', '{output}/scores.csv'],
                             outputs={'scores': 'scores.csv'}, interpreter=sys.executable, use=['psycopg'],
                             confirm=lambda review: True)
            self.assertEqual(trial['state'], 'succeeded', trial)
            with v1.Project(folder) as client:
                result = client.table(trial['run'], 'scores', offset=24000)
                self.assertEqual(result['rows'], [['02', 'last']])
            cli = run('table', folder, trial['run'], 'scores', '--offset', '24000')
            self.assertEqual(cli.returncode, 0, cli.stderr)
            self.assertEqual(json.loads(cli.stdout), result)
        finally:
            if (folder/'tuldok.json').is_file():
                store.drop_project(json.loads((folder/'tuldok.json').read_text())['id'])
