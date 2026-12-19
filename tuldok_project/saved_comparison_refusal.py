"""Machine-readable runtime refusals for the offline comparison CLI."""

from .snapshot import SnapshotError

_ACTIONS = {
    'unknown-commit': 'use-checkout-containing-revision',
    'not-in-git': 'choose-project-in-git',
    'not-found': 'check-selection-and-committed-evidence',
    'invalid': 'check-selection-and-committed-evidence',
    'stale': 'review-saved-report-and-producer',
    'git-failed': 'check-local-git',
    'unsafe-archive': 'review-committed-paths',
    'too-large': 'choose-evidence-within-size-limit',
}


def refusal(error):
    """Report a stable code and remedy without copying paths or arbitrary exception text."""
    if isinstance(error, SnapshotError) and error.code in _ACTIONS:
        code, action = error.code, _ACTIONS[error.code]
    elif isinstance(error, FileExistsError):
        code, action = 'output-exists', 'choose-new-output-file'
    elif isinstance(error, OSError):
        code, action = 'io-failed', 'check-local-input-and-output-access'
    else:
        code, action = 'comparison-refused', 'review-comparison-inputs'
    return {'error': {'code': code, 'next_action': action}}
