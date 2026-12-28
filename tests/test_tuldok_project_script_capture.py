"""Capture ordinary commands without importing a project or its dependencies."""
from importlib import metadata
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
import venv

from tuldok_project import v1


ROOT = Path(__file__).resolve().parents[1]
GUARD = """
import socket, sys
sys.modules['psycopg'] = None
def forbidden(*args, **kwargs):
    raise AssertionError('unexpected network connection')
socket.socket.connect = forbidden
from tuldok_project.__main__ import main
status = main(sys.argv[1:])
assert 'tuldok_project.store' not in sys.modules
sys.exit(status)
"""


class Capture(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.project = self.root / 'project'
        self.code = self.root / 'code'
        self.code.mkdir()
        v1.initialize(self.project, 'Capture', code_root='../code')
        self.entry = self.code / 'fit.py'
        self.entry.write_text('import jsonschema\nraise AssertionError("unexpected run")\n')
        self.command = ['python', '-B', 'fit.py', '{output}', '--seed=7', '--label', 'a b', '--', '--help']
        self.options = dict(interpreter=sys.executable, outputs={'cases': 'cases.csv'})

    def capture(self, **overrides):
        return v1.capture_script(self.project, 'fit', self.command, **{**self.options, **overrides})

    def cli(self, *flags):
        return subprocess.run([sys.executable, '-B', '-c', GUARD, 'capture', '--interpreter',
                               self.options['interpreter'], '--output', 'cases=cases.csv', *flags,
                               'project', 'fit', '--', *self.command],
                              cwd=self.root, text=True, capture_output=True, timeout=45,
                              env=dict(os.environ, PYTHONPATH=str(ROOT), TULDOK_DATABASE_URL='invalid'))

    def test_same_bound_preview_as_manual_declaration_without_database_or_command(self):
        self.entry.write_text('from helpers import model\nraise AssertionError("unexpected run")\n')
        (self.code / 'helpers').mkdir()
        (self.code / 'helpers/model.py').write_text(
            'from pathlib import Path\nfrom jsonschema import validate\nPath(__file__).with_name("settings.json")\n'
            '__import__(plugin)\n')
        (self.code / 'helpers/settings.json').write_text('{"private": true}')
        preview = self.capture()
        cli = self.cli()
        self.assertEqual((cli.returncode, cli.stderr), (0, ''))
        self.assertEqual(json.loads(cli.stdout), preview)
        self.assertNotIn(str(self.root), cli.stdout)
        self.assertNotIn('private', cli.stdout)
        self.assertIn('dynamic imports in helpers/model.py', cli.stdout)
        self.assertNotIn(sys.executable, cli.stdout)
        expected = v1.preview_script(self.project, 'fit', self.command, outputs=self.options['outputs'],
                                     sources=['helpers/model.py', 'helpers/settings.json'],
                                     packages={'jsonschema': metadata.version('jsonschema')}, for_save=True)
        self.assertEqual({**preview, 'notes': []}, {**expected, 'notes': []})
        self.assertEqual(list(self.project.iterdir()), [self.project / 'tuldok.json'])
        preview['definition']['run']['command'][4] = '--seed=100'
        with self.assertRaisesRegex(v1.Error, 'changed'):
            v1.save_script_preview(self.project, preview)
        self.assertTrue(v1.capabilities()['script_capture']['executes_trusted_interpreter'])

    def test_local_module_wins_and_ordinary_review_does_not_change(self):
        self.entry.write_text('import jsonschema, pathlib\n')
        (self.code / 'jsonschema.py').write_text('raise AssertionError("local")')
        self.command = ['python', '-m', 'fit', '{output}']
        preview = self.capture()
        self.assertEqual(preview['definition']['run']['sources'], ['fit.py', 'jsonschema.py'])
        self.assertEqual(preview['environment_request']['packages'], {})
        self.assertEqual(set(v1.sources(self.code, self.command)), {'sources', 'notes'})

    def test_metadata_only_in_trusted_interpreter_even_for_cuda_declaration(self):
        # Empty venv with genuine distribution metadata. No model library or
        # accelerator is required. Startup checks the isolation of the query.
        path = self.root / 'trusted'
        venv.EnvBuilder(symlinks=True, with_pip=False).create(path)
        self.options['interpreter'] = str(path / 'bin/python')
        site, = (path / 'lib').glob('python*/site-packages')
        marker = self.root / 'imported'
        (site / 'sitecustomize.py').write_text(
            'import os, sys\n'
            'if not (sys.flags.isolated and os.getcwd() == os.environ["HOME"] and '
            'os.environ.get("CUDA_VISIBLE_DEVICES") == "" and "PYTHONPATH" not in os.environ '
            'and "TULDOK_DATABASE_URL" not in os.environ): os._exit(85)\n')
        for dist, module in [('one', 'shared'), ('two', 'shared'), ('torch', 'torch'), ('extra', 'plugin')]:
            info = site / f'{dist}-1.2.dist-info'
            info.mkdir()
            (info / 'top_level.txt').write_text(module + '\n')
            (info / 'METADATA').write_text(f'Metadata-Version: 2.1\nName: {dist}\nVersion: 1.2\n')
            (site / (module + '.py')).write_text(f'open({str(marker)!r}, "w").close()')
        self.entry.write_text(f'open({str(marker)!r}, "w").close()\nimport shared, torch.nn\n'
                              'if False:\n    import optional\n')
        refused = self.cli()
        self.assertEqual((refused.returncode, refused.stdout), (1, ''))
        for hint in ('shared', 'optional', 'fit.py', 'one', 'two', '--map', '--ignore-import'):
            self.assertIn(hint, refused.stderr)
        accepted = self.cli('--map', 'shared=two', '--use', 'extra', '--ignore-import', 'optional', '--device', 'cuda')
        self.assertEqual(accepted.returncode, 0, accepted.stderr)
        preview = json.loads(accepted.stdout)
        self.assertEqual(preview['environment_request']['packages'], {'extra': '1.2', 'torch': '1.2', 'two': '1.2'})
        self.assertEqual(preview['environment_request']['device'], 'cuda')
        self.assertIn('Ignored import optional', accepted.stdout)
        self.assertFalse(marker.exists())

    def test_unavailable_distribution_and_invalid_overrides(self):
        with self.assertRaisesRegex(v1.Error, 'versions for absent'):
            self.capture(use=['absent-tuldok-test-package'])
        for invalid in [dict(interpreter='python'), dict(ignore=['absent']), dict(mapping={'absent': 'jsonschema'}),
                        dict(ignore=['jsonschema'], mapping={'jsonschema': 'jsonschema'}),
                        dict(use='jsonschema'), dict(use=['../../private'])]:
            with self.subTest(invalid=invalid), patch('subprocess.run') as launch, self.assertRaises(v1.Error):
                self.capture(**invalid)
            launch.assert_not_called()
        self.assertEqual(self.cli('--map', 'bad').returncode, 2)
        self.command.insert(1, '-S')
        with self.assertRaisesRegex(v1.Error, 'site packages'):
            self.capture()

    def test_query_timeout_and_unexpected_metadata_are_refusals(self):
        def malformed(*args, stdout, **kwargs):
            stdout.write(b'["3.12", {"jsonschema":["jsonschema"]}, {"unrequested":"private"}]')

        for failure in [malformed, subprocess.TimeoutExpired('ignored', 30)]:
            with patch('subprocess.run', side_effect=failure), self.assertRaises(v1.Error) as caught:
                self.capture()
            self.assertEqual(caught.exception.code, 'not-ready')
            self.assertNotIn('private', str(caught.exception))
        self.assertEqual(list(self.project.iterdir()), [self.project / 'tuldok.json'])

    def test_unreadable_import_graph_stays_advisory_only_in_source_review(self):
        (self.code / 'bad.py').write_text('syntax error')
        (self.code / 'alias.py').symlink_to(self.code / 'bad.py')
        (self.code / 'pkg').mkdir()
        (self.code / 'pkg/__init__.py').write_text('')
        for statement, problem in [('import bad', 'bad.py'), ('import alias', 'link'),
                                   ('from . import model', 'relative'), ('import pkg.missing', 'pkg.missing')]:
            self.entry.write_text(statement)
            with self.subTest(statement=statement), patch('subprocess.run') as launch:
                self.assertGreater(len(v1.sources(self.code, self.command)['notes']), 1)
                with self.assertRaisesRegex(v1.Error, problem):
                    self.capture()
                launch.assert_not_called()

    def test_manifest_change_during_metadata_query(self):
        def change(*_):
            path = self.project / 'tuldok.json'
            path.write_text(json.dumps(dict(json.loads(path.read_text()), name='Renamed')))
            return '3.12', {'jsonschema': ['jsonschema']}, {'jsonschema': '1'}

        with patch('tuldok_project.script_capture._metadata', side_effect=change), self.assertRaises(v1.Error) as caught:
            self.capture()
        self.assertEqual(caught.exception.code, 'stale')

    @unittest.skipUnless(os.environ.get('TULDOK_DATABASE_URL'), 'Use a disposable project database.')
    def test_reviewed_capture_saves_once_and_launches_no_work(self):
        from tuldok_project import builds, store

        self.addCleanup(store.drop_project, json.loads((self.project / 'tuldok.json').read_text())['id'])
        draft = self.capture()
        v1.save_script_preview(self.project, json.loads(json.dumps(draft)))
        with self.assertRaises(v1.Error):
            v1.save_script_preview(self.project, draft)
        with store.open_project(self.project) as project:
            self.assertEqual(builds.runs(project), [])
            self.assertEqual(project.definition_record('steps/fit')['document'], draft['definition'])
            self.assertEqual(project.definition_record('environments/cpu')['document']['packages'],
                             draft['environment_request']['packages'])

    @unittest.skipUnless(os.environ.get('TULDOK_DATABASE_URL'), 'Use a disposable project database.')
    def test_direct_and_managed_cpu_fit_follow_adjacent_settings(self):
        from tuldok_project import builds, local, store

        try:
            pins = {name: metadata.version(name) for name in ('torch', 'numpy', 'pillow')}
        except metadata.PackageNotFoundError:
            self.skipTest('Requires torch, numpy and pillow.')
        self.addCleanup(store.drop_project, json.loads((self.project / 'tuldok.json').read_text())['id'])
        self.entry.write_text("""from pathlib import Path
import argparse
import json
from network import fit

parser = argparse.ArgumentParser()
parser.add_argument('out', type=Path)
parser.add_argument('--seed', type=int)
parser.add_argument('--steps', type=int)
args = parser.parse_args()
config = json.loads(Path(__file__).with_name("config.json").read_text())
(args.out / 'scores.json').write_text(json.dumps(fit(args.seed, args.steps, config)))
""")
        (self.code / 'network.py').write_text("""import numpy as np
from PIL import Image
import torch.nn as nn
import torch

def fit(seed, steps, config):
    torch.manual_seed(seed)
    pixels = np.array(Image.new('L', (3, 2), color=80))
    x = torch.from_numpy(pixels).float() / 255
    model = nn.Linear(3, 1)
    opt = torch.optim.SGD(model.parameters(), lr=config['lr'])
    for i in range(steps):
        opt.zero_grad()
        model(x).square().mean().backward()
        opt.step()
    return model(x).detach().tolist()
""")
        config = self.code / 'config.json'
        config.write_text('{"lr": 0.1}')
        env = dict(CUDA_VISIBLE_DEVICES='', PYTHONDONTWRITEBYTECODE='1', PYTHONPATH=str(ROOT),
                   OMP_NUM_THREADS='1', MKL_NUM_THREADS='1', OPENBLAS_NUM_THREADS='1',
                   GIT_AUTHOR_NAME='Capture', GIT_COMMITTER_NAME='Capture',
                   GIT_AUTHOR_EMAIL='capture@example.invalid', GIT_COMMITTER_EMAIL='capture@example.invalid')
        env[local.HOME_VARIABLE] = str(self.root / 'products')
        settings = ['--steps=3', '--seed', '19']

        def invoke(*args):
            done = subprocess.run(args, cwd=self.root, capture_output=True, text=True, timeout=90)
            self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
            return done.stdout

        def tu(*args):
            return invoke(sys.executable, '-m', 'tuldok_project', *args)

        with patch.dict(os.environ, env):
            invoke('git', 'init', '-q')
            draft = tu('capture', '--interpreter', sys.executable, '--output', 'scores=scores.json',
                       'project', 'fit', '--', 'python', 'fit.py', '{output}', *settings)
            preview = json.loads(draft)
            self.assertEqual({k.lower(): v for k, v in preview['environment_request']['packages'].items()}, pins)
            self.assertEqual(preview['definition']['run']['sources'], ['fit.py', 'network.py', 'config.json'])
            (self.root / 'review.json').write_text(draft)
            tu('script', 'project', '--from-preview', 'review.json')
            tu('connect', 'project', 'cpu', sys.executable)
            predictions = []
            for count, rate in enumerate((0.1, 0.2), 1):
                config.write_text(json.dumps({'lr': rate}))
                invoke('git', 'add', 'code', 'project')
                invoke('git', '-c', 'commit.gpgsign=false', 'commit', '-qm', f'Rate {rate}')
                direct = self.root / f'direct-{count}'
                direct.mkdir()
                invoke(sys.executable, self.entry, direct, *settings)
                tu('build', 'project', 'steps/fit', '--yes')
                tu('build', 'project', 'steps/fit', '--yes')
                with store.open_project(self.project) as project:
                    self.assertEqual(len(builds.runs(project)), count)
                    product, = builds.products(project, 'steps/fit')
                    self.assertFalse(product['scratch'])
                    actual = (Path(product['directory']) / 'scores.json').read_bytes()
                self.assertEqual(actual, (direct / 'scores.json').read_bytes())
                predictions.append(actual)
            self.assertNotEqual(*predictions)
