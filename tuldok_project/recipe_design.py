"""Derive map links from the author's ordered experimental factors."""
from copy import deepcopy
import math
import re

from . import documents
from .errors import ProjectError


def _invalid(message):
    raise ProjectError(message, 'invalid')


def _level(value, key):
    if (type(value) not in (str, bool, int, float)
            or (type(value) is str and (not value.isprintable() or not value.strip()))
            or (type(value) is float and not math.isfinite(value))):
        _invalid(f'Use a finite number, printable string or boolean for {key}.')
    # Match the factor reader, including the distinction between true, 1 and 1.0.
    try:
        return documents.render_copy(value)
    except ValueError as error:
        raise ProjectError(f'Use a representable JSON value for {key}.', 'invalid') from error


def _controls(controls, seed):
    levels = controls(seed) if callable(controls) else controls
    if not isinstance(levels, dict) or not 1 <= len(levels) <= 50:
        _invalid('Declare 1 to 50 ordered factor names and their control levels.')
    for key in levels:
        if not isinstance(key, str) or not re.fullmatch('[a-z][a-z0-9_]{0,63}', key) or key == 'seed':
            _invalid('Use lowercase setting names other than seed for the design factors.')
    return {key: (_level(value, key), value) for key, value in levels.items()}


def _index(recipes, controls):
    cells, baselines = {}, {}
    order = None
    for ref, doc in recipes.items():
        parsed = documents.parse_reference(ref)
        if not parsed or parsed[0] != 'recipes' or not isinstance(doc, dict) or doc.get('kind') != 'recipe':
            _invalid('Map each recipes/NAME reference to its recipe definition.')
        run = doc.get('run')
        settings = run.get('settings') if isinstance(run, dict) else None
        if not isinstance(settings, dict) or type(settings.get('seed')) is not int:
            _invalid(f'{ref} needs an integer seed in inline run.settings.')
        seed = settings['seed']
        if seed not in baselines:
            baselines[seed] = _controls(controls, seed)
            if order is None:
                order = tuple(baselines[seed])
            elif tuple(baselines[seed]) != order:
                _invalid('Keep the same ordered factor names across seeds.')
        for key in order:
            if key not in settings:
                _invalid(f'{ref} needs the {key} setting.')
        levels = tuple(_level(settings[key], key) for key in order)
        if (seed, levels) in cells:
            other = cells[seed, levels]
            _invalid(f'{ref} and {other} have the same seed and factor levels. Add the missing design factor.')
        cells[seed, levels] = ref
    return cells, baselines, order


def annotate(recipes, controls, *, change, show_values):
    if not isinstance(recipes, dict) or not recipes:
        _invalid('Supply a nonempty dictionary of recipe definitions.')
    if type(show_values) is not bool:
        _invalid('Use a boolean show_values.')
    cells, baselines, order = _index(recipes, controls)
    kinds = change if isinstance(change, dict) else dict.fromkeys(order, change)
    if set(kinds) != set(order) or any(kind not in ('training-policy', 'architecture', 'component', 'refinement')
                                       for kind in kinds.values()):
        _invalid('Choose one recipe change other than sweep-trial, or one for each declared factor.')
    result = {}
    for (seed, levels), ref in cells.items():
        doc = deepcopy(recipes[ref])
        comparisons = []
        primary = None
        for i, (key, (token, base)) in enumerate(baselines[seed].items()):
            if levels[i] == token:
                continue
            other = levels[:i] + (token,) + levels[i+1:]
            if (seed, other) not in cells:
                _invalid(f'Missing {key} control for {ref}. Restore only {key} at seed {seed}.')
            text = f'Vary {key} at seed {seed}.'
            if show_values:
                text = f"Vary {key} from {base} to {doc['run']['settings'][key]} at seed {seed}."
            primary = key
            comparisons.append(dict(recipe=cells[seed, other], explanation=text))

        # Every edge removes exactly one departure from this seed's control.
        links = (dict(derived_from=comparisons[-1]['recipe'], change=kinds[primary], compared_with=comparisons)
                 if comparisons else {})
        for field in ('derived_from', 'change', 'compared_with'):
            if field in doc and (field not in links or doc[field] != links[field]):
                raise ProjectError(f'Review the existing {field} on {ref} before changing its design.', 'conflict')
        doc.update(links)
        problems = documents.schema_problems('recipe', doc)
        if problems:
            _invalid(f'Check the recipe at {ref}{problems[0][0]}.')
        result[ref] = doc
    return result
