"""Per-launch stopping thresholds from a validated build definition."""
CHECKPOINT_MARGIN = 'checkpoint_before_timeout_seconds'
DEFAULT_WALL_HOURS = 24
DEFAULT_DISK_GB = 50
GB = 1000 ** 3


def for_run(resources):
    """Return a fresh launcher payload. Estimates have their own fixed budget."""
    wall = resources.get('wall_hours') or DEFAULT_WALL_HOURS
    disk = resources.get('disk_gb') or DEFAULT_DISK_GB
    limits = {'wall_seconds': float(wall) * 3600, 'disk_bytes': int(float(disk) * GB)}
    if CHECKPOINT_MARGIN in resources:
        limits[CHECKPOINT_MARGIN] = resources[CHECKPOINT_MARGIN]
    return limits
