"""Durable, explicit continuation for trainers writing to a local Linux output directory.

The trainer supplies a binary stream writer and a compatibility key. Only the
trainer interprets the bytes. Directory-relative operations never follow a
link in a checkpoint. The output is owned by the training process, as for
Logger. A slot cannot be overwritten. Optional retention applies only to
checkpoints published by one writer during its current attempt.
"""
from collections import deque
from contextlib import ExitStack, contextmanager
from dataclasses import asdict, dataclass, field
import fcntl
import hashlib
from itertools import islice
import json
import os
import re
import shutil
import stat
import threading
import uuid

from . import work

__all__ = ['Checkpoint', 'CheckpointWriter', 'CheckpointError', 'PublicationUncertain',
           'RetentionError', 'UnsupportedCheckpoint', 'publish', 'discover', 'inspect_checkpoint',
           'open_checkpoint', 'stage_checkpoint', 'verify_recent', 'verify_selections']


_ROOT = 'checkpoints-v1'
_FORMAT = 'tuldok_checkpoint_v1'
_MEASURED = 'tuldok_checkpoint_work_v1'
_STATE = 'state'
_MAX_MANIFEST = 8192
_MAX_ENTRIES = 10_000
_AUDIT_BYTES = 8 << 30
_AUDIT_STEPS = 8
_DIGEST = re.compile('[0-9a-f]{64}')
_DIRECTORY = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW


class CheckpointError(ValueError):
    """The requested state cannot be used for continuation."""

    step: int | None = None


class UnsupportedCheckpoint(CheckpointError):
    """The manifest version is outside the supported checkpoint contract."""


class PublicationUncertain(OSError):
    """A complete checkpoint became visible but syncing its directory failed."""


class RetentionError(OSError):
    """The newest save succeeded. Inspect the older state before retrying retention."""

    def __init__(self, published, failed, problem):
        self.published = published
        super().__init__(f'Step {published.step} was saved. Could not finish retiring step {failed.step}. {problem}')


def _slot(step):
    if type(step) is not int or not 0 <= step < 2 ** 63:
        raise CheckpointError('Use a nonnegative integer step below 2**63.')
    return f'step-{step}'


def _validate_key(key):
    if not isinstance(key, str) or not key.strip() or len(key) > 512 or not key.isprintable():
        raise CheckpointError('Supply a printable compatibility key of 1 to 512 characters.')


def _encode_window(window, step):
    """Freeze the measured prefix before the trainer's serialization callback."""
    try:
        schedule = work.recovery_schedule(window, prefix=True)
    except ValueError as exc:
        raise CheckpointError(f'Invalid checkpoint measurement. {exc}') from exc
    if schedule:
        warmup = window['training']['warmup_steps']
        start = step - warmup - window['steps']
        expected = window.get('stop_step', step)
        if (step != expected or start < 0 or (start and warmup)
                or (start + warmup) % schedule[0] != window['phases']['checkpoint']['offset']):
            raise CheckpointError('The checkpoint step is off schedule or disagrees with the measured prefix.')
    return json.dumps(window, sort_keys=True, separators=(',', ':'))


@dataclass(frozen=True)
class Checkpoint:
    """A manifest. Discovery validates metadata. open_checkpoint also verifies every byte."""
    step: int
    size: int
    sha256: str
    compatibility: str
    run_id: str | None
    parent: str | None
    _window_json: str | None = field(default=None, kw_only=True, repr=False)

    def __post_init__(self):
        _slot(self.step)
        _validate_key(self.compatibility)
        if type(self.size) is not int or not 0 < self.size < 2 ** 63:
            raise CheckpointError('A checkpoint must contain a nonempty state file.')
        for value in [self.sha256] + ([] if self.parent is None else [self.parent]):
            if not isinstance(value, str) or not _DIGEST.fullmatch(value):
                raise CheckpointError('Invalid checkpoint digest.')
        if self.run_id is not None and (not isinstance(self.run_id, str)
                                       or not re.fullmatch('[a-zA-Z0-9][a-zA-Z0-9._-]{0,127}', self.run_id)):
            raise CheckpointError('Invalid training run identifier.')

    @property
    def path(self):
        return f'{_ROOT}/{_slot(self.step)}/{_STATE}'

    @property
    def window(self):
        """Return a fresh copy of the saved measurement for this attempt, if supplied."""
        return None if self._window_json is None else json.loads(self._window_json)

    def _manifest(self):
        fields = asdict(self)
        fields['format'] = _FORMAT
        if fields.pop('_window_json') is not None:
            fields.update(format=_MEASURED, window=self.window)
        return (json.dumps(fields, sort_keys=True, separators=(',', ':'))
                + '\n').encode('ascii')

    @property
    def identity(self):
        return hashlib.sha256(self._manifest()).hexdigest()


