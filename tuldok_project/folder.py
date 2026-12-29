"""Reading a project folder safely: the layout, file types and size caps of the format.

Owns section 2.1 of docs/plans/definition-first-projects/spec-m1-m2.md. It walks
the folder through directory descriptors without following symbolic links,
accepts only regular files and directories, enforces the size caps, and returns
every file it could read together with the problems it found. It decodes
tuldok.json and the definitions (documents.decode) but normally judges nothing else
about their content; that is check.py's work. read_project_file separately
validates the manifest alone for both portable readers and store attachment.
read_note reads a confined UTF-8 note for both local readers and the workspace.
annotations/ may also hold the
line files of its tasks, <name>.jsonl (spec-d4.md section 2), which it reads
as text; whether each has its task is check.py's rule too.
"""
from contextlib import contextmanager
from dataclasses import dataclass, field
import errno
import hashlib
import json
import os
import stat
import time
import uuid

from . import documents
from .documents import Problem
from .errors import ProjectError
from .kept import Kept
from . import usage

DEFINITION_LIMIT = 1024 * 1024
PROJECT_LIMIT = 64 * 1024
RESULTS_LIMIT = 16 * 1024 * 1024
LINES_LIMIT = 64 * 1024 * 1024     # annotations.FILE_LIMIT
NOTE_LIMIT = 1024 * 1024

PROJECT_FILE = 'tuldok.json'
OPTIONAL_FILES = ('README.md', '.gitignore')
RESULTS = 'results'
NOTES = 'notes'
ANNOTATIONS = 'annotations'
LINES_SUFFIX = '.jsonl'

# Flags for opening a directory without following a symbolic link.
DIRECTORY_FLAGS = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC
_FILE_FLAGS = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_CLOEXEC


@dataclass(frozen=True)
class File:
    """One file read from the folder. document is the decoded JSON object, or None."""
    path: str
    raw: bytes
    sha256: str
    text: str | None
    document: dict | None


@dataclass(frozen=True)
class Definition(File):
    kind: str = ''
    name: str = ''

    @property
    def directory(self):
        return documents.DIRECTORIES[self.kind]

    @property
    def reference(self):
        return documents.reference(self.directory, self.name)


@dataclass
class Folder:
    """What read_folder found. root is the absolute path of the folder."""
    root: str
    project: File | None = None
    definitions: list = field(default_factory=list)
    annotations: list = field(default_factory=list)   # File per annotations/<name>.jsonl, document None
    sidecars: dict = field(default_factory=dict)      # task name -> {file name: size} of annotations/<name>/ (spec-t4)
    results: list = field(default_factory=list)
    notes: frozenset = frozenset()
    problems: list = field(default_factory=list)


class Unsafe(Exception):
    """A file that the format does not allow; the message is one sentence for the owner."""


class Missing(Unsafe):
    """An absent file can be distinguished from an unsafe entry for optional reads."""


@contextmanager
def regular_file(directory_fd, name, limit):
    """Open one leaf. The reader must still guard against growth while reading."""
    try:
        fd = os.open(name, _FILE_FLAGS, dir_fd=directory_fd)
    except OSError as exc:
        if isinstance(exc, FileNotFoundError):
            raise Missing(f'The file cannot be opened: {exc.strerror}.') from None
        if exc.errno == errno.ELOOP:
            raise Unsafe('This is a symbolic link; replace it with a regular file.') from None
        raise Unsafe(f'The file cannot be opened: {exc.strerror}.') from None
    try:
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode):
            raise Unsafe('This is not a regular file; replace it with one.')
        if info.st_size > limit:
            raise Unsafe(f'The file is {info.st_size} bytes; the limit for this file is {limit} bytes.')
        yield fd
    finally:
        os.close(fd)


def read(directory_fd, name, limit):
    """Return the bytes of a regular file, refusing links, other file types and oversize files."""
    with regular_file(directory_fd, name, limit) as fd:
        chunks, size = [], 0
        while size <= limit:
            chunk = os.read(fd, min(1024 * 1024, limit + 1 - size))
            if not chunk:
                break
            chunks.append(chunk)
            size += len(chunk)
        if size > limit:
            raise Unsafe(f'The file grew past the limit of {limit} bytes while it was read.')
        return b''.join(chunks)


