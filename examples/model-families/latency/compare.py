"""Check both exports and compare paired observations with the standard library."""
import json
from pathlib import Path
from statistics import mean, median
import sys

METHODS = ('short', 'rank', 'close', 'deep')


def orders(number, reverse):
    for offset in range(8):
        i = (number+offset) % len(METHODS)
        row = METHODS[i:]+METHODS[:i]
        yield row[::-1] if reverse else row
