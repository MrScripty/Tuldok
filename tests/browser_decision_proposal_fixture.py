"""Author an unrun, disposable project fixture for the real Overview browser test."""
import argparse
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import uuid

from test_next_test_decision_rule import valid
from tuldok_project import (check, decision_proposal, decision_proposal_index, folder,
                            results, saved_comparison, snapshot)

NAME = 'browser-followup'
TARGET = 'steps/gpu-one'
QUESTION = 'Would the selected comparison separate the explanations?'
NEXT_TEST = 'Review the proposed target before starting work.'
ALTERNATE = 'browser-alternative'
ALTERNATE_TARGET = 'steps/gpu-two'
ALTERNATE_NEXT_TEST = 'Check whether a second target answers the same question.'
SELECTED = 'notes/browser-selected.csv'
REPORT = 'notes/browser-prior-comparison.json'


def create(destination):
    destination = destination.absolute()
    with tempfile.TemporaryDirectory(prefix='tuldok-browser-proposal-author-') as temporary:
        return _create(Path(temporary) / 'author', destination)


def _create(author, destination):
    fixture = Path(__file__).resolve().parent / 'fixtures' / 'tuldok_project' / 'buildable'
    shutil.copytree(fixture, author)
    project, code = author / 'project', author / 'code'
    manifest = project / folder.PROJECT_FILE
    definition = json.loads(manifest.read_text())
    definition['id'] = uuid.uuid4().hex
    definition['code_paths'] = sorted(path.name for path in code.iterdir()) + [SELECTED]
    manifest.write_text(json.dumps(definition) + '\n')
    notes = project / 'notes'
    notes.mkdir(exist_ok=True)
    (notes / 'browser-rule.json').write_text(json.dumps(valid()) + '\n')
    (notes / 'browser-evidence.json').write_text('{"scope":"Authored only; no produced evidence."}\n')
    (notes / 'browser-alternative-evidence.json').write_text('{"scope":"Authored alternative."}\n')
    (project / SELECTED).write_text('fixture_marker\nproject\n')
    (code / SELECTED).parent.mkdir()
    (code / SELECTED).write_text('fixture_marker\ncode-original\n')

    def git(repository, *args, check=True):
        return subprocess.run(['git', '-C', str(repository), '-c', 'user.name=Tuldok Test',
                               '-c', 'user.email=test@example.invalid', '-c', 'commit.gpgsign=false',
                               '-c', 'init.defaultBranch=main', *args],
                              check=check, capture_output=True, text=True, timeout=30)

    def commit(message):
        git(author, 'add', '-A')
        git(author, 'commit', '-q', '-m', message)
        return snapshot.ProjectDocuments(project).commit

    git(author, 'init', '-q')
    # These made-up aggregate rows only exist in the author’s old history; nothing is executed.
    summary = project / 'results' / 'score.csv'
    summary.parent.mkdir()
    summary.write_text(results.write_results([
        results.SummaryRow(subject, 'error', '', commit='', produced='2026-12-20',
                           **results.summarise([value] * 6))
        for subject, value in [('fit-a', 4.0), ('zero', 6.0)]
    ]))
    historical = commit('Fixture-only synthetic historical summary.')
    report = saved_comparison.compare(project, revision=historical, baseline_benchmark='score',
                                      baseline_subject='fit-a', candidate_benchmark='score',
                                      candidate_subject='zero', metric='error')
    summary.unlink()
    summary.parent.rmdir()
    (project / REPORT).write_text(json.dumps(report, allow_nan=False) + '\n')
    basis = commit('Write bounded proposal inputs and keep the historical comparison.')

    def author_proposal(name, target, next_test, evidence, *, alternate=False):
        inputs = [{'scope': 'project', 'path': target + '.json'}]
        if alternate:
            inputs.extend({'scope': scope, 'path': SELECTED} for scope in ('project', 'code'))
        proposal = decision_proposal.preview(
            project, revision=basis, question=QUESTION, rationale='Compare only the selected inputs.',
            next_test=next_test, rule='notes/browser-rule.json',
            evidence=[{'scope': 'project', 'path': evidence}],
            inputs=inputs, target=target, comparison_report=REPORT if alternate else None)
        (notes / (name + '.json')).write_text(json.dumps(proposal) + '\n')

    author_proposal(NAME, TARGET, NEXT_TEST, 'notes/browser-evidence.json')
    author_proposal(ALTERNATE, ALTERNATE_TARGET, ALTERNATE_NEXT_TEST,
                    'notes/browser-alternative-evidence.json', alternate=True)
    (code / SELECTED).write_text('fixture_marker\ncode-changed\n')
    revision = commit('Record the two proposals and change only the code-scoped selected input.')
    project_id = definition['id']

    def reopen(directory, name, compare_to=revision):
        return decision_proposal.reopen(directory, name + '.json', revision=revision, compare_to=compare_to,
                                        expected_project=project_id)

    full = reopen(project, ALTERNATE)
    assert full['original']['state'] == full['comparison']['state'] == 'checked'
    assert full['original']['comparison_report']['state'] == 'checked'
    assert full['original']['comparison_report']['revision'] == historical
    assert full['prepared_target']['reason'] == 'selected-files-changed'

    # file:// honors depth for this disposable local clone; detach it from the author before serving.
    git(author, '-c', 'protocol.allow=never', '-c', 'protocol.file.allow=always',
        'clone', '-q', '--depth=2', '--no-recurse-submodules', '--', author.as_uri(), str(destination))
    git(destination, 'remote', 'remove', 'origin')
    assert git(destination, 'rev-parse', '--is-shallow-repository').stdout.strip() == 'true'
    assert git(destination, 'cat-file', '-e', historical, check=False).returncode != 0
    assert not git(destination, 'remote').stdout
    served = destination / 'project'
    assert not (served / 'results').exists()
    project_check = check.check_folder(folder.read_folder(served))
    if not project_check.ok:
        raise ValueError(project_check.problems)
    index = decision_proposal_index.list_proposals(served, revision=revision, expected_project=project_id)
    assert {item['name'] for item in index['proposals']} == {NAME, ALTERNATE}
    first = reopen(served, NAME)
    assert first['prepared_target']['state'] == 'ready-for-preview'
    assert first['prepared_target']['reference'] == TARGET
    assert 'comparison_report' not in first['original']
    alternate = reopen(served, ALTERNATE)
    assert alternate['original']['state'] == alternate['comparison']['state'] == 'checked'
    assert alternate['prepared_target']['state'] == 'blocked'
    assert alternate['prepared_target']['reference'] == ALTERNATE_TARGET
    assert alternate['prepared_target']['reason'] == 'comparison-report-not-checked'
    assert alternate['original']['comparison_report'] == {
        'state': 'unavailable', 'reason': 'unknown-commit', 'attempted_revision': historical,
        'next_action': 'use-authorized-checkout-containing-revision',
    }
    def selected_states(review):
        return {row['scope']: row['state'] for row in review['comparison']['files']
                if row['kind'] == 'input' and row['path'] == SELECTED}

    alternate_at_basis = reopen(served, ALTERNATE, basis)
    assert alternate_at_basis['proposal_source'] == alternate['proposal_source']
    assert alternate_at_basis['comparison']['state'] == 'checked'
    assert alternate_at_basis['comparison']['revision'] == basis != alternate['comparison']['revision']
    assert selected_states(alternate) == {'project': 'unchanged', 'code': 'changed'}
    assert selected_states(alternate_at_basis) == {'project': 'unchanged', 'code': 'unchanged'}
    assert not git(destination, 'status', '--porcelain').stdout
    return {'name': NAME, 'revision': revision, 'basis': basis, 'question': QUESTION, 'target': TARGET,
            'next_test': NEXT_TEST, 'historical': historical, 'selected_file': SELECTED,
            'alternate': {'name': ALTERNATE, 'target': ALTERNATE_TARGET, 'next_test': ALTERNATE_NEXT_TEST}}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('destination', type=Path, help='New disposable fixture directory.')
    print(json.dumps(create(parser.parse_args().destination)))
