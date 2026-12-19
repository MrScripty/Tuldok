"""Mechanical continuity fixture checks; no agents or research workloads."""
import json
import re
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from tuldok_project import documents, saved_comparison, snapshot

ROOT = Path(__file__).resolve().parents[1]
PACKET = Path('docs/plans/cold-handoff/packet')
PROJECT = PACKET / 'project'


def git(repo, *args):
    return subprocess.check_output(['git', '-C', str(repo), *args], text=True).strip()


class ColdHandoffFixtureTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # A checkout may intentionally have depth 1. Never fetch or repin the
        # public fixture: reconstruct a separate, disclosed mechanical history.
        temporary = tempfile.TemporaryDirectory()
        cls.addClassCleanup(temporary.cleanup)
        cls.history = Path(temporary.name) / 'synthetic-history'
        cls.history.mkdir()
        git(cls.history, 'init', '-q')
        git(cls.history, 'config', 'user.name', 'MrScripty')
        git(cls.history, 'config', 'user.email', 'MrScripty@users.noreply.github.com')

        def commit(message):
            git(cls.history, 'add', '.')
            git(cls.history, '-c', 'commit.gpgsign=false', '-c', 'core.hooksPath=/dev/null',
                'commit', '-q', '--allow-empty', '-m', message)
            return git(cls.history, 'rev-parse', 'HEAD')

        cls.base = commit('Test-only local base; not the original participant history')
        # Exact committed source bytes, independent of dirty working files.
        files = ('tuldok.json', 'benchmarks/archived-cold.json',
                 'benchmarks/archived-warm.json', 'datasets/requests.json',
                 'recipes/baseline.json', 'recipes/parser.json',
                 'results/archived-cold.csv', 'results/archived-warm.csv', 'notes/methods.md')
        for name in files:
            relative = PROJECT / name
            target = cls.history / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(subprocess.check_output(
                ['git', '-C', str(ROOT), 'show', 'HEAD:' + relative.as_posix()]))
        cls.evidence = commit('Test-only exact synthetic evidence bytes')
        report = cls.history / PACKET / 'evidence/comparison.json'
        report.parent.mkdir(parents=True)
        result = subprocess.run(
            [sys.executable, '-B', '-m', 'tuldok_project', 'compare-saved-evidence',
             str(cls.history / PROJECT), '--revision', cls.evidence,
             '--baseline-benchmark', 'archived-cold', '--baseline-subject', 'baseline',
             '--candidate-benchmark', 'archived-warm', '--candidate-subject', 'parser',
             '--metric', 'latency_ms', '--save-review', str(report), '--json'],
            cwd=ROOT, capture_output=True, text=True)
        if result.returncode:
            raise AssertionError(result.stderr)
        cls.reconstructed = json.loads(report.read_text())
        cls.public_report = json.loads(subprocess.check_output(
            ['git', '-C', str(ROOT), 'show', 'HEAD:' + (PACKET / 'evidence/comparison.json').as_posix()],
            text=True))
        commit('Test-only generated report; original handoffs and trials untouched')

    def test_reconstructed_report_preserves_every_public_value_except_revision(self):
        reconstructed, public = self.reconstructed.copy(), self.public_report.copy()
        self.assertEqual(reconstructed.pop('revision'), self.evidence)
        self.assertNotEqual(self.evidence, public.pop('revision'))
        self.assertEqual(reconstructed, public)  # Includes exact seven blob citations.

    def test_original_public_pin_rechecks_or_explicitly_refuses_missing_history(self):
        report = ROOT / PACKET / 'evidence/comparison.json'
        revision = self.public_report['revision']
        available = subprocess.run(['git', '-C', str(ROOT), 'cat-file', '-e', revision + '^{commit}'],
                                   capture_output=True).returncode == 0
        original = report.read_bytes()
        if available:
            self.assertEqual(saved_comparison.check_review(ROOT / PROJECT, report), self.public_report)
        else:
            self.assertEqual(git(ROOT, 'rev-parse', '--is-shallow-repository'), 'true',
                             'A full fixture checkout must retain its original public evidence pin.')
            # This is a tested refusal, NOT an original-history verification.
            with self.assertRaises(snapshot.SnapshotError) as refused:
                saved_comparison.check_review(ROOT / PROJECT, report)
            self.assertEqual(refused.exception.code, 'unknown-commit')
        self.assertEqual(report.read_bytes(), original)

    def test_project_definitions_and_equal_fact_handoffs(self):
        p = ROOT / PACKET
        for f in (p / 'project').rglob('*.json'):
            value = json.loads(f.read_text())
            kind = 'project' if f.name == 'tuldok.json' else value['kind']
            self.assertFalse([x for x in documents.schema_problems(kind, value) if x.severity == 'error'], f)
        fields = json.loads((p / 'handoff.json').read_text())
        sections = (p / 'handoff.md').read_text().split('\n\n')[1:]
        rendered = dict((sections[i].removeprefix('## '), sections[i + 1].strip())
                        for i in range(0, len(sections), 2))
        self.assertEqual(fields, rendered)
        report = json.loads((p / 'evidence/comparison.json').read_text())
        self.assertIn(report['revision'], fields['evidence'])
        self.assertIn('synthetic', fields['qualification'])
        self.assertLess(max(len((p / f).read_bytes()) for f in ('handoff.md', 'handoff.json')), 3500)

    def test_decision_note_links_resolve_from_the_note(self):
        packet = ROOT / PACKET
        note = packet / 'project/notes/decisions.md'
        links = re.findall(r'\[[^\]]+\]\(([^)]+)\)', note.read_text())
        self.assertEqual([(note.parent / link).resolve() for link in links],
                         [packet / 'evidence/comparison.json', packet / 'project/notes/methods.md'])
        self.assertTrue(all((note.parent / link).is_file() for link in links))

    def test_reconstructed_report_rechecks_and_no_matched_claim(self):
        p = self.history / PACKET
        r = saved_comparison.check_review(self.history / PROJECT, p / 'evidence/comparison.json')
        self.assertEqual([r[x]['summary']['statistics']['median'] for x in ('baseline','candidate')], [12.0,9.0])
        self.assertEqual(r['metric'], 'latency_ms')
        self.assertEqual(r['candidate']['metric']['units'], 'ms/request')
        self.assertEqual(r['pairing']['state'], 'unavailable')
        self.assertEqual(r['baseline']['summary']['producer_binding'], 'unbound')
        self.assertEqual(r['candidate']['summary']['producer_binding'], 'unbound')
        self.assertFalse((ROOT / PROJECT / 'results/matched.csv').exists())

    def test_fresh_clone_cli_integrity_and_tampered_refusal(self):
        with tempfile.TemporaryDirectory() as temp:
            clone = Path(temp) / 'moved-clone'
            subprocess.run(['git', 'clone', '-q', '--no-local', str(self.history), str(clone)], check=True)
            project, report = clone / PROJECT, clone / PACKET / 'evidence/comparison.json'
            (project / 'results/archived-cold.csv').write_text('dirty,ignored\n')
            original = report.read_bytes()
            args = [sys.executable, '-B', '-m', 'tuldok_project', 'compare-saved-evidence', str(project),
                    '--check-review', str(report), '--json']
            result = subprocess.run(args, cwd=ROOT, capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(json.loads(result.stdout)['baseline']['summary']['statistics']['median'],12.0)
            self.assertEqual(original, report.read_bytes())
            changed = json.loads(original)
            changed['candidate']['summary']['statistics']['median'] = 8.0
            report.write_text(json.dumps(changed))
            failure = subprocess.run(args, cwd=ROOT, capture_output=True, text=True)
            self.assertEqual(failure.returncode, 1)
            self.assertIn('error', json.loads(failure.stdout))
            self.assertNotIn('Traceback', failure.stderr)

    def test_two_commit_bundle_from_local_base_rechecks(self):
        # No remote fetch or download. Bundle has a documented local base prerequisite.
        with tempfile.TemporaryDirectory() as temp:
            recipient, bundle = Path(temp) / 'recipient', Path(temp) / 'fixture.bundle'
            base = self.base
            subprocess.run(['git','-C',str(self.history),'bundle','create',str(bundle),'HEAD','^'+base],
                           check=True, capture_output=True)
            recipient.mkdir()
            subprocess.run(['git','-C',str(recipient),'init','-q'],check=True)
            missing = subprocess.run(['git','-C',str(recipient),'bundle','verify',str(bundle)],
                                     capture_output=True, text=True)
            self.assertNotEqual(missing.returncode, 0)
            subprocess.run(['git','-C',str(recipient),'fetch','-q',str(self.history),base+':refs/heads/fixture-base'],check=True)
            subprocess.run(['git','-C',str(recipient),'fetch','-q',str(bundle),'HEAD'],check=True)
            subprocess.run(['git','-C',str(recipient),'checkout','-q','--detach','FETCH_HEAD'],check=True)
            report = recipient / PACKET / 'evidence/comparison.json'
            checked = saved_comparison.check_review(recipient / PROJECT,report)
            self.assertEqual(checked['revision'],json.loads(report.read_text())['revision'])
            self.assertEqual(git(recipient,'status','--porcelain'),'')

    def test_depth_one_clone_explicitly_refuses_unavailable_evidence(self):
        with tempfile.TemporaryDirectory() as temp:
            clone = Path(temp) / 'shallow'
            # file:// makes Git honor depth even for a local, offline source.
            subprocess.run(['git', 'clone', '-q', '--depth=1', self.history.as_uri(), str(clone)],
                           check=True)
            self.assertEqual(git(clone, 'rev-parse', '--is-shallow-repository'), 'true')
            self.assertNotEqual(subprocess.run(
                ['git', '-C', str(clone), 'cat-file', '-e', self.evidence + '^{commit}'],
                capture_output=True).returncode, 0)
            report = clone / PACKET / 'evidence/comparison.json'
            original = report.read_bytes()
            result = subprocess.run(
                [sys.executable, '-B', '-m', 'tuldok_project', 'compare-saved-evidence',
                 str(clone / PROJECT), '--check-review', str(report), '--json'],
                cwd=ROOT, capture_output=True, text=True)
            self.assertEqual(result.returncode, 1)
            self.assertEqual(json.loads(result.stdout), {'error': {
                'code': 'unknown-commit', 'next_action': 'use-checkout-containing-revision'}})
            self.assertNotIn('Traceback', result.stderr)
            self.assertEqual(report.read_bytes(), original)


if __name__ == '__main__':
    unittest.main()
