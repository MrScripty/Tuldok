"""Compact descriptions of paired density fields for Tuldok's case inspector."""
import numpy as np


def peaks(pair):
    def peak(field):
        row, col = np.unravel_index(field.argmax(), field.shape)
        return f'{field[row, col]:.6g} at ({row}, {col})'
    return f'continue {peak(pair[0])} | turn {peak(pair[1])}'


def observation(case, step, target, prediction, measures, index):
    return dict(case=case, step=step, target=peaks(target), prediction=peaks(prediction),
                **{key: float(values[index]) for key, values in measures.items() if values[index] is not None})
