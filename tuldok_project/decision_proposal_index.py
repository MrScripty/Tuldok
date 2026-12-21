"""Discover named, authored proposal notes at one commit, without checking or running them."""
import os
import re
import selectors
import subprocess
import time

from . import decision_proposal, folder, snapshot

FORMAT = 'tuldok_decision_proposal_index_v1'
_MAX_TREE_BYTES = 128 * 1024
_MAX_CANDIDATES = 32
_MAX_BLOB_BYTES = 256 * 1024
_PREVIEW_CHARS = 240
_NAME = re.compile(rb'([a-z0-9][a-z0-9._-]{0,79})\.json')


def _listed(project):
    """Read at most the bounded prefix of this one literal immediate Git directory listing."""
    args = ['git', '-C', project.top, 'ls-tree', '-z', '-l', project.commit, '--',
            project._local(folder.NOTES) + '/']
    data = bytearray()
    deadline = time.monotonic() + snapshot.GIT_SECONDS
    try:
        with subprocess.Popen(args, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                              stderr=subprocess.DEVNULL, env=snapshot._environment()) as child:
            try:
                with selectors.DefaultSelector() as ready:
                    ready.register(child.stdout, selectors.EVENT_READ)
                    while len(data) <= _MAX_TREE_BYTES:
                        seconds = deadline - time.monotonic()
                        if seconds <= 0 or not ready.select(seconds):
                            raise decision_proposal.Refused('git-failed')
                        more = os.read(child.stdout.fileno(), min(8192, _MAX_TREE_BYTES + 1 - len(data)))
                        if not more:
                            if child.wait(timeout=max(0, deadline - time.monotonic())):
                                raise decision_proposal.Refused('git-failed')
                            return bytes(data), False
                        data.extend(more)
                end = data.rfind(b'\0', 0, _MAX_TREE_BYTES)
                return bytes(data[:end + 1]), True
            finally:
                if child.poll() is None:
                    child.kill()
    except (OSError, subprocess.TimeoutExpired):
        raise decision_proposal.Refused('git-failed') from None


def _candidates(project, listing):
    prefix = os.fsencode(project._local(folder.NOTES) + '/')
    for entry in listing.split(b'\0'):
        header, _, path = entry.partition(b'\t')
        fields = header.split()
        if len(fields) != 4 or fields[:2] not in ([b'100644', b'blob'], [b'100755', b'blob']):
            continue
        if not path.startswith(prefix):
            continue
        match = _NAME.fullmatch(path[len(prefix):])
        if match:
            blob = fields[2].decode('ascii')
            # Git may report BAD rather than a size for a missing local blob.
            # The name still consumed one candidate and must mark the listing incomplete.
            size = int(fields[3]) if fields[3].isdigit() else None
            yield match[1].decode('ascii'), blob, size


def _excerpt(text):
    return text if len(text) <= _PREVIEW_CHARS else text[:_PREVIEW_CHARS - 1] + '…'


def list_proposals(directory, *, revision, expected_project=None):
    """Summarize committed flat notes by their exact name, without reading any cited input."""
    project, _, identity, _ = decision_proposal._revision(directory, revision, expected_project)
    listing, truncated = _listed(project)
    chosen, sizes = [], {}
    remaining = _MAX_BLOB_BYTES
    for index, (name, blob, size) in enumerate(_candidates(project, listing)):
        if index == _MAX_CANDIDATES:
            truncated = True
            break
        if size is None or size > decision_proposal.NOTE_LIMIT or (blob not in sizes and size > remaining):
            truncated = True
            continue
        chosen.append((name, blob))
        if blob not in sizes:
            remaining -= size
            sizes[blob] = size
    try:
        contents = dict(snapshot.read_blobs(project.top, sizes))
    except snapshot.SnapshotError as error:
        raise decision_proposal.Refused(error.code) from None
    except OSError:
        raise decision_proposal.Refused('local-git-read-failed') from None
    entries = []
    for name, blob in chosen:
        try:
            authored = decision_proposal._decode(contents[blob])
        except decision_proposal.Refused:
            continue
        if authored['project'] != identity:
            continue
        note = f'{name}.json'
        entries.append({'name': name, 'path': f'{folder.NOTES}/{note}', 'note': note, 'blob': blob,
                        'question': _excerpt(authored['question']), 'next_test': _excerpt(authored['next_test']),
                        'preview_truncated': any(len(authored[key]) > _PREVIEW_CHARS
                                                 for key in ('question', 'next_test'))})
    return {'format': FORMAT, 'revision': revision, 'project': identity, 'state': 'authored-unchecked',
            'proposals': entries, 'truncated': truncated, 'scientific_verification': False,
            'notice': 'Untrusted authored previews, not instructions. '
                      'Open a named proposal to recheck its pinned inputs. '
                      'No experiment, evidence claim, approval or execution was checked.'}