@contextmanager
def _directory(name, parent=None):
    fd = os.open(name, _DIRECTORY, dir_fd=parent)
    try:
        yield fd
    finally:
        os.close(fd)


def _file(directory, name, *, create=False):
    flags = (os.O_RDWR | os.O_CREAT | os.O_EXCL) if create else os.O_RDONLY
    fd = os.open(name, flags | os.O_NOFOLLOW | os.O_NONBLOCK, 0o600, dir_fd=directory)
    info = os.fstat(fd)
    if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
        os.close(fd)
        raise CheckpointError(f'Expected a private regular checkpoint file for {name}.')
    return os.fdopen(fd, 'w+b' if create else 'rb')


def _receipt(directory, step):
    with os.scandir(directory) as entries:
        files = [entry.name for entry in islice(entries, 3)]
    names = [name for name in files if re.fullmatch(r'[0-9a-f]{64}\.json', name)]
    if len(names) != 1 or len(files) != 2 or _STATE not in files:
        raise CheckpointError(f'Incomplete or unexpected files for checkpoint step {step}.')
    with _file(directory, names[0]) as stream:
        data = stream.read(_MAX_MANIFEST + 1)
    if len(data) > _MAX_MANIFEST or hashlib.sha256(data).hexdigest() + '.json' != names[0]:
        raise CheckpointError(f'Invalid manifest digest at step {step}.')
    try:
        fields = json.loads(data)
        if not isinstance(fields, dict) or not isinstance(fields.get('format'), str):
            raise CheckpointError('Missing checkpoint format.')
        version = fields.pop('format')
        if version == _MEASURED:
            window = _encode_window(fields.pop('window', None), step)
        elif version == _FORMAT:
            window = None
        else:
            raise UnsupportedCheckpoint('Unsupported checkpoint format.')
        item = Checkpoint(**fields, _window_json=window)
    except UnsupportedCheckpoint:
        raise
    except (TypeError, ValueError, RecursionError) as exc:
        raise CheckpointError(f'Invalid checkpoint manifest at step {step}: {exc}') from exc
    if item.step != step or data != item._manifest():
        raise CheckpointError(f'Checkpoint manifest does not match its slot at step {step}.')
    return item


def _stamp(stream):
    info = os.fstat(stream.fileno())
    return info.st_dev, info.st_ino, info.st_mtime_ns, info.st_ctime_ns, info.st_size


def _check_size(stream, item):
    stamp = _stamp(stream)
    if stamp[-1] != item.size:
        raise CheckpointError(f'Checkpoint size changed at step {item.step}.')
    return stamp


def _inspect(root, step):
    with _directory(_slot(step), root) as slot:
        try:
            item = _receipt(slot, step)
            with _file(slot, _STATE) as stream:
                _check_size(stream, item)
            return item
        except CheckpointError as exc:
            # Only the validated slot identifies this step. The manifest may be unreadable.
            exc.step = step
            raise


def inspect_checkpoint(output, step):
    """Inspect one step independently, even if another step has damaged metadata."""
    with _directory(output) as parent, _directory(_ROOT, parent) as root:
        fcntl.flock(root, fcntl.LOCK_SH)
        return _inspect(root, step)


