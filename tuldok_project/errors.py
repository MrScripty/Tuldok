"""Errors shared by portable project readers and configured workspace operations."""

class ProjectError(Exception):
    """An open, edit or save that was refused; nothing was changed.

    code is one of: invalid (the folder or the edit breaks the format; problems
    lists why), conflict (files changed on disk where the database has unsaved
    edits), bound-elsewhere, busy, in-use, changed-on-disk, not-found,
    nothing-to-revert (revert_definition); and for
    environments (environments.py): not-set-up (nothing is recorded for it),
    no-install, no-installer, target-exists, install-failed; and for builds
    (builds.py): blocked, running, not-ready, and a snapshot.SnapshotError's
    code (dirty, not-in-git, ...), whose files names the changed files; and
    settings, which host.py raises for a local.SettingsError. references names the definitions concerned.
    """

    def __init__(self, message, code, *, problems=(), references=(), files=()):
        super().__init__(message)
        self.code = code
        self.problems = list(problems)
        self.references = list(references)
        self.files = list(files)


class AdditionalBuildsRequired(ProjectError):
    """An exact-target plan needs builds outside the selected targets."""
