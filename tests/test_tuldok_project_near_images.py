"""Transformed image review with exhaustive references and isolated project runs."""
import json
from pathlib import Path
import random
import tempfile
import unittest
from unittest.mock import patch

from PIL import Image, ImageDraw, ImageFilter

from test_tuldok_project_cli import run
from test_tuldok_project_image_pixels import encoded, listing, product, raster
import test_tuldok_project_steps as fixtures
from tuldok_project import contamination, image_pixels, v1
from tuldok_project.errors import ProjectError


def grey(value, size=(16, 16)):
    return encoded(Image.new('RGB', size, (value,) * 3))


class Review(unittest.TestCase):
    def make(self, *samples):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        root = Path(directory.name)
        listing(root, samples)
        return product(root)

    def test_lossy_and_resized_versions_need_review_without_creating_exact_matches(self):
        train = self.make(('original', encoded(raster()), {}))
        test = self.make(('resized', encoded(raster().resize((64, 32))), {}),
                         ('jpeg', encoded(raster(), 'JPEG', quality=85), {}))
        before = contamination.compare(train, test)
        self.assertEqual(before['status'], 'no_match')
        self.assertNotIn('near_images', before)
        result = contamination.compare(train, test, image_rmse=5)
        self.assertEqual((result['status'], result['matched'], result['by_reason']), ('review', 0, {}))
        self.assertEqual(result['independence'], 'unknown')
        review = result['near_images']
        self.assertEqual(review['candidates'], 2)
        self.assertEqual({(r['benchmark'], r['training']) for r in review['examples']},
                         {('jpeg', 'original'), ('resized', 'original')})

    def test_threshold_is_inclusive_and_ties_are_lexical_with_repeated_records(self):
        test = self.make(('edge', grey(105), {}), ('far', grey(130), {}), ('exact', grey(100), {}),
                         ('copy', grey(105), {}), ('closer', grey(109), {}))
        rows = [('z', grey(100), {}), ('y', grey(100), {}), ('a', grey(110), {})]
        for order in (rows, rows[::-1]):
            train = self.make(*order)
            result = contamination.compare(train, test, image_rmse=5, limit=2)
            self.assertEqual((result['status'], result['matched']), ('overlap', 1))
            review = result['near_images']
            self.assertEqual((review['already_exact'], review['searched'], review['candidates']), (1, 4, 3))
            self.assertTrue(review['truncated'])
            self.assertEqual(review['ambiguous'], 2)
            self.assertEqual(review['examples'], [
                dict(benchmark='closer', training='a', rmse=1, squared_error=768, tied_records=1,
                     within_threshold=1, alternatives=[]),
                dict(benchmark='copy', training='a', rmse=5, squared_error=19200, tied_records=3,
                     within_threshold=3, alternatives=[dict(training=t, rmse=5, squared_error=19200)
                                                       for t in ('y', 'z')])])
            self.assertEqual(contamination.compare(train, test, image_rmse=4)['near_images']['candidates'], 1)

    def test_exif_and_zero_thumbnail_error_are_not_proof_of_identity(self):
        labels = Image.Exif()
        labels[274] = 6
        train = self.make(('x', encoded(raster()), {}), ('solid', grey(201), {}))
        test = self.make(('turned', encoded(raster().transpose(Image.Transpose.ROTATE_90), exif=labels), {}),
                         ('other-size', grey(201, (30, 30)), {}))
        report = contamination.compare(train, test, image_rmse=0)
        self.assertEqual(report['by_reason'], {'image_pixels': 1})
        self.assertEqual(report['near_images']['examples'], [
            dict(benchmark='other-size', training='solid', rmse=0, squared_error=0, tied_records=1,
                 within_threshold=1, alternatives=[])])

    def test_ambiguous_cases_count_every_qualifier_and_rank_three_even_when_limit_is_one(self):
        train = self.make(*[(str(i), grey(i), {}) for i in (105, 97, 101, 98, 94, 99, 103, 106)])
        test = self.make(('query', grey(100), {}))
        review = contamination.compare(train, test, image_rmse=5, limit=1)['near_images']
        self.assertEqual((review['ambiguous'], review['truncated']), (1, False))
        item, = review['examples']
        self.assertEqual((item['training'], item['tied_records'], item['within_threshold']), ('101', 2, 6))
        self.assertEqual([(a['training'], a['rmse']) for a in item['alternatives']], [('99', 1), ('98', 2)])

    def test_only_selected_images_are_candidates_and_similarity_never_bridges_groups(self):
        data = self.make(('a', grey(100), {'split': 'train'}), ('b', grey(104), {'split': 'dev'}),
                         ('c', grey(108), {'split': 'test'}), ('d', grey(103), {'split': 'test'}),
                         ('e', grey(103), {'split': 'dev'}))
        with patch.object(image_pixels, '_decode', wraps=image_pixels._decode) as reads:
            result = contamination.compare(data, data, train_split='train', benchmark_split='test', image_rmse=5)
        self.assertEqual(reads.call_count, 8)
        self.assertEqual(result['matched'], 0)
        self.assertEqual([e['benchmark'] for e in result['near_images']['examples']], ['d'])
        clean = contamination.compare(data, data, train_split='train', benchmark_split='test', image_rmse=2)
        self.assertEqual((clean['status'], clean['near_images']['candidates']), ('no_match', 0))

    def test_small_label_change_can_collide_and_must_remain_review_only(self):
        image = Image.new('RGB', (512, 512), 'white')
        drawing = ImageDraw.Draw(image)
        drawing.line((100, 100, 112, 100), fill='black', width=2)
        a = self.make(('minus', encoded(image), {}))
        drawing.line((106, 94, 106, 106), fill='black', width=2)
        b = self.make(('plus', encoded(image), {}))
        result = contamination.compare(a, b, image_rmse=5)
        self.assertEqual((result['status'], result['matched'], result['near_images']['candidates']), ('review', 0, 1))

    def test_narrow_input_agrees_with_direct_resize(self):
        from tuldok_project import near_images
        rng = random.Random(93)
        for width, height in ((1, 4096), (3, 100), (100, 3), (4096, 1)):
            image = Image.frombytes('RGB', (width, height), rng.randbytes(width * height * 3))
            factors = max(1, width // 64), max(1, height // 64)
            reduced = image.reduce(factors)
            resized = reduced.resize((16, 16), Image.Resampling.BILINEAR,
                                     box=(0, 0, width / factors[0], height / factors[1]))
            self.assertEqual(near_images._thumbnail(image), resized.filter(ImageFilter.GaussianBlur(0.5)).tobytes())

    def test_all_witnesses_and_scores_match_exhaustive_integer_arithmetic(self):
        rng = random.Random(1947)
        train = {f't{i}': rng.randbytes(768) for i in range(50)}
        test = {f'q{i}': bytes(min(255, max(0, p + rng.randrange(-i, i + 1))) for p in row)
                for i, row in enumerate(train.values(), 1)}
        test.update({f'n{i}': rng.randbytes(768) for i in range(18)})

        def make(rows):
            return self.make(*[(name, encoded(Image.frombytes('RGB', (16, 16), data)), {})
                               for name, data in rows.items()])

        a, b = make(train), make(test)

        def smooth(rows):
            return {name: Image.frombytes('RGB', (16, 16), row).filter(ImageFilter.GaussianBlur(0.5)).tobytes()
                    for name, row in rows.items()}

        references = smooth(train)
        distances = {key: min((sum((x - y)**2 for x, y in zip(data, ref)), name)
                              for name, ref in references.items()) for key, data in smooth(test).items()}
        for cutoff in (1, 5, 16, 32):
            with self.subTest(cutoff=cutoff):
                report = contamination.compare(a, b, image_rmse=cutoff, limit=100)['near_images']
                expected = sorted((s, key, name) for key, (s, name) in distances.items() if s <= 768 * cutoff**2)
                self.assertEqual([(r['squared_error'], r['benchmark'], r['training']) for r in report['examples']],
                                 expected)
                self.assertFalse(report['truncated'])

    def test_unavailable_and_incompatible_requests_do_not_return_an_empty_search(self):
        data = self.make(('a', grey(0), {}))
        for value in (True, -1, 33, 1.5, '1'):
            with self.subTest(value=value), self.assertRaisesRegex(ProjectError, 'RMSE'):
                contamination.compare(data, data, image_rmse=value)
        with self.assertRaisesRegex(ProjectError, 'pixel'):
            contamination.compare(data, data, image_rmse=2, image_pixels=False)
        bad = self.make(('bad', b'damaged', {}))
        with self.assertRaisesRegex(ProjectError, 'bad'):
            contamination.compare(data, bad, image_rmse=2)
        root = Path(bad['directory'])
        (root / 'records.jsonl').write_text('{"id":"txt","kind":"text","text":"words"}\n')
        with self.assertRaisesRegex(ProjectError, 'benchmark.*image'):
            contamination.compare(data, product(root), image_rmse=2)

    def test_work_caps_fail_closed(self):
        from tuldok_project import near_images
        a, b = self.make(('x', grey(80), {})), self.make(('y', grey(81), {}))
        for name in ('MAX_IMAGES', 'MAX_COARSE_PAIRS', 'MAX_FINE_PAIRS'):
            with self.subTest(cap=name), patch.object(near_images, name, 0), self.assertRaisesRegex(ProjectError, 'limit'):
                contamination.compare(a, b, image_rmse=1)


@unittest.skipUnless(fixtures.DATABASE, 'Requires disposable PostgreSQL.')
class Managed(unittest.TestCase):
    def test_cli_and_api_flag_a_transformed_copy_in_a_real_freeze(self):
        case = fixtures.Built()
        self.addCleanup(case.doCleanups)
        case.setUp()
        raw = fixtures._import_definition(dict(source='data', pattern='**/*.png'))
        (case.folder / 'datasets/raw.json').write_text(json.dumps(raw))
        for name, image in [('a.png', raster()), ('b.png', raster().resize((64, 32)))]:
            (case.root / 'code/data' / name).write_bytes(encoded(image))
        case.write_lines('quality', [fixtures._row(n, 'accepted', 'good') for n in ('a.png', 'b.png')])
        spec = fixtures._freeze_definition(['annotations/quality'])
        spec['run']['settings'].update(shares=dict(train=1, test=1))
        (case.folder / 'datasets/frozen.json').write_text(json.dumps(spec))
        case.commit('Evaluate a transformed image.')
        case.build('datasets/frozen')
        key = case.product('datasets/frozen')['run_id']
        args = ['contamination', case.folder, key, key, '--train-split', 'train', '--benchmark-split', 'test',
                '--fail-on-overlap']
        self.assertEqual(run(*args).returncode, 0)
        report = v1.contamination(case.folder, key, key, train_split='train', benchmark_split='test', image_rmse=5)
        result = run(*args, '--image-rmse', '5', '--json')
        self.assertEqual(result.returncode, 3, result.stderr)
        self.assertEqual(json.loads(result.stdout), report)
        self.assertEqual(report['status'], 'review')
        plain = run(*args, '--image-rmse', '5')
        for phrase in ('RMSE', 'review', 'a.png', 'b.png'):
            self.assertIn(phrase, plain.stdout)
        refused = run(*args, '--image-rmse', '5', '--skip-image-pixels')
        self.assertNotIn(refused.returncode, (0, 3))
        self.assertIn('pixel', refused.stderr)
        self.assertEqual(case.build('datasets/frozen')['steps'], [])