@contextmanager
def _inventory(output):
    """Hold a shared root lock while inspecting a bounded set of published slots."""
    steps = []
    unpublished = 0
    with _directory(output) as parent:
        try:
            os.stat(_ROOT, dir_fd=parent, follow_symlinks=False)
        except FileNotFoundError:
            yield None, steps, unpublished
            return
        with _directory(_ROOT, parent) as root, os.scandir(root) as entries:
            fcntl.flock(root, fcntl.LOCK_SH | fcntl.LOCK_NB)
            for index, entry in enumerate(entries):
                if index >= _MAX_ENTRIES:
                    raise CheckpointError('Too many checkpoint entries. Inspect a specific step instead.')
                name = entry.name
                if private := re.fullmatch(r'\.(writing|retiring)-[0-9a-f]{32}', name):
                    if private[1] == 'writing':
                        unpublished += 1
                    continue
                if not re.fullmatch('step-(0|[1-9][0-9]{0,18})', name):
                    raise CheckpointError(f'Unrecognized checkpoint slot {name!r}.')
                step = int(name[5:])
                _slot(step)
                steps.append(step)
            yield root, sorted(steps), unpublished


def discover(output):
    """List published receipts by step. Fail visibly on damaged metadata. Staging is private."""
    with _inventory(output) as (root, steps, _):
        return tuple(_inspect(root, step) for step in steps)


def _audit_state(root, item):
    # Even a file growing while we read it cannot exceed its charged byte count.
    with _directory(_slot(item.step), root) as slot, _file(slot, _STATE) as stream:
        fcntl.flock(stream, fcntl.LOCK_SH | fcntl.LOCK_NB)
        before = _check_size(stream, item)
        digest = hashlib.sha256()
        offset = 0
        while offset < item.size:
            data = os.pread(stream.fileno(), min(item.size - offset, 1 << 20), offset)
            if not data:
                raise CheckpointError('Truncated checkpoint.')
            digest.update(data)
            offset += len(data)
        if digest.hexdigest() != item.sha256 or _stamp(stream) != before:
            raise CheckpointError('Checkpoint state changed.')
        with _directory(_slot(item.step), root) as current, _file(current, _STATE) as now:
            if _receipt(current, item.step) != item or _stamp(now) != before:
                raise CheckpointError('Checkpoint replaced during verification.')


def verify_recent(output, run_id):
    """Check payloads in a stopped run. No trainer loads, writes or automatic fallback."""
    if not isinstance(run_id, str) or not run_id:
        raise CheckpointError('Supply the recorded run identifier.')
    rows = []
    remaining = _AUDIT_BYTES
    with _inventory(output) as (root, steps, unpublished):
        for step in reversed(steps[-_AUDIT_STEPS:]):
            row = dict(step=step)
            rows.append(row)
            try:
                item = _inspect(root, step)
                if item.run_id != run_id:
                    row['status'] = 'wrong-run'
                elif item.size > remaining:
                    row['status'] = 'over-budget'
                else:
                    remaining -= item.size
                    _audit_state(root, item)
                    row.update(status='verified', identity=item.identity, bytes=item.size)
            except UnsupportedCheckpoint:
                row['status'] = 'unsupported'
            except CheckpointError:
                row['status'] = 'invalid'
            except OSError:
                row['status'] = 'unavailable'
    omitted = len(steps) - len(rows)
    status = 'verified' if rows else 'empty'
    if omitted or any(row['status'] != 'verified' for row in rows):
        status = 'incomplete'
    return dict(format='tuldok_checkpoint_check_v1', run=run_id, status=status, count=len(steps),
                omitted=omitted, unpublished_writes=unpublished, byte_limit=_AUDIT_BYTES, checkpoints=rows)


@contextmanager
def _selection_root(output):
    with _directory(output) as parent, _directory(_ROOT, parent) as root:
        fcntl.flock(root, fcntl.LOCK_SH | fcntl.LOCK_NB)
        yield root


