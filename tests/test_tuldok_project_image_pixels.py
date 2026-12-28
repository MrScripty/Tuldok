"""Cross-encoding checks on local synthetic rasters, direct products and committed builds."""
from hashlib import sha256
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from PIL import Image, features

from dataset_releases import allocate
from test_dataset_releases import row as catalog_row
from test_tuldok_project_cli import run
import test_tuldok_project_steps as fixtures
from tuldok_project import check, contamination, image_pixels, integrity, plan, steps, v1
from tuldok_project.errors import ProjectError


def raster():
    return Image.frombytes('RGB', (8, 4), bytes(range(96)))


def encoded(image, fmt='PNG', **options):
    stream = io.BytesIO()
    image.save(stream, format=fmt, **options)
    return stream.getvalue()


def product(root):
    return dict(id=root.name, reference='datasets/pictures', directory=str(root),
                content_sha256=integrity.tree_digest(root))


def listing(root, samples):
    rows = []
    for name, data, labels in samples:
        path = root / 'images' / name
        path.parent.mkdir(exist_ok=True)
        path.write_bytes(data)
        rows.append(dict(id=name, path='images/' + name, kind='image', **labels))
    (root / 'records.jsonl').write_text(''.join(json.dumps(r) + '\n' for r in rows))
    return rows