@contextmanager
def relative_parent(root, path):
    """Open the parent of a relative file beneath root, refusing links along the way."""
    if documents.relative_path_problem(path):
        raise Unsafe('Choose a relative file path under the product directory.')
    *parts, name = path.split('/')
    fd = os.open(root, DIRECTORY_FLAGS)
    try:
        for part in parts:
            child = os.open(part, DIRECTORY_FLAGS, dir_fd=fd)
            os.close(fd)
            fd = child
        yield fd, name
    finally:
        os.close(fd)


def read_relative(root, path, limit):
    """Read a bounded leaf below root without following links in any component."""
    with relative_parent(root, path) as (fd, name):
        return read(fd, name, limit)


_digests = Kept(65536)               # (device, inode) -> ((size, mtime, ctime), SHA-256) of files read before
_SETTLED_NS = 2 * 10 ** 9   # a file changed this recently could change again within one clock tick of its times


def read_sha256(directory_fd, name, limit):
    """SHA-256 of what read() returns, without reading again a file whose identity, size and times are unchanged."""
    started = time.time_ns()
    file, before = _stamp(directory_fd, name, limit)
    known = _digests.get(file)
    if known is not None and known[0] == before:
        return known[1]
    with usage.stage('files'):
        digest = hashlib.sha256(read(directory_fd, name, limit)).hexdigest()
    if (file is not None and max(before[1:]) < started - _SETTLED_NS
            and _stamp(directory_fd, name, limit) == (file, before)):
        _digests.put(file, (before, digest))
    return digest


def _stamp(directory_fd, name, limit):
    """((device, inode), (size, mtime, ctime)) of a regular file within the limit, or (None, None)."""
    try:
        info = os.stat(name, dir_fd=directory_fd, follow_symlinks=False)
    except OSError:
        return None, None
    if not stat.S_ISREG(info.st_mode) or info.st_size > limit:
        return None, None
    return (info.st_dev, info.st_ino), (info.st_size, info.st_mtime_ns, info.st_ctime_ns)


def read_project_file(root):
    """Return tuldok.json decoded and schema-valid, or None when the checker must explain why not."""
    try:
        root_fd = os.open(root, os.O_RDONLY | os.O_DIRECTORY | os.O_CLOEXEC)
    except OSError:
        return None
    try:
        raw = read(root_fd, PROJECT_FILE, PROJECT_LIMIT)
        document = documents.decode(raw)
    except (Unsafe, documents.DocumentError):
        return None
    finally:
        os.close(root_fd)
    return None if documents.schema_problems('project', document) else document


def read_note(folder, path, *, optional=False):
    """{path, text} of notes/<path> in the folder on disk; ProjectError not-found for anything else.

    path is relative to notes/ and in normal form. Every directory on the
    way and the file itself are opened without following a link; the file
    must be regular, at most NOTE_LIMIT bytes and UTF-8. Only an absent
    directory or file returns None for optional discovery.
    """
    def refused(why):
        return ProjectError(f'There is no note {path!r}: {why}', 'not-found', references=[str(path)])

    wrong = documents.relative_path_problem(path)
    if wrong:
        raise refused(f'the path {wrong}.')
    *directories, name = path.split('/')
    try:
        fd = os.open(os.fspath(folder), os.O_RDONLY | os.O_DIRECTORY | os.O_CLOEXEC)
    except OSError as exc:
        raise refused(f'the project folder cannot be opened ({exc.strerror}).') from None
    try:
        for part in (NOTES, *directories):
            try:
                child = os.open(part, DIRECTORY_FLAGS, dir_fd=fd)
            except OSError as exc:
                if optional and isinstance(exc, FileNotFoundError):
                    return None
                raise refused(f'{part} is not a directory of the folder (a link is not followed).') from None
            os.close(fd)
            fd = child
        try:
            raw = read(fd, name, NOTE_LIMIT)
        except Unsafe as exc:
            if optional and isinstance(exc, Missing):
                return None
            raise refused(str(exc)) from None
    finally:
        os.close(fd)
    try:
        text = raw.decode('utf-8')
    except UnicodeDecodeError as exc:
        raise refused(f'the file is not UTF-8 text (bad byte at offset {exc.start}).') from None
    return {'path': path, 'text': text}


