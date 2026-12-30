"""Opt into saving at a trainer-defined safe boundary before cancellation."""
import json
import os
from pathlib import Path

VARIABLE = 'TULDOK_CHECKPOINT_STOP'
READY = 'checkpoint-ready'
REQUEST = 'checkpoint-request'
RECEIPT = 'checkpoint-stopped'
EXIT_STATUS = 75


class CheckpointStop:
    """Register once in the training process. Outside a managed recipe requests stay off."""

    def __enter__(self):
        directory = os.environ.get(VARIABLE)
        self._directory = Path(directory) if directory else None
        if self._directory:
            with (self._directory / READY).open('xb') as ready:
                ready.write(os.environ['TULDOK_RUN_ID'].encode('ascii'))
        return self

    def __exit__(self, *exc):
        if self._directory:
            (self._directory / READY).unlink(missing_ok=True)

    def requested(self):
        """Check after a recoverable update, before the ordinary save decision."""
        return self._directory is not None and (self._directory / REQUEST).is_file()

    def finish(self, checkpoint):
        """Acknowledge a completed save and exit without publishing a finished model."""
        if not self.requested() or checkpoint.run_id != os.environ['TULDOK_RUN_ID']:
            raise ValueError('Expected a checkpoint from the run asked to stop.')
        with (self._directory / RECEIPT).open('x', encoding='utf-8') as handle:
            json.dump(dict(step=checkpoint.step, identity=checkpoint.identity), handle)
        raise SystemExit(EXIT_STATUS)
