"""Mechanical continuity fixture checks; no agents or research workloads."""
import json
import re
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from tuldok_project import documents, saved_comparison

ROOT = Path(__file__).resolve().parents[1]
PACKET = Path('docs/plans/cold-handoff/packet')
PROJECT = PACKET / 'project'


def git(repo, *args):
    return subprocess.check_output(['git', '-C', str(repo), *args], text=True).strip()


class ColdHandoffFixtureTests(unittest.TestCase):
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

    def test_existing_report_rechecks_and_no_matched_claim(self):
        p = ROOT / PACKET
        r = saved_comparison.check_review(ROOT / PROJECT, p / 'evidence/comparison.json')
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
            subprocess.run(['git', 'clone', '-q', '--no-local', str(ROOT), str(clone)], check=True)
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
            evidence = json.loads((ROOT / PACKET / 'evidence/comparison.json').read_text())['revision']
            base = git(ROOT, 'rev-parse', evidence + '^')
            subprocess.run(['git','-C',str(ROOT),'bundle','create',str(bundle),'HEAD','^'+base],
                           check=True, capture_output=True)
            recipient.mkdir()
            subprocess.run(['git','-C',str(recipient),'init','-q'],check=True)
            subprocess.run(['git','-C',str(recipient),'fetch','-q','--update-shallow',str(ROOT),base+':refs/heads/fixture-base'],check=True)
            subprocess.run(['git','-C',str(recipient),'fetch','-q',str(bundle),'HEAD'],check=True)
            subprocess.run(['git','-C',str(recipient),'checkout','-q','--detach','FETCH_HEAD'],check=True)
            report = recipient / PACKET / 'evidence/comparison.json'
            checked = saved_comparison.check_review(recipient / PROJECT,report)
            self.assertEqual(checked['revision'],json.loads(report.read_text())['revision'])
            self.assertEqual(git(recipient,'status','--porcelain'),'')


if __name__ == '__main__':
    unittest.main()
