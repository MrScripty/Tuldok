"""Review transformed image copies and preserve confirmed connections on rebuild."""
import base64
from hashlib import sha256
import io
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from PIL import Image, PngImagePlugin

from test_tuldok_project_cli import run
from test_tuldok_project_image_pixels import encoded, listing, product
from test_tuldok_project_near_images import grey
import test_tuldok_project_steps as fixtures
from tuldok_project import check, contamination, image_pixels, image_review, plan, steps, v1
from tuldok_project.errors import ProjectError


def link(a, b):
    return sorted([sha256(a).hexdigest(), sha256(b).hexdigest()])


def payload(page):
    return json.loads(page.read_text().split('id="data">', 1)[1].split('</script>', 1)[0])


def inspect_in_browser(page):
    script = Path(__file__).with_name('browser_image_review.cjs')
    subprocess.run(['node', script, page], check=True, timeout=90)
    return json.loads((page.parent / 'image-review.json').read_text())


class ReviewPage(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.page = self.root / 'review.html'
        self.left = self.make('train', [('x', grey(101), {}), ('y', grey(102), {}), ('far', grey(200), {})])
        self.right = self.make('test', [('q', grey(100), {}), ('q2', grey(100), {})])

    def make(self, side, rows):
        path = self.root / side
        path.mkdir()
        listing(path, rows)
        return product(path)

    def review(self, **options):
        return contamination.compare(self.left, self.right, image_rmse=5, image_review=self.page, **options)

    def test_export_is_private_truncated_and_contains_only_verified_previews(self):
        metadata = PngImagePlugin.PngInfo()
        metadata.add_text('Description', 'private embedded metadata')
        original = encoded(Image.new('RGB', (2048, 32), (101, 101, 101)), pnginfo=metadata)
        self.left = self.make('other', [('__proto__', original, {}), ('far', grey(210), {})])
        self.left['reference'] = '</script><script>throw Error(1)</script>'
        report = self.review(limit=1)
        self.assertEqual(self.page.stat().st_mode & 0o777, 0o600)
        data = payload(self.page)
        self.assertEqual(report, data['report'])
        self.assertTrue(report['near_images']['truncated'])
        self.assertNotIn(self.left['reference'], self.page.read_text())
        self.assertNotIn(str(self.root), self.page.read_text())
        self.assertEqual(list(data['records']['training']), ['__proto__'])
        self.assertEqual(list(data['records']['benchmark']), ['q'])
        selected = data['records']['training']['__proto__']
        self.assertEqual(selected['sha256'], sha256(original).hexdigest())
        raw = base64.b64decode(data['images'][selected['pixels']]['png'])
        with Image.open(io.BytesIO(raw)) as preview:
            self.assertEqual(preview.size, (1024, 16))
            self.assertFalse(preview.info)
            self.assertEqual(preview.getpixel((0, 0)), (101, 101, 101))

    def test_review_rechecks_with_the_same_explicit_budget(self):
        with patch.object(contamination, 'LIST_BYTES', 1):
            report = self.review(corpus_mib=64)
        self.assertEqual(report['corpus_mib'], 64)
        self.assertEqual(payload(self.page)['report'], report)

    def test_no_candidates_and_no_clobber_even_through_a_symlink(self):
        self.right = self.make('distinct', [('query', grey(60), {})])
        self.assertEqual(self.review()['status'], 'no_match')
        self.assertEqual(payload(self.page)['images'], {})
        before = self.page.read_bytes()
        with self.assertRaisesRegex(ProjectError, 'already exists'):
            self.review()
        old = self.page
        self.page = self.root / 'link.html'
        self.page.symlink_to(old)
        with self.assertRaisesRegex(ProjectError, 'already exists'):
            self.review()
        self.assertEqual(old.read_bytes(), before)
        self.page = Path(self.right['directory']) / 'another.html'
        with self.assertRaisesRegex(ProjectError, 'outside'):
            self.review()

    def test_page_offsets_retain_counts_and_show_each_case_once(self):
        pages = []
        for offset in (0, 1):
            self.page = self.root / f'{offset}.html'
            report = self.review(image_offset=offset, limit=1)
            near = report['near_images']
            self.assertEqual((report['status'], near['offset'], near['candidates'], near['searched']),
                             ('review', offset, 2, 2))
            self.assertTrue(near['truncated'])
            pages.extend(payload(self.page)['records']['benchmark'])
        self.assertEqual(pages, ['q', 'q2'])
        for number in (True, -1, 1.5, 2, 200000):
            with self.assertRaisesRegex(ProjectError, 'offset'):
                self.review(image_offset=number)

    def test_missing_cutoff_preview_budget_and_late_substitution_publish_nothing(self):
        with self.assertRaisesRegex(ProjectError, 'image-rmse'):
            contamination.compare(self.left, self.right, image_review=self.page)
        with patch.object(image_review, 'MAX_PREVIEW_BYTES', 1), self.assertRaisesRegex(ProjectError, '24 MiB'):
            self.review()
        read = image_pixels._read
        calls = 0

        def changed(root, path):
            nonlocal calls
            if root == self.left['directory'] and path == 'images/x':
                calls += 1
                if calls == 2:
                    return grey(103)
            return read(root, path)

        with patch.object(image_pixels, '_read', side_effect=changed), self.assertRaisesRegex(ProjectError, 'changed'):
            self.review()
        self.assertFalse(self.page.exists())

    @unittest.skipUnless(os.getenv('TULDOK_TEST_IMAGE_REVIEW') == '1', 'Opt in with a headless browser.')
    def test_browser_review_repeated_pairs_and_alternatives(self):
        self.review()
        saved = inspect_in_browser(self.page)
        self.assertEqual(saved['settings'], {'image_links': [link(grey(102), grey(100))]})
        self.assertEqual([row['decision'] for row in saved['decisions']], ['different', 'same'] * 2)
        self.assertNotIn('images', saved)

    @unittest.skipUnless(os.getenv('TULDOK_TEST_IMAGE_REVIEW') == '1', 'Opt in with a headless browser.')
    def test_transformed_screen_is_ranked_second_and_can_be_confirmed(self):
        screens = Path(__file__).resolve().parents[1] / 'docs/plans/finding/reports/screens'
        original = (screens / 'digits-controls.png').read_bytes()
        other = (screens / 'train-digits.png').read_bytes()
        with Image.open(io.BytesIO(original)) as source:
            half = source.convert('RGB').resize((source.width // 2, source.height // 2), Image.Resampling.LANCZOS)
            transformed = encoded(half, 'JPEG', quality=75)
        self.left = self.make('example-training', [('digits-controls', original, {}), ('train-digits', other, {})])
        self.right = self.make('example-benchmark', [('half-size-jpeg', transformed, {})])
        self.assertEqual(self.review()['near_images']['examples'][0]['training'], 'train-digits')
        saved = inspect_in_browser(self.page)
        self.assertEqual(saved['settings'], {'image_links': [link(original, transformed)]})


class Grouping(unittest.TestCase):
    def setUp(self):
        self.case = fixtures.Freeze()
        self.addCleanup(self.case.doCleanups)
        self.case.setUp()
        self.a, self.b, self.c, self.d = (grey(i) for i in (100, 101, 102, 200))
        self.rows = [('a', self.a, {}), ('b', self.b, {}), ('c', self.c, {}), ('d', self.d, {})]
        self.ab = link(self.a, self.b)
        self.bc = link(self.b, self.c)

    def freeze(self, pairs, **settings):
        listing(self.case.product, self.rows)
        accepted = [fixtures._row(name, 'accepted', 'good') for name, _, _ in self.rows]
        if 'temporal' not in settings:
            settings.setdefault('shares', {'train': 1, 'test': 1})
        return self.case.freeze(dict(seed=42, image_links=pairs, **settings),
                                [self.case.task('quality', accepted)])

    def test_unselected_bridge_propagates_an_existing_holdout(self):
        self.rows[0][2]['split'] = 'test'
        out, _, rows, _ = self.freeze([self.ab, self.bc], records=['c', 'd'])
        self.assertEqual({r['id']: r['split'] for r in rows}, {'c': 'test', 'd': 'train'})
        report = json.loads((out / 'split-report.json').read_text())
        self.assertEqual(report['linked_unselected_records'], 2)
        self.assertEqual(report['image_links'], sorted([self.ab, self.bc]))

    def test_missing_or_changed_image_fails_even_when_excluded(self):
        self.rows[1] = ('b', grey(103), {})
        with self.assertRaisesRegex(steps.StepError, 'image_links.*absent'):
            self.freeze([self.ab], records=['a'], shares={'train': 1})

    def test_invalid_or_duplicate_pairs_are_refused(self):
        for links in ([], None, ['a', 'b'], [[1, 2]], [self.ab, self.ab[::-1]], [[self.ab[0]] * 2],
                      [[self.ab[0], 'a' * 63]], [self.ab] * 3001):
            with self.subTest(data=str(links)[:80]), self.assertRaisesRegex(steps.StepError, 'image_links'):
                self.freeze(links)

    def test_existing_or_chronological_conflict_cannot_move_records(self):
        self.rows[0][2]['split'] = 'train'
        self.rows[1][2]['split'] = 'test'
        with self.assertRaisesRegex(steps.StepError, 'conflicting existing splits'):
            self.freeze([self.ab])
        self.rows = [(key, data, dict(meta=dict(start=i, end=i + 1))) for i, (key, data, _) in enumerate(self.rows)]
        with self.assertRaisesRegex(steps.StepError, 'cross temporal splits'):
            self.freeze([self.bc], temporal=dict(start='meta.start', end='meta.end', unit='frame', gap=0,
                                                  test_from=2))


@unittest.skipUnless(fixtures.DATABASE, 'Requires disposable PostgreSQL.')
class Rebuild(unittest.TestCase):
    def test_confirmed_pair_rebuilds_just_the_freeze_and_reaudit_preserves_history(self):
        case = fixtures.Built()
        self.addCleanup(case.doCleanups)
        case.setUp()
        target = 'datasets/frozen'
        raw = fixtures._import_definition(dict(source='data', pattern='**/*.png'))
        (case.folder / 'datasets/raw.json').write_text(json.dumps(raw))
        names = sorted(['frame.png', 'view.png', 'scene.png'], key=lambda k: sha256(f'11:{k}'.encode()).hexdigest())
        for name, value in zip(names, (100, 200, 101)):
            (case.root / 'code/data' / name).write_bytes(grey(value))
        case.write_lines('quality', [fixtures._row(n, 'accepted', 'good') for n in names])
        spec = fixtures._freeze_definition(['annotations/quality'])
        settings = spec['run']['settings']
        settings.update(shares=dict(train=2, test=1))
        path = case.folder / 'datasets/frozen.json'
        path.write_text(json.dumps(spec))
        case.commit('Freeze with a near copy.')
        case.build(target)
        original = case.product(target)['run_id']
        raw_run = case.product('datasets/raw')['run_id']
        page = case.root.parent / 'pairs.html'
        args = ['contamination', case.folder, original, original, '--train-split', 'train',
                '--benchmark-split', 'test', '--image-rmse', '5', '--image-review', page, '--fail-on-overlap']
        result = run(*args, '--json')
        self.assertEqual(result.returncode, 3, result.stderr)
        options = dict(train_split='train', benchmark_split='test', image_rmse=5)
        before = v1.contamination(case.folder, original, original, image_review=page.with_name('api.html'), **options)
        self.assertEqual(before, json.loads(result.stdout))
        self.assertEqual(before, payload(page)['report'])
        self.assertEqual(payload(page), payload(page.with_name('api.html')))
        self.assertEqual(before['status'], 'review')
        if os.getenv('TULDOK_TEST_IMAGE_REVIEW') == '1':
            confirmed = inspect_in_browser(page)['settings']
        else:
            records = payload(page)['records']
            confirmed = {'image_links': [sorted([records['training'][names[0]]['sha256'],
                                                 records['benchmark'][names[2]]['sha256']])]}
        self.assertEqual(confirmed, {'image_links': [link(grey(100), grey(101))]})
        settings['image_links'] = [[]]
        path.write_text(json.dumps(spec))
        self.assertIn('/run/settings/image_links', [p.pointer for p in check.check_folder(case.folder).problems])
        settings.update(confirmed)
        path.write_text(json.dumps(spec))
        case.commit('Keep the confirmed pair together.')
        with case.opened() as project:
            review = plan.review(project, [target])
        self.assertTrue(any('reviewed image' in note for note in review['notes']))
        self.assertEqual([s['reference'] for s in case.build(target)['steps']], [target])
        self.assertEqual(case.product('datasets/raw')['run_id'], raw_run)
        new = case.product(target)['run_id']
        self.assertEqual(v1.contamination(case.folder, new, new, **options)['status'], 'no_match')
        self.assertEqual(v1.contamination(case.folder, original, original, **options), before)
        self.assertEqual(case.build(target)['steps'], [])
