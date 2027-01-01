"""Bounds shared by live and exported study comparisons."""
from .measurements_v1 import VALUES_LIMIT

MAX_PAIRS = 64
MAX_ROWS = 200_000
MAX_SEED_METRICS = 16
MAX_METRIC_PAIRS = 16
MAX_SEED_REPORT_ROWS = 1_000_000  # Explicit offline requests only. One seed stays within MAX_ROWS.
MAX_BYTES = VALUES_LIMIT
