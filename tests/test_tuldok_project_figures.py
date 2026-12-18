"""Only passive, verified drawings from declared step outputs reach the viewer."""
import base64
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
from xml.etree import ElementTree

from test_tuldok_project_cli import DATABASE, run
from tuldok_project import integrity, local, store, v1

ROOT = '<svg xmlns="http://www.w3.org/2000/svg" width="120" height="80" viewBox="0 0 120 80">'
DRAWING = (ROOT + '<title>α &amp; β</title><g transform="translate(1 2)" data-sample="private">'
           '<rect x="0" y="1" width="12" height="14" fill="#121212"/>'
           '<text x="1" y="20">One &lt; two</text></g></svg>').encode()


class Drawings(unittest.TestCase):
    def test_reconstructed_image_keeps_the_drawing_and_plain_text(self):
        from tuldok_project import figures
        result = figures.preview(DRAWING)
        self.assertEqual((result['width'], result['height'], result['title']), (120, 80, 'α & β'))
        data = base64.b64decode(result['svg_base64'], validate=True)
        self.assertNotIn(b'private', data)
        image = ElementTree.fromstring(data)
        self.assertEqual(image.find('.//{*}text').text, 'One < two')
        self.assertEqual(image.find('.//{*}rect').get('fill'), '#121212')

    def test_native_ranking_chart_labels_survive_without_inline_style(self):
        from test_tuldok_project_charts import point, ranking
        from tuldok_project import charts, figures
        data = ranking([point('a', 1.0, title='A' * 80), point('b', 2.0)])
        for theme in ('light', 'dark'):
            raw = charts.render_svg(data, theme=theme).encode()
            result = figures.preview(raw)
            clean = base64.b64decode(result['svg_base64'])
            self.assertEqual(result['title'], data['title'])
            self.assertNotIn(b'style=', clean)
            self.assertEqual(list(ElementTree.fromstring(raw).itertext()),
                             list(ElementTree.fromstring(clean).itertext()))

    def test_reject_unsupported_content_and_bounds(self):
        from tuldok_project import figures
        for raw in [b'not xml', b'\xff', DRAWING.replace(b'120"', b'8000"', 1),
                    b'<!DOCTYPE svg>' + DRAWING, b'<?xml-stylesheet href="x"?>' + DRAWING,
                    DRAWING.replace(b'<rect ', b'<rect onclick="x" '),
                    DRAWING.replace(b'#121212', b'url(other.svg)'),
                    DRAWING.replace(b'#121212', b'&#117;rl(other.svg)'),
                    DRAWING.replace(b'xmlns=', b'xmlns:other='),
                    *(f'{ROOT}{element}</svg>'.encode() for element in (
                        '<script/>', '<foreignObject/>', '<style/>', '<image href="x"/>', '<use/>',
                        '<rect style="fill:red"/>', '<animate/>', '<g xmlns="urn:other"/>',
                        '<g>' * 50 + '</g>' * 50, '<rect/>' * 11000))]:
            with self.subTest(raw=raw[:120]), self.assertRaises(v1.Error) as refused:
                figures.preview(raw)
            self.assertEqual(refused.exception.code, 'unsupported')


@unittest.skipUnless(DATABASE, 'Use a disposable project database.')
class FigureReads(unittest.TestCase):
    def setUp(self):
        tmp = self.enterContext(tempfile.TemporaryDirectory())
        products = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch.dict('os.environ', {local.HOME_VARIABLE: str(products)}))
        self.folder = Path(tmp) / 'project'
        (Path(tmp) / 'draw.py').write_text(
            'from pathlib import Path\nimport sys\nroot = Path(sys.argv[1])\n'
            f'(root/"plot.SVG").write_bytes({DRAWING!r})\n'
            '(root/"data.csv").write_text("id,n\\n1,2\\n")\n')
        self.addCleanup(self.drop)
        self.result = v1.trial(self.folder, 'draw', ['python', 'draw.py', '{output}'],
                               outputs={'plot': 'plot.SVG', 'rows': 'data.csv'}, interpreter=sys.executable,
                               use=['psycopg'], confirm=lambda review: True)
        self.assertEqual(self.result['state'], 'succeeded', self.result)
        for path in self.result['outputs'].values():
            self.assertTrue(Path(path).is_relative_to(products), path)
        self.run = self.result['run']
        self.client = self.enterContext(v1.Project(self.folder))

    def drop(self):
        manifest = self.folder / 'tuldok.json'
        if manifest.exists():
            store.drop_project(json.loads(manifest.read_text())['id'])

    def test_single_capture_and_public_clients(self):
        c = self.client
        with patch.object(integrity, 'verified_files', wraps=integrity.verified_files) as verify:
            detail = c.call('run', run=self.run)
            self.assertEqual(detail['figure_outputs'], ['plot'])
            self.assertEqual(detail['csv_outputs'], ['rows'])
            self.assertEqual(c.call('products')['products'][0]['figure_outputs'], ['plot'])
            verify.assert_not_called()
            result = c.figure(self.run, 'plot')
            verify.assert_called_once()
        digest = hashlib.sha256(DRAWING).hexdigest()
        self.assertEqual(result['source']['file_sha256'], digest)
        self.assertEqual(result['source']['run'], self.run)
        self.assertTrue(result['source']['scratch'])
        self.assertNotIn(str(self.folder.parent), json.dumps(result))
        self.assertEqual(c.figure('steps/draw', 'plot', sha256=digest), result)
        cli = run('figure', self.folder, self.run[:8], 'plot', '--sha256', digest)
        self.assertEqual(cli.returncode, 0, cli.stderr)
        self.assertEqual(json.loads(cli.stdout), result)
        self.assertEqual(c.table(self.run, 'rows')['rows'], [['1', '2']])

    def test_size_refusal_precedes_decoding(self):
        from tuldok_project import step_outputs
        with patch.object(step_outputs, 'BYTES', len(DRAWING) - 1):
            with self.assertRaises(v1.Error) as error:
                self.client.figure(self.run, 'plot')
        self.assertEqual(error.exception.code, 'unsupported')

    def test_refusals_before_display(self):
        c = self.client
        with patch.object(integrity, 'verified_files', side_effect=AssertionError):
            with self.assertRaises(store.ProjectError) as denied:
                c._service.call('output_figure', dict(run=self.run, output='plot'), dict(kind='agent', scopes=[]))
            self.assertEqual(denied.exception.code, 'forbidden')
            for name in ('../plot.SVG', 'rows', 'other'):
                with self.assertRaises(v1.Error) as refused:
                    c.figure(self.run, name)
                self.assertEqual(refused.exception.code, 'not-found')
            with self.assertRaises(v1.Error):
                c.table(self.run, 'plot')
        with self.assertRaises(v1.Error) as mismatch:
            c.figure(self.run, 'plot', sha256='0' * 64)
        self.assertEqual(mismatch.exception.code, 'stale')
        other = Path(self.result['outputs']['rows'])
        other.chmod(0o600)
        other.write_bytes(b'changed')
        with self.assertRaises(v1.Error) as stale:
            c.figure(self.run, 'plot')
        self.assertEqual(stale.exception.code, 'stale')
        Path(self.result['outputs']['plot']).unlink()
        with self.assertRaises(v1.Error) as missing:
            c.figure(self.run, 'plot')
        self.assertEqual(missing.exception.code, 'stale')