NOTE_EXCERPT_LINES = 200
NOTE_EXCERPT_BYTES = 64 * 1024


def read_committed_note(folder, path, revision, *, lines=None):
    """Return exact UTF-8 note bytes, optionally a bounded inclusive LF-line range.

    Validate the entire committed note before selecting any excerpt. Coordinates
    refer to the immutable blob, not the working copy; this is not a search.
    """
    if lines is not None:
        if (not isinstance(lines, tuple) or len(lines) != 2
                or any(type(n) is not int for n in lines)
                or not 1 <= lines[0] <= lines[1] <= NOTE_LIMIT
                or lines[1] - lines[0] + 1 > NOTE_EXCERPT_LINES):
            raise ProjectError('Use an inclusive (start, end) line tuple with positive integers, '
                               'at most 200 lines, and coordinates at most 1048576.', 'invalid')
    from . import snapshot

    wrong = documents.relative_path_problem(path)
    if wrong:
        raise ProjectError(f'The note path {wrong}.', 'invalid')
    try:
        path.encode('utf-8')
    except UnicodeError:
        raise ProjectError('Use a UTF-8 note path relative to notes/.', 'invalid') from None

    committed = snapshot.ProjectDocuments(folder, commit=revision)
    snapshot.require_commit(committed.top, revision)
    if snapshot._git(committed.top, 'verify the note revision', 'cat-file', '-t', revision).strip() != b'commit':
        raise ProjectError('Select a full Git commit ID, not a tag object.', 'invalid')
    files = committed.required({f'{NOTES}/{path}': NOTE_LIMIT}, {})
    if files is None:
        raise ProjectError(f'No regular note {path!r} in the selected revision.', 'not-found')
    raw = next(files)
    try:
        raw.decode('utf-8')
    except UnicodeError:
        raise ProjectError('The committed note is not UTF-8 text.', 'invalid') from None
    if lines is not None:
        # Only LF delimits lines. Retain CRLF and the absence of a final LF.
        parts = raw.split(b'\n')
        count = 0 if not raw else len(parts) - int(raw.endswith(b'\n'))
        first, last = lines
        if last > count:
            raise ProjectError('The requested line range exceeds the committed note.', 'invalid')
        excerpt = b'\n'.join(parts[first - 1:last])
        if last < len(parts):
            excerpt += b'\n'
        if len(excerpt) > NOTE_EXCERPT_BYTES:
            raise ProjectError('The requested note excerpt exceeds 65536 bytes.', 'invalid')
        return excerpt
    return raw


def entries(directory_fd):
    """Return (name, kind) for each entry, sorted; kind is 'file', 'directory', 'link' or 'other'."""
    found = []
    with os.scandir(directory_fd) as listing:
        for entry in listing:
            if entry.is_symlink():
                kind = 'link'
            elif entry.is_dir(follow_symlinks=False):
                kind = 'directory'
            elif entry.is_file(follow_symlinks=False):
                kind = 'file'
            else:
                kind = 'other'
            found.append((entry.name, kind))
    return sorted(found)


def _wrong_type(kind, wanted):
    if kind == 'link':
        return f'This is a symbolic link; replace it with a regular {wanted}.'
    return f'This must be a {wanted}.'


def _load(folder, directory_fd, name, path, limit, *, decode):
    """Read one file into a File, or record why not and return None."""
    try:
        raw = read(directory_fd, name, limit)
    except Unsafe as exc:
        folder.problems.append(Problem('error', path, '', str(exc)))
        return None
    digest = hashlib.sha256(raw).hexdigest()
    try:
        text = raw.decode('utf-8')
    except UnicodeDecodeError as exc:
        folder.problems.append(Problem('error', path, '', f'The file is not UTF-8 text (bad byte at offset {exc.start}).'))
        return File(path, raw, digest, None, None)
    document = None
    if decode:
        try:
            document = documents.decode(text)
        except documents.DocumentError as exc:
            folder.problems.append(Problem('error', path, '', str(exc)))
    return File(path, raw, digest, text, document)