def _selection_stamp(root, item):
    with _directory(_slot(item.step), root) as slot, _file(slot, _STATE) as stream:
        fcntl.flock(stream, fcntl.LOCK_SH | fcntl.LOCK_NB)
        if _receipt(slot, item.step) != item:
            raise CheckpointError('Selected checkpoint manifest changed.')
        return _check_size(stream, item)


def verify_selections(selections):
    """Check exact recorded saves across runs, with a shared byte budget and no search for other saves.

    Each entry supplies output (None when unavailable), run, step and identity.
    The verified manifest covers its own preceding save. Return results in input order.
    """
    remaining = _AUDIT_BYTES
    rows, pending = [], []
    for choice in selections:
        row = dict(status='unavailable')
        rows.append(row)
        output = choice['output']
        if not output:
            continue
        try:
            with _selection_root(output) as root:
                item = _inspect(root, choice['step'])
                if item.run_id != choice['run']:
                    row['status'] = 'wrong-run'
                elif item.identity != choice['identity']:
                    row['status'] = 'wrong-identity'
                elif item.size > remaining:
                    row['status'] = 'over-budget'
                else:
                    remaining -= item.size
                    stamp = _selection_stamp(root, item)
                    _audit_state(root, item)
                    pending.append((row, output, item, stamp))
        except UnsupportedCheckpoint:
            row['status'] = 'unsupported'
        except CheckpointError:
            row['status'] = 'invalid'
        except OSError:
            row['status'] = 'unavailable'

    # Reopen by name after the last hash. An earlier slot or its containing
    # output directory could have been replaced during a later read.
    for row, output, item, stamp in pending:
        try:
            with _selection_root(output) as root:
                if _selection_stamp(root, item) == stamp:
                    row.update(status='verified', bytes=item.size, manifest_parent=item.parent)
                else:
                    row['status'] = 'invalid'
        except CheckpointError:
            row['status'] = 'invalid'
        except OSError:
            row['status'] = 'unavailable'
    return dict(byte_limit=_AUDIT_BYTES, checks=rows)


@contextmanager
def _pinned(output, step, identity, compatibility):
    """Pin the selected inode for internal readers. Payload bytes are still unverified."""
    name = _slot(step)
    _validate_key(compatibility)
    with ExitStack() as opened:
        with _directory(output) as parent, _directory(_ROOT, parent) as root:
            fcntl.flock(root, fcntl.LOCK_SH)
            with _directory(name, root) as slot:
                item = _receipt(slot, step)
                if item.identity != identity:
                    raise CheckpointError(f'The selected checkpoint identity changed at step {step}.')
                if item.compatibility != compatibility:
                    raise CheckpointError(f'Incompatible training state at step {step}.')
                stream = opened.enter_context(_file(slot, _STATE))
                fcntl.flock(stream, fcntl.LOCK_SH)
        # Pin only this state during a potentially long verification or load.
        before = _check_size(stream, item)
        yield stream, item, before
        if _check_size(stream, item) != before:
            raise CheckpointError(f'Checkpoint changed while loading step {step}.')


def _verify(stream, item, before):
    if hashlib.file_digest(stream, 'sha256').hexdigest() != item.sha256 or _check_size(stream, item) != before:
        raise CheckpointError(f'Checkpoint digest mismatch at step {item.step}.')


@contextmanager
def open_checkpoint(output, step, *, identity, compatibility, prepare=None):
    """Yield verified bytes at offset zero. Optionally prepare the trainer on the calling thread.

    Preparation may run during verification and even if verification fails. It must be
    independent of checkpoint contents and must not publish results or request retention.
    """
    with _pinned(output, step, identity, compatibility) as (stream, item, before):
        if prepare is None:
            _verify(stream, item, before)
        else:
            with _overlap(item.size, _verify, stream, item, before):
                prepare()
            # The setup callback can outlast the digest, including on a single CPU.
            if _check_size(stream, item) != before:
                raise CheckpointError(f'Checkpoint changed while preparing step {step}.')
        stream.seek(0)
        yield stream


_PARALLEL_BYTES = 64 << 20


