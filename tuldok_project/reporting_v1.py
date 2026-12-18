"""Optional standard-library writer for a single training process in a fresh, trusted output directory."""
import json
import math
from pathlib import Path
import time


class Reporter:
    """Append live observations. Project code still owns training and all artifact bytes."""

    def __init__(self, output):
        self.output = Path(output).resolve(strict=True)
        self.training = self.output / 'training'
        self.training.mkdir(exist_ok=True)
        if self.training.is_symlink():
            raise ValueError('Use a local training directory.')
        self._start = time.monotonic()

    def _record(self, filename, step, figures, **extra):
        if type(step) is not int or step < 0:
            raise ValueError('Step must be a nonnegative integer.')
        for key, value in figures.items():
            if (key in ('time', 'step', 'path') or not 1 <= len(key) <= 200
                    or type(value) not in (int, float) or not math.isfinite(value)):
                raise ValueError('Use named finite scalar measurements.')
        row = dict(step=step, time=time.monotonic() - self._start, **extra, **figures)
        line = (json.dumps(row, allow_nan=False) + '\n').encode()
        if len(line) > 65536:
            raise ValueError('Training line exceeds 64 KiB.')
        target = self.training / filename
        if target.is_symlink():
            raise ValueError('Use a local training log.')
        with target.open('ab') as stream:
            stream.write(line)

    def metrics(self, step, **values):
        """Append one measurement, such as metrics(10, loss=0.15)."""
        self._record('metrics.jsonl', step, values)

    def checkpoint(self, step, path, **values):
        """Record a completed output file relative to the output root. Does not serialize weights."""
        relative = Path(path)
        saved = self.output / relative
        if (relative.is_absolute() or '..' in relative.parts or len(str(relative)) > 4096
                or not saved.resolve().is_relative_to(self.output) or not saved.is_file()):
            raise ValueError('Write a checkpoint inside the output directory first.')
        self._record('checkpoints.jsonl', step, values, path=relative.as_posix())

    def predictions(self, rows):
        """Write one small case trace per evaluator output. Existing files are preserved."""
        data = list(rows)
        if any(not isinstance(row, dict) or not {'case', 'target', 'prediction'} <= row.keys() for row in data):
            raise ValueError('Each prediction needs case, target and prediction fields.')
        payload = (json.dumps(data, allow_nan=False, ensure_ascii=False) + '\n').encode()
        if len(payload) > 4 * 1024 * 1024:
            raise ValueError('Prediction trace exceeds 4 MiB. Save large tables as separate outputs.')
        with (self.output / 'predictions.json').open('xb') as stream:
            stream.write(payload)
