"""Draw a fixed independent sample per split. Only train.npz goes to the trainer."""
from pathlib import Path
import sys

import numpy as np

for i, (split, count) in enumerate([('train', 1024), ('validation', 128), ('test', 128)]):
    x = np.random.default_rng(1234 + i).standard_normal((count, 8), dtype=np.float32)
    y = np.sin(x[:, 0] + x[:, 1]) + x[:, 2] * x[:, 3]
    np.savez(Path(sys.argv[1], split + '.npz'), x=x, y=y)
