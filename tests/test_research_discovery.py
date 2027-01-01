"""A slow scan must neither block startup nor silently replace an owner's saved Map."""
import gc
import json
import os
from pathlib import Path
import tempfile
import threading
import time
import unittest
from unittest import mock
import urllib.request

from scripts import research_profile
from tuldok_project import desktop, local, store


class Discovery(unittest.TestCase):
    def test_discovery_requires_a_local_desktop_and_explicit_map(self):
        with mock.patch.object(research_profile, 'service') as service, mock.patch('sys.stderr'):
            for args in (['desktop'], ['status', '--research-library', 'studies.json']):
                with self.assertRaises(SystemExit):
                    research_profile.control(Path('.'), [*args, '--refresh-from', 'studies'])
            service.assert_not_called()

    @unittest.skipUnless(os.environ.get('TULDOK_TEST_DESKTOP'), 'Needs Tk under Xvfb.')
    def test_profile_supplies_the_selected_root(self):
        with mock.patch.object(desktop, 'main') as show:
            research_profile.control(Path('.'), ['desktop', '--research-library', 'studies.json',
                                                 '--refresh-from', 'collection'])
            self.assertEqual(show.call_args.kwargs['refresh_from'], Path('collection'))

    @unittest.skipUnless(os.environ.get('TULDOK_DATABASE_URL') and os.environ.get('TULDOK_TEST_DESKTOP'),
                         'Needs Tk under Xvfb and disposable PostgreSQL.')
    def test_held_discovery_then_local_reload_in_the_same_session(self):
        import tkinter
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        project = desktop.create_project(root/'project', 'Pilot')
        path = root/'studies.json'
        original = dict(id='one', title='First', models=[], links={})
        extra = dict(id='two', title='Next', models=[], links={}, report='private.html')

        def save(*studies):
            path.write_text(json.dumps(dict(format='tuldok_research_map_v1', studies=studies)))

        save(original)
        home = mock.patch.dict(os.environ, {local.HOME_VARIABLE: str(root/'storage')})
        home.start()
        self.addCleanup(home.stop)
        window = tkinter.Tk()
        self.addCleanup(gc.collect)
        self.addCleanup(window.destroy)
        picker = desktop.Picker(window, research_library=path)
        picker.dialog = mock.Mock()
        picker.start(project)
        workspace = picker.workspace
        self.addCleanup(store.drop_project, workspace.document['id'])
        self.addCleanup(picker.close)
        gate = threading.Event()
        self.addCleanup(gate.set)
        started = threading.Event()

        def scan():
            started.set()
            if not gate.wait(10):
                raise TimeoutError('Blocked the desktop')
            save(original, extra)
            return {'studies': 2, 'added': ['Next']}

        def finish():
            deadline = time.monotonic()+5
            while picker.discovering and time.monotonic() < deadline:
                window.update()
                time.sleep(.02)
            self.assertFalse(picker.discovering)

        picker.discover(scan)
        self.assertTrue(started.wait(2))
        window.update()
        self.assertTrue(picker.buttons['reload'].instate(['disabled']))
        self.assertTrue(picker.buttons['login'].instate(['!disabled']))
        login = urllib.request.Request(workspace.url+'api/access/session',
            json.dumps({'token': workspace.login_code()}).encode(),
            {'Origin': workspace.url.rstrip('/'), 'Content-Type': 'application/json'})
        with urllib.request.urlopen(login, timeout=5) as response:
            cookie = response.headers['Set-Cookie'].split(';')[0]

        def read():
            request = urllib.request.Request(workspace.url+'api/desktop/research-library', headers={'Cookie': cookie})
            with urllib.request.urlopen(request, timeout=5) as response:
                return json.load(response)['studies']

        self.assertEqual(read(), [original])
        gate.set()
        finish()
        self.assertIn('2 studies', picker.discovery.get())
        self.assertEqual(read(), [original])
        picker.buttons['reload'].invoke()
        self.assertIs(workspace, picker.workspace)
        self.assertEqual(workspace.library_count, 2)
        extra.pop('report')
        self.assertEqual(read(), [original, extra])
        picker.discover(lambda: dict(studies=2, added=[], updated=[], linked=[]))
        finish()
        self.assertIn('No changes', picker.discovery.get())
        self.assertNotIn('Reload', picker.discovery.get())
        picker.discover(lambda: dict(studies=2, updated=['Branch name']))
        finish()
        self.assertIn('Reload library', picker.discovery.get())
        path.write_text('damaged')
        picker.buttons['reload'].invoke()
        picker.dialog.showerror.assert_called_once()
        self.assertEqual(read(), [original, extra])
        picker.discover(mock.Mock(side_effect=ValueError('bad checkout')))
        finish()
        self.assertIn('bad checkout', picker.discovery.get())
        self.assertEqual(read(), [original, extra])