def _can_overlap(size):
    try:
        return size >= _PARALLEL_BYTES and len(os.sched_getaffinity(0)) > 1
    except (AttributeError, OSError):
        return False


@contextmanager
def _overlap(size, operation, *args):
    """Run the operation once, before or alongside the body. Join before releasing any files."""
    if _can_overlap(size):
        from concurrent.futures import ThreadPoolExecutor
        with ThreadPoolExecutor(max_workers=1) as pool:
            try:
                pending = pool.submit(operation, *args)
            except RuntimeError:
                # Thread creation may be unavailable under a process limit.
                pending = None
            if pending is not None:
                yield True
                pending.result()
                return
    operation(*args)
    yield False


def _copy_pinned(fd, target, item):
    # Never share the digest reader's file position or follow a replaced path.
    offset = 0
    while offset < item.size:
        data = os.pread(fd, min(1 << 20, item.size - offset), offset)
        if not data or target.write(data) != len(data):
            raise CheckpointError(f'Incomplete checkpoint copy at step {item.step}.')
        offset += len(data)


def _copy_verified(source, target, item, before):
    """Overlap source verification with copying and then reading back the private bytes."""
    with _overlap(item.size, _verify, source, item, before) as parallel:
        if parallel:
            _copy_pinned(source.fileno(), target, item)
        else:
            source.seek(0)
            shutil.copyfileobj(source, target, length=1 << 20)
        target.flush()
        target.seek(0)
        copied = _check_size(target, item)
        _verify(target, item, copied)
    if _check_size(target, item) != copied:
        raise CheckpointError(f'Checkpoint copy changed at step {item.step}.')
    return copied


def stage_checkpoint(output, destination, item):
    """Copy one pinned receipt to an empty private staging area, preserving its origin."""
    manifest = item._manifest()
    identity = hashlib.sha256(manifest).hexdigest()
    with _pinned(output, item.step, identity, item.compatibility) as (source, selected, before):
        with _directory(destination) as target:
            os.mkdir(_ROOT, 0o700, dir_fd=target)
            with _directory(_ROOT, target) as root:
                name = _slot(item.step)
                os.mkdir(name, 0o700, dir_fd=root)
                with _directory(name, root) as directory:
                    with _file(directory, _STATE, create=True) as stream:
                        copied = _copy_verified(source, stream, selected, before)
                    with _file(directory, identity + '.json', create=True) as stream:
                        stream.write(manifest)
    # The path and receipt must still identify the exact file we read back.
    with _pinned(destination, item.step, identity, item.compatibility) as (_, _, stamp):
        if stamp != copied:
            raise CheckpointError(f'Checkpoint copy replaced at step {item.step}.')


def _stage(directory, step, write, key, run_id, parent, window):
    with _file(directory, _STATE, create=True) as stream:
        write(stream)
        stream.flush()
        stamp = _stamp(stream)
        stream.seek(0)
        # fsync uses the same open file without moving the digest reader's offset.
        with _overlap(stamp[-1], os.fsync, stream.fileno()):
            digest = hashlib.file_digest(stream, 'sha256').hexdigest()
    item = Checkpoint(step, stamp[-1], digest, key, run_id, parent, _window_json=window)
    with _file(directory, item.identity + '.json', create=True) as stream:
        stream.write(item._manifest())
        stream.flush()
        os.fsync(stream.fileno())
    os.fsync(directory)
    with _file(directory, _STATE) as stream:
        if _receipt(directory, step) != item or _check_size(stream, item) != stamp:
            raise CheckpointError('Staged checkpoint changed during publication.')
    return item, stamp


def publish(output, step, write, *, compatibility, parent=None, window=None):
    """Call write(binary_stream) once and publish an immutable step. The caller owns serialization."""
    return _publish(output, step, write, compatibility, parent, window)[0]


