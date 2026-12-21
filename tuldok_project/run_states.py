"""Run vocabulary shared by writers and readers, including offline review."""

ACTIVE = ('queued', 'running')
LAUNCH_OUTCOMES = ('succeeded', 'failed', 'timed-out', 'over-disk', 'cancelled', 'unknown')
ADOPTED = 'adopted'  # Imported files have a producer but no launcher outcome.
PERSISTED = (*ACTIVE, *LAUNCH_OUTCOMES, ADOPTED)