class Pixels(unittest.TestCase):
    def setUp(self):
        self.case = fixtures.Freeze()
        self.addCleanup(self.case.doCleanups)
        self.case.setUp()
        self.a = encoded(raster(), compress_level=0)
        self.b = encoded(raster(), compress_level=9)
        self.assertNotEqual(self.a, self.b)
        changed = raster()
        changed.putpixel((7, 3), (93, 94, 96))
        self.c = encoded(changed)

    def freeze(self, samples, *, select=None, **settings):
        rows = listing(self.case.product, samples)
        accepted = [fixtures._row(r['id'], 'accepted', 'good') for r in rows if select is None or r['id'] in select]
        if 'temporal' not in settings:
            settings.setdefault('shares', dict(train=1, test=1))
        return self.case.freeze(dict(seed=42, **settings), [self.case.task('quality', accepted)])

    def make(self, samples):
        root = Path(tempfile.mkdtemp(dir=self.case.temporary))
        listing(root, samples)
        return product(root)

    def test_catalog_and_project_agree_and_preserve_original_payloads(self):
        copies = [('a', self.a, {}), ('b', self.b, {})]
        with self.assertRaisesRegex(steps.StepError, 'independent source groups'):
            self.freeze(copies)
        samples = [*copies, ('changed', self.c, {}), ('shape', encoded(Image.frombytes(
            'RGB', (4, 8), raster().tobytes())), {})]
        source = []
        for name, data, _ in samples:
            with Image.open(io.BytesIO(data)) as image:
                pixels = sha256(str(image.size).encode() + image.tobytes()).hexdigest()
            source.append(catalog_row(name, kind='image', content=sha256(data).hexdigest(), pixels=pixels))
        shares = dict(train=50, validation=25, test=25)
        expected, _ = allocate(source, source, shares, 42)
        for ordered in (samples, samples[::-1]):
            out, _, frozen, _ = self.freeze(ordered, shares=shares)
            self.assertEqual({r['id']: r['split'] for r in frozen}, expected)
            self.assertEqual(expected['a'], expected['b'])
            self.assertEqual(len(set(expected.values())), 3)
            originals = {name: data for name, data, _ in samples}
            for record in frozen:
                self.assertEqual((out / record['path']).read_bytes(), originals[record['id']])
            audit = json.loads((out / 'split-report.json').read_text())['image_pixels']
            self.assertEqual((audit['decoded'], audit['distinct_rgb'], audit['selected']), (4, 3, 4))
            self.assertEqual(audit['pillow'], Image.__version__)
            self.assertEqual(audit['decoded_pixels'], 128)

    def test_preassigned_and_temporal_splits_and_an_excluded_bridge(self):
        rows = [('anchor', self.a, dict(split='test')), ('copy', self.b, {}), ('other', self.c, {})]
        with self.assertRaisesRegex(steps.StepError, 'unavailable split'):
            self.freeze(rows, select=['copy'], shares=dict(train=1))
        frozen = self.freeze(rows, select=['copy', 'other'])[2]
        self.assertEqual({r['id']: r['split'] for r in frozen}, {'copy': 'test', 'other': 'train'})
        clock = dict(start='meta.first', end='meta.stop', gap=0, unit='frame', test_from=10)
        with self.assertRaisesRegex(steps.StepError, 'cross temporal splits'):
            self.freeze([('early', self.a, dict(first=0, stop=5)), ('late', self.b, dict(first=11, stop=15))],
                        temporal=clock)
        linked = [('a', self.a, dict(family='first')), ('b', self.b, dict(family='second')),
                  ('c', self.c, dict(family='second'))]
        with self.assertRaisesRegex(steps.StepError, 'independent source groups'):
            self.freeze(linked, group_by=['meta.family'], select=['a', 'c'])
        training = self.make([('a', self.a, dict(split='train', family='first'))])
        questions = self.make([('b', self.b, dict(split='validation', family='second')),
                               ('c', self.c, dict(split='test', family='second'))])
        result = contamination.compare(training, questions, group_by=['meta.family'], benchmark_split='test')
        self.assertEqual(result['examples'], [dict(benchmark='c', training_by_reason={'connected': 'a'})])
        self.assertEqual(result['benchmark']['image_pixels']['selected'], 1)

    def test_orientation_alpha_and_exact_cross_format_matches(self):
        labels = Image.Exif()
        labels[274] = 6
        oriented = encoded(raster().transpose(Image.Transpose.ROTATE_90), exif=labels)
        alpha = raster().convert('RGBA')
        alpha.putalpha(32)
        training = self.make([('first', self.a, {})])
        benchmark = self.make([('rotated', oriented, {}), ('alpha', encoded(alpha), {}),
                               ('bmp', encoded(raster(), 'BMP'), {}), ('changed', self.c, {}),
                               ('exact', self.a, {})])
        result = contamination.compare(training, benchmark)
        self.assertEqual(result['by_reason'], dict(image_pixels=4, content=1))
        self.assertEqual([e['benchmark'] for e in result['examples']], ['alpha', 'bmp', 'exact', 'rotated'])
        self.assertEqual(result['benchmark']['image_pixels']['distinct_rgb'], 2)
        self.assertEqual(contamination.compare(training, benchmark, image_pixels=False)['by_reason'], {'content': 1})

    def test_still_image_formats_match_a_png_of_their_decoded_pixels(self):
        for fmt in ('GIF', 'JPEG', 'WEBP'):
            if fmt == 'WEBP' and not features.check('webp'):
                continue
            with self.subTest(fmt=fmt):
                raw = encoded(raster(), fmt)
                with Image.open(io.BytesIO(raw)) as decoded:
                    png = encoded(decoded.convert('RGB'))
                training = self.make([('input', raw, {})])
                benchmark = self.make([('copy', png, {})])
                self.assertEqual(contamination.compare(training, benchmark)['by_reason'], {'image_pixels': 1})

    def test_plain_single_destination_does_not_need_a_decoder(self):
        samples = [('opaque', b'opaque image data', {})]
        out, _, frozen, _ = self.freeze(samples, shares={'train': 1})
        self.assertEqual((out / frozen[0]['path']).read_bytes(), samples[0][1])
        with self.assertRaisesRegex(steps.StepError, 'opaque'):
            self.freeze(samples, shares={'train': 1}, image_pixels=True)
        self.assertEqual(len(self.freeze(samples, shares={'train': 1}, image_pixels=False)[2]), 1)

    def test_bytes_only_escape_hatch_is_visible_and_keeps_byte_checks(self):
        out, _, frozen, said = self.freeze([('a', self.a, {}), ('b', self.b, {})], image_pixels=False)
        self.assertEqual({r['split'] for r in frozen}, {'train', 'test'})
        self.assertTrue(any('disabled' in line for line in said))
        data = product(out)
        options = dict(train_split='train', benchmark_split='test')
        self.assertEqual(contamination.compare(data, data, **options)['by_reason'], {'image_pixels': 1})
        report = contamination.compare(data, data, image_pixels=False, **options)
        self.assertEqual(report['status'], 'no_match')
        self.assertEqual(report['training']['image_pixels']['method'], 'bytes_only')
        with self.assertRaisesRegex(steps.StepError, 'independent source groups'):
            self.freeze([('a', self.a, {}), ('b', self.a, {})], image_pixels=False)
        for invalid in (0, 1, None, 'false'):
            with self.assertRaisesRegex(ProjectError, 'image_pixels'):
                contamination.compare(data, data, image_pixels=invalid)
            with self.assertRaisesRegex(steps.StepError, 'image_pixels'):
                self.freeze([('a', self.a, {}), ('b', self.b, {})], image_pixels=invalid)

    def test_fail_closed_on_damaged_oversized_or_animated_sources_even_when_unselected(self):
        valid = self.make([('base', self.c, {})])
        movie = encoded(raster(), 'GIF', save_all=True, append_images=[raster().transpose(Image.Transpose.FLIP_TOP_BOTTOM)])
        for bad in (b'malformed', self.a[:45], movie):
            samples = [('hidden', bad, dict(split='train')), ('q', self.b, dict(split='test'))]
            with self.assertRaisesRegex(ProjectError, 'hidden'):
                contamination.compare(valid, self.make(samples), benchmark_split='test')
            with self.assertRaisesRegex(steps.StepError, 'hidden'):
                self.freeze(samples, select=['q'])
        for field in ('MAX_BYTES', 'MAX_PIXELS', 'MAX_AUDIT_PIXELS'):
            with patch.object(image_pixels, field, 1), self.assertRaisesRegex(ProjectError, 'base'):
                contamination.compare(valid, valid)
        with patch.object(image_pixels, 'MAX_AUDIT_PIXELS', 32):
            with self.assertRaisesRegex(ProjectError, 'decoded pixels'):
                contamination.compare(valid, self.make([('a', self.a, {}), ('b', self.b, {})]))
            copies = self.make([('a', self.a, {}), ('b', self.a, {})])
            result = contamination.compare(valid, copies)
            self.assertEqual(result['benchmark']['image_pixels']['decoded'], 1)
            self.assertEqual(result['benchmark']['image_pixels']['records'], 2)

    def test_verified_capture_refuses_substitution_and_intermediate_symlinks(self):
        data = self.make([('target', self.a, {})])
        with patch.object(image_pixels, '_read', return_value=self.c), patch.object(image_pixels, '_decode') as decode:
            with self.assertRaisesRegex(ProjectError, 'changed since verification'):
                contamination.compare(data, data)
            decode.assert_not_called()
        root = Path(data['directory'])
        (root / 'images').rename(root / 'real')
        (root / 'images').symlink_to('real', target_is_directory=True)
        index = image_pixels.Index(root, True)
        with self.assertRaisesRegex(image_pixels.SplitError, 'target'):
            index.observe(dict(id='target', kind='image', path='images/target', hash=sha256(self.a).hexdigest()), True)

    def test_stream_1024_rasters_and_find_every_planted_copy(self):
        def samples(queries):
            for i in range(512):
                value = i if not queries or i % 8 == 0 else i + 512
                with Image.new('RGB', (256, 256), (value // 256, value % 256, 15)) as image:
                    yield str(i), encoded(image, 'BMP' if queries else 'PNG', compress_level=0), {}

        training, benchmark = self.make(samples(False)), self.make(samples(True))
        report = contamination.compare(training, benchmark, limit=64)
        self.assertEqual(report['by_reason'], {'image_pixels': 64})
        self.assertFalse(report['truncated'])
        self.assertEqual({r['benchmark']: r['training_by_reason']['image_pixels'] for r in report['examples']},
                         {str(i): str(i) for i in range(0, 512, 8)})
        for side in ('training', 'benchmark'):
            self.assertEqual(report[side]['image_pixels']['decoded_pixels'], 512 * 256 * 256)

    def test_multiple_hash_bands_equal_historical_catalog_digest(self):
        size = (705, 1103)
        raw = bytes(range(255)) * (3 * size[0] * size[1] // 255 + 1)
        pixels = raw[:3 * size[0] * size[1]]
        expected = sha256(str(size).encode() + pixels).hexdigest()
        with Image.frombytes('RGB', size, pixels) as image:
            for fmt in ('PNG', 'BMP'):
                digest, count = image_pixels._decode(encoded(image, fmt), None)
                self.assertEqual((digest, count), (expected, size[0] * size[1]))


@unittest.skipUnless(fixtures.DATABASE, 'Requires disposable PostgreSQL.')
class Managed(unittest.TestCase):
    def test_cli_and_api_catch_the_old_split_and_only_rebuild_the_freeze(self):
        case = fixtures.Built()
        self.addCleanup(case.doCleanups)
        case.setUp()
        raw = fixtures._import_definition(dict(source='data', pattern='**/*.png'))
        (case.folder / 'datasets/raw.json').write_text(json.dumps(raw))
        photos = {'a.png': encoded(raster(), compress_level=0), 'b.png': encoded(raster(), compress_level=9)}
        for name, data in photos.items():
            (case.root / 'code/data' / name).write_bytes(data)
        case.write_lines('quality', [fixtures._row(name, 'accepted', 'good') for name in photos])
        spec = fixtures._freeze_definition(['annotations/quality'])
        settings = spec['run']['settings']
        path = case.folder / 'datasets/frozen.json'
        target = 'datasets/frozen'
        for bad in (0, None, 'no'):
            settings['image_pixels'] = bad
            path.write_text(json.dumps(spec))
            self.assertIn('/run/settings/image_pixels', [p.pointer for p in check.check_folder(case.folder).problems])
        settings.update(image_pixels=False, shares=dict(train=1, test=1))
        path.write_text(json.dumps(spec))
        case.commit('Reproduce leakage with byte comparison only.')
        with case.opened() as project:
            self.assertTrue(any('skips image' in n for n in plan.review(project, [target])['notes']))
        case.build(target)
        original = case.product(target)
        raw_run = case.product('datasets/raw')['run_id']
        previous = original['run_id']
        report = v1.contamination(case.folder, previous, previous, train_split='train', benchmark_split='test')
        self.assertEqual(report['by_reason'], {'image_pixels': 1})
        args = ['contamination', case.folder, previous[:12], previous[:12], '--train-split', 'train',
                '--benchmark-split', 'test', '--fail-on-overlap']
        result = run(*args, '--json')
        self.assertEqual(result.returncode, 3, result.stderr)
        self.assertEqual(json.loads(result.stdout), report)
        self.assertIn('oriented RGB', run(*args).stdout)
        weaker = run(*args, '--skip-image-pixels')
        self.assertEqual(weaker.returncode, 0, weaker.stderr)
        self.assertIn('disabled', weaker.stdout)
        del settings['image_pixels']
        path.write_text(json.dumps(spec))
        case.commit('Require independent decoded images.')
        with case.opened() as project:
            made = plan.build_plan(project, [target])
        self.assertEqual([s['reference'] for s in made['steps'] if s['action'] == 'build'], [target])
        self.assertTrue(any('oriented RGB' in n for n in made['notes']))
        refused = fixtures.builds.execute(case.folder, made, confirm=lambda plan: True)
        self.assertFalse(refused['ok'])
        log = Path(refused['steps'][-1]['directory']) / 'stderr.log'
        self.assertIn('independent source groups', log.read_text())
        self.assertEqual(case.product('datasets/raw')['run_id'], raw_run)
        self.assertEqual(json.loads(run(*args, '--json').stdout), report)
        (case.root / 'code/data/independent.png').write_bytes(encoded(Image.new('RGB', (8, 4), 'black')))
        case.write_lines('quality', [fixtures._row(name, 'accepted', 'good') for name in [*photos, 'independent.png']])
        case.commit('Add independent data for evaluation.')
        case.build(target)
        current = case.product(target)
        split = {r['id']: r['split'] for r in fixtures._records(current['directory'])}
        self.assertEqual(split['a.png'], split['b.png'])
        self.assertNotEqual(split['a.png'], split['independent.png'])
        run_id = current['run_id']
        audited = v1.contamination(case.folder, run_id, run_id, train_split='train', benchmark_split='test')
        self.assertEqual(audited['status'], 'no_match')
        self.assertEqual(case.build(target)['steps'], [])
        with case.opened() as project:
            project._execute("UPDATE {schema}.runs SET dependencies = dependencies || "
                             "jsonb_build_object('split_policy', 'whole-content-v3') WHERE id = %s", (run_id,))
        self.assertEqual(case.status()[target]['state'], 'out-of-date')
        self.assertEqual([s['reference'] for s in case.build(target)['steps']], [target])
