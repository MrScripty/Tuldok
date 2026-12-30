"""Handle an opt-in stop independently of the launcher's immediate cancel flag."""
from dataclasses import replace
import os

from tuldok_log import checkpoint_stop as protocol, checkpoints

from . import documents, folder
from .errors import ProjectError


def _eligible(row):
    return (row['state'] == 'running' and not row['scratch'] and row['commit']
            and row['reference'].startswith('recipes/') and row.get('builder_alive', True))


def status(row):
    """Inspect registration without creating a request. Only the final outcome verifies a save."""
    if not _eligible(row) or not row['directory']:
        return None
    try:
        directory = os.open(row['directory'], folder.DIRECTORY_FLAGS)
        try:
            if folder.read(directory, protocol.READY, 32) != row['id'].encode('ascii'):
                return None
            try:
                folder.read(directory, protocol.REQUEST, 0)
            except folder.Missing:
                return 'ready'
            return 'requested'
        finally:
            os.close(directory)
    except (OSError, folder.Unsafe):
        return None


def request(row):
    if not _eligible(row):
        raise ProjectError('Choose a running, committed recipe that supports checkpoint stops.', 'invalid')
    already = request_registered(row['directory'], row['id'])
    return dict(id=row['id'], reference=row['reference'], subject=row['subject'], state=row['state'],
                checkpoint_requested=True, already_asked=already)


def request_registered(path, run_id):
    """Place one request for this registered attempt. Return whether one was already pending."""
    try:
        directory = os.open(path, folder.DIRECTORY_FLAGS)
        try:
            if folder.read(directory, protocol.READY, 32) != run_id.encode('ascii'):
                raise ProjectError('The checkpoint stop registration belongs to another run.', 'stale')
            already = False
            try:
                os.close(os.open(protocol.REQUEST, os.O_CREAT | os.O_EXCL | os.O_WRONLY | os.O_NOFOLLOW,
                                 0o600, dir_fd=directory))
            except FileExistsError:
                folder.read(directory, protocol.REQUEST, 0)
                already = True
        finally:
            os.close(directory)
    except folder.Missing as exc:
        raise ProjectError('This trainer has not registered for checkpoint stops. Check startup or use ordinary '
                           'cancel to stop immediately.', 'invalid') from exc
    except (OSError, folder.Unsafe) as exc:
        raise ProjectError(f'Cannot request a checkpoint stop. {exc}', 'invalid') from exc
    return already


def check_exit(outcome, directory, output, run_id, *, disk_bytes):
    """After process cleanup, verify an acknowledged stop before recording cancellation."""
    if (outcome.state != 'failed' or outcome.exit_status != protocol.EXIT_STATUS
            or not os.path.lexists(os.path.join(directory, protocol.REQUEST))):
        return outcome
    if outcome.bytes > disk_bytes:
        return replace(outcome, state='over-disk', problem=None)
    try:
        root = os.open(directory, folder.DIRECTORY_FLAGS)
        try:
            folder.read(root, protocol.REQUEST, 0)
            receipt = documents.decode(folder.read(root, protocol.RECEIPT, 256))
        finally:
            os.close(root)
        item = checkpoints.inspect_checkpoint(output, receipt.get('step'))
        if item.run_id != run_id or receipt.get('identity') != item.identity:
            raise ValueError('Checkpoint identity or run changed.')
        with checkpoints.open_checkpoint(output, item.step, identity=item.identity, compatibility=item.compatibility):
            pass
    except (OSError, folder.Unsafe, ValueError, checkpoints.CheckpointError) as exc:
        return replace(outcome, problem=f'Could not verify the requested checkpoint stop. {exc}')
    return replace(outcome, state='cancelled', problem=f'Verified the requested checkpoint at step {item.step}.')
