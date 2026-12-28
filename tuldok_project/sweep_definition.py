"""Pure sweep declaration checks, setting paths and deterministic trial schedules.

Shared by the folder checker and the configured sweep runtime. This module
never opens a project, starts a trial, or imports the database client.
"""
import itertools
import json
import math
import random

from . import documents

GRID_MOST = 100_000
DRAWS_WITHOUT_NEW = 1000


def _number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


# ================================================================ paths into run.settings

def parts(path):
    """The parts of a dotted path: keys, and whole numbers for parts of digits (a list's index)."""
    return [int(part) if part.isdigit() else part for part in path.split('.')]


def _child(holder, part):
    """(found, value) of one part in an object or a list."""
    if isinstance(holder, dict) and isinstance(part, str) and part in holder:
        return True, holder[part]
    if isinstance(holder, dict) and isinstance(part, int) and str(part) in holder:
        return True, holder[str(part)]
    if isinstance(holder, list) and isinstance(part, int) and part < len(holder):
        return True, holder[part]
    return False, None


def path_problem(settings, path):
    """A sentence when path cannot be set in settings (its parents missing, or not objects or lists), else None."""
    holder = settings
    steps = parts(path)
    for depth, part in enumerate(steps[:-1]):
        found, value = _child(holder, part)
        if not found:
            return f'{".".join(map(str, steps[:depth + 1]))} is not in the recipe\'s settings'
        if not isinstance(value, (dict, list)):
            return f'{".".join(map(str, steps[:depth + 1]))} is not an object or a list in the recipe\'s settings'
        holder = value
    last = steps[-1]
    if isinstance(holder, list) and not (isinstance(last, int) and last < len(holder)):
        return f'{path} indexes a list of {len(holder)} items past its end'
    return None


def set_path(settings, path, value):
    """Set value at path in settings (changed in place); the parents exist (path_problem said so)."""
    holder = settings
    steps = parts(path)
    for part in steps[:-1]:
        holder = _child(holder, part)[1]
    last = steps[-1]
    if isinstance(holder, list):
        holder[last] = value
    else:
        holder[str(last)] = value


# ================================================================ checking