def _open_directory(folder, parent_fd, name, path):
    try:
        return os.open(name, DIRECTORY_FLAGS, dir_fd=parent_fd)
    except OSError as exc:
        folder.problems.append(Problem('error', path, '', f'The directory cannot be opened: {exc.strerror}.'))
        return None


def _read_definitions(folder, root_fd, directory):
    fd = _open_directory(folder, root_fd, directory, directory)
    if fd is None:
        return
    kind = documents.KINDS[directory]
    try:
        for name, entry_kind in entries(fd):
            path = f'{directory}/{name}'
            lines = directory == ANNOTATIONS and name.endswith(LINES_SUFFIX)
            if directory == ANNOTATIONS and entry_kind == 'directory' and documents.is_name(name):
                _read_sidecars(folder, fd, name, path)
                continue
            if entry_kind != 'file' or not (name.endswith('.json') or lines):
                allowed = ('<name>.json files, one task each, and their <name>.jsonl annotations'
                           if directory == ANNOTATIONS else '<name>.json files, one definition each')
                message = (_wrong_type(entry_kind, 'file') if entry_kind == 'link'
                           else f'{directory}/ may hold only {allowed}; move or remove this.')
                folder.problems.append(Problem('error', path, '', message))
                continue
            stem = name[:-len(LINES_SUFFIX if lines else '.json')]
            if not documents.is_name(stem):
                folder.problems.append(Problem('error', path, '', f'{stem!r} is not a valid name; use lowercase letters, digits, ".", "_" or "-", starting with a letter or digit.'))
                continue
            if lines:
                loaded = _load(folder, fd, name, path, LINES_LIMIT, decode=False)
                if loaded is not None:
                    folder.annotations.append(loaded)
                continue
            loaded = _load(folder, fd, name, path, DEFINITION_LIMIT, decode=True)
            if loaded is not None:
                folder.definitions.append(Definition(**vars(loaded), kind=kind, name=stem))
    finally:
        os.close(fd)


def _read_sidecars(folder, parent_fd, name, path):
    """List annotations/<name>/, a task's sidecars (spec-t4.md section 2): regular files named by their content."""
    from .annotation_payloads import is_kept_name
    fd = _open_directory(folder, parent_fd, name, path)
    if fd is None:
        return
    found = folder.sidecars.setdefault(name, {})
    try:
        for file, entry_kind in entries(fd):
            if entry_kind != 'file' or not is_kept_name(file):
                folder.problems.append(Problem('error', f'{path}/{file}', '', (
                    _wrong_type(entry_kind, 'file') if entry_kind == 'link' else
                    f'{path}/ may hold only sidecars named by the first 16 hexadecimal characters of their SHA-256 '
                    'and .png or .npy; move or remove this.')))
                continue
            found[file] = os.stat(file, dir_fd=fd, follow_symlinks=False).st_size
    finally:
        os.close(fd)


def _read_results(folder, root_fd):
    fd = _open_directory(folder, root_fd, RESULTS, RESULTS)
    if fd is None:
        return
    try:
        for name, entry_kind in entries(fd):
            path = f'{RESULTS}/{name}'
            stem = name[:-len('.csv')] if name.endswith('.csv') else None
            if entry_kind != 'file' or stem is None or not documents.is_name(stem):
                message = (_wrong_type(entry_kind, 'file') if entry_kind == 'link'
                           else 'results/ may hold only <benchmark name>.csv files; move or remove this.')
                folder.problems.append(Problem('error', path, '', message))
                continue
            loaded = _load(folder, fd, name, path, RESULTS_LIMIT, decode=False)
            if loaded is not None:
                folder.results.append(loaded)
    finally:
        os.close(fd)


