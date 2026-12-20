"""Author an unrun, disposable project fixture for the real Overview browser test."""
import argparse
import json
from pathlib import Path
import shutil
import subprocess
import uuid

from test_next_test_decision_rule import valid
from tuldok_project import check, decision_proposal, decision_proposal_index, folder, snapshot

NAME = 'browser-followup'
TARGET = 'steps/gpu-one'
QUESTION = 'Would the selected comparison separate the explanations?'


def create(destination):
    fixture = Path(__file__).resolve().parent / 'fixtures' / 'tuldok_project' / 'buildable'
    shutil.copytree(fixture, destination)
    project = destination / 'project'
    manifest = project / folder.PROJECT_FILE
    definition = json.loads(manifest.read_text())
    definition['id'] = uuid.uuid4().hex
    manifest.write_text(json.dumps(definition) + '\n')
    notes = project / 'notes'
    notes.mkdir(exist_ok=True)
    (notes / 'browser-rule.json').write_text(json.dumps(valid()) + '\n')
    (notes / 'browser-evidence.json').write_text('{"scope":"Authored only; no produced evidence."}\n')

    def git(*args):
        return subprocess.run(['git', '-C', str(destination), '-c', 'user.name=Tuldok Test',
                               '-c', 'user.email=test@example.invalid', '-c', 'commit.gpgsign=false',
                               '-c', 'init.defaultBranch=main', *args],
                              check=True, capture_output=True, text=True, timeout=30)

    def commit(message):
        git('add', '-A')
        git('commit', '-q', '-m', message)
        return snapshot.ProjectDocuments(project).commit

    git('init', '-q')
    basis = commit('Write bounded proposal inputs.')
    proposal = decision_proposal.preview(
        project, revision=basis, question=QUESTION, rationale='Compare only the selected inputs.',
        next_test='Review the proposed target before starting work.', rule='notes/browser-rule.json',
        evidence=[{'scope': 'project', 'path': 'notes/browser-evidence.json'}],
        inputs=[{'scope': 'project', 'path': TARGET + '.json'}], target=TARGET)
    (notes / (NAME + '.json')).write_text(json.dumps(proposal) + '\n')
    revision = commit('Record the authored proposal without running it.')
    project_check = check.check_folder(folder.read_folder(project))
    if not project_check.ok:
        raise ValueError(project_check.problems)
    index = decision_proposal_index.list_proposals(project, revision=revision, expected_project=definition['id'])
    reviewed = decision_proposal.reopen(project, NAME + '.json', revision=revision, compare_to=revision,
                                       expected_project=definition['id'])
    assert len(index['proposals']) == 1 and index['proposals'][0]['name'] == NAME
    assert reviewed['prepared_target']['state'] == 'ready-for-preview'
    assert not git('status', '--porcelain').stdout
    return {'name': NAME, 'revision': revision, 'basis': basis, 'question': QUESTION, 'target': TARGET}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('destination', type=Path, help='New disposable fixture directory.')
    print(json.dumps(create(parser.parse_args().destination)))
