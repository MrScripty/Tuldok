"""Read committed experiment reports independently of products or a database."""
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from test_tuldok_project_cli import run
from tuldok_project import case_notes, replay, snapshot, v1


class Reports(unittest.TestCase):
    def setUp(self):
        repo = tempfile.TemporaryDirectory()
        self.addCleanup(repo.cleanup)
        self.root = Path(repo.name)
        self.code = self.root / 'research'
        self.folder = self.code / 'project'
        self.code.mkdir()
        v1.initialize(self.folder, 'Two methods')
        self.git('init', '-q')
        self.git('config', 'user.email', 'example@localhost')
        self.git('config', 'user.name', 'Example')
        for kind in ('steps', 'benchmarks'):
            (self.folder / kind).mkdir(exist_ok=True)

    def git(self, *args):
        return subprocess.check_output(['git', '-C', self.root, *args], text=True).strip()

    def commit(self):
        self.git('add', '-A')
        self.git('commit', '-qm', 'Record the experiment')
        return self.git('rev-parse', 'HEAD')

    def note(self, label, text, kind='steps'):
        item = v1.experiment(self.code, label)
        if kind:
            (self.folder / kind / (item['name'] + '.json')).write_text('{}')
        path = self.code / item['note']
        path.write_bytes(text)
        return path

    def test_only_committed_project_notes_with_one_revision_and_no_product_read(self):
        first = self.note('weight', b'# Validation\n\nOne loss.')
        name = first.parent.name
        (self.folder / 'benchmarks' / (name + '.json')).write_text('{}')
        self.note('unrelated', b'No definition.', None)
        revision = self.commit()
        first.write_text('Local edits.')
        self.note('working', b'Uncommitted.')
        with patch('psycopg.connect', side_effect=AssertionError), \
                patch.object(snapshot, '_repository', wraps=snapshot._repository) as locate, \
                patch.object(snapshot, 'head', wraps=snapshot.head) as head:
            result = v1.read_experiment_notes(self.folder)
            locate.assert_called_once()
            head.assert_called_once()
        self.assertEqual(result, dict(commit=revision, state='unchecked', omitted=0, notes=[
            dict(path='research/' + name + '/README.md', targets=['benchmarks/' + name, 'steps/' + name],
                 text='# Validation\n\nOne loss.')]))
        cli = run('experiment-notes', self.folder, '--json', database=False)
        self.assertEqual(cli.returncode, 0, cli.stderr)
        self.assertEqual(json.loads(cli.stdout), result)
        text = run('experiment-notes', self.folder, database=False).stdout
        self.assertIn(revision, text)
        self.assertIn('unchecked', text)
        self.assertIn('One loss.', text)
        self.assertNotIn('Local edits.', text)

    def study(self, name, target, *, project_id=None, question='Recover two cases?'):
        path = self.folder / 'notes' / (name + '.md')
        path.parent.mkdir(exist_ok=True)
        identity = json.loads((self.folder / 'tuldok.json').read_text())['id']
        citation = target + '#subject' if target.startswith('benchmarks/') else target
        receipt = dict(format='tuldok_replay_v1', project=project_id or identity,
                       validation=[target], final=[], validation_inputs='a' * 64, all_inputs='a' * 64,
                       runs={citation: dict(run='b' * 32, commit='c' * 40, files={'cases': 'f' * 64})})
        fields = dict(question=question, outcome='No gains.', evidence='One loss.',
                      limitation='Validation only.', next_experiment='Inspect the neighborhood.')
        intro = case_notes.study_intro(receipt, fields, 'project', {}, path.name)
        path.write_text('\n'.join(intro + [replay.block(replay.FENCE, receipt)]))
        return path

    def test_overview_matches_a_custom_benchmark_without_discovering_arbitrary_prose(self):
        (self.folder / 'benchmarks/test.json').write_text('{}')
        decision = self.study('validation-case', 'benchmarks/test')
        (decision.parent / 'test.md').write_text('Unrelated private note.')
        (self.code / 'test').mkdir()
        (self.code / 'test/README.md').write_text('Unrelated code.')
        original = decision.read_text()
        revision = self.commit()
        decision.write_text('Working edit.')
        with patch('psycopg.connect', side_effect=AssertionError):
            result = v1.read_experiment_notes(self.folder)
        self.assertEqual(result['commit'], revision)
        self.assertEqual(len(result['notes']), 1)
        note, = result['notes']
        self.assertTrue(note['overview'])
        self.assertEqual(note['targets'], ['benchmarks/test'])
        self.assertEqual(note['study']['state'], 'unchecked')
        self.assertEqual(note['text'], original)
        self.assertEqual(json.loads(run('experiment-notes', self.folder, '--json', database=False).stdout), result)

    def test_custom_overview_needs_a_regular_committed_target_and_a_matching_receipt(self):
        definition = self.folder / 'steps/follow-up.json'
        definition.symlink_to('../tuldok.json')
        decision = self.study('validation-case', 'steps/follow-up')
        self.commit()
        self.assertEqual(v1.read_experiment_notes(self.folder)['notes'], [])
        definition.unlink()
        definition.write_text('{}')
        self.commit()
        self.assertEqual([entry['targets'] for entry in v1.read_experiment_notes(self.folder)['notes']],
                         [['steps/follow-up']])
        valid = decision.read_text()
        foreign = self.study('validation-case', 'steps/follow-up', project_id='b'*32).read_text()
        for content in (foreign, valid.replace('No gains.', 'Wrong.'), 'Free text.', 'x' * 65537):
            decision.write_text(content)
            self.commit()
            self.assertEqual(v1.read_experiment_notes(self.folder)['notes'], [])

    def test_named_study_without_readme_is_committed_and_replayable(self):
        readme = self.note('weight', b'')
        readme.unlink()
        name = readme.parent.name
        target = 'steps/' + name
        path = self.study(name, target)
        original = path.read_text()
        self.commit()
        path.write_text('Local edit.')
        with patch('psycopg.connect', side_effect=AssertionError):
            result = v1.read_experiment_notes(self.folder)
        item, = result['notes']
        self.assertEqual(item['study']['state'], 'unchecked')
        self.assertEqual(item['path'], 'research/project/notes/' + name + '.md')
        self.assertEqual(item['targets'], [target])
        self.assertEqual(item['text'], original)
        self.assertEqual(item['study']['validation'], [target])
        self.assertEqual(item['study']['question'], 'Recover two cases?')
        cli = run('experiment-notes', self.folder, database=False)
        self.assertEqual(cli.returncode, 0, cli.stderr)
        self.assertIn('Recover two cases?', cli.stdout)
        self.assertIn('--check ' + item['study']['checksum'], cli.stdout)
        self.assertNotIn('Local edit.', cli.stdout)
        self.assertEqual(json.loads(run('experiment-notes', self.folder, '--json', database=False).stdout), result)

    def test_committed_decision_and_original_are_choices_for_the_same_experiment(self):
        name = self.note('cadence', b'Controls', 'benchmarks').parent.name
        ref = 'benchmarks/' + name
        author = self.study(name, ref)
        decision = self.study('validation-case', ref, question='Try another cadence?')
        self.study('other', ref)
        original = decision.read_text()
        self.commit()
        decision.write_text('Uncommitted edit')
        with patch.object(snapshot, 'head', wraps=snapshot.head) as head, \
                patch('psycopg.connect', side_effect=AssertionError):
            notes = v1.read_experiment_notes(self.folder)['notes']
            head.assert_called_once()
        studies = [n for n in notes if n.get('study')]
        self.assertEqual([Path(n['path']).name for n in studies], [author.name, decision.name])
        self.assertTrue(studies[-1]['overview'])
        self.assertNotIn('overview', studies[0])
        self.assertEqual(studies[-1]['text'], original)
        self.assertEqual(studies[-1]['targets'], [ref])
        for content in ('Unrelated', self.study('other', 'steps/another').read_text()):
            decision.write_text(content)
            self.commit()
            self.assertEqual(v1.read_experiment_notes(self.folder)['notes'], notes[:-1])

    def test_misplaced_protocol_points_to_the_experiment_note_without_offering_a_check(self):
        readme = self.note('phase', b'', 'benchmarks')
        name = readme.parent.name
        readme.unlink()
        misplaced = self.study(name, 'benchmarks/' + name)
        misplaced.write_text('Proposal only.')
        self.commit()
        item, = v1.read_experiment_notes(self.folder)['notes']
        self.assertIn(name + '/README.md', item['problem'])
        self.assertNotIn('text', item)
        self.assertNotIn('study', item)
        self.assertIn(item['problem'], run('experiment-notes', self.folder, database=False).stdout)
        misplaced.rename(readme)
        self.commit()
        corrected, = v1.read_experiment_notes(self.folder)['notes']
        self.assertEqual(corrected['text'], 'Proposal only.')
        self.assertNotIn('study', corrected)

    def test_wrong_or_damaged_evidence_never_offers_a_check(self):
        for label in ('wrong', 'other', 'broken', 'link', 'valid'):
            readme = self.note(label, b'Author text', 'benchmarks')
            name = readme.parent.name
            target = 'benchmarks/' + name
            study = self.study(name, 'steps/' + name if label == 'wrong' else target,
                               project_id='b' * 32 if label == 'other' else None)
            if label == 'broken':
                study.write_text(study.read_text().replace('No gains.', 'Two gains.'))
            if label == 'link':
                study.unlink()
                study.symlink_to(readme)
        self.commit()
        items = v1.read_experiment_notes(self.folder)['notes']
        self.assertEqual(sum(item.get('text') == 'Author text' for item in items), 5)
        self.assertEqual(sum('problem' in item for item in items), 3)
        self.assertEqual(sum('study' in item for item in items), 1)
        self.assertTrue(all('text' not in item for item in items if 'problem' in item))
        self.assertIn('exp_valid_', next(item['path'] for item in items if 'study' in item))

    def test_commit_moves_after_selection(self):
        path = self.note('quarter', b'First', 'benchmarks')
        revision = self.commit()

        def move(_):
            path.write_text('Second')
            self.commit()
            return revision

        with patch.object(snapshot, 'head', side_effect=move):
            result = v1.read_experiment_notes(self.folder)
        self.assertEqual(result['commit'], revision)
        self.assertEqual(result['notes'][0]['text'], 'First')
        self.assertEqual(v1.read_experiment_notes(self.folder)['notes'][0]['text'], 'Second')

    def test_irregular_and_unreadable_reports_do_not_hide_other_results(self):
        self.note('large', b'a' * (65536 + 1))
        self.note('bad', b'bad\x1b[31m')
        self.note('binary', b'\xff')
        good = self.note('ok', b'Read me.')
        link = self.note('link', b'')
        link.unlink()
        link.symlink_to(good)
        other = self.note('other', b'No regular definition.')
        definition = self.folder / 'steps' / (other.parent.name + '.json')
        definition.unlink()
        definition.symlink_to(good)
        self.commit()
        notes = v1.read_experiment_notes(self.folder)['notes']
        self.assertEqual(len(notes), 4)
        self.assertEqual(sum('problem' in entry for entry in notes), 3)
        self.assertEqual([entry['text'] for entry in notes if 'text' in entry], ['Read me.'])

    def test_limits_count_repeated_content_against_the_response_budget(self):
        for i in range(34):
            self.note('n' + str(i), b'a' * 65536)
        self.commit()
        result = v1.read_experiment_notes(self.folder)
        self.assertEqual(len(result['notes']), 32)
        self.assertEqual(result['omitted'], 2)
        self.assertEqual(sum('text' in entry for entry in result['notes']), 4)

    def test_named_reports_keep_priority_over_a_custom_overview(self):
        for i in range(32):
            self.note('n' + str(i), b'Report')
        (self.folder / 'benchmarks/test.json').write_text('{}')
        self.study('validation-case', 'benchmarks/test')
        self.commit()
        result = v1.read_experiment_notes(self.folder)
        self.assertEqual(result['omitted'], 1)
        self.assertEqual([item['text'] for item in result['notes']], ['Report'] * 32)

    def test_project_identity_and_empty_checkout(self):
        self.commit()
        self.assertEqual(v1.read_experiment_notes(self.folder)['notes'], [])
        manifest = self.folder / 'tuldok.json'
        manifest.write_text(json.dumps(dict(json.loads(manifest.read_text()), id='b' * 32)))
        with self.assertRaises(v1.Error):
            v1.read_experiment_notes(self.folder)
