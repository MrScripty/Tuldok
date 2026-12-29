"""Frozen specialist choices. Each question targets one operation and minimum contract version."""
TASKS = (
    ('Estimate uncertainty across paired JEPA and direct training seeds with an explicit unit, without a matrix.', 'intervals', 2, 'statistics'),
    ('Save edited project definitions.', 'save', 1, 'definitions'),
    ('Check a saved study against a supplied checksum.', 'saved_case', 1, 'evidence'),
    ('Compare two weight files by layer.', 'weights_compare', 1, 'models'),
    ('List scalar series logged during training.', 'training_series', 1, 'training'),
    ('Cancel a running training job by run ID.', 'cancel_run', 1, 'training'),
    ('Find near copies of training data in held-out embeddings.', 'embedding_leakage', 1, 'data'),
    ('Read the dependencies of one definition.', 'definition', 1, 'definitions'),
)

LIMITED = ['summary', 'definition', 'map', 'training_series', 'chart', 'intervals', 'evidence', 'record',
           'weights_compare', 'fields', 'annotation', 'served', 'environments']
