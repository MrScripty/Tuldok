"""Facts derivable from a validation receipt without interpreting authored text."""
from typing import Literal, TypedDict


class StudyFindings(TypedDict):
    """Independent conclusions from one checked validation selection."""

    coverage: Literal['matched', 'different', 'unchecked']
    producers: Literal['cited', 'different', 'mixed', 'unknown']
    producer_scope: Literal['available', 'checked']
    objectives: Literal['met', 'missed', 'unevaluable', 'undeclared', 'unverified']
    interpretation: Literal['unchecked']


def findings(receipt) -> StudyFindings:
    """Keep file agreement, producer identity and declared study outcomes independent."""
    coverage = receipt['coverage']['validation']
    pending = coverage == 'unchecked'
    producers = receipt.get('pending_producers', {}) if pending else receipt['producers']
    kinds = set(producers)
    if kinds == {'cited-run', 'different-run'}:
        identity = 'mixed'
    elif kinds == {'cited-run'}:
        identity = 'cited'
    elif kinds == {'different-run'}:
        identity = 'different'
    else:
        identity = 'unknown'

    # The counters describe local results. Attribute a decision to the cited
    # study only after the whole selection matches by its recorded methods.
    rules = receipt['objectives']
    if not rules:
        outcome = 'undeclared'
    elif coverage != 'matched':
        outcome = 'unverified'
    elif 'missed' in rules:
        outcome = 'missed'
    elif set(rules) == {'met'}:
        outcome = 'met'
    else:
        outcome = 'unevaluable'

    return StudyFindings(coverage=coverage, producers=identity, producer_scope='available' if pending else 'checked',
                         objectives=outcome, interpretation='unchecked')