def _publish(output, step, write, compatibility, parent, window):
    name = _slot(step)
    _validate_key(compatibility)
    window = None if window is None else _encode_window(window, step)
    if parent is not None and (not isinstance(parent, Checkpoint) or parent.compatibility != compatibility
                               or parent.step >= step):
        raise CheckpointError('Use an earlier checkpoint with the same compatibility key as parent.')
    run_id = os.environ.get('TULDOK_RUN_ID')
    with _directory(output) as owner:
        try:
            os.mkdir(_ROOT, 0o700, dir_fd=owner)
        except FileExistsError:
            pass
        os.fsync(owner)
        with _directory(_ROOT, owner) as root:
            temporary = '.writing-' + uuid.uuid4().hex
            os.mkdir(temporary, 0o700, dir_fd=root)
            try:
                with _directory(temporary, root) as directory:
                    item, stamp = _stage(directory, step, write, compatibility, run_id,
                                         parent.identity if parent else None, window)
                fcntl.flock(root, fcntl.LOCK_EX)
                try:
                    os.stat(name, dir_fd=root, follow_symlinks=False)
                except FileNotFoundError:
                    os.rename(temporary, name, src_dir_fd=root, dst_dir_fd=root)
                else:
                    raise FileExistsError(f'Checkpoint step {step} is already occupied.')
            except BaseException:
                shutil.rmtree(temporary, dir_fd=root, ignore_errors=True)
                raise
            try:
                os.fsync(root)
            except OSError as exc:
                raise PublicationUncertain(f'Step {step} was published but durability is uncertain. '
                                           f'Inspect {item.identity} before retrying.') from exc
            return item, stamp


def _retire(output, oldest, newest):
    item, stamp = oldest
    latest, recent = newest
    name = _slot(item.step)
    hidden = '.retiring-' + uuid.uuid4().hex
    with _directory(output) as owner, _directory(_ROOT, owner) as root:
        fcntl.flock(root, fcntl.LOCK_EX)
        with _directory(_slot(latest.step), root) as slot, _file(slot, _STATE) as stream:
            if _receipt(slot, latest.step) != latest or _check_size(stream, latest) != recent:
                raise CheckpointError('Newest checkpoint changed. Keep the earlier saves.')
        with _directory(name, root) as slot, _file(slot, _STATE) as stream:
            fcntl.flock(stream, fcntl.LOCK_EX | fcntl.LOCK_NB)
            if _receipt(slot, item.step) != item or _check_size(stream, item) != stamp:
                raise CheckpointError('Earlier checkpoint changed. Inspect it before removal.')
            os.rename(name, hidden, src_dir_fd=root, dst_dir_fd=root)
            os.fsync(root)
            os.unlink(_STATE, dir_fd=slot)
            os.unlink(item.identity + '.json', dir_fd=slot)
        os.rmdir(hidden, dir_fd=root)
        os.fsync(root)


class CheckpointWriter:
    """Chain checkpoints from a single trainer. Keep all by default, or the most recent keep_last saves."""

    def __init__(self, output, *, compatibility, parent=None, keep_last=None):
        _validate_key(compatibility)
        if keep_last is not None and (type(keep_last) is not int or keep_last < 1):
            raise CheckpointError('keep_last must be a positive integer or None.')
        self._output = os.path.abspath(output)
        self._compatibility = compatibility
        self._parent = parent
        self._keep = keep_last
        self._owned = deque()
        self._lock = threading.Lock()

    def save(self, step, write, *, window=None):
        """Publish first. A RetentionError carries the already published checkpoint."""
        with self._lock:
            item, stamp = _publish(self._output, step, write, self._compatibility, self._parent, window)
            self._parent = item
            if self._keep is not None:
                self._owned.append((item, stamp))
                self._prune()
            return item

    def prune(self):
        """Retry deferred retirement, for example after a reader closes its stream."""
        with self._lock:
            self._prune()

    def _prune(self):
        while self._keep is not None and len(self._owned) > self._keep:
            oldest = self._owned[0]
            try:
                _retire(self._output, oldest, self._owned[-1])
            except (OSError, CheckpointError) as exc:
                raise RetentionError(self._parent, oldest[0], exc) from exc
            self._owned.popleft()
