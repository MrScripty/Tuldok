"""Review a changed benchmark command without opening a store or running it."""
from contextlib import nullcontext, redirect_stderr, redirect_stdout
from copy import deepcopy
from io import StringIO
import json
from pathlib import Path
import socket
import subprocess
import sys
from types import ModuleType, SimpleNamespace
import unittest
from unittest.mock import Mock, patch

import tuldok_project
from tuldok_project import v1
from tuldok_project.__main__ import main


FIXTURE = Path(__file__).resolve().parent / 'fixtures/tuldok_project/buildable/project'


class OfflineBenchmarkVariant(unittest.TestCase):
    def test_mismatch_in_saved_evaluator_returns_to_preview_not_trial(self):
        benchmark, step, runtime = 'benchmarks/score', 'steps/gpu-one', 'environments/test-python'
        definitions = {ref: json.loads((FIXTURE / (ref + '.json')).read_bytes())
                       for ref in (benchmark, step, runtime)}
        command = definitions[benchmark]['run']['command']
        command.extend(['--panel', 'validation', '--control', 'reference', '--diagnostic', 'reference'])
        definitions[step]['run'].update(resources={'wall_hours': 0.025}, command=['python', 'hold.py', 'reviewed'])

        def record(ref):
            doc = definitions[ref]
            return dict(text=json.dumps(doc), document=doc, unsaved=False, removed=False)

        forbid = Mock(side_effect=AssertionError('No SQL, project execution, write, or connection.'))
        project = SimpleNamespace(project_id='a' * 32, definition_record=record, preview_creation=Mock(),
                                  _execute=forbid, create_definitions=forbid, save=forbid)
        store = ModuleType('tuldok_project.store')
        store.ProjectError = v1.Error
        store.open_project = lambda *_, **__: nullcontext(project)
        driver = ModuleType('psycopg')
        driver.Error = type('UnusedDriverError', (Exception,), {})
        driver.connect = forbid
        metadata = ModuleType('metadata')
        metadata.StorageError = type('UnusedStorageError', (Exception,), {})

        def cli(parent, edit):
            with redirect_stdout(StringIO()) as out, redirect_stderr(StringIO()) as err:
                status = main(['vary', 'project', parent, 'matched', '--preview',
                               '--replace', edit + '=matched', '--database-url', 'inert-only'])
            return status, out.getvalue(), err.getvalue()

        with (patch.dict(sys.modules, {'psycopg': driver, 'metadata': metadata, 'tuldok_project.store': store}),
              patch.object(tuldok_project, 'store', store, create=True),
              patch.object(socket.socket, 'connect', forbid), patch.object(subprocess, 'Popen', forbid)):
            initial = v1.preview_variant('project', benchmark, 'matched', replace={'validation': 'matched'})
            command[command.index('--panel') + 1] = 'reviewed'
            definitions[benchmark]['cases']['count'] = 5
            changed = deepcopy(definitions)
            for before in ('validation', 'reference'):  # absent and repeated current values
                with self.subTest(before=before):
                    with self.assertRaises(v1.Error) as caught:
                        v1.preview_variant('project', benchmark, 'matched', replace={before: 'matched'})
                    expected = (f'Expected one exact application argument {before!r}. Inspect the saved evaluator '
                                'command, then preview the benchmark variant again with an edit matching exactly '
                                'one current argument.')
                    self.assertEqual((caught.exception.code, str(caught.exception)), ('invalid', expected))
                    self.assertEqual((caught.exception.references, caught.exception.files, caught.exception.problems),
                                     ([], [], []))
                    self.assertEqual(cli(benchmark, before), (1, '', expected + '\n'))
            self.assertEqual(cli(step, 'validation'),
                             (1, '', "Expected one exact application argument 'validation'. "
                                     "For other changes declare a new trial.\n"))
            status, out, err = cli(benchmark, 'reviewed')
            self.assertEqual((status, err), (0, ''))
            fresh = v1.preview_variant('project', benchmark, 'matched', replace={'reviewed': 'matched'})
            self.assertEqual(json.loads(out), fresh)
            self.assertNotEqual(fresh['review'], initial['review'])
            proposed = json.loads(fresh['text'])
            self.assertEqual(proposed['run']['command'][-6:],
                             ['--panel', 'matched', '--control', 'reference', '--diagnostic', 'reference'])
            self.assertEqual(proposed['cases']['count'], 5)
            self.assertEqual(definitions, changed)
            self.assertEqual(project.preview_creation.call_count, 3)
            forbid.assert_not_called()
