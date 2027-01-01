"""Read the recorded restoration chain on the project side, outside the trainer bundle."""
from contextlib import contextmanager
import fcntl

from tuldok_log import checkpoints


@contextmanager
def _selection_root(output):
    with checkpoints._directory(output) as parent, checkpoints._directory(checkpoints._ROOT, parent) as root:
        fcntl.flock(root, fcntl.LOCK_SH | fcntl.LOCK_NB)
        yield root


def _selection_stamp(root, item):
    with checkpoints._directory(checkpoints._slot(item.step), root) as slot, checkpoints._file(slot, checkpoints._STATE) as stream:
        fcntl.flock(stream, fcntl.LOCK_SH | fcntl.LOCK_NB)
        if checkpoints._receipt(slot, item.step) != item:
            raise checkpoints.CheckpointError('Selected checkpoint manifest changed.')
        return checkpoints._check_size(stream, item)


def _read_large(jobs):
    """Each worker reopens its own run. Never pass a borrowed descriptor to a thread."""
    def read(group):
        for row, output, item, stamp in group:
            with checkpoints._audit_result(row), _selection_root(output) as root:
                if _selection_stamp(root, item) != stamp:
                    raise checkpoints.CheckpointError('Checkpoint replaced before verification.')
                checkpoints._audit_state(root, item)
                row['status'] = 'read'

    if len(jobs) < 2:
        read(jobs)
    else:
        with checkpoints._overlap(checkpoints._PARALLEL_BYTES, read, jobs[::2]):
            read(jobs[1::2])


def verify_selections(selections):
    """Check exact recorded saves across runs, with a shared byte budget and no search for other saves.

    Each entry supplies output (None when unavailable), run, step and identity.
    The verified manifest covers its own preceding save. Return results in input order.
    """
    remaining = checkpoints._AUDIT_BYTES
    rows, pending, large = [], [], []
    for choice in selections:
        row = dict(status='unavailable')
        rows.append(row)
        output = choice['output']
        if not output:
            continue
        with checkpoints._audit_result(row):
            with _selection_root(output) as root:
                item = checkpoints._inspect(root, choice['step'])
                if item.run_id != choice['run']:
                    row['status'] = 'wrong-run'
                elif item.identity != choice['identity']:
                    row['status'] = 'wrong-identity'
                elif item.size > remaining:
                    row['status'] = 'over-budget'
                else:
                    remaining -= item.size
                    job = (row, output, item, _selection_stamp(root, item))
                    if checkpoints._can_overlap(item.size):
                        large.append(job)
                    else:
                        checkpoints._audit_state(root, item)
                        row['status'] = 'read'
                    pending.append(job)

    _read_large(large)
    # Reopen by name after the last hash. An earlier slot or its containing
    # output directory could have been replaced during a later read.
    for row, output, item, stamp in pending:
        if row['status'] != 'read':
            continue
        try:
            with _selection_root(output) as root:
                if _selection_stamp(root, item) == stamp:
                    row.update(status='verified', bytes=item.size, manifest_parent=item.parent)
                else:
                    row['status'] = 'invalid'
        except checkpoints.CheckpointError:
            row['status'] = 'invalid'
        except OSError:
            row['status'] = 'unavailable'
    return dict(byte_limit=checkpoints._AUDIT_BYTES, checks=rows)
