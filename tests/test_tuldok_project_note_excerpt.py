"""Bounded exact pinned-note excerpts, not automatic methods interpretation."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from tuldok_project import folder, v1

ROOT = Path(__file__).resolve().parents[1]


class NoteExcerpts(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.project = self.root / 'project'
        notes = self.project / 'notes'
        notes.mkdir(parents=True)
        (self.project / 'tuldok.json').write_text(json.dumps(dict(format='tuldok_project_v1', id='a'*32,
                                                                name='Synthetic methods', code_root='..')))
        self.raw = 'Title\r\n\r\nα method\nLast line'.encode()
        for name, raw in [('method.md', self.raw), ('empty.md', b''), ('lf.md', b'\n'),
                          ('bad.md', b'good\n\xff'), ('long.md', b'x'*65537+b'\n'),
                          ('big.md', b'good\n'+b'x'*folder.NOTE_LIMIT),
                          ('many.md', b'x\n'*201), ('cap.md', b'x'*65535+b'\n'),
                          ('only-lf.md', b'cr\rvt\x0bff\x0c\nlast')]:
            (notes / name).write_bytes(raw)
        (notes / 'link.md').symlink_to('method.md')
        self.git('init', '-q')
        self.git('config', 'core.autocrlf', 'false')
        self.git('add', '.')
        self.git('commit', '-qm', 'Synthetic note inputs')
        self.rev = self.git('rev-parse', 'HEAD').strip()
        (notes / 'method.md').write_bytes(b'Working copy must not be selected')

    def git(self, *args):
        return subprocess.run(['git', '-C', str(self.root), '-c', 'user.name=Tuldok Test',
                               '-c', 'user.email=test@example.invalid', *args], check=True,
                              text=True, capture_output=True).stdout

    def read(self, name='method.md', lines=None):
        return v1.read_committed_note(self.project, name, revision=self.rev, lines=lines)

    def cli(self, *extra, name='method.md'):
        return subprocess.run([sys.executable, '-m', 'tuldok_project', 'note', str(self.project), name,
                               *extra], cwd=ROOT, capture_output=True)

    def test_exact_lf_crlf_unicode_and_unterminated_line(self):
        self.assertEqual(self.read(), self.raw)
        for bounds, expected in [((1,1),b'Title\r\n'), ((2,2),b'\r\n'),
                                 ((3,3),'α method\n'.encode()), ((4,4),b'Last line'),
                                 ((1,4),self.raw), ((2,4),self.raw[len(b'Title\r\n'):])]:
            with self.subTest(bounds=bounds):
                self.assertEqual(self.read(lines=bounds), expected)
                cli = self.cli('--revision', self.rev, '--lines', f'{bounds[0]}:{bounds[1]}')
                self.assertEqual((cli.returncode,cli.stdout,cli.stderr),(0,expected,b''))
        self.assertEqual(self.read('lf.md', (1,1)), b'\n')
        self.assertEqual(self.read('only-lf.md', (1,1)), b'cr\rvt\x0bff\x0c\n')
        self.assertEqual(self.read('cap.md', (1,1)), b'x'*65535+b'\n')
        self.assertEqual(self.read('empty.md'), b'')
        self.assertEqual(self.cli('--revision', self.rev).stdout, self.raw)
        self.assertEqual(self.cli().stdout, b'Working copy must not be selected\n')

    def test_python_invalid_ranges_are_typed_and_bounded(self):
        for lines in [(0,1),(-1,2),(3,2),(1,5),(1,201),(1,1048577), (True,2),
                      (1,False),(1.,2),(1,'2'),[1,2],'1:2',(1,),(),(1,2,3)]:
            with self.subTest(lines=lines), self.assertRaises(v1.Error):
                self.read(lines=lines)
        with self.assertRaises(v1.Error):
            self.read('empty.md', (1,1))
        self.assertEqual(self.read('many.md',(1,200)), b'x\n'*200)
        with self.assertRaises(v1.Error):
            self.read('long.md',(1,1))

    def test_whole_blob_validated_before_excerpt(self):
        for name in ['bad.md','big.md','link.md','missing.md','../fit.py']:
            with self.subTest(name=name), self.assertRaises(v1.Error):
                self.read(name, (1,1))
        for revision in ['HEAD', None, 1, [], {}, '\ud800']:
            with self.subTest(revision=revision), self.assertRaises(v1.Error):
                v1.read_committed_note(self.project,'method.md',revision=revision,lines=(1,1))

    def test_cli_refusal_is_atomic_and_requires_revision(self):
        for selection in ['0:1','2:1','1:5','1:201','1:1048577','1:2:3','+1:2',' 1:2','١:2',
                          '1','1:','1.0:2','1:2\n','1'*500+':2']:
            with self.subTest(selection=selection):
                cli=self.cli('--revision',self.rev,'--lines',selection)
                self.assertNotEqual(cli.returncode,0)
                self.assertEqual(cli.stdout,b'')
                self.assertNotIn(b'Traceback',cli.stderr)
        cli=self.cli('--lines','1:2')
        self.assertNotEqual(cli.returncode,0)
        self.assertEqual(cli.stdout,b'')
        for name in ['bad.md','big.md','link.md','long.md','empty.md']:
            cli=self.cli('--revision',self.rev,'--lines','1:1',name=name)
            self.assertNotEqual(cli.returncode,0)
            self.assertEqual(cli.stdout,b'')
            self.assertNotIn(b'Traceback',cli.stderr)

    def test_no_driver_connection_or_non_git_execution(self):
        script = r'''
import importlib.abc, socket, subprocess, sys
class Guard(importlib.abc.MetaPathFinder):
    def find_spec(self, fullname, path=None, target=None):
        if fullname.partition('.')[0] == 'psycopg':
            raise AssertionError('Driver import attempted')
sys.meta_path.insert(0,Guard())
def forbidden(*a,**kw): raise AssertionError('Network attempted')
socket.socket.connect=forbidden
popen=subprocess.Popen
def process(command,*a,**kw):
    assert isinstance(command,list) and command[:1]==['git'] and command[1]=='-C'
    assert command[3] in {'rev-parse','ls-tree','cat-file'} and not kw.get('shell')
    return popen(command,*a,**kw)
subprocess.Popen=process
from tuldok_project import v1
assert v1.read_committed_note(sys.argv[1],'method.md',revision=sys.argv[2],lines=(3,3)) == 'α method\n'.encode()
assert not {'tuldok_project.store','tuldok_project.workspace','tuldok_project.builds'} & sys.modules.keys()
'''
        done=subprocess.run([sys.executable,'-c',script,str(self.project),self.rev],cwd=ROOT,capture_output=True)
        self.assertEqual((done.returncode,done.stdout,done.stderr),(0,b'',b''))


if __name__ == '__main__':
    unittest.main()
