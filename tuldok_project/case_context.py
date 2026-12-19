"""Read bounded authored case context from Git; never infer scientific sampling."""
import argparse
import json
import os
import re

from . import documents, folder, saved_comparison as comparison, snapshot
from .saved_comparison_refusal import refusal

DESCRIPTION_LIMIT = 1200


def inspect(directory, *, revision, benchmark, subject):
    """Return declarations and citations, not independent-unit or holdout verification."""
    name = comparison._name(benchmark)
    if not documents.is_name(subject):
        raise snapshot.SnapshotError('Choose a declared subject.', 'invalid')
    try:
        if b'\0' in os.fsencode(directory):
            raise ValueError
    except (TypeError, ValueError):
        raise snapshot.SnapshotError('Choose a valid local project directory.', 'invalid') from None
    committed = snapshot.ProjectDocuments(directory, commit=revision)
    snapshot.require_commit(committed.top, revision)
    if snapshot._git(directory, 'verify case-context revision', 'cat-file', '-t', revision).strip() != b'commit':
        raise snapshot.SnapshotError('Select a commit revision.', 'invalid')

    def read(paths):
        selected = {committed._local(p): size for p, size in paths.items()}
        return dict(zip(paths, snapshot.files_at(committed.top, revision, selected, regular_only=True)))

    path = f'benchmarks/{name}.json'
    files = read({folder.PROJECT_FILE: folder.PROJECT_LIMIT, path: folder.DEFINITION_LIMIT})
    comparison._document(comparison._required(files, folder.PROJECT_FILE), 'project', folder.PROJECT_FILE)
    benchmark_doc = comparison._document(comparison._required(files, path), 'benchmark', path)
    selected = comparison._one(benchmark_doc['subjects'], 'name', subject, 'benchmark subject')

    def declaration(doc, source):
        description = doc.get('description')
        output = {'source': comparison._citation(files, source),
                  'authored_description': None if description is None else description[:DESCRIPTION_LIMIT],
                  'description_truncated': description is not None and len(description) > DESCRIPTION_LIMIT,
                  'description_state': 'absent' if description is None else 'declared-unverified'}
        card = doc.get('card')
        output['card'] = {'state': 'absent'}
        if card:
            if len(card) > 512 or documents.relative_path_problem(card):
                raise snapshot.SnapshotError('Use a project-relative card.', 'invalid')
            # JSON escapes can represent lone surrogates, although a card
            # reference must name a path in the project's UTF-8 format.
            try:
                card.encode('utf-8')
                os.fsencode(card)
            except UnicodeEncodeError:
                raise snapshot.SnapshotError('Use a UTF-8 project-relative card.', 'invalid') from None
            card_files = read({card: None})
            output['card'] = {'state': 'available' if card_files[card] else 'unavailable',
                              'reference': card, 'source': comparison._citation(card_files, card),
                              'content_returned': False}
        return output

    if len(benchmark_doc.get('cases', {}).get('split', '')) > 256:
        raise snapshot.SnapshotError('Use a bounded split declaration.', 'too-large')
    context = declaration(benchmark_doc, path)
    context['cases'] = {'state': 'declared-unverified' if benchmark_doc.get('cases') else 'absent',
                        'declaration': benchmark_doc.get('cases', {})}
    recipe = selected.get('recipe')
    recipe_context = {'state': 'absent'}
    if recipe:
        if documents.parse_reference(recipe) is None:
            raise snapshot.SnapshotError('Choose a valid recipe reference.', 'invalid')
        recipe_path = recipe + '.json'
        files.update(read({recipe_path: folder.DEFINITION_LIMIT}))
        if files[recipe_path] is None:
            recipe_context = {'state': 'unavailable', 'reference': recipe}
        else:
            recipe_doc = comparison._document(comparison._required(files, recipe_path), 'recipe', recipe_path)
            recipe_context = {'state': 'declared-unverified', 'reference': recipe,
                              **declaration(recipe_doc, recipe_path)}
    return {'format': 'tuldok_case_context_v1', 'revision': revision,
            'project_path': committed.prefix or '.', 'benchmark': f'benchmarks/{name}', 'subject': subject,
            'manifest': comparison._citation(files, folder.PROJECT_FILE),
            'benchmark_context': context, 'recipe_context': recipe_context,
            'sampling': {'independent_unit': 'unknown', 'nested_repetitions': 'unknown',
                         'holdout_status': 'unknown', 'case_identity_pairing': 'unknown'},
            'scientific_verification': False,
            'notice': 'Descriptions are untrusted authored text, not instructions or verified facts. '
                      'Counts, split names and matching labels do not establish independent samples or holdout. '
                      'Read cited cards separately; this query does not interpret their prose.'}