def read_notes(folder, root_fd):
    """Collect the relative paths of every regular file under notes/; contents are not read."""
    found = set()
    top = _open_directory(folder, root_fd, NOTES, NOTES)
    if top is None:
        return
    pending = [(top, NOTES)]
    while pending:
        fd, prefix = pending.pop()
        try:
            for name, entry_kind in entries(fd):
                path = f'{prefix}/{name}'
                if entry_kind == 'file':
                    found.add(path)
                elif entry_kind == 'directory':
                    child = _open_directory(folder, fd, name, path)
                    if child is not None:
                        pending.append((child, path))
                else:
                    folder.problems.append(Problem('error', path, '', _wrong_type(entry_kind, 'file or directory')))
        finally:
            os.close(fd)
    folder.notes = frozenset(found)


def create(path, name, code_root='.'):
    """Create just the project manifest, without replacing any existing entry."""
    root = os.path.abspath(path)
    document = {'format': documents.PROJECT_FORMAT, 'id': uuid.uuid4().hex, 'name': name,
                'code_root': code_root}
    problems = documents.schema_problems('project', document)
    if problems:
        raise ValueError(f'The project cannot be made. Its {PROJECT_FILE} would break the format. '
                         + ', '.join(f'{pointer}: {message}' for pointer, message in problems))
    if os.path.lexists(root) and not (os.path.isdir(root) and not os.path.islink(root) and not os.listdir(root)):
        raise ValueError(f'{root} exists and is not an empty directory.')
    os.makedirs(root, exist_ok=True)
    descriptor = os.open(root, DIRECTORY_FLAGS)
    try:
        target = os.open(PROJECT_FILE, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW,
                         0o644, dir_fd=descriptor)
        with os.fdopen(target, 'w', encoding='utf-8') as handle:
            handle.write(json.dumps(document, indent=2, ensure_ascii=False) + '\n')
    finally:
        os.close(descriptor)
    return document


def allows_attachment(project, destination, *, private=False):
    """Only shareable attachments may go in the managed notes/ tree."""
    root = os.path.realpath(project)
    parent = os.path.realpath(os.path.dirname(destination) or '.')
    return (os.path.commonpath([root, parent]) != root
            or (not private and os.path.relpath(parent, root).split(os.sep)[0] == NOTES))


def root_layout(root_fd):
    """Return usable entries and all root violations for both import and attachment."""
    top, problems = [], []
    listed = dict(entries(root_fd))
    for name, kind in listed.items():
        if name == PROJECT_FILE or name in OPTIONAL_FILES:
            wanted = 'file'
        elif name in documents.KINDS or name in (RESULTS, NOTES):
            wanted = 'directory'
        else:
            problems.append(Problem('error', name, '', 'This entry is not part of the project folder format. '
                                    'Move it into notes/ or out of the folder.'))
            continue
        if kind == wanted:
            top.append(name)
        else:
            problems.append(Problem('error', name, '', _wrong_type(kind, wanted)))
    if PROJECT_FILE not in listed:
        problems.append(Problem('error', PROJECT_FILE, '', 'The folder has no tuldok.json; add one with format, id and name.'))
    return top, problems


def read_folder(path):
    """Read the project folder at path; return a Folder with every file read and every layout problem."""
    root = os.path.abspath(os.fspath(path))
    folder = Folder(root)
    try:
        root_fd = os.open(root, os.O_RDONLY | os.O_DIRECTORY | os.O_CLOEXEC)
    except OSError as exc:
        folder.problems.append(Problem('error', '.', '', f'The project folder {root} cannot be opened: {exc.strerror}.'))
        return folder
    try:
        top, problems = root_layout(root_fd)
        folder.problems.extend(problems)
        for name in top:
            if name == PROJECT_FILE:
                folder.project = _load(folder, root_fd, name, name, PROJECT_LIMIT, decode=True)
            elif name == RESULTS:
                _read_results(folder, root_fd)
            elif name == NOTES:
                read_notes(folder, root_fd)
            elif name in documents.KINDS:
                _read_definitions(folder, root_fd, name)
    finally:
        os.close(root_fd)
    return folder
