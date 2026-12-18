"""Inspect only committed comparison claims in the exact export revision."""
import json
import tempfile
from pathlib import Path
from unittest.mock import patch

from test_tuldok_project_builds import BuildCase
from test_tuldok_project_cli import run
from tuldok_project import folder, integrity, replay, snapshot, v1

FIRST, LAST = 'steps/gpu-one', 'steps/gpu-two'


class Evidence(BuildCase):
    def setUp(self):
        super().setUp()
        self.assertTrue(self.build(FIRST, LAST, extra_env={'BUILDABLE_HOLD_SECONDS': '0'})['ok'])
        with v1.Project(self.folder) as client:
            self.receipt = client.evidence([FIRST], final=[LAST])
            self.study = client.handoff([FIRST], study=dict(question='Question', evidence='Check',
                outcome='Result', limitation='One panel', next_experiment='Repeat'), variables=['PRIVATE'])
        self.top = Path(snapshot._repository(self.folder)[0])
        self.cited = self.receipt['runs'][FIRST]['run']
        self.path = self.top / 'study.json'

    def use_root(self):
        path = self.folder / 'tuldok.json'
        manifest = json.loads(path.read_text())
        path.write_text(json.dumps(dict(manifest, code_root='..')))
        return self.top / 'HANDOFF.md'

    def test_read_committed_handoff_only_when_no_saved_study(self):
        path = self.use_root()
        message = '# Check the result\n\nOne miss.\n\n' + replay.block(replay.FENCE, self.receipt)
        path.write_text(message)
        self.commit('Publish a handoff for the project at this root.')
        commit = snapshot.head(self.folder)
        path.write_text('Local edits must stay private.')
        with patch.object(snapshot, '_repository', wraps=snapshot._repository) as locate, \
                patch.object(snapshot, 'head', wraps=snapshot.head) as revision, \
                patch.object(integrity, 'verified_files', side_effect=AssertionError), \
                patch('psycopg.connect', side_effect=AssertionError):
            result = v1.read_decision(self.folder, include_handoff=True)
            locate.assert_called_once()
            revision.assert_called_once()
        note = result['handoff']
        self.assertEqual((note['text'], note['commit']), (message, commit))
        self.assertEqual(note['final'], [LAST])
        self.assertEqual(note['validation'], [FIRST])
        self.assertNotIn('handoff', v1.read_decision(self.folder))
        summary = run('saved-case', self.folder, '--summary', database=False)
        self.assertEqual(summary.returncode, 0, summary.stderr)
        self.assertIn('One miss.', summary.stdout)
        self.assertIn('unchecked', summary.stdout)
        self.assertIn(LAST, summary.stdout)
        self.assertNotIn('Local edits', summary.stdout)
        study = self.folder / 'notes/validation-case.md'
        study.parent.mkdir(exist_ok=True)
        study.write_text(self.study)
        with patch.object(snapshot, 'head', side_effect=AssertionError):
            self.assertIn('study', v1.read_decision(self.folder, include_handoff=True))

    def test_checkout_handoff_refusals(self):
        with tempfile.TemporaryDirectory() as outside:
            v1.initialize(outside, 'Offline')
            (Path(outside) / 'HANDOFF.md').write_text('Local only.')
            self.assertNotIn('handoff', v1.read_decision(outside, include_handoff=True))
        with self.assertRaises(v1.Error):
            v1.read_decision(self.folder, note='absent.md', include_handoff=True)

        def read():
            return v1.read_decision(self.folder, include_handoff=True).get('handoff')
        with patch.object(snapshot, '_read_blob', side_effect=AssertionError):
            self.assertIsNone(read())
        path = self.top / 'HANDOFF.md'
        path.write_text('Only at the repository root.')
        self.commit('Unrelated project rooted inside the repository.')
        self.assertIsNone(read())
        self.use_root()
        self.commit('Declare a root project.')
        self.assertEqual(read()['text'], path.read_text())
        manifest = self.folder / 'tuldok.json'
        current = manifest.read_text()
        manifest.write_text(current.replace(self.project_id, 'b' * 32))
        self.assertIsNone(read())
        manifest.write_text(current)
        path.unlink()
        path.symlink_to('project/tuldok.json')
        self.commit('A link cannot supply the handoff.')
        self.assertIsNone(read())
        path.unlink()
        for invalid in (b'\xff', b'\x00', b'text\rrewrite', b'X' * (256 * 1024 + 1)):
            path.write_bytes(invalid)
            self.commit('Invalid handoff bytes.')
            self.assertIn('problem', read())
            self.assertNotIn('text', read())
        path.write_text('Title\n' + replay.FENCE + '\n{}\n```\n')
        self.commit('Invalid embedded receipt.')
        self.assertIn('problem', read())
        self.assertNotIn('final', read())
        self.assertEqual(read()['text'], path.read_text())

    def test_history_and_snapshot_separate_citations_from_ordinary_prose(self):
        (self.top / 'HANDOFF.md').write_text('An earlier run ' + 'e' * 32)
        self.commit('Only a written report.')
        empty = v1.preview(self.folder)
        self.assertEqual(empty['comparisons'], [])
        self.assertIn('No replay receipt found', empty['inventory'])
        self.path.write_text(json.dumps(self.receipt))
        note = self.folder / 'notes/correction.md'
        note.parent.mkdir(exist_ok=True)
        note.write_text(self.study)
        self.commit('Share both a validation decision and a two-panel comparison.')
        with patch.object(folder, 'read_folder', wraps=folder.read_folder) as read, \
                patch.object(integrity, 'verified_files', side_effect=AssertionError), \
                patch.object(replay, 'read_handoff', wraps=replay.read_handoff) as parsed:
            review = v1.preview(self.folder)
        read.assert_called_once()
        self.assertEqual(parsed.call_count, 2)
        self.assertFalse(review['incomplete'])
        self.assertIn('Project at project ·', review['inventory'])
        rows = {r['path']: r for r in review['comparisons']}
        self.assertEqual(set(rows), {'study.json', note.relative_to(self.top).as_posix()})
        self.assertEqual(rows['study.json']['validation'], [FIRST])
        self.assertEqual(rows['study.json']['final'], [LAST])
        self.assertEqual(rows['study.json']['runs'][FIRST]['run'], self.cited)
        self.assertEqual(rows['study.json']['runs'][FIRST]['source'], 'included')
        self.assertEqual(rows[note.relative_to(self.top).as_posix()]['final'], [])
        self.assertIn('PRIVATE', ' '.join(review['warnings']))
        self.assertNotIn('e' * 32, review['inventory'])
        self.assertIn(self.cited, review['inventory'])
        self.assertNotIn(str(self.top), review['inventory'])
        for current in (False, True):
            args = ['preview-export', self.folder] + (['--snapshot'] if current else [])
            expected = v1.preview(self.folder, current_only=current)
            result = run(*args, '--json', database=False)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(json.loads(result.stdout), expected)
            self.assertEqual(run(*args, database=False).stdout.rstrip(), expected['inventory'])
            for row in expected['comparisons']:
                for item in row['runs'].values():
                    self.assertEqual(item['source'], 'omitted' if current else 'included')

    def test_only_regular_committed_blobs_and_valid_coverage_count(self):
        self.path.write_text(json.dumps(self.receipt))
        (self.top / 'copy.md').write_text(replay.block(replay.FENCE, self.receipt))
        (self.top / 'alias.json').symlink_to('study.json')
        (self.top / 'broken.json').write_text(json.dumps(dict(self.receipt, runs={})))
        (self.top / 'foreign.json').write_text(json.dumps(dict(self.receipt, project='other')))
        (self.top / 'bad.md').write_text(replay.FENCE + '\nprivate body\n')
        (self.top / 'unrelated.json').write_text('{"unrelated": "private body"}')
        self.commit('Compare real files, a link and invalid receipts.')
        self.git('update-index', '--assume-unchanged', 'study.json')
        self.path.write_text('private body')
        review = v1.preview(self.folder)
        self.assertEqual({r['path'] for r in review['comparisons']}, {'study.json', 'copy.md'})
        self.assertTrue(review['incomplete'])
        self.assertNotIn('private body', json.dumps(review))
        for name in ('broken.json', 'foreign.json', 'bad.md'):
            self.assertIn(name, ' '.join(review['warnings']))
        self.assertNotIn('unrelated.json', ' '.join(review['warnings']))

    def test_export_refuses_a_table_that_disagrees_with_its_receipt(self):
        self.build_all()
        rule = dict(benchmark='score', subject='zero', metric='error', above=0)
        with v1.Project(self.folder) as client:
            note = client.handoff(['benchmarks/score'], count_above=[rule])
        (self.top / 'HANDOFF.md').write_text(note)
        (self.top / 'edited.md').write_text(note.replace('6/6', '5/6'))
        self.commit('Keep original and disputed counts.')
        review = v1.preview(self.folder)
        self.assertEqual([row['path'] for row in review['comparisons']], ['HANDOFF.md'])
        self.assertTrue(review['incomplete'])
        self.assertIn('edited.md', ' '.join(review['warnings']))

    def test_named_receipt_is_read_once_even_with_a_configured_profile(self):
        self.path.write_text(json.dumps(self.receipt))
        args = ['resume', self.folder, self.path]
        with patch.object(folder, 'read', wraps=folder.read) as reads, \
                patch.object(replay, 'read_handoff', wraps=replay.read_handoff) as parsed, \
                patch.object(folder, 'read_folder', side_effect=AssertionError), \
                patch.object(snapshot, 'head', side_effect=AssertionError), \
                patch.object(integrity, 'verified_files', side_effect=AssertionError), \
                patch('psycopg.connect', side_effect=AssertionError):
            summary = v1.read_receipt(self.folder, self.path)
        self.assertEqual(reads.call_count, 2)
        parsed.assert_called_once()
        self.assertEqual(summary['runs'], self.receipt['runs'])
        self.assertEqual(summary['state'], 'unchecked')
        self.assertNotIn('plan', summary)
        self.assertEqual(json.loads(run(*args, '--summary', '--json').stdout), summary)
        shown = run(*args, '--summary', database=False)
        self.assertEqual(shown.returncode, 0, shown.stderr)
        self.assertIn('unchecked', shown.stdout)
        self.assertIn('Validation · ' + FIRST, shown.stdout)
        self.assertIn('Final · ' + LAST, shown.stdout)
        for row in self.receipt['runs'].values():
            for field in [row['commit'], row['run'], *row['files'].values()]:
                self.assertIn(field, shown.stdout)
        for extra in ([], ['--include-final']):
            missing = run(*args, *extra, database=False)
            self.assertEqual(missing.returncode, 2)
            self.assertEqual(missing.stdout, '')
            self.assertIn(shown.stdout.strip(), missing.stderr)
            self.assertIn('No database is set', missing.stderr)
        for extra in (['--build'], ['--json'], ['--view'], ['--from-plan', '1' * 32]):
            result = run(*args, *extra, database=False)
            self.assertEqual(result.returncode, 2)
            self.assertNotIn(self.cited, result.stdout + result.stderr)
        for extra in (['--build'], ['--include-final'], ['--env', 'A=b'], ['--table', FIRST, 'times']):
            result = run(*args, '--summary', *extra)
            self.assertEqual(result.returncode, 2, result.stderr)
        self.assertEqual(run(*args).returncode, 0)

    def test_named_receipt_handles_notes_and_rejects_incomplete_or_unsafe_inputs(self):
        self.path.write_text(self.study)
        result = v1.read_receipt(self.folder, self.path)
        self.assertEqual(result['validation'], [FIRST])
        self.assertEqual(result['final'], [])
        self.assertEqual(result['prerequisites']['PRIVATE'], 'author')
        self.assertIn('PRIVATE', run('resume', self.folder, self.path, '--summary', database=False).stdout)
        alias = self.top / 'alias.json'
        alias.symlink_to(self.path)
        with self.assertRaises(v1.Error):
            v1.read_receipt(self.folder, alias)
        for bad in (dict(self.receipt, runs={}), dict(self.receipt, project='foreign'),
                    dict(self.receipt, runs={LAST: self.receipt['runs'][LAST]}), 'broken', 'x' * 262145):
            self.path.write_text(json.dumps(bad))
            with self.assertRaises(v1.Error):
                v1.read_receipt(self.folder, self.path)
            failed = run('resume', self.folder, self.path, '--summary', database=False)
            self.assertEqual(failed.returncode, 1)
            self.assertFalse(failed.stdout)
            self.assertNotIn('Traceback', failed.stderr)

    def test_unreachable_source_and_bounded_search(self):
        self.receipt['runs'][FIRST]['commit'] = 'f' * 40
        self.path.write_text(json.dumps(self.receipt))
        self.commit('Reference source outside the history.')
        row, = v1.preview(self.folder)['comparisons']
        self.assertEqual(row['runs'][FIRST]['source'], 'unavailable')
        with patch('tuldok_project.export_evidence.MAX_BYTES', 1):
            review = v1.preview(self.folder)
        self.assertTrue(review['incomplete'])
        self.assertIn('incomplete', review['inventory'])
        self.assertNotIn('No replay receipt found', review['inventory'])