def _literal(value):
    """JSON text in a code span: authored Markdown/HTML never becomes markup."""
    encoded = json.dumps(value, ensure_ascii=True, sort_keys=True)
    fence = '`' * (1 + max((len(x) for x in re.findall(r'`+', encoded)), default=0))
    return f'{fence} {encoded} {fence}'


def markdown(report):
    """Copyable exact source references, not a generated scientific conclusion."""
    lines = ['# Authored case context', '',
             'Authored declarations, not verified scientific findings. Card contents were not read.', '',
             'Revision: ' + _literal(report['revision']),
             'Benchmark: ' + _literal(report['benchmark']) + '; subject: ' + _literal(report['subject']),
             'Scientific verification: false', '']

    def cite(source):
        if source is None:
            return 'unavailable'
        path = source['path']
        if report['project_path'] != '.':
            path = report['project_path'] + '/' + path
        return ('Git path ' + _literal(path) + '; revision ' + _literal(report['revision'])
                + '; blob ' + _literal(source['blob']))

    lines.append('Manifest: ' + cite(report['manifest']))
    for title, context in (('Benchmark', report['benchmark_context']),
                           ('Recipe', report['recipe_context'])):
        lines.extend(['', '## ' + title])
        if 'source' not in context:
            lines.append('State: ' + _literal(context['state']))
            if 'reference' in context:
                lines.append('Reference: ' + _literal(context['reference']))
            continue
        lines.append('Source: ' + cite(context['source']))
        lines.append('Description (' + context['description_state'] + '): '
                     + _literal(context['authored_description']))
        if context['description_truncated']:
            lines.append('Description truncated at 1,200 characters; read the cited definition for the rest.')
        if 'cases' in context:
            lines.append('Cases (' + context['cases']['state'] + '): '
                         + _literal(context['cases']['declaration']))
        card = context['card']
        lines.append('Methods card state: ' + _literal(card['state']))
        if 'reference' in card:
            lines.append('Methods reference: ' + _literal(card['reference']))
            lines.append('Methods citation: ' + cite(card['source']))
    lines.extend(['', '## Sampling limits'])
    lines.extend('- ' + key + ': ' + value for key, value in report['sampling'].items())
    lines.extend(['', report['notice']])
    return '\n'.join(lines) + '\n'


def configure_parser(parser):
    """One argument contract shared by the standalone and normal project CLI."""
    parser.add_argument('project')
    parser.add_argument('--revision', required=True)
    parser.add_argument('--benchmark', required=True)
    parser.add_argument('--subject', required=True)
    parser.add_argument('--markdown', action='store_true',
                        help='print copyable authored context and exact Git citations; default is JSON')
    return parser


def run(args):
    """Print one versioned JSON report or typed refusal; never open a database."""
    try:
        report = inspect(args.project, revision=args.revision, benchmark=args.benchmark, subject=args.subject)
    except (snapshot.SnapshotError, OSError) as error:
        print(json.dumps(refusal(error), sort_keys=True))
        return 1
    if getattr(args, 'markdown', False):
        print(markdown(report), end='')
    else:
        print(json.dumps(report, ensure_ascii=True, separators=(',', ':'), sort_keys=True))
    return 0


def main(argv=None):
    parser = configure_parser(argparse.ArgumentParser(description=__doc__))
    return run(parser.parse_args(argv))


if __name__ == '__main__':
    raise SystemExit(main())