def check_sweeps(definitions, add):
    """Report the rules of section 2 that need the recipe, or that a schema cannot say, for every sweep.

    definitions maps references to folder.Definition. A missing recipe is
    check_references' problem.
    """
    for reference, definition in definitions.items():
        document = definition.document
        if definition.kind != 'sweep' or not isinstance(document, dict):
            continue
        path = definition.path
        parameters = [item for item in document.get('parameters') or [] if isinstance(item, dict)]
        seen = set()
        for index, item in enumerate(parameters):
            name = item.get('path')
            if not isinstance(name, str):
                continue
            where = documents.pointer('parameters', index)
            if name in seen:
                add('error', path, where + '/path', f'{name} is varied twice; keep one parameter for it.')
            seen.add(name)
            low, high = item.get('low'), item.get('high')
            if _number(low) and _number(high):
                if low >= high:
                    add('error', path, where, f'low ({low}) must be less than high ({high}).')
                if item.get('scale') == 'log' and low <= 0:
                    add('error', path, where + '/low', 'A log scale needs low above 0.')
                if item.get('integer') and not (float(low).is_integer() and float(high).is_integer()):
                    add('error', path, where, 'An integer range needs whole numbers for low and high.')
            values = item.get('values')
            if isinstance(values, list) and len({json.dumps(value) for value in values}) != len(values):
                add('error', path, where + '/values', 'The values repeat; list each once.')
        strategy = document.get('strategy') if isinstance(document.get('strategy'), dict) else {}
        if strategy.get('kind') == 'grid':
            for index, item in enumerate(parameters):
                if 'low' in item and 'count' not in item:
                    add('error', path, documents.pointer('parameters', index),
                        'A grid takes count points of a range; add count (2 to 64).')
            if not any(('low' in item and 'count' not in item) for item in parameters):
                size = math.prod(len(_grid_points(item)) for item in parameters) if parameters else 0
                trials = (document.get('budget') or {}).get('trials') if isinstance(document.get('budget'), dict) else None
                if size > GRID_MOST:
                    add('error', path, '/parameters', f'The grid has {size:,} points; at most {GRID_MOST:,} are allowed.')
                elif isinstance(trials, int) and size > trials:
                    add('warning', path, '/budget/trials', f'The grid has {size:,} points and the budget {trials}; '
                                                           f'the first {trials} in order are run.')
        if strategy.get('kind') == 'halving' and strategy.get('unit', 'step') == 'step' and _number(strategy.get('min')) \
                and not float(strategy['min']).is_integer():
            add('error', path, '/strategy/min', 'A rung in steps is a whole number of steps.')
        if strategy.get('kind') == 'halving' and strategy.get('observation') == 'exact' and strategy.get('unit') == 'time':
            add('error', path, '/strategy/observation', 'Use step rungs for exact observations or latest for time.')
        objectives = [item for item in document.get('objectives') or [] if isinstance(item, dict)]
        if len({item.get('metric') for item in objectives}) != len(objectives):
            add('error', path, '/objectives', 'The two objectives name the same metric; name two.')
        recipe = definitions.get(document.get('recipe')) if isinstance(document.get('recipe'), str) else None
        if recipe is None or recipe.kind != 'recipe' or not isinstance(recipe.document, dict):
            continue
        run = recipe.document.get('run') if isinstance(recipe.document.get('run'), dict) else None
        if run is None or 'command' not in run:
            add('error', path, '/recipe', f'{document["recipe"]} has no run.command, so it has no trials to run.')
            continue
        if not isinstance(run.get('settings'), dict):
            add('error', path, '/recipe', f'{document["recipe"]} has no settings written in it'
                + (' (its settings are in a file)' if 'settings_file' in run else '')
                + '; a sweep varies run.settings. Branch from here gives a branch its own copy.')
            continue
        for index, item in enumerate(parameters):
            if isinstance(item.get('path'), str):
                wrong = path_problem(run['settings'], item['path'])
                if wrong:
                    add('error', path, documents.pointer('parameters', index, 'path'), f'{wrong}.')


# ================================================================ the schedule

def rounded(value, integer=False, low=None, high=None):
    """A drawn value as kept: 6 significant digits, or for an integer floor(x + 0.5) within low and high."""
    if integer:
        whole = math.floor(value + 0.5)
        return int(min(high, max(low, whole)))
    return float(f'{value:.6g}')


def _range_value(item, u):
    low, high = float(item['low']), float(item['high'])
    if item.get('scale') == 'log':
        value = math.exp(math.log(low) + u * (math.log(high) - math.log(low)))
    else:
        value = low + u * (high - low)
    return rounded(value, bool(item.get('integer')), low, high)


def _grid_points(item):
    if 'values' in item:
        return list(item['values'])
    count = item.get('count') or 2
    points = []
    for index in range(count):
        value = _range_value(item, index / (count - 1))
        if not any(_same(value, point) for point in points):
            points.append(value)
    return points


def _same(a, b):
    return documents.canonical_value(a) == documents.canonical_value(b)


def _key(values):
    return tuple(documents.canonical_value(value) for value in values)


def schedule(document):
    """Yield {path: value} for each trial in order (section 3); finite for a grid, until exhausted for random."""
    parameters = document['parameters']
    names = [item['path'] for item in parameters]
    strategy = document['strategy']
    if strategy['kind'] == 'grid':
        for combination in itertools.product(*(_grid_points(item) for item in parameters)):
            yield dict(zip(names, combination))
        return
    rng = random.Random(strategy['seed'])
    seen = set()
    misses = 0
    while misses < DRAWS_WITHOUT_NEW:
        drawn = []
        for item in parameters:
            if 'values' in item:
                drawn.append(item['values'][rng.randrange(len(item['values']))])
            else:
                drawn.append(_range_value(item, rng.random()))
        key = _key(drawn)
        if key in seen:
            misses += 1
            continue
        misses = 0
        seen.add(key)
        yield dict(zip(names, drawn))
