"""Command line for project folders: `python -m tuldok_project <command> FOLDER ...`.

Owns the command-line surface of the package: parsing arguments, printing
reports as aligned text for a person or as one JSON document, and the exit
status (0 done, 1 refused or failed, 2 usage error, 3 unmet optional analysis gate). `check` reads the folder
alone (check.check_folder). `case-context` and `compare-saved-evidence` read
committed Git evidence without a database. Other commands work on the folder's database
copy through store.open_project: it opens the project (importing what changed
on disk), does its one piece of work and closes the Project before exiting, so
the project's lock is never held past the command. `results` and `values` read
benchmark results from the database only; `import-values` checks every values
file before it imports any. `chart` and `report` draw from the summary rows in
the database (charts.py) and never read a results or values file. `plan` lists
what has to be built for some definitions (plan.py) and runs nothing. A benchmark
or chart may be named bare (`rollout`) or as a reference (`benchmarks/rollout`).
`environments`, `connect`, `check-environment`, `set-up` and `disconnect`
work with the interpreters that fulfil environments on this machine
(environments.py). An environment may be named bare too. `resume`
and `check-trials` inspect by default and require `--build` to run work.
`build` makes the plan, closes the project, asks
for confirmation and runs the plan with builds.execute, which opens the
project only between commands; `runs` and `products` list what was built.
`run`, `progress`, `cancel` and `stop` work on one run, named by its id or a
prefix of it, while a build runs in another process: they open the project
only for a moment (waiting while a build has it open) and read the run's logs
with it closed. `estimate` runs the build steps' estimate commands; `plan` shows what it stored.
`branch` prints a new recipe branched from one (workspace.draft_branch) and,
with --keep, stores it as an unsaved edit; `revert` puts a definition's file
back in place of its unsaved edit or removal.
`map` prints the project's map (workspace.py): its groups with how many
models of each kind of change they hold, the lines, the comparisons and the
track, from the database only. `note` prints one file under notes/, read
from the folder on disk by default or a named Git commit, without the database.
`requests`, `approve` and `decline` work on the build requests asked through
the app (build_requests.py); approving and declining act as the owner, as
the actor "command line", and write an activity row each. An approved
request is run by the app serving the folder, not here.
"""
import argparse
import contextlib
import gc
import json
import os
import sys
import time


@contextlib.contextmanager
def _loading():
    """Import without collecting garbage, then leave what was loaded out of every later collection.

    Modules live as long as the process, so looking through them for garbage only
    costs time. In a process that runs one command only, never in one that imported this.
    """
    if __name__ == '__main__':
        gc.disable()
    try:
        yield
    finally:
        if __name__ == '__main__':
            gc.freeze()
            gc.enable()


with _loading():
    from . import usage
    from . import documents, folder as folder_reader, results as results_format
    from .operations import CHANGES, STUDY_NOTE, TABLE_PAGE_SIZE
    from .check import check_folder, missing_code_path_message

DATABASE_VARIABLE = 'TULDOK_DATABASE_URL'
KINDS = tuple(sorted(documents.KINDS.values()))
THEMES = ('light', 'dark')
REASON_CHARACTERS = 400
COMMAND_LINE = {'actor_id': None, 'kind': 'owner', 'label': 'command line'}   # who approves and declines here
OPEN_WAIT_SECONDS = 5.0     # how long a command waits for a project that the app or another command has open


class UsageError(Exception):
    """A command that cannot start as given; exit status 2."""


# ------------------------------------------------------------- arguments

class _OneIdentity(argparse.Action):
    def __call__(self, parser, namespace, values, option_string=None):
        if getattr(namespace, self.dest, None) is not None:
            raise argparse.ArgumentError(self, 'choose one run ID' if self.dest == 'from_run' else 'choose one plan ID')
        setattr(namespace, self.dest, values)


class _ProjectParser(argparse.ArgumentParser):
    def parse_known_args(self, args=None, namespace=None):
        parsed, extra = super().parse_known_args(args, namespace)
        # argparse can consume an optional positional as absent before an intervening option.
        # Preserve 'uncertainty project --unit fit metric --pair ...' for existing callers.
        if (getattr(parsed, 'command', None) == 'uncertainty' and parsed.metric is None
                and not parsed.comparisons and len(extra) == 1 and not extra[0].startswith('-')):
            parsed.metric = extra[0]
            return parsed, []
        return parsed, extra

    def parse_args(self, args=None, namespace=None):
        words = list(sys.argv[1:] if args is None else args)
        if not words or words[0] not in ('sources', 'capture', 'script', 'trial') or words.count('--') < 2:
            return super().parse_args(words, namespace)

        # Early Python 3.12 argparse strips a '--' from *each* positional.
        # Only the first terminates Tuldok options. Protect subsequent literals,
        # even when the terminator precedes the project folder or step name.
        marker = '__tuldok_double_dash__'
        while marker in words:
            marker += '_'
        start = words.index('--') + 1
        words[start:] = [marker if word == '--' else word for word in words[start:]]
        parsed = super().parse_args(words, namespace)
        for field in ('code_root', 'folder', 'name'):
            if getattr(parsed, field, None) == marker:
                setattr(parsed, field, '--')
        parsed.argv = ['--' if word == marker else word for word in parsed.argv]
        return parsed


class _NotThisCommand(Exception):
    """The parser of one command cannot answer for the whole command line."""


class _OneCommandParser(_ProjectParser):
    def error(self, message):
        raise _NotThisCommand


class _Skipped:
    """Stands in for the parser of a command that was not asked for, and for all that is made or changed on it."""

    def _itself(self, *arguments, **named):
        return self

    __getattr__ = __call__ = __iadd__ = __setitem__ = _itself


class _OneCommand:
    """The add_parser of argparse's subparsers, for one command name."""

    def __init__(self, commands, name):
        self._commands, self._name = commands, name

    def add_parser(self, name, **options):
        return self._commands.add_parser(name, **options) if name == self._name else _Skipped()


def _parse(argv):
    """The parsed command line. Only the command it names is described to argparse, unless something is wrong with it."""
    words = sys.argv[1:] if argv is None else list(argv)
    if words and not words[0].startswith('-'):
        try:
            return _parser(only=words[0]).parse_args(words)
        except _NotThisCommand:
            pass    # the full parser words the error, or accepts what this one did not know
    return _parser().parse_args(argv)


def _add_comparison_pins(parser, first, second):
    for flag, side in (('--expect-inventory', first), ('--expect-other-inventory', second)):
        parser.add_argument(flag, metavar='SHA256', action='append',
                            help=f'require this SHA-256 for {side} products.json (one per supplied directory)')


def _parser(only=None):
    discover = ('Inspect a script before a trial  tu sources . -- python fit.py\n'
                'Preview work before a build      tu plan PROJECT steps/NAME\n'
                'Investigate a failed fit         tu decision-review PROJECT recipes/NAME --json\n'
                '\n'
                'Committed proposals: tu decision-proposal list PROJECT --revision FULL_COMMIT\n'
                'Named saved comparison: tu compare-saved-evidence PROJECT --check-review FILE\n'
                'Saved validation case: tu saved-case PROJECT --summary\n'
                'Named replay receipt: tu resume PROJECT RECEIPT --summary')
    kind = _ProjectParser if only is None else _OneCommandParser
    parser = kind(prog='python -m tuldok_project',
                  description='Work with a Tuldok project folder.\n' + discover,
                  formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest='command', required=True, metavar='COMMAND', title='commands')
    if only is not None:
        commands = _OneCommand(commands, only)
    check = commands.add_parser('check', help='validate a project folder')
    check.add_argument('folder', help='the project folder (the one holding tuldok.json)')
    check.add_argument('--no-code', action='store_true', help='do not look up paths in the code root')
    check.add_argument('--json', action='store_true', help='print the report as one JSON object')
    doctor = commands.add_parser('doctor', help='check installation and optional project runtime',
                                 description='Query local storage without opening a project. An explicitly chosen '
                                             'trusted Python runs in isolation with CUDA hidden to compare package pins.')
    doctor.add_argument('folder', nargs='?', help='optional project folder containing tuldok.json')
    doctor.add_argument('--interpreter', help='absolute path of the trusted Python to check against a project')
    doctor.add_argument('--environment', help='project environment name, required if there are multiple')
    doctor.add_argument('--benchmark', help='check the committed summary and producer evidence before rebuilding')
    doctor.add_argument('--check-run-paths', action='store_true',
                        help='check saved run and product directories against the current project home')
    doctor.add_argument('--json', action='store_true', help='print the checks and recovery actions as JSON')
    gpu = commands.add_parser('gpu-status', help='check GPU memory and desktop use without starting CUDA')
    gpu.add_argument('--observe', type=_positive, metavar='SECONDS',
                     help='recheck for 1–300 seconds after admission, stopping at the first refusal')
    gpu.add_argument('--json', action='store_true', help='print policy, aggregate readings and decision as JSON')
    home = commands.add_parser('home', help="show the parent directory of local project homes",
                               description="Show the directory that holds every project's local home, or save it "
                                           'as a setting with --set.')
    home.add_argument('--set', metavar='PATH', help='save this absolute path as the setting; made when missing')
    home.add_argument('--json', action='store_true', help='print one JSON document')
    new = commands.add_parser('new', help='create a folder with only tuldok.json',
                              description='Make a new project folder holding tuldok.json alone.')
    new.add_argument('folder', help='the folder to make; it must not exist, or be an empty directory')
    new.add_argument('--name', required=True, help='the name of the project, 1 to 120 characters')
    new.add_argument('--code-root', default='.', metavar='PATH',
                     help="the code root, relative to the folder (default '.')")
    new.add_argument('--json', action='store_true', help='print one JSON document')
    export = commands.add_parser('preview-export', help='review local Git files, replay receipts and cited sources')
    export.add_argument('folder', help='the project folder holding tuldok.json')
    export.add_argument('--snapshot', action='store_true', help='review just the current tree without prior history')
    export.add_argument('--json', action='store_true', help='print the complete review as JSON')
    export = commands.add_parser('export', help='save a locally reviewed Git bundle; never push or publish')
    export.add_argument('folder', help='the project folder holding tuldok.json')
    export.add_argument('destination', help='a new local bundle file outside the repository')
    export.add_argument('--review', required=True, metavar='FILE',
                        help='the complete preview-export --json output, after local review of inventory and warnings')
    export.add_argument('--json', action='store_true', help='print the saved local destination and reviewed scope')
    proposal = commands.add_parser(
        'decision-proposal', help='find, preview or reopen committed research proposals; never approve work',
        description='Read an authored handoff without running project code or opening a database:\n'
                    '  tu decision-proposal list PROJECT --revision FULL_COMMIT\n'
                    '  tu decision-proposal open-many PROJECT NOTE [NOTE ...] --revision FULL_COMMIT --compact\n'
                    'Use the returned revision and the note value from each chosen row (one to four).\n'
                    'For a short handoff with shared evidence, use --brief on open-many.\n'
                    'For a linked comparison stored under notes/, recheck its exact committed report:\n'
                    '  tu compare-saved-evidence PROJECT --from-review-note REPORT_NOTE FULL_BASIS_COMMIT --compact\n'
                    'REPORT_NOTE is proposal.comparison_report.path without the leading notes/.\n'
                    'Use proposal.basis_revision for FULL_BASIS_COMMIT. In --brief, the linked report source\n'
                    'provides the same path and revision as source.path and source.revision.\n'
                    'The basis holds the report, not necessarily the proposal delivery or --compare-to commit.\n'
                    'The report names its evidence commit separately. Do not substitute the working file.\n'
                    'Use --check-review only for a separately supplied report file.\n'
                    'A checked report is not scientific verification or approval.',
        formatter_class=argparse.RawDescriptionHelpFormatter)
    proposal_commands = proposal.add_subparsers(dest='proposal_action', required=True)
    list_proposals = proposal_commands.add_parser(
        'list', help='list bounded authored proposals at one committed revision; no checks or execution')
    list_proposals.add_argument('folder', help='the project folder holding tuldok.json')
    list_proposals.add_argument('--revision', required=True, help='full local Git commit to inspect')

    preview = proposal_commands.add_parser('preview', help='print a proposed note; no files are written')
    preview.add_argument('folder', help='the project folder holding tuldok.json')
    preview.add_argument('--revision', required=True, help='full local Git commit for the rule and declared files')
    preview.add_argument('--question', required=True, help='share-safe authored research question')
    preview.add_argument('--rationale', required=True, help='share-safe authored reason for the next test')
    preview.add_argument('--next-test', required=True, help='share-safe authored proposal, not a command to run')
    preview.add_argument('--target', help='optional exact committed steps/NAME for a separate plan preview')
    preview.add_argument('--rule', required=True, help='project-relative decision-rule JSON path')
    preview.add_argument('--comparison-report',
                         help='optional project-relative committed saved comparison to recheck against its history')
    for option in ('evidence', 'input'):
        preview.add_argument('--' + option, action='append', nargs=2, required=True, metavar=('SCOPE', 'PATH'),
                             help='repeat as needed; scope is project or code; use a path relative to that scope')
    reopen = proposal_commands.add_parser('open', help='recheck an explicitly named committed proposal')
    reopen.add_argument('folder', help='the project folder holding tuldok.json')
    reopen.add_argument('note', help='proposal path relative to the project notes directory')
    reopen.add_argument('--revision', required=True, help='full local Git commit holding the proposal')
    reopen.add_argument('--compare-to', help='optional full local Git commit to check for relevant changes')
    reopen_many = proposal_commands.add_parser(
        'open-many', help='recheck up to four explicitly named committed proposals, in selection order',
        description='Print one JSON array in the supplied order, or a compact handoff object with --brief. '
                    'Check each choice for a refusal; a successful command does not mean all notes rechecked.')
    reopen_many.add_argument('folder', help='the project folder holding tuldok.json')
    reopen_many.add_argument('notes', nargs='+', metavar='NOTE', help='one to four exact paths relative to notes/')
    reopen_many.add_argument('--revision', required=True, help='full local Git commit holding the proposals')
    reopen_many.add_argument('--compare-to', help='optional full local Git commit to check for relevant changes')
    for review in (reopen, reopen_many):
        review.add_argument('--absolute-summary-side', metavar='{baseline,candidate}',
                            help='optional frozen summary for arithmetic range membership, not scientific evidence')
    reopen_many.add_argument('--compact', action='store_true', help='emit the same JSON values without indentation')
    reopen_many.add_argument('--brief', action='store_true',
                             help='emit one compact handoff object with shared evidence; --compact is optional')
    proposal_plan = proposal_commands.add_parser(
        'plan', help='preview one pinned proposal target in the configured workspace; never request work')
    proposal_plan.add_argument('folder', help='the project folder holding tuldok.json')
    proposal_plan.add_argument('name', help='short note name without its .json extension')
    proposal_plan.add_argument('--revision', required=True, help='full local Git commit holding the proposal')
    proposal_plan.add_argument('--database-url', help=f'the Postgres database; default ${DATABASE_VARIABLE}')

    from . import case_context
    case_context.configure_parser(commands.add_parser(
        'case-context', help='read case definitions and methods citations offline',
        description=case_context.__doc__))
    saved = commands.add_parser('compare-saved-evidence',
                                help='compare committed benchmark summaries offline',
                                epilog='For notes/prior.json, use: tu compare-saved-evidence PROJECT '
                                       '--from-review-note prior.json FULL_NOTE_COMMIT --compact')
    saved.add_argument('folder', help='the project folder holding tuldok.json')
    selection = saved.add_mutually_exclusive_group(required=True)
    selection.add_argument('--revision', help='the full Git commit to read')
    selection.add_argument('--check-review', metavar='FILE',
                           help='recompute and verify a previously saved JSON report')
    selection.add_argument('--from-review-note', nargs=2, metavar=('NOTES_RELATIVE_PATH', 'NOTE_COMMIT'),
                           help='verify a comparison stored under the project notes directory at this full local Git '
                                'commit. The report separately identifies its own evidence commit.')
    for side in ('baseline', 'candidate'):
        saved.add_argument(f'--{side}-benchmark', help=f'{side} benchmark name')
        saved.add_argument(f'--{side}-subject', help=f'exact {side} subject name')
    metric_selection = saved.add_mutually_exclusive_group()
    metric_selection.add_argument('--metric', help='exact metric name')
    metric_selection.add_argument('--metrics', nargs='+', metavar='METRIC',
                                  help='one to sixteen explicit metrics; return ordered unchanged reports')
    saved.add_argument('--coverage', action='store_true',
                       help='read planned, assessment-expected, measured and unavailable counts for one metric '
                            'with --revision or a checked --from-review-note; output is not a saved report')
    saved.add_argument('--compact', action='store_true', help='emit the same JSON values without indentation')
    # --co abbreviated --compact before --coverage made that spelling ambiguous.
    saved.add_argument('--co', dest='compact', action='store_true', help=argparse.SUPPRESS)
    saved.add_argument('--json', action='store_true', help='emit machine-readable JSON (the default)')
    saved.add_argument('--save-review', metavar='NEW_FILE',
                       help='save the comparison as JSON, refusing any existing destination')
    note = commands.add_parser('note', help='print one file under the notes directory of a project folder',
                               description='Print one file under the notes directory of a project folder.')
    note.add_argument('folder', help='the project folder (the one holding tuldok.json)')
    note.add_argument('path', help='the path relative to notes/, for example fits/early-fit.md')
    note.add_argument('--revision', metavar='FULL_COMMIT',
                      help='read the committed note instead of the working copy')

    note.add_argument('--lines', metavar='START:END',
                      help='with --revision, read 1-based inclusive LF lines (at most 200 lines / 64 KiB)')

    notes = commands.add_parser('experiment-notes', help='read committed experiment reports without checking results')
    notes.add_argument('folder', help='the project folder holding tuldok.json')
    notes.add_argument('--json', action='store_true', help='include Git revision, paths, targets and unchecked text')

    experiment = commands.add_parser('experiment', help='start a separate experiment with a unique step or benchmark name',
                                     description='Create a directory for a new step or benchmark. Reuse the name for the '
                                                 'Python module, tests and note. Saves no definition and runs nothing.')
    experiment.add_argument('label', help='short lowercase name for the idea, e.g. mixed-term')
    experiment.add_argument('--code-root', default='.', help='existing code directory, defaults to the current directory')
    display = experiment.add_mutually_exclusive_group()
    display.add_argument('--name-only', action='store_true', help='print only the directory name for shell scripts')
    display.add_argument('--json', action='store_true', help='print paths and Python command as JSON')

    sources = commands.add_parser('sources', help='suggest local Python dependencies as JSON without running code')
    sources.add_argument('code_root', help='source directory, often .')
    sources.add_argument('argv', nargs='+', help='after -- give python or python3, a script or -m module and arguments')

    database = argparse.ArgumentParser(add_help=False)
    database.add_argument('folder', help='the project folder (the one holding tuldok.json)')
    database.add_argument('--database-url', help=f'the Postgres database; default ${DATABASE_VARIABLE}')

    relocate = commands.add_parser('relocate-runs', parents=[database],
        help='review paths in a restored database against an existing copy under the selected home')
    relocate.add_argument('--apply', metavar='REVIEW', help='recheck and update recorded directories for this review')
    relocate.add_argument('--json', action='store_true', help='print one JSON document')

    ordinary = argparse.ArgumentParser(add_help=False)
    ordinary.add_argument('--environment', help='environment name, defaults to the device name')
    ordinary.add_argument('--device', choices=('cpu', 'cuda'), help='execution device, defaults to cpu')
    ordinary.add_argument('--source', action='append', default=[], help='additional relative source path')
    ordinary.add_argument('--input', action='append', default=[], metavar='NAME=REFERENCE:OUTPUT')
    ordinary.add_argument('--seconds', type=int, help='wall limit for this step')

    capture = commands.add_parser('capture', parents=[ordinary],
                                  help='suggest local sources and installed packages for an existing Python script',
                                  description='Run a trusted Python for package metadata with CUDA hidden. '
                                              'Review the JSON before using script or trial PROJECT --from-preview FILE.')
    capture.add_argument('folder', help='initialized project folder containing tuldok.json')
    capture.add_argument('name', help='new step name')
    capture.add_argument('argv', nargs='+', help='after -- give python, a script or -m module and arguments')
    capture.add_argument('--interpreter', required=True, help='absolute path to a trusted Python interpreter')
    capture.add_argument('--output', action='append', required=True, metavar='NAME=PATH')
    capture.add_argument('--use', action='append', default=[], metavar='PACKAGE', help='also pin a plugin or extra')
    capture.add_argument('--map', dest='mapping', action='append', default=[], metavar='IMPORT=DISTRIBUTION',
                         help='specify the distribution providing a top-level import')
    capture.add_argument('--ignore-import', action='append', default=[], metavar='IMPORT',
                         help='omit an optional import after reviewing it')

    configured = argparse.ArgumentParser(add_help=False, parents=[database, ordinary])
    configured.add_argument('--sources-from', metavar='FILE',
                            help='reuse reviewed JSON from sources . -- python fit.py, plus any --source paths')
    script = commands.add_parser('script', parents=[configured],
                                 help='save a Python command as a new step or benchmark. See docs/agent-quickstart.md',
                                 epilog='Save an unchanged --preview --for-save result with PROJECT --from-preview FILE. '
                                        'For another panel with the same evaluator, see tu vary --help.')
    script.add_argument('--output', action='append', metavar='NAME=PATH')
    script.add_argument('name', nargs='?', help='new step name (omit with --from-preview)')
    script.add_argument('argv', nargs='*', help='after -- give python, script and arguments')
    script.add_argument('--preview', action='store_true', help='print a checked declaration without saving or running it')
    script.add_argument('--for-save', action='store_true', help='bind a preview to an initialized project for later save')
    script.add_argument('--from-preview', metavar='FILE', help='save an exact project-bound declaration without running it')
    script.add_argument('--local-input', action='append', default=[], metavar='NAME=PIN',
                        help='declare a pinned data argument such as {env.DATA} with its file: or tree: digest')
    script.add_argument('--pin-local-file', action='append', default=[], nargs=2,
                        metavar=('NAME', 'CODE_ROOT_RELATIVE_FILE'),
                        help='Use a regular file path relative to code_root in tuldok.json, not to the current '
                             'directory or project folder. Preview pins up to 16 MiB; --from-preview reselects '
                             'the same file contents by name. The private path is not retained.')
    script.add_argument('--title', help='display name or research question')
    script.add_argument('--study', metavar='FILE', help='benchmark fields as JSON, or - for stdin. Declare --output results=PATH')
    pins = script.add_mutually_exclusive_group()
    pins.add_argument('--package', action='append', default=[], metavar='NAME=VERSION')
    pins.add_argument('--stdlib', action='store_true', help='declare Python with no third-party package requirements')
    script.add_argument('--python', help='Python version for a new environment, defaults to this major.minor')
    trial = commands.add_parser('trial', parents=[configured],
                                help='save and try a local Python step. To change a saved command see vary',
                                epilog='Example: trial --cpu "$CPU" --use numpy --output cases=cases.csv project '
                                       'control -- python fit.py {output}/cases.csv')
    trial.add_argument('--output', action='append', metavar='NAME=PATH')
    trial.add_argument('name', nargs='?', help='new step name (omit with --from-preview)')
    trial.add_argument('argv', nargs='*', help='after -- give python, script and arguments')
    trial.add_argument('--from-preview', metavar='FILE',
                       help='save and try a trusted capture or saveable step preview with its reviewed limits')
    trial.add_argument('--pin-local-file', action='append', default=[], nargs=2,
                       metavar=('NAME', 'CODE_ROOT_RELATIVE_FILE'),
                       help='reselect and use a file pinned in --from-preview relative to the project code root')
    interpreter = trial.add_mutually_exclusive_group()
    interpreter.add_argument('--cpu', help='absolute path of a trusted CPU Python interpreter')
    interpreter.add_argument('--cuda', metavar='PYTHON',
                             help='select CUDA with an absolute interpreter path. Include --use torch or --use jax on first use')
    installed = trial.add_mutually_exclusive_group()
    installed.add_argument('--stdlib', action='store_true', help='declare Python with no third-party package requirements')
    installed.add_argument('--use', action='append', default=[], metavar='PACKAGE',
                       help='pin an installed package from --cpu or --cuda. Repeat for each package on first use')
    trial.add_argument('--env', action='append', default=[], metavar='NAME=VALUE', help='local variable. Use {env.DATA} as an argument to pin a file or directory passed with --env DATA=PATH')
    trial.add_argument('--yes', action='store_true', help='confirm this local exploratory command without a prompt')

    vary = commands.add_parser('vary', parents=[database],
                               help='vary a step or save a benchmark variant with --save-only',
                               epilog='Example: vary project baseline second --replace baseline=validation '
                                      '--output rows=validation.csv --preview. Benchmark: vary project benchmarks/score '
                                      'NAME --module NAME.model --replace validation=matched --cases 8 --preview. '
                                      'Use tu experiment LABEL for a unique name. Save benchmark previews with '
                                      '--from-preview FILE --save-only and plan the build separately.')
    vary.add_argument('parent', nargs='?', help='step name, steps/NAME or benchmarks/NAME')
    vary.add_argument('name', nargs='?', help='new name without a directory')
    vary.add_argument('--title', help='step or benchmark title (defaults to the new name)')
    vary.add_argument('--description', help='explain the purpose of the new step or benchmark')
    vary.add_argument('--cases', type=int, help='new benchmark case count, retaining the dataset and split')
    entry = vary.add_mutually_exclusive_group()
    entry.add_argument('--module', metavar='NAME.model',
                       help='write the local module before previewing it. Run with -m and keep the original sources')
    entry.add_argument('--script', metavar='FILE.py',
                       help='use a separate Python file and keep the original sources for replay')
    vary.add_argument('--replace', action='append', default=[], metavar='OLD=NEW',
                      help="change one exact application argument. For flags use --replace=--old=--new. "
                           "To bind a literal benchmark result name, use --replace 'OLD={benchmark.name}'")
    vary.add_argument('--drop', action='append', default=[], metavar='ARG', help='remove one argument, e.g. --drop=--baseline')
    vary.add_argument('--append', action='append', default=[], metavar='ARG', help='append one argument, repeat in order')
    vary.add_argument('--output', action='append', default=[], metavar='NAME=PATH',
                      help='change an existing named output path and its exact {output}/PATH argument')
    vary.add_argument('--preview', action='store_true', help='print the proposed definition and review ID as JSON without saving')
    vary.add_argument('--save-only', action='store_true',
                      help='save the new definition and print its JSON proposal without running it. Review before building')
    vary.add_argument('--from-preview', metavar='FILE', help='use the saved preview instead of names and edits')
    vary.add_argument('--review', help='require this review ID when repeating the edits')
    vary.add_argument('--env', action='append', default=[], metavar='NAME=VALUE', help='supply local bindings again')
    vary.add_argument('--yes', action='store_true', help='confirm this local exploratory command without a prompt')

    backup = commands.add_parser('backup-project', parents=[database],
                                 help='back up private Git history, database and run folders')
    backup.add_argument('destination', help='new directory outside the checkout and product storage')
    backup.add_argument('--include-library', metavar='FILE',
                        help='include the full private research map JSON, including other studies and excluding linked files')
    backup.add_argument('--json', action='store_true')
    verify_backup = commands.add_parser('verify-backup', help='check a private backup offline')
    verify_backup.add_argument('directory')
    verify_backup.add_argument('--expect', help='compare with the original backup SHA-256')
    verify_backup.add_argument('--checkpoints', action='store_true',
                               help='verify published checkpoint files in all outputs, including completed fits')
    verify_backup.add_argument('--json', action='store_true')

    opening = argparse.ArgumentParser(add_help=False, parents=[database])
    opening.add_argument('--rebind', action='store_true',
                         help='take the copy over from the folder it is bound to and bind it to this one')
    conflict = opening.add_mutually_exclusive_group()
    conflict.add_argument('--keep', dest='on_conflict', action='store_const', const='keep',
                          help='where a file changed on disk and has unsaved edits here, keep the edits')
    conflict.add_argument('--discard', dest='on_conflict', action='store_const', const='discard',
                          help='where a file changed on disk and has unsaved edits here, take the file')

    reading = argparse.ArgumentParser(add_help=False, parents=[opening])
    reading.add_argument('--json', action='store_true', help='print one JSON document')

    def add(name, parents, help_text):
        return commands.add_parser(name, parents=parents, help=help_text, description=help_text)

    add('open', [reading], 'open a project and import changed files')
    listing = add('list', [reading], 'list the definitions with their state')
    listing.add_argument('--kind', choices=KINDS, help='only definitions of this kind')
    show = add('show', [reading], 'show one definition, what it uses and what uses it')
    show.add_argument('reference', help='for example recipes/pilot-dense-k1')
    graph = add('graph', [reading], 'show definition states and dependencies')
    graph.add_argument('--order', action='store_true', help='print the build order instead')
    add('status', [reading], 'list unsaved edits and changed project files')
    add('map', [reading], 'show model groups, ancestry, comparisons and track')
    setting = add('set', [opening], 'replace or add a definition in the database (not saved to the folder)')
    setting.add_argument('reference', help='for example recipes/pilot-dense-k1')
    setting.add_argument('file', help='the file holding the new definition text')
    removing = add('remove', [opening], 'remove a definition in the database (not saved to the folder)')
    removing.add_argument('reference', help='for example recipes/pilot-dense-k1')
    # Not [reading]: there --keep keeps unsaved edits in a conflict; here it keeps the branch (spec-w3.md section 2).
    branching = add('branch', [database], "print a new recipe branched from a recipe, with its name and problems")
    branching.set_defaults(on_conflict=None)
    branching.add_argument('--rebind', action='store_true',
                           help='take the copy over from the folder it is bound to and bind it to this one')
    branching.add_argument('--json', action='store_true', help="print the draft as one JSON document")
    branching.add_argument('recipe', help='the parent, for example pilot-dense-k1 or recipes/pilot-dense-k1')
    branching.add_argument('--title', required=True, help='the title of the new recipe, 1 to 200 characters')
    branching.add_argument('--name', help='its name; by default one made from the title')
    branching.add_argument('--change', choices=CHANGES, help="its kind of change; by default the parent's")
    branching.add_argument('--description', help='what the new model changes, at most 4,000 characters')
    branching.add_argument('--keep', action='store_true',
                           help='store it as an unsaved edit when it has no error (not saved to the folder)')
    reverting = add('revert', [reading], "put a definition's file back in place of its unsaved edit or removal")
    reverting.add_argument('reference', help='for example recipes/pilot-dense-k1')
    saving = add('save', [reading], 'write the unsaved edits to the folder')
    saving.add_argument('--publish-results', metavar='BENCHMARK',
                        help='also write this assessed benchmark summary for review and commit')
    case = add('inspect-case', [database], 'open an assessment example at its checked runs')
    case.add_argument('selection', help='JSON file with the example’s selection, or - for standard input')
    case.add_argument('--json', action='store_true', help='print the full result as JSON')
    assessing = add('assess', [reading], 'compare a managed benchmark with Git and check its objectives')
    assessing.add_argument('benchmark', help='the benchmark name or benchmarks/name')
    assessing.add_argument('--require-objectives', action='store_true',
                           help='also exit nonzero if objectives are absent, incomplete or missed')
    showing = add('results', [reading], "show results or one benchmark's summary rows")
    showing.add_argument('benchmark', nargs='?', help='a benchmark, for example rollout or benchmarks/rollout')
    showing.add_argument('--subject', help='only this subject')
    showing.add_argument('--metric', help='only this metric id')
    showing.add_argument('--group', action='append', help="only this group key; '' for the ungrouped rows")
    cases = add('cases', [reading], 'rank current cases with their committed runs')
    cases.add_argument('benchmark', help='the benchmark name or benchmarks/name')
    selection = cases.add_mutually_exclusive_group(required=True)
    selection.add_argument('--subject', help='the subject to rank')
    selection.add_argument('--pair-seeds', nargs=2, metavar=('BASELINE_PREFIX', 'CANDIDATE_PREFIX'), action='append',
                           help='rank readings that regressed across all recorded fit seeds')
    cases.add_argument('--metric', required=True, help='the metric id, worst first when a direction is declared')
    cases.add_argument('--show-metric', action='append', dest='show_metrics', metavar='ID',
                       help='show another metric on these same cases for one subject (repeat up to seven times)')
    cases.add_argument('--also-metric', action='append', dest='also_metrics', metavar='ID',
                       help='rank another metric separately on the same run or comparison (repeat up to seven times)')
    cases.add_argument('--follow', action='store_true',
                       help='include positions and prediction traces for up to ten rows and their --show-metric columns')
    cases.add_argument('--case', help='locate this case in each ranking and show its trace')
    cases.add_argument('--case-group', help='full group string for --case (default ungrouped)')
    cases.add_argument('--group', action='append', metavar='KEY=VALUE',
                       help='require this group pair, repeat for more keys (all must match)')
    cases.add_argument('--baseline', help='compare with this subject on matching cases and full groups')
    cases.add_argument('--rank', choices=('value', 'regression'),
                       help='rank by subject value (default) or deterioration relative to --baseline')
    cases.add_argument('--offset', type=int, default=0, help='number of ranked rows to skip (default 0)')
    cases.add_argument('--limit', type=_positive, default=10, help='number of rows to show (default 10, maximum 50)')
    values = add('values', [reading], "show a subject's per-case values held on this machine")
    values.add_argument('benchmark', help='a benchmark, for example rollout or benchmarks/rollout')
    values.add_argument('--subject', required=True, help='the subject')
    values.add_argument('--metric', help='only this metric id')
    values.add_argument('--limit', type=_positive, default=200, help='at most this many rows (default 200)')
    importing = add('import-values', [reading], 'import tuldok_results_v1 values files; all are checked first')
    importing.add_argument('files', nargs='+', metavar='FILE', help='values files')
    drawing = add('chart', [reading], "print a chart's data from the summary rows, or write its drawing")
    drawing.add_argument('chart', help='a chart, for example rollout-ranking or charts/rollout-ranking')
    drawing.add_argument('--svg', metavar='FILE', help='write the drawing to this SVG file')
    drawing.add_argument('--theme', choices=THEMES, default='light', help='colours of the drawing (default light)')
    reporting = add('report', [opening], 'write one self-contained HTML page of the project and its charts')
    reporting.add_argument('--output', required=True, metavar='FILE', help='the HTML file to write')
    reporting.add_argument('--theme', choices=THEMES, default='light', help='colours of the page (default light)')
    planning = add('plan', [reading], 'preview build order or check a saved training step')
    planning.add_argument('targets', nargs='*', metavar='TARGET', help='references, for example recipes/pilot-dense-k1')
    planning.add_argument('--env', action='append', default=[], metavar='NAME=VALUE',
                          help='with --scratch, preview working-file overrides. For committed work supply --env at build time')
    planning.add_argument('--impact', action='store_true', help='summarize reuse, blockers and pending launch limits')
    planning.add_argument('--save-review', metavar='FILE', help='save the selection privately for build --review')
    planning.add_argument('--all', action='store_true', help='plan every dataset, recipe, step and benchmark')
    planning.add_argument('--eligible', action='store_true', help='plan all targets except blocked chains')
    planning.add_argument('--check-latest', metavar='RUN',
                          help='verify the highest published checkpoint of this interrupted run and preview it. '
                               'No fallback. Use --save-review to pin the checked identity')
    planning.add_argument('--continue-at', nargs=2, metavar=('RUN', 'STEP'),
                          help='look up the recipe and checkpoint for review only. Use --save-review to pin this choice')
    add('environments', [reading], 'list the environments: which interpreter fulfils each here and its last check')
    connecting = add('connect', [reading], 'record an existing interpreter for an environment, then check it')
    connecting.add_argument('environment', help='for example lab-cpu or environments/lab-cpu')
    connecting.add_argument('interpreter', help='the absolute path of the Python executable')
    checking = add('check-environment', [reading], 'check recorded environments again (all when none is named)')
    checking.add_argument('environments', nargs='*', metavar='ENVIRONMENT', help='for example lab-cpu')
    setting_up = add('set-up', [reading], "install an environment with uv from its definition's install section")
    setting_up.add_argument('environment', help='for example lab-cpu or environments/lab-cpu')
    setting_up.add_argument('--dry-run', action='store_true', help='print the commands, the target and the log; run nothing')
    setting_up.add_argument('--compile-bytecode', action='store_true',
                            help='ask uv to compile installed packages for faster repeated starts '
                                 '(uses extra setup time and disk space)')
    setting_up.add_argument('--replace', action='store_true', help='remove an existing target first')
    disconnecting = add('disconnect', [opening], "forget an environment's interpreter; an installed one is not deleted")
    disconnecting.add_argument('environment', help='for example lab-cpu or environments/lab-cpu')
    building = add('build', [opening], 'review, confirm and build')
    building.add_argument('targets', nargs='*', metavar='TARGET', help='references, for example recipes/pilot-dense-k1')
    building.add_argument('--review', metavar='FILE', help='recheck the selection from plan --save-review')
    building.add_argument('--all', action='store_true', help='build every dataset, recipe, step and benchmark')
    building.add_argument('--eligible', action='store_true', help='build all targets except blocked chains')
    for command in (planning, building):
        command.add_argument('--continue-from', nargs=3, metavar=('RUN', 'STEP', 'IDENTITY'),
                             help='restore one interrupted recipe from an exact checkpoint listed by tu run --json')
        command.add_argument('--parent-commit', metavar='ID',
                             help='for continuation, use the interrupted run’s full Git commit despite later edits')
        command.add_argument('--targets-only', action='store_true',
                             help='refuse builds outside the named targets, including training dependencies')
        command.add_argument('--recover', action='store_true',
                             help='rebuild scratch or adopted inputs of named steps or benchmarks from Git')
        command.add_argument('--scratch', action='store_true',
                             help='use working files and check prior scratch commands for reuse')
    building.add_argument('--yes', action='store_true', help='do not ask for confirmation')
    building.add_argument('--json', action='store_true',
                          help='with --yes, return run IDs and exact local product paths as one JSON result')
    building.add_argument('--checkpoint-on-interrupt', action='store_true',
                          help='on Ctrl+C give a registered trainer up to 10 seconds to checkpoint, Ctrl+C again to stop')
    building.add_argument('--recipe-jobs', type=int, choices=range(1, 5), default=1,
                          help='run up to this many independent CPU training recipes together (default 1)')
    building.add_argument('--evaluation-jobs', type=int, choices=range(1, 5), default=1,
                          help='run up to this many independent CPU benchmark subjects together (default 1)')
    building.add_argument('--env', action='append', default=[], metavar='NAME=VALUE',
                          help="add a variable to every command's environment; may be repeated")
    evidence = add('evidence', [opening], 'print a portable JSON receipt for committed deterministic script outputs')
    handoff = add('handoff', [opening], 'print Markdown for HANDOFF.md or a validation study note')
    handoff.add_argument('--variable', action='append', default=[], metavar='NAME',
                         help='name a local build variable for the recipient to supply, never a value')
    handoff.add_argument('--view', metavar='FILE', help='save a CSV view with the study, as JSON or - for stdin')
    for field in STUDY_NOTE['required']:
        handoff.add_argument('--' + field.replace('_', '-'),
                             help='study text (supply all five fields and omit --final)')
    for capture in (evidence, handoff):
        targets = capture
        if capture is handoff:
            targets = handoff.add_mutually_exclusive_group(required=True)
            targets.add_argument('--review', metavar='FILE', help='use table --save-review or the study_review object from resume --json')
        targets.add_argument('--validation', action='append', required=capture is evidence, metavar='TARGET',
                             help='repeat for each validation step or benchmark')
        capture.add_argument('--count-above', nargs=4, action='append', default=[],
                             metavar=('BENCHMARK', 'SUBJECT', 'METRIC', 'LIMIT'),
                             help='record cases strictly above a limit for replay. Use a bare benchmark name. '
                                  'Repeatable.' + (' Replaces automatic counts for declared absolute upper limits.'
                                                   if capture is handoff else ''))
        capture.add_argument('--trial', action='append', default=[], metavar='RUN',
                             help='cite a matching working-file run ID or unique steps/NAME for validation. Repeat per step')
        capture.add_argument('--final', action='append', default=[], metavar='TARGET',
                             help='repeat for frozen final steps or benchmarks')
    resume = add('resume', [database], 'preview validation from a replay receipt')
    resume.description += ('.\nFor interrupted training, inspect checkpoints with tu run FOLDER RUN.\n'
                           'Preview a checkpoint with tu plan FOLDER --continue-at RUN STEP.\n' + discover)
    resume.formatter_class = argparse.RawDescriptionHelpFormatter
    trials = add('check-trials', [database], 'compare trial files with a committed validation rebuild')
    trials.add_argument('--cite-trials', action='store_true',
                        help='include working-file run IDs in the matched receipt for sharing')
    trials.add_argument('--receipt', metavar='FILE', help='save matched JSON to a new file beside the project folder or under its notes/')
    trials.add_argument('run', nargs='?', help='original trial ID or steps/NAME with one successful trial')
    trials.add_argument('--control', metavar='RUN', help='distinct trial by steps/NAME or original run ID')
    trials.add_argument('--save-review', metavar='FILE', help='save the exact local selection for a later build outside Git')
    trials.add_argument('--review', metavar='FILE', help='reuse the private selection instead of run and --control')
    resume.add_argument('--observations', action='store_true',
                        help='include matched benchmark rows with --json (up to 2 MiB of result files)')
    resume.add_argument('--summary', action='store_true',
                        help='read only the named receipt without a database or verification')
    resume.add_argument('receipt', help='JSON file from evidence or Markdown containing one handoff block')
    connect_help = 'connect an unbound runtime to a trusted local Python before review'
    building.add_argument('--connect', metavar='ENVIRONMENT=INTERPRETER', help=connect_help)
    resume.add_argument('--followup', type=int, metavar='N', help='check only report N in a linked validation case note')
    view = resume.add_mutually_exclusive_group()
    # Register the previously unambiguous prefixes with the same action, but keep help canonical.
    report = view.add_argument('--report', '--r', '--re', action='store_true',
                               help='inspect a paired decision, saved study or receipt, optionally with --include-final')
    report.option_strings[:] = ['--report']
    view.add_argument('--view', action='store_true',
                      help='require the study’s saved CSV view on a match, optionally with --offset')
    view.add_argument('--view-if-present', dest='view', action='store_const', const='if-present',
                      help='check validation and show a saved CSV view if available')
    resume.add_argument('--table', nargs=2, metavar=('STEP', 'OUTPUT'),
                        help='preview a named CSV on a match, e.g. --table steps/overlap counts or --table overlap counts')
    resume.add_argument('--from-plan', action='append', metavar='ID',
                        help='inspect earlier local files only. Repeat for separate builds. Use plan_id from runs --json')
    resume.add_argument('--include-final', action='store_true', help='also check the frozen final comparison')
    resume.add_argument('--require-final-match', action='store_true',
                        help='exit nonzero unless both panels and recorded counts match (inspect with --include-final)')
    for comparison in (resume, trials):
        comparison.add_argument('--json', action='store_true', help='print inspection as one JSON document')
        comparison.add_argument('--connect', metavar='ENVIRONMENT=INTERPRETER', help=connect_help + ' (requires --build)')
        comparison.add_argument('--build', action='store_true', help='ask before running missing work and checking files')
        comparison.add_argument('--yes', action='store_true', help='confirm reviewed work without prompting (requires --build)')
        comparison.add_argument('--env', action='append', default=[], metavar='NAME=VALUE',
                                help='local build variable (requires --build)')
    decision = add('decision-review', [database],
                   'read retained evidence and the latest attempt together; never run or approve work')
    decision.add_argument('--json', action='store_true', help='print the complete read-only review as JSON')
    decision.add_argument('reference', help='steps/NAME or recipes/NAME. Bare NAME always selects a step')
    decision.add_argument('--output', help='cite a retained file or recipe weights output without reading it')
    decision.add_argument('--next-step', help='authored proposal, not an approved or verified recommendation')
    decision.add_argument('--expected-producer', help='optional full producer run ID to guard against changed selection')
    decision.add_argument('--expected-latest', help='optional full latest attempt ID to guard against changed selection')
    decision.add_argument('--rule', help='explicit next-test rule file, checked only when supplied')
    decision.add_argument('--comparison', help='explicit saved comparison to recheck with --rule')
    group = decision.add_mutually_exclusive_group()
    group.add_argument('--group-membership', nargs=3, metavar=('REV', 'CALIBRATION', 'EVALUATION'))
    group.add_argument('--group-csv', nargs=5, metavar=('REV', 'CALIBRATION', 'EVALUATION', 'COLUMN', 'NAMESPACE'))
    restore = add('restore-evaluation', [reading], 'make a matching earlier evaluation current without running it')
    restore.add_argument('benchmark', help='benchmark name or reference')
    selection = restore.add_mutually_exclusive_group()
    selection.add_argument('--expect-plan', action=_OneIdentity, metavar='ID',
                           help='require the newest match to have this full plan ID')
    selection.add_argument('--from-plan', action=_OneIdentity, metavar='ID',
                           help='restore only this exact matching plan, even if older')
    listing_runs = add('runs', [reading], 'list runs with their Git revisions, newest first')
    listing_help = 'full reference or unique name among current definitions'
    listing_runs.add_argument('reference', nargs='?', help=listing_help)
    listing_products = add('products', [reading], 'list or save current products or an earlier run')
    listing_products.add_argument('reference', nargs='?', help=listing_help)
    listing_products.add_argument('--matching', action='store_true',
                                  help='find a complete benchmark matching committed code and current inputs')
    listing_products.add_argument('--from-plan', action=_OneIdentity, metavar='ID',
                                  help='check only this benchmark plan from runs --json, even beyond the last 16')
    listing_products.add_argument('--from-run', action=_OneIdentity, metavar='RUN',
                                  help='select one product by run ID, even when another run is current')
    listing_products.add_argument('--with-inputs', action='store_true',
                                  help='include original inputs and links for benchmarks/NAME or --from-run RUN')
    listing_products.add_argument('--with-lineage', action='store_true',
                                  help='with --save-to, include recorded input run IDs for an offline guide')
    listing_products.add_argument('--save-to', metavar='DIRECTORY',
                                  help='copy complete outputs including any private files to a new local directory')
    source = commands.add_parser('restore-study', help='restore a study from a Git bundle')
    source.add_argument('map', help='trusted local research map JSON')
    source.add_argument('study', help='entry ID in the saved map')
    source.add_argument('bundle', help='trusted local Git bundle containing the recorded commit and its history')
    source.add_argument('destination', help='new local checkout directory')
    source.add_argument('--expect', metavar='SHA256',
                        help='verify a private copy against the separately saved SHA-256 of the entire Git bundle')
    source.add_argument('--keep-branches', action='store_true',
                        help='keep all local branches and tags from the trusted bundle for future backups')
    source.add_argument('--json', action='store_true', help='print the manifest path, revision and project ID')
    recovery = commands.add_parser('recover-project', help='restore a trusted backup to new storage')
    recovery.add_argument('archive', help='trusted backup directory, including a database dump that can execute SQL')
    recovery.add_argument('destination', help='new checkout path outside the backup and product home')
    recovery.add_argument('--expect', required=True, help='SHA-256 recorded separately when making the backup')
    recovery.add_argument('--source-only', action='store_true',
                          help='recover only Git source, branches and tags without a database or research Map')
    recovery.add_argument('--database-url', help=f'the local Postgres database, default ${DATABASE_VARIABLE}')
    recovery.add_argument('--json', action='store_true')
    review = commands.add_parser('review-study', help='check a saved revision for scientific exclusions in Map')
    review.add_argument('map', help='private research library JSON')
    review.add_argument('project', help='full project ID')
    review.add_argument('revision', help='full Git commit ID')
    review.add_argument('--exclude', metavar='REASON', help='record an exclusion for this exact project revision')
    review.add_argument('--json', action='store_true', help='show the decision and nearest recorded exclusion')
    refresh = commands.add_parser('refresh-map', help='add committed projects to a local research library')
    refresh.add_argument('map', help='private .json map to create or extend')
    refresh.add_argument('roots', nargs='+', help='trusted Git checkouts or directories containing them')
    selection = refresh.add_mutually_exclusive_group()
    selection.add_argument('--revision', action='append', default=[], metavar='COMMIT',
                           help='index a full commit ID in one local checkout without switching branches (repeatable)')
    selection.add_argument('--branches', action='store_true', help='include local branch tips, names and Git parents')
    refresh.add_argument('--with-branch-names', action='store_true',
                         help='include local branch names pointing to the selected --revision commits')
    refresh.add_argument('--check', action='store_true', help='leave the map alone and exit 3 if entries are missing')
    refresh.add_argument('--json', action='store_true', help='print counts and added studies as JSON')
    histories = commands.add_parser('map-backups', help='index backups in a Map')
    histories.add_argument('map', help='existing research library JSON')
    histories.add_argument('--backup', nargs=2, action='append', required=True, metavar=('DIRECTORY', 'SHA256'),
                           help='trusted backup and separately recorded digest, repeat for each copy')
    histories.add_argument('--checkpoints', action='store_true',
                           help='verify and count published saves in all outputs, including completed fits')
    histories.add_argument('--check', action='store_true', help='preview only, exit 3 if records are missing')
    histories.add_argument('--json', action='store_true', help='print updated study IDs and unmatched digests')
    origins = commands.add_parser('audit-benchmark', help='find shared fits and differing inputs in saved scores')
    origins.add_argument('directory', help='trusted saved products with recorded lineage')
    origins.add_argument('benchmark', help='benchmark name, for example test')
    origins.add_argument('--against', action='append', metavar='DIRECTORY', help='include a second export')
    origins.add_argument('--expect-inventory', action='append', metavar='SHA256', help='pin the first products.json')
    origins.add_argument('--expect-against', action='append', metavar='SHA256', help='pin the second products.json')
    origins.add_argument('--fit-file', action='append', metavar='PATH', help='compare one file in every subject fit')
    origins.add_argument('--json', action='store_true', help='include all selected producer identities and edges')
    verify_products = commands.add_parser('verify-products', help='check saved outputs offline')
    verify_products.add_argument('directory', help='directory made by products --save-to')
    verify_products.add_argument('--json', action='store_true', help='print the inventory or selected hashes as JSON')
    verification = verify_products.add_mutually_exclusive_group()
    verification.add_argument('--diagnose', action='store_true',
                              help='check every output and input chain, exit 3 for damage or gaps')
    verification.add_argument('--index', action='store_true',
                              help='create a private DIRECTORY.html beside the verified copy')
    verification.add_argument('--layout', action='store_true',
                              help='save empty directories in DIRECTORY.layout.json for Git transfers')
    verify_products.add_argument('--expect-inventory', metavar='SHA256', action='append',
                                 help='require this products.json digest with --diagnose or --trace-benchmark')
    verification.add_argument('--trace-benchmark', metavar='NAME',
                              help='trace all saved subjects of one benchmark, up to 256, in a --with-lineage export')
    verification.add_argument('--trace', metavar='RUN', action='append',
                              help='verify a run and its recorded inputs in a --with-lineage export (repeatable)')
    verification.add_argument('--file', nargs=2, action='append', metavar=('RUN', 'PATH'),
                              help='check only selected run trees and show file SHA256 by reference or run ID (repeatable)')
    results = commands.add_parser('map-results', help='match saved outputs in a Map')
    results.add_argument('map', help='existing private research library JSON')
    results.add_argument('--products', nargs=2, action='append', required=True, metavar=('DIRECTORY', 'SHA256'),
                         help='saved products and separately recorded products.json digest (repeatable)')
    results.add_argument('--include-runs', action='store_true',
                         help='keep complete private v2 inventories and input links in the Map')
    results.add_argument('--source-links', nargs=2, metavar=('PROJECT', 'FILE'),
                         help='declare which saved evaluations informed a committed benchmark source with --include-runs')
    results.add_argument('--match-inputs', nargs=2, metavar=('PROJECT', 'REVISION'),
                         help='match committed analysis files by content against all declared exports')
    results.add_argument('--check', action='store_true', help='preview changes and exit 3 if results are missing')
    results.add_argument('--json', action='store_true')
    restore = commands.add_parser('restore-products', help='restore a Git layout or recover from two incomplete transfers')
    restore.add_argument('directory', help='original saved directory (default uses DIRECTORY.layout.json)')
    restore.add_argument('--save-to', required=True, metavar='DIRECTORY', help='new private output directory')
    restore.add_argument('--json', action='store_true', help='print the verified original inventory')
    subset = commands.add_parser('select-products', help='copy saved runs including private files')
    for command in (restore, subset):
        command.add_argument('--fill-missing-files', action='store_true',
                             help='with --recover-from, keep original files and fill only absent paths from COPY')
        command.add_argument('--recover-from', action='append', metavar='COPY',
                             help='recover missing or damaged runs from another transfer (requires --expect-inventory)')
        command.add_argument('--expect-inventory', action='append', metavar='SHA256',
                             help='trusted SHA-256 of the original products.json for --recover-from')
    subset.add_argument('directory', help='directory made by products --save-to')
    subset.add_argument('--save-to', required=True, metavar='DIRECTORY', help='new private output directory')
    subset.add_argument('--json', action='store_true', help='print the new verified inventory')
    subset.add_argument('--with-inputs', action='store_true',
                        help='include all recorded inputs, including complete private datasets')
    selection = subset.add_mutually_exclusive_group(required=True)
    selection.add_argument('--link-runs', nargs=2, action='append', metavar=('PROJECT', 'HISTORY'),
                           help='recover all v1 input links using Git and a trusted runs --json file')
    selection.add_argument('--benchmark', action='append', metavar='NAME',
                           help='copy every saved subject of one benchmark in inventory order')
    selection.add_argument('--recipes', action='store_true', help='copy all recipe outputs, including scratch and adopted')
    selection.add_argument('--run', action='append', help='full reference or unique run ID prefix (6+ characters), repeatable')
    diff = commands.add_parser('compare-products', help='verify and compare saved outputs')
    _add_comparison_pins(diff, 'before', 'after')
    diff.add_argument('before')
    diff.add_argument('after')
    diff.add_argument('--limit', type=int, default=50, help='show up to 1–10000 path differences (default 50)')
    diff.add_argument('--check-weights', choices=('python', 'numpy'),
                      help='scan displayed SafeTensors files changed on both sides')
    diff.add_argument('--require-identical', action='store_true', help='exit 3 if output trees differ')
    diff.add_argument('--json', action='store_true', help='include full run identities and path digests')
    showing_run = add('run', [reading], 'show run details, outputs and last progress')
    audit = showing_run.add_mutually_exclusive_group()
    audit.add_argument('--verify-checkpoints', action='store_true',
                       help='hash up to 8 recent checkpoints (8 GiB total) of an interrupted recipe without loading')
    audit.add_argument('--verify-restores', action='store_true',
                       help='check selected saves (8 GiB total) and trainer confirmations behind a successful run')
    showing_run.add_argument('--logs', action='store_true',
                             help='include up to the last 8192 bytes of each local log, which may contain private data')
    showing_run.add_argument('--lineage', action='store_true',
                             help='follow original input runs and recorded checkpoint selections for successful fits')
    showing_run.add_argument('--check-trace', nargs=2, action='append', metavar=('CONTROL', 'THROUGH'),
                             help='compare trace.jsonl for a resumed recipe or its benchmark run through the final step')
    showing_run.add_argument('--trace-tolerance', nargs=3, action='append', metavar=('FIELD', 'ABS', 'REL'),
                             help='allow a float field to differ in --check-trace (repeat for each field)')
    showing_run.add_argument('run', help='a run id, or at least its first six characters')
    watching = add('progress', [reading], "show a run's last progress event and the end of its logs")
    watching.add_argument('run', help='a run id, or at least its first six characters')
    watching.add_argument('--follow', action='store_true',
                          help='look again every two seconds, printing what is new, until the run ends')
    cancelling = add('cancel', [reading], 'ask a queued or running run to stop; does not wait')
    cancelling.add_argument('run', help='a run id, or at least its first six characters')
    cancelling.add_argument('--checkpoint', action='store_true',
                            help='ask a participating recipe to save and stop at its next safe point')
    stopping = add('stop', [reading], 'for a run whose build is gone: kill what it left running and mark it unknown')
    stopping.add_argument('run', help='a run id, or at least its first six characters')
    sweep = add('sweep', [database], 'list searches or inspect one sweep and its recorded trial decisions')
    sweep.add_argument('name', nargs='?', help='sweep name or sweeps/NAME (omit to list)')
    sweep.add_argument('--run', help='full sweep run ID (default latest), distinct from a trial run ID')
    sweep.add_argument('--json', action='store_true', help='print the sweeps or sweep operation result')
    factorial = add('factorial', [reading], 'compare two or three training settings and their interactions within seed')
    factorial.add_argument('benchmark', help='current benchmark with all combinations per seed')
    factorial.add_argument('metric', help='benchmark metric ID')
    factorial.add_argument('--factor', required=True, nargs=3, action='append', metavar=('KEY', 'FROM', 'TO'),
                           help='repeat two or three times with a recipe setting and two JSON scalar levels or plain labels')
    factorial.add_argument('--block', nargs=3, action='append', metavar=('KEY', 'LEVEL', 'LEVEL'),
                           help='show effects separately at two levels of another setting within each seed')
    factorial.add_argument('--group-by', action='append', metavar='FIELD',
                           help='show effects separately for each label of one evaluation group field')

    sensitivity = add('sample-sensitivity', [reading], 'check how calibration samples change model rankings')
    sensitivity.add_argument('metric', help='benchmark metric ID')
    sensitivity.add_argument('--field', required=True, help='group key identifying the calibration sample')
    sensitivity.add_argument('--samples', required=True, nargs='+', metavar='LABEL',
                             help='list all expected sample labels, including the original')
    sensitivity.add_argument('--pair', required=True, nargs=2, action='append', metavar=('BASELINE', 'CANDIDATE'),
                             help='benchmark run IDs or prefixes, repeat for paired fit seeds')
    sensitivity.add_argument('--require-interval', action='store_true', help='exit 3 without a paired fit interval')
    matrix = add('matrix', [reading], 'preview, save or analyse a matched multi-seed study')
    matrix.add_argument('design', help='matrix design JSON file or - for stdin')
    matrix.add_argument('--finalist', metavar='ARM', help='select one arm for a separate test panel')
    matrix.add_argument('--target-half-width', type=float, metavar='MARGIN',
                        help='with a validation report, price a fresh paired t study in metric units')
    mode = matrix.add_mutually_exclusive_group()
    mode.add_argument('--plan', action='store_true', help='check saved definitions against the design and preview builds')
    matrix.add_argument('--save-review', metavar='FILE', help='with --plan, save a private review for build --review')
    mode.add_argument('--save', metavar='REVIEW', help='save the reviewed definitions without running them')
    mode.add_argument('--report', action='store_true', help='verify fit costs and compare current products')
    paired = add('uncertainty', [reading], 'compare paired fits, cases, sources or timing sessions')
    paired.add_argument('metric', nargs='?', help='benchmark metric ID (omit with --comparisons)')
    paired.add_argument('--unit', choices=('fit', 'fit-case', 'fit-source', 'within-fit', 'case', 'source', 'session'),
                        required=True, help='use within-fit for two evaluations of each fit, or fit-case or fit-source '
                        'to resample paired seeds and a shared evaluation panel')
    evidence = paired.add_mutually_exclusive_group(required=True)
    evidence.add_argument('--comparisons', metavar='FILE', action='append',
                          help='one JSON selection of subject contrasts and outcomes on a benchmark, or - for stdin')
    evidence.add_argument('--pair', nargs=2, metavar=('BASELINE', 'CANDIDATE'), action='append',
                          help='benchmark run IDs or prefixes, repeat for paired fit seeds')
    evidence.add_argument('--pair-seeds', nargs=3, action='append',
                          metavar=('BENCHMARK', 'BASELINE_PREFIX', 'CANDIDATE_PREFIX'),
                          help='match current subjects with these literal prefixes by recorded recipe seed')
    evidence.add_argument('--matrix', metavar='DESIGN', help='check an interval on a verified matrix (JSON or -)')
    paired.add_argument('--arm', help='non-control matrix arm to compare with the control')
    paired.add_argument('--component', action='append', metavar='ID',
                        help='repeat for two to eight metrics that add to the selected metric on every reading')
    paired.add_argument('--tradeoff', metavar='ID',
                        help='show paired directions and intervals for another metric on the same fit pairs')
    paired.add_argument('--require-margins', type=float, nargs=2, metavar=('MIN_GAIN', 'MAX_LOSS'),
                        help='with --tradeoff and paired-t, require primary gain above MIN_GAIN and secondary '
                        'loss below MAX_LOSS across both interval bounds, or exit 3')
    paired.add_argument('--secondary-metric', metavar='ID',
                        help='check another benchmark outcome on the same matrix cases and fits')
    paired.add_argument('--final', action='store_true', help='check the saved final panel for this arm')
    paired.add_argument('--group-by', action='append', metavar='KEY',
                        help='benchmark group field, repeat from outermost source or session to innermost subgroup')
    paired.add_argument('--change', nargs=3, metavar=('KEY', 'BEFORE', 'AFTER'),
                        help='compare changes from BEFORE to AFTER on matching cases and remaining group labels')
    paired.add_argument('--limit', type=int, default=20, help='show 1 to 1000 unit and missing examples (default 20)')
    bounds = paired.add_mutually_exclusive_group()
    bounds.add_argument('--rate-floor', nargs=2, action='append', metavar=('RATIO', 'SESSIONS'),
                        help='compare median rates and individual sessions with an inclusive ratio floor')
    bounds.add_argument('--cost-ceiling', nargs=2, action='append', metavar=('RATIO', 'SESSIONS'),
                        help='compare median costs and individual sessions with an inclusive ratio ceiling')
    paired.add_argument('--thread-time', nargs=2, action='append', metavar=('METRIC', 'REPEATS'),
                        help='with --cost-ceiling and --group-by SESSION --group-by REPEAT, compare elapsed '
                        'and calling thread times by summing case medians in each session')
    paired.add_argument('--require-interval', action='store_true', help='exit with status 3 if no interval is available')
    paired.add_argument('--omit-one-fit', action='store_true',
                        help='show how dropping each seed pair changes the mean on the fixed panel')
    paired.add_argument('--interval-method', choices=('bootstrap', 'paired-t'), default='bootstrap',
                        help='paired-t assumes independent normal differences on a fixed panel (fit or within-fit)')
    cases = commands.add_parser('compare-saved-cases', help='rank case regressions in verified saved outputs offline')
    cases.add_argument('project', help='project folder in the Git checkout containing the recorded commits')
    cases.add_argument('directory', help='directory from products --save-to')
    cases.add_argument('benchmark', help='benchmark name or reference')
    cases.add_argument('candidate', help='candidate subject name')
    cases.add_argument('baseline', nargs='?', help='baseline subject name, omit with --baseline-metric')
    cases.add_argument('--baseline-metric', action='append', metavar='METRIC',
                       help='rank two metrics in one evaluation with matching units and direction')
    cases.add_argument('metric', help='metric declaring which direction is better')
    cases.add_argument('--also', action='append', metavar='METRIC', default=[],
                       help='rank another metric on this pair (repeat for up to 16 total)')
    cases.add_argument('--trace-over', action='append', nargs='+', metavar='LABEL',
                       help='give a group field and levels in order to trace cases ranked at the last level')
    cases.add_argument('--average-over', action='append', nargs='+', metavar='LABEL',
                       help='name a group field and all its levels to average within each case before ranking')
    cases.add_argument('--limit', type=int, default=20, help='show 1 to 200 pairs per metric, default 20')
    cases.add_argument('--json', action='store_true', help='include evaluation identities and output digests')
    seeds = commands.add_parser('compare-saved-seeds', help='compare matched seeds and case regressions offline')
    seeds.add_argument('project', help='project folder with the evaluation commit in Git')
    seeds.add_argument('directory', help='directory from products --save-to')
    seeds.add_argument('benchmark', nargs='?', help='benchmark name or reference, optional with --matrix')
    outcomes = seeds.add_mutually_exclusive_group(required=True)
    outcomes.add_argument('metric', nargs='?', help='metric with a better direction')
    outcomes.add_argument('--metrics', nargs='+', action='append', metavar='METRIC',
                          help='compare 1 to 16 outcomes and count losses on every seed')
    outcomes.add_argument('--matrix', action='append', metavar='DESIGN',
                          help='use the repository-relative validation design at the saved commit and verify inputs')
    seeds.add_argument('--arms', nargs='+',
                       help='setting name, baseline and candidate labels, or just setting and value for within-arm')
    details = seeds.add_mutually_exclusive_group()
    details.add_argument('--case', dest='case_ids', action='append', metavar='ID',
                         help='show both scores and differences by seed for a case on every metric, repeat for more')
    details.add_argument('--follow', action='store_true',
                         help='show primary mean losses and the largest hidden loss by seed across metrics')
    seeds.add_argument('--seed-key', help='integer recipe setting to match on')
    seeds.add_argument('--reading-limit', type=int, action='append', metavar='N',
                       help='bound selected readings with --metrics (default 200,000, up to 1,000,000 total, '
                            '200,000 per matched seed)')
    seeds.add_argument('--limit', type=int, default=20, help='show 1 to 200 worst cases per candidate')
    seeds.add_argument('--case-prefix', nargs=2, metavar=('PREFIX', 'COUNT'), action='append',
                       help='calculate results for exactly COUNT case IDs starting with PREFIX')
    seeds.add_argument('--paired-prefix', metavar='PREFIX', action='append',
                       help='rank changes in benefit by matching suffixes with --case-prefix and --paired-change within-arm')
    seeds.add_argument('--paired-change', choices=['describe', 'by-arm', 'independent-seeds', 'within-arm'], action='append',
                       help='compare improvement on --metrics BEFORE AFTER or selected pairs with matching units. '
                            'within-arm compares outcomes on one arm (--arms SETTING VALUE). '
                            'by-arm also shows each arm’s own improvement. '
                            'independent-seeds assumes independent pairs, verifies inputs and tests signs')
    seeds.add_argument('--pair', nargs=2, action='append', metavar=('BEFORE', 'AFTER'),
                       help='select a change within --metrics for --paired-change. Repeat for up to 16 pairs')
    seeds.add_argument('--json', action='store_true', help='include every seed difference and saved run identity')
    conditions = commands.add_parser('compare-saved-conditions', help='compare paired changes by group offline')
    switches = commands.add_parser('compare-saved-switches', help='separate two changes in a paired gap offline')
    design = switches.add_mutually_exclusive_group(required=True)
    design.add_argument('--factors', nargs=2, metavar=('FIRST', 'SECOND'),
                        help='two integer settings with matching alternatives, requires --anchor')
    design.add_argument('--grid', nargs='+', action='append', metavar='FACTOR',
                        help='partition paired gaps on a complete grid of two to four integer settings')
    switches.add_argument('--anchor', type=int, help='starting value shared by both settings')
    switches.add_argument('--average-over', action='append', nargs='+', metavar='LABEL',
                          help='sole group field and every level to average within each case')
    switches.add_argument('--majority', choices=('increase', 'decrease'),
                          help='check whether each switch consistently recovers over half the joint gap change')
    switches.add_argument('--json', action='store_true', help='include all paired scores, run IDs and omissions')
    for reader in (conditions, switches):
        reader.add_argument('project', help='project folder in the Git checkout containing the evaluation commit')
        reader.add_argument('directory', help='directory from products --save-to')
        reader.add_argument('benchmark', help='benchmark name or reference')
        reader.add_argument('metric', help='metric to compare')
        reader.add_argument('--arms', required=True, nargs=3, metavar=('SETTING', 'BASELINE', 'CANDIDATE'),
                            help='recipe setting and two arm labels')
    for reader in (seeds, conditions, switches):
        reader.add_argument('--verify-inputs', action='store_true',
                            help='verify all recorded input trees and fit settings')
        reader.add_argument('--expect-inventory', metavar='SHA256', action='append',
                            help='verify inputs and require this products.json digest')
        reader.add_argument('--arm-type', choices=('string', 'integer', 'boolean'),
                            default=None if reader is seeds else 'string',
                            help='type of the recipe setting, default string. Use false and true for booleans')
    conditions.add_argument('--seed-key', default='seed', help='integer recipe setting to pair on (default seed)')
    conditions.add_argument('--change', required=True, nargs=3, metavar=('FIELD', 'BEFORE', 'AFTER'),
                            help='measurement group field and two values to compare within each case')
    conditions.add_argument('--split', required=True, nargs=3, metavar=('FIELD', 'FIRST', 'SECOND'),
                            help='second field to compare alongside the pooled result')
    details = conditions.add_mutually_exclusive_group()
    details.add_argument('--case', dest='case_ids', action='append', metavar='ID',
                         help='show both arm scores for this case, repeat for more cases')
    details.add_argument('--all-cases', action='store_true', help='include every case in ID order')
    conditions.add_argument('--json', action='store_true', help='include evaluation identities and per-seed results')
    live_scan = add('compare-weights', [reading], 'compare SafeTensors across runs')
    saved_scan = commands.add_parser('compare-saved-weights', help='compare saved SafeTensors offline')
    _add_comparison_pins(saved_scan, 'candidate', 'separate baseline')
    saved_scan.add_argument('directory', help='directory from products --save-to')
    saved_scan.add_argument('--other-directory', help='separate saved directory for the baseline')
    saved_scan.add_argument('--json', action='store_true', help='print the full report and saved run identities')
    for scan, selector in ((live_scan, 'run ID or unique prefix'),
                           (saved_scan, 'full reference, run ID or unique prefix')):
        scan.add_argument('run', help='candidate ' + selector)
        scan.add_argument('path', help='candidate product path to a SafeTensors file or index')
        scan.add_argument('other_run', help='baseline ' + selector)
        scan.add_argument('other_path', help='baseline product path to a SafeTensors file or index')
        scan.add_argument('--layer', action='append', help='exact layer name, repeat to select more')
        scan.add_argument('--engine', choices=('python', 'numpy', 'exact'), default='python',
                          help='use numpy for faster numerical scans or exact for tensor byte identity')
    audit = add('contamination', [reading], 'check two data runs for training and benchmark overlap')
    audit.add_argument('training', help='training data run ID or prefix, all records by default')
    audit.add_argument('benchmark', help='benchmark data run ID or prefix, all records by default')
    audit.add_argument('--train-split', metavar='NAME', help='restrict training records to this split')
    audit.add_argument('--benchmark-split', metavar='NAME', help='restrict benchmark records to this split')
    audit.add_argument('--group-by', action='append', metavar='FIELD',
                       help='also check source labels such as meta.speaker (repeat for more fields)')
    audit.add_argument('--phrase-details', action='store_true',
                       help='with --phrase-words, count covered words and locate example matches')
    audit.add_argument('--phrase-words', type=int, metavar='N', help='also check contiguous phrases of 2 to 64 words')
    audit.add_argument('--corpus-mib', type=int, metavar='N',
                       help='MiB per manifest and separately per product for text files (1 to 4096, default 32)')
    audit.add_argument('--skip-image-pixels', action='store_true',
                       help='skip decoded image checks and rely on bytes and other source evidence')
    audit.add_argument('--image-rmse', type=int, metavar='N',
                       help='review similar images with smoothed 16 × 16 RGB thumbnail RMSE at most N (0 to 32)')
    audit.add_argument('--image-review', metavar='FILE.html',
                       help='save private offline previews of the shown candidates (requires --image-rmse)')
    audit.add_argument('--image-offset', type=int, default=0, metavar='N',
                       help='skip the first N ranked image cases when displaying or exporting examples')
    audit.add_argument('--limit', type=int, default=20, help='show 1 to 1000 matching benchmark cases (default 20)')
    audit.add_argument('--fail-on-overlap', action='store_true',
                       help='exit with status 3 for overlap or requested image review candidates')
    budget = add('budget', [reading], 'forecast training or evaluation costs from completed runs')
    budget.add_argument('runs', nargs='+', metavar='RUN', help='one to sixteen measured run IDs or prefixes')
    budget.add_argument('--hours', type=float, default=8, help='time available in hours (default 8)')
    budget.add_argument('--evaluation-jobs', type=int, action='append', metavar='N',
                        help='forecast a complete benchmark repeat from one run with 1 to 4 jobs')
    budget.add_argument('--units', type=int, help='total work target in the measured unit')
    budget.add_argument('--checkpoint-every', type=int, action='append', metavar='STEPS',
                        help='compare save intervals for one counted pilot with --units (repeatable)')
    budget.add_argument('--actual', metavar='RUN', help='check the forecast against another compatible measured run')
    budget.add_argument('--repeats', action='store_true',
                        help='summarize 3 to 16 matching pilots with --units or --actual')
    budget.add_argument('--step-setting', action='append', metavar='NAME',
                        help='with --repeats, allow only this inline measured step count to change in the observation')
    budget.add_argument('--flops', type=int, metavar='N',
                        help='match declared training FLOPs per run up to this ceiling, including warmup')
    budget.add_argument('--verify', nargs='+', metavar='RUN',
                        help='check observed runs in pilot order against the common FLOP target')
    estimating = add('estimate', [reading], "run the estimate commands of what would be built, and store what they print")
    estimating.add_argument('targets', nargs='*', metavar='TARGET', help='references, for example recipes/pilot-dense-k1')
    estimating.add_argument('--all', action='store_true', help='estimate every dataset, recipe, step and benchmark')
    estimating.add_argument('--scratch', action='store_true',
                            help='run from the code root as it is, uncommitted changes included')
    estimating.add_argument('--env', action='append', default=[], metavar='NAME=VALUE',
                            help="add a variable to every command's environment; may be repeated")
    add('requests', [reading], 'list the build requests asked through the app, newest first')
    figure = add('figure', [database], 'preview a named static SVG step output as JSON with a base64 image')
    figure.add_argument('run', help='run ID or steps/name for its current product')
    figure.add_argument('output', help='declared SVG output name')
    figure.add_argument('--sha256', help='require the original file digest from a checked report')
    table = add('table', [database], 'inspect an exploratory CSV from a completed step as JSON')
    table.add_argument('--limit', type=int, help=f'return 1–{TABLE_PAGE_SIZE} rows while checking the entire CSV')
    table.add_argument('--save-review', metavar='FILE', help='check committed outputs and save the selection for handoff')
    table.add_argument('--include', action='append', metavar='TARGET', help='also bind this validation target to the review')
    table.add_argument('--column', action='append', dest='columns', help='repeat for ordered review columns without --compare')
    table.add_argument('--percent', action='append', help='display a selected fraction column as a percentage')
    table.add_argument('--controls', metavar='FILE', help='review controls as JSON or - for stdin')
    draft = add('case-note', [database], 'print a Markdown decision for one paired validation case')
    draft.add_argument('--cite-study', nargs=2, action='append', metavar=('NAME.md', 'CHECKSUM'),
                       help='cite a committed validation study by note name and study checksum, repeatable')
    followup = add('case-followup', [database], 'print a case note with a later reported result for review')
    followup.add_argument('receipt', help='existing Markdown case note')
    followup.add_argument('--from-study', metavar='NAME.md',
                          help='copy all four fields and link this committed study in notes/ instead of writing prose')
    followup.add_argument('--check', metavar='CHECKSUM', help='require the reviewed --from-study checksum')
    for field in ('outcome', 'evidence', 'limitation', 'next-experiment'):
        followup.add_argument('--' + field, help='author text, required unless using --from-study')
    followup.add_argument('--comparison', metavar='PATH',
                          help='link the new report to a committed validation receipt relative to the code root')
    link = add('case-link', [database], 'print a note with a numbered report linked to a committed validation receipt')
    link.add_argument('receipt', help='existing Markdown case note')
    link.add_argument('followup', type=int, help='report number starting at 1')
    link.add_argument('path', help='committed JSON or Markdown receipt relative to the code root')
    saved = add('saved-case', [database], 'read a saved note as JSON without a database unless checking')
    for command in (handoff, saved):
        command.add_argument('--note', metavar='NAME.md',
                             help='study filename inside notes/ (default validation-case.md)')
    saved.add_argument('--protocol', metavar='NAME.md', action='append',
                       help='compare a committed note at delivery and at the study’s cited run commits')
    saved.add_argument('--receipt-only', action='store_true',
                       help='with --check return compact validation findings and evidence counts as JSON')
    mode = saved.add_mutually_exclusive_group()
    mode.add_argument('--summary', action='store_true', help='list unchecked outcomes and preview commands as text')
    mode.add_argument('--check', metavar='CHECKSUM', help='check this recorded decision against local evidence')
    saved.add_argument('--history', action='store_true', help='with --check list unchecked local study builds')
    saved.add_argument('--from-plan', metavar='ID', action='append',
                       help='with --check verify a study against a local plan from --history (repeat for split builds)')
    saved.add_argument('--against-plan', metavar='ID', action='append',
                       help='compare --from-plan to a second selection (repeat for split builds)')
    saved.add_argument('--text', action='store_true', help='read a checked study, its history or a pair of plans as text')
    saved.add_argument('--followup', type=int, metavar='N', help='with --check inspect only the linked report N')
    saved.add_argument('--view', action='store_true', help='with --check show the saved CSV view on a match')
    saved.add_argument('--offset', type=int, help='with --check and --view skip this many filtered rows')
    opening_note = add('open-case-note', [database], 'read a Markdown decision and check its local evidence as JSON')
    opening_note.add_argument('receipt', help='Markdown file from case-note')
    variant = add('case-variant', [database], 'preview a variant from a validation note or keep a reviewed draft')
    variant.add_argument('receipt', help='Markdown case note')
    variant.add_argument('reference', help='new steps/name')
    variant.add_argument('--question', required=True, help='question and prediction for the new step')
    variant.add_argument('--argv', required=True, help='full proposed command as a JSON array of strings')
    variant.add_argument('--keep', metavar='REVIEW', help='stage the exact preview as an unsaved edit')
    for view in (table, draft, resume):
        if view is not resume:
            view.add_argument('run', help='run ID or steps/name for its current product, also accepted by --compare')
            view.add_argument('output', help='declared CSV output name')
        view.add_argument('--compare', nargs=6, required=view is draft,
                          metavar=('STEP' if view is resume else 'RUN', 'OUTPUT', 'KEY', 'TRUTH', 'PREDICTION', 'BASELINE'),
                          help='compare exact labels with a control output using the four named columns')
        view.add_argument('--case', required=view is draft, help='filter by exact case id')
    for field in ('reasoning', 'limitation', 'next-experiment'):
        draft.add_argument('--' + field, required=True, help='text to include in the shared decision')
    for view in (table, resume):
        view.add_argument('--where', nargs=2, action='append', metavar=('COLUMN', 'VALUE'),
                          help='match exact text in a single CSV before paging. Repeat to require all conditions')
        view.add_argument('--different', nargs=2, action='append', metavar=('COLUMN', 'OTHER'),
                          help='keep single CSV rows where two columns differ as text. Repeatable')
        view.add_argument('--outcome', help='filter by improved, regressed, both_correct, both_wrong or unpaired')
        view.add_argument('--offset', type=int, help='first row in the filtered selection, starting at zero')
    request = add('request', [database], 'read one build request and its runs')
    request.add_argument('request', help='request id, or an unambiguous prefix for an immediate read')
    inspection = request.add_mutually_exclusive_group()
    inspection.add_argument('--preview', action='store_true', help='check a pending plan without approving it')
    inspection.add_argument('--experiment', action='store_true', help='preview with committed experiment code as local owner')
    inspection.add_argument('--wait', type=int, metavar='SECONDS', help='wait 1 to 120 seconds for a full request id')
    inspection.add_argument('--status-only', action='store_true',
                            help='check a full request ID without commands, paths, logs or approval details')
    request.add_argument('--json', action='store_true', help='print the full result as JSON')
    approving = add('approve', [opening], 'show what a build request covers, ask, then approve it')
    approving.add_argument('request', help='a request id, or at least its first six characters')
    approving.add_argument('--yes', action='store_true', help='do not ask for confirmation')
    declining = add('decline', [opening], 'decline a build request awaiting approval')
    declining.add_argument('request', help='a request id, or at least its first six characters')
    declining.add_argument('--reason', default='', help=f'why, in at most {REASON_CHARACTERS} characters')
    adopting = add('adopt', [reading], 'adopt existing files from a manifest or saved products')
    adopting.add_argument('manifest', nargs='?', help='the tuldok_adoption_v1 manifest')
    adopting.add_argument('--from-products', metavar='DIRECTORY', help='copy from a verified saved product inventory')
    adopting.add_argument('--take', nargs=4, action='append', metavar=('RUN', 'FILE', 'REFERENCE', 'PATH'),
                          help='choose a saved run by reference or ID, its file, a destination definition and '
                          'relative path. Repeat for more files')
    adopting.add_argument('--dry-run', action='store_true', help='print what would be done; change nothing')
    adopting.add_argument('--copy', action='store_true', help='copy the files instead of linking them')
    adopting.add_argument('--replace', action='store_true',
                          help='adopt also where the definition has a current product, which stays, no longer current')
    add('forget', [database], "drop this project's copy from the database; the folder is not touched")
    return parser


def _positive(text):
    try:
        value = int(text)
    except ValueError:
        value = 0
    if value < 1:
        raise argparse.ArgumentTypeError(f'{text!r} is not a whole number of at least 1')
    return value


# ----------------------------------------------------------------- output

def _plural(count, word):
    return f'{count} {word}' + ('' if count == 1 else 's')


def _columns(rows):
    """Print rows of strings as columns separated by two spaces, the last column unpadded."""
    rows = [[str(cell) for cell in row] for row in rows]
    if not rows:
        return
    widths = [max((len(row[index]) for row in rows if index < len(row) - 1), default=0)
              for index in range(max(map(len, rows)))]
    for row in rows:
        cells = [cell.ljust(widths[index]) for index, cell in enumerate(row[:-1])] + row[-1:]
        print('  '.join(cells).rstrip())


def _json(value):
    json.dump(value, sys.stdout, indent=2, ensure_ascii=False, default=str)
    sys.stdout.write('\n')


def _compact_json(value, *, ensure_ascii=False, allow_nan=True, default=str):
    # Finish serialization before writing so an invalid value cannot leave a partial JSON response.
    print(json.dumps(value, ensure_ascii=ensure_ascii, allow_nan=allow_nan, separators=(',', ':'), default=default))


def _stdout_exact(text):
    # Commands must preserve the literal path just as pinned evidence must preserve its text.
    encoding = getattr(sys.stdout, 'encoding', None)
    try:
        return not encoding or text.encode(encoding).decode(encoding) == text
    except UnicodeError:
        return False


def _pinned_report_json(value, *, compact):
    # The pinned reader already bounds and rechecks the saved report. Preflight the
    # complete JSON before writing; a streamed dump could leave a partial response.
    style = {'separators': (',', ':')} if compact else {'indent': 2}
    rendered = json.dumps(value, ensure_ascii=False, default=str, **style) + '\n'
    if not _stdout_exact(rendered):
        # Some codecs alias code points or replace errors; neither preserves the report.
        rendered = json.dumps(value, ensure_ascii=True, default=str, **style) + '\n'
    sys.stdout.write(rendered)


def _problem_line(problem):
    return f'{problem.severity}  {problem.path}  {problem.pointer or "-"}  {problem.message}'


def _marks(row):
    return ' (removed)' if row['removed'] else ' (unsaved)' if row['unsaved'] else ''


# --------------------------------------------------------------- commands

def _gpu_status(arguments):
    from . import gpu_guard, v1

    def memory(size):
        shown = f'{size / gpu_guard.MIB:,.2f}'.rstrip('0').rstrip('.')
        if '.' not in shown and size % gpu_guard.MIB:
            return f'{size:,} bytes'
        return shown + ' MiB'

    if arguments.observe and not arguments.json and sys.stdout.isatty():
        print(f'Checking GPU admission for {arguments.observe} s after the first pass. Press Ctrl+C to stop.',
              flush=True)
    try:
        report = v1.gpu_status(observe_seconds=arguments.observe)
    except KeyboardInterrupt:
        print('GPU check cancelled.', file=sys.stderr)
        return 130
    except v1.Error as error:
        print(str(error), file=sys.stderr)
        return 2
    if arguments.json:
        _json(report)
    else:
        if policy := report['policy']:
            print(gpu_guard.advice(policy))
        if window := report.get('observation'):
            if window['checks_passed']:
                print(f"{window['checks_passed']} checks passed · {window['readings']} readings · "
                      f"{window['elapsed_seconds']:.2f} s since first pass ({window['requested_seconds']} s requested)")
            else:
                print('Initial check failed. Observation did not start.')
            if window['readings']:
                print(f"Minimum free {memory(window['min_free_bytes'])} · "
                      f"peak compute clients {memory(window['peak_client_bytes'])}")
        for sample in report['samples']:
            busy = sample['utilization_pct']
            activity = 'utilization unknown' if busy is None else f'{busy}% utilization'
            print(f"{memory(sample['free_bytes'])} free of {memory(sample['total_bytes'])} · "
                  f"compute clients {memory(sample['client_bytes'])} · {activity}")
        if check := report.get('memory_check'):
            needed = memory(check['required_free_bytes'])
            available = check['available_budget_mib']
            print(f"{needed} required free in total · {available:,} MiB budget at minimum free VRAM after reserve")
            if gap := check['shortfall_bytes']:
                missing = '1 byte' if gap == 1 else memory(gap)
                print(f"Minimum free memory was {missing} short.")
            if check['exceeds_total']:
                print('The configured requirement exceeds total VRAM even on an idle device.')
        if clients := report.get('background_check'):
            count = clients['client_count']
            label = 'client' if count == 1 else 'clients'
            excess = clients['excess_bytes']
            over = '1 byte' if excess == 1 else memory(excess)
            print(f"{count} compute {label} · largest {memory(clients['largest_client_bytes'])} · "
                  f"{over} over the combined allowance")
        print(report['message'])
    if report['status'] == 'invalid-policy':
        return 2
    return 0 if report['status'] == 'passed' else 3


def _check(arguments):
    report = check_folder(arguments.folder, code=not arguments.no_code)
    errors, warnings = report.count('error'), report.count('warning')
    if arguments.json:
        _json({'folder': report.folder, 'ok': report.ok, 'errors': errors, 'warnings': warnings,
               'problems': [problem.as_dict() for problem in report.problems]})
    else:
        for problem in report.problems:
            print(_problem_line(problem))
        print(f'{_plural(errors, "error")}, {_plural(warnings, "warning")} in {report.folder}')
    return 0 if report.ok else 1


def _open(project, arguments):
    summary = project.summary()
    if arguments.json:
        _json({**summary, 'seconds': round(arguments.seconds, 3)})
        return 0
    total = sum(summary['kinds'].values())
    print(f'Opened {summary["name"]} ({summary["project_id"]}) from {summary["folder"]} in {arguments.seconds:.2f} s.')
    print()
    _columns([('kind', 'count'), *summary['kinds'].items(), ('total', total)])
    print()
    _columns([('state', 'count'), *summary['states'].items()])
    return 0


def _list(project, arguments):
    rows = project.definitions(kind=arguments.kind)
    if arguments.json:
        _json(rows)
    else:
        _columns([(row['reference'], row['state'] + _marks(row), row['title']) for row in rows])
    return 0


def _show(project, arguments):
    shown = project.definition(arguments.reference)
    if arguments.json:
        _json(shown)
        return 0
    rows = [('reference', shown['reference']), ('title', shown['title']), ('kind', shown['kind']),
            ('state', shown['state'] + _marks(shown))]
    rows += [('uses', use['reference'], use['role']) for use in shown['uses']] or [('uses', 'nothing')]
    rows += [('used by', user['reference'], user['role']) for user in shown['used_by']] or [('used by', 'nothing')]
    _columns(rows)
    print()
    sys.stdout.write(shown['text'] if shown['text'].endswith('\n') else shown['text'] + '\n')
    return 0


def _graph(project, arguments):
    if arguments.order:
        states = {node['reference']: node['state'] for node in project.graph()['nodes']}
        order = [{'reference': reference, 'state': states[reference]} for reference in project.order()]
        if arguments.json:
            _json(order)
        else:
            _columns([(item['reference'], item['state']) for item in order])
        return 0
    drawn = project.graph()
    if arguments.json:
        _json(drawn)
        return 0
    _columns([(node['reference'], node['kind'], node['state']) for node in drawn['nodes']])
    print()
    _columns([(edge['from'], edge['role'], edge['to']) for edge in drawn['edges']])
    return 0


_STATUS_WORDS = (
    ('unsaved', 'unsaved'), ('removed', 'removed'), ('added', 'added on disk'),
    ('changed', 'changed on disk'), ('missing', 'missing on disk'), ('irregular', 'not a definition file'),
    ('results_unsaved', 'results unsaved'), ('results_changed', 'results changed on disk'),
    ('annotations_changed', 'annotations changed on disk'),
)


def _status(project, arguments):
    status = project.status()
    if arguments.json:
        _json(status)
        return 0
    rows = [(word, reference) for key, word in _STATUS_WORDS for reference in status[key]]
    rows += [('annotations unsaved', f'{item["task"]} ({_plural(item["records"], "record")})')
             for item in status['annotations_unsaved']]
    if rows:
        _columns(rows)
    else:
        print('Nothing is unsaved and no file changed on disk since the last import.')
    return 0


def _set(project, arguments):
    project.set_definition(arguments.reference, arguments.text)
    print(f'Set {arguments.reference} in the database; run save to write it to the folder.')
    return 0


def _remove(project, arguments):
    project.remove_definition(arguments.reference)
    print(f'Removed {arguments.reference} in the database; run save to apply it to the folder.')
    return 0


def _branch(project, arguments):
    from . import workspace
    from .documents import Problem

    draft = workspace.draft_branch(project, arguments.recipe, arguments.title, name=arguments.name,
                                   change=arguments.change, description=arguments.description)
    problems = [Problem(**problem) for problem in draft['problems']]
    errors = [problem for problem in problems if problem.severity == 'error']
    kept = arguments.keep and not errors
    if kept:
        project.set_definition(draft['reference'], draft['text'])
    if arguments.json:
        _json(draft)
    else:
        print(f'{draft["reference"]}, branched from {draft["parent"]}'
              + (f', with the settings of {draft["inlined"]} copied in' if draft['inlined'] else '') + '.')
        for problem in problems:
            print(_problem_line(problem))
        print()
        sys.stdout.write(draft['text'])
    if kept and not arguments.json:
        print(f'Kept {draft["reference"]} in the database; run save to write it to the folder.')
    if arguments.keep and not kept:
        print(f'{draft["reference"]} was not kept: it has {_plural(len(errors), "error")}.', file=sys.stderr)
        return 1
    return 0


def _revert(project, arguments):
    done = project.revert_definition(arguments.reference)
    if arguments.json:
        _json(done)
    elif done['dropped']:
        print(f'Dropped {done["reference"]} from the database: the folder holds no file for it.')
    else:
        print(f'Reverted {done["reference"]} to its file in the folder.')
    return 0


def _save(project, arguments):
    name = _bare(arguments.publish_results, 'benchmarks') if arguments.publish_results is not None else None
    held = {}
    saved = project.save(publish_results=name, held_results=held)
    if arguments.json:
        if held:
            saved['results_held'] = held
        _json(saved)
        return 0
    rows = [('wrote', reference) for reference in saved['written']]
    rows += [('deleted', reference) for reference in saved['deleted']]
    rows += [('wrote', f'results/{name}.csv') for name in saved['results_written']]
    rows += [('deleted', f'results/{name}.csv') for name in saved['results_deleted']]
    rows += [('wrote', path) for path in saved['annotations_written']]
    rows += [('deleted', path) for path in saved['annotations_deleted']]
    if rows:
        _columns(rows)
    elif not held:
        print('Nothing to save.')
    for benchmark, reason in held.items():
        print(f'Kept results for benchmarks/{benchmark} in the local database. The CSV is unchanged.')
        if reason == 'assessment':
            print('Review the assessment before using --publish-results.')
        else:
            print('The measurements lack verified committed inputs. Check for adopted, scratch or stale inputs. '
                  'Use products --save-to to preserve the outputs.')
    return 0


def _number(value):
    return '-' if value is None else f'{value:.4g}'


def _bare(text, directory):
    """The name in a bare name or a <directory>/<name> reference; a usage error for anything else."""
    name = documents.bare_name(text, directory)
    if not documents.is_name(name):
        raise UsageError(f'{text!r} is not a name or a reference such as {directory}/<name>.')
    return name


def _print_assessment(report, *, with_receipt=False):
    label = 'Git summary comparison' if with_receipt else 'reproduction'
    print(f"{report['benchmark']}  {label} {report['reproduction']}  {report['commit'] or ''}".rstrip())
    if report['reason']:
        print(report['reason'])
    for row in report['metrics']:
        print(f"{row['metric']}  {_plural(row['comparisons'], 'statistic')}, "
              f"{_plural(row['mismatches'], 'difference')}  {', '.join(report['statistics'])}")
        for sample in ([row['statistic']] if 'statistic' in row else row['examples']):
            print(f"  {sample['subject']} {sample['group']} {sample['field']}  "
                  f"published {sample['published']}  local {sample['local']}")
    for row in report['objectives']:
        passed = '-' if row['passed'] is None else row['passed']
        score = f"{passed}/{row['cases']} passed"
        if row['misses']:
            score += ' · ' + _plural(row['misses'], 'case') + ' outside the limit'
        print(f"{row['status']}  {score}  {row['rule']['title']}")
        for sample in ([row['limiting_case']] if 'limiting_case' in row else row['examples']):
            kind = sample['kind'] + '  ' if 'kind' in sample else ''
            print(f"  {kind}{sample['case']}  measured {sample['value']}  limit {sample['target']}")


def _assess(project, arguments):
    from .assessment import assess
    report = assess(project, arguments.benchmark)
    if arguments.json:
        _json(report)
    else:
        _print_assessment(report)
    met = report['objectives'] and all(r['status'] == 'met' for r in report['objectives'])
    if report['reproduction'] == 'undeclared':
        return 0 if met else 1
    return 0 if report['reproduction'] == 'matched' and (not arguments.require_objectives or met) else 1


def _results(project, arguments):
    if len(arguments.group or []) > 1:
        raise UsageError('Stored summaries accept one --group. Use cases to filter on several keys.')
    if arguments.benchmark is None:
        overview = project.results_overview()
        if arguments.json:
            _json(overview)
            return 0
        _columns([('benchmark', 'subjects', 'with values', 'rows', 'from file', 'from values', 'saved'),
                  *((item['benchmark'], item['subjects_with_results'], item['subjects_with_values'], item['rows'],
                     item['rows_file'], item['rows_values'], 'differs' if item['differs_from_file'] else 'yes' if item['rows'] else '-')
                    for item in overview)])
        return 0
    stored = project.result_summaries(arguments.benchmark, subject=arguments.subject, metric=arguments.metric,
                                      group=arguments.group[0] if arguments.group else None)
    if arguments.json:
        _json([item.as_dict() for item in stored])
        return 0
    if not stored:
        print(f'benchmarks/{arguments.benchmark} has no summary rows that match.')
        return 0
    _columns([(*('subject', 'metric', 'group', 'count', 'unavailable'), *results_format.STATISTICS, 'produced', 'origin'),
              *((item.row.subject, item.row.metric, item.row.group or '-', item.row.count, item.row.unavailable,
                 *(_number(getattr(item.row, name)) for name in results_format.STATISTICS),
                 item.row.produced, item.origin) for item in stored)])
    return 0


def _checkpoint_sources(rows):
    for row in rows:
        history = row.get('checkpoint_history')
        if not history:
            continue
        print(f"Recorded checkpoint selections for {row['reference']} · {row['run']} (latest first)")
        for item in history['selections']:
            print(f"  Step {item['step']} from {item['run']} at {item['commit']}")
            print(f"  Checkpoint {item['identity']} · restoration {item['restoration']}")
            if cost := item.get('recovery'):
                if 'staging_seconds' in cost:
                    print(f"  Staging {cost['staging_seconds']:.4g} s")
                if 'logged_step_gap' in cost:
                    print(f"  Logged step gap {cost['logged_step_gap']} through parent step {cost['last_logged_step']}")
                if 'logged_interval_seconds' in cost:
                    print(f"  Parent logged interval {cost['logged_interval_seconds']:.4g} s")
                if point := cost.get('first_after_parent'):
                    print(f"  First log past parent at step {point['step']} after {point['seconds']:.4g} s from staging")
        if history['state'] != 'complete':
            print(f"  Earlier checkpoint history {history['state']}.")


def _case_producers(subject, result, trace_reason):
    print(f'{subject} producing runs')
    _columns([('reference', 'run', 'commit'),
              *((item['reference'], item['run'], item['commit']) for item in result['lineage'])])
    _checkpoint_sources(result['lineage'])
    if result['truncated']:
        print('Only part of the input history is shown.')
    if trace_reason:
        print(trace_reason)
    else:
        print('Prediction trace for the first row')
        _columns([('step', 'target', 'prediction', 'value'),
                  *((row['step'] if row['step'] is not None else '-', json.dumps(row['target']),
                     json.dumps(row['prediction']), row['value']) for row in result['trace'])])


def _print_trace_changes(changes):
    print(f"Matched {changes['matched']} of {changes['total']} recorded steps with the same reference "
          'and comparable values. Change = selected minus baseline.')
    reasons = {'subject_only': 'selected only', 'baseline_only': 'baseline only',
               'target_mismatch': 'different reference', 'missing_value': 'missing value',
               'overflow': 'difference out of range'}
    excluded = [f'{n} {reasons[key]}' for key, n in changes['excluded'].items() if n]
    if excluded:
        print('Excluded ' + ', '.join(excluded) + '.')
    if changes['matched'] and 'first_worse' in changes and not changes['first_worse']:
        print('No regression on matched steps.')
    for key, label in [('first_worse', 'First regression'), ('largest_worse', 'Largest regression'),
                       ('largest_better', 'Largest improvement'), ('largest_change', 'Largest absolute change')]:
        if point := changes.get(key):
            print(f"{label} at step {point['step']} · {point['value']} vs {point['baseline']} "
                  f"({point['difference']:+})")


def _case_table(page):
    if not page['rows']:
        print(f"{page['metric']} — {page['reason']}")
        return
    comparison = page.get('comparison', {})
    direction = 'smallest first' if page['better'] == 'higher' else 'largest first'
    if page['rank'] == 'regression':
        direction = f"worst change first against {page['baseline']} (difference = value minus baseline)"
        if page['offset'] == 0:
            first = page['rows'][0]['outcome']
            if first == 'missing':
                direction += '. No comparable cases'
            elif first != 'worse':
                direction += '. No paired cases got worse'
    start = page['offset'] + 1
    print(f"{page['subject']} by {page['metric']}, {direction}. "
          f"Rows {start}–{start + len(page['rows']) - 1} of {page['total']}.")
    header = ('case', 'group', 'value', *page.get('shown_metrics', ()))
    if 'counts' in comparison:
        header += ('baseline',)
    if page['rank'] == 'regression':
        header += ('difference', 'outcome')
    table = [header]
    for row in page['rows']:
        value = row['value'] if row['value'] is not None else json.dumps(row['reason'])
        cells = (json.dumps(row['case']), json.dumps(row['group']) if row['group'] else '-', value)
        cells += tuple(r['value'] if r['value'] is not None else json.dumps(r['reason'])
                       for r in row.get('readings', {}).values())
        if 'baseline' in row:
            cells += (row['baseline'] if row['baseline'] is not None else json.dumps(row['baseline_reason']),)
        if 'difference' in row:
            cells += (row['difference'] if row['difference'] is not None else '-', row['outcome'])
        table.append(cells)
    _columns(table)
    if 'position' in page['rows'][0]:
        print('Positions by metric. Use --json for each prediction trace and its availability.')
        _columns([('case', 'group', page['metric'], *page.get('shown_metrics', ())),
                  *((json.dumps(row['case']), json.dumps(row['group']) if row['group'] else '-',
                     *(f"#{r['position']}/{r['total']}" if r['position'] else '-'
                       for r in [row, *row.get('readings', {}).values()])) for row in page['rows'])])
    if 'trace_changes' in comparison:
        _print_trace_changes(comparison['trace_changes'])
    _case_producers(page['subject'], page, page['reason'])
    if 'counts' in comparison:
        print('Candidate vs baseline across all matching groups, ' +
              ', '.join(f'{key} {value}' for key, value in comparison['counts'].items()))
        _case_producers(page['baseline'], comparison, comparison['trace_reason'])
    elif comparison:
        print(comparison['reason'])


def _recurring_table(metric, page):
    print(f"{metric} · {page['total']} of {page['readings']} readings worse on every seed "
          f"· {page['hidden']} hidden by a tied or improved case mean")
    if page['rows']:
        print('Candidate minus baseline, averaged over seeds')
        others = page.get('additional', {})
        _columns([('case', 'group', 'change', 'case mean', 'hidden', *others),
                  *((r['case'], r['group'] or '-', f"{r['difference']:+.6g}", f"{r['case_difference']:+.6g}",
                     'yes' if r['hidden'] else '-', *(r['also'][key]['status'] for key in others))
                    for r in page['rows'])])
    if page['truncated']:
        print(f"Continue with --offset {page['offset'] + len(page['rows'])}.")


def _shared_cases(shared):
    if shared is None:
        print('Overlap unavailable. Check the empty rankings above.')
    elif not shared:
        print('No measured cases appear on multiple displayed pages.')
    else:
        print('Cases on multiple pages and their positions in each ranking')
        _columns([('case', 'group', 'positions'), *(
            (json.dumps(row['case']), json.dumps(row['group']) if row['group'] else '-',
             ', '.join(f'{key} #{rank}' for key, rank in row['positions'].items())) for row in shared)])


def _cases(project, arguments):
    from . import case_inspection

    group = ';'.join(arguments.group or [])
    locate = None
    if arguments.case is not None or arguments.case_group is not None:
        if not arguments.case or arguments.pair_seeds or group or arguments.offset:
            raise UsageError('Use --case ID with --subject and optional --case-group, without --offset or --group.')
        locate = (arguments.case, arguments.case_group or '')
    if arguments.limit > case_inspection.PAGE:
        raise UsageError(f'Choose --limit up to {case_inspection.PAGE}.')
    if not 0 <= arguments.offset < 2**31:
        raise UsageError('Choose --offset between 0 and 2147483647.')
    if arguments.show_metrics and (arguments.pair_seeds or arguments.baseline or arguments.rank == 'regression'
                                   or arguments.also_metrics):
        raise UsageError('Use --show-metric with one --subject and no comparison or --also-metric.')
    if arguments.follow and (arguments.pair_seeds or arguments.baseline or arguments.rank == 'regression'
                             or arguments.also_metrics or arguments.limit > 10):
        raise UsageError('Use --follow with one --subject, --limit up to 10 and optional --show-metric columns.')
    if arguments.subject and arguments.rank != 'regression' and (
            arguments.show_metrics or arguments.also_metrics or arguments.follow):
        if arguments.baseline:
            raise UsageError('Use --rank regression with --baseline and --also-metric.')
        page = case_inspection.readings(project, arguments.benchmark, arguments.subject, arguments.metric,
                                        show_metrics=arguments.show_metrics, also_metrics=arguments.also_metrics,
                                        case=arguments.case, case_group=arguments.case_group, follow=arguments.follow,
                                        group=group, offset=arguments.offset, limit=arguments.limit)
        pages = [page, *page.get('additional', {}).values()]
        if arguments.json:
            _json(page)
        else:
            for report in pages:
                _case_table(report)
            if arguments.also_metrics:
                _shared_cases(page['shared_cases'])
        return 0 if all(report['rows'] for report in pages) else 1
    if arguments.pair_seeds:
        if len(arguments.pair_seeds) != 1 or arguments.baseline is not None or group or arguments.rank:
            raise UsageError('Use --pair-seeds once, without --baseline, --rank or --group.')
        page = case_inspection.recurring(project, arguments.benchmark, *arguments.pair_seeds[0], arguments.metric,
                                         offset=arguments.offset, limit=arguments.limit,
                                         also_metrics=arguments.also_metrics)
        if arguments.json:
            _json(page)
        else:
            _columns([('seed', 'baseline', 'candidate'), *((str(p['seed']), p['baseline']['subject'],
                                                            p['candidate']['subject']) for p in page['pairs'])])
            _recurring_table(arguments.metric, page)
            for metric, extra in page.get('additional', {}).items():
                _recurring_table(metric, extra)
                counts = page['overlap'][metric]
                print(f"Among the {page['total']} {arguments.metric} losses, {metric} was "
                      f"worse on all seeds for {counts['worse']}, better for {counts['better']}, "
                      f"tied for {counts['tied']} and mixed for {counts['mixed']}.")
            print('Descriptive counts on these fits. Use --json for per-seed scores and run IDs.')
        return 0
    arguments.rank = arguments.rank or 'value'
    if arguments.rank == 'regression' and not arguments.baseline:
        raise UsageError('Choose --baseline SUBJECT to rank regressions.')
    page = case_inspection.inspect(project, arguments.benchmark, arguments.subject, arguments.metric,
                                   group=group, offset=arguments.offset, baseline=arguments.baseline,
                                   rank=arguments.rank, also_metrics=arguments.also_metrics, locate=locate)
    doc = project.definition_record('benchmarks/' + arguments.benchmark)['document']
    pages = {arguments.metric: page, **page.get('additional', {})}
    for key, report in pages.items():
        metric = next(item for item in doc['metrics'] if item['id'] == key)
        report.update(benchmark=arguments.benchmark, subject=arguments.subject, metric=key, rank=arguments.rank,
                      better=metric.get('better', 'none'), baseline=arguments.baseline, rows=report['rows'][:arguments.limit])
    if arguments.json:
        _json(page)
    else:
        for report in pages.values():
            _case_table(report)
    return 0 if all(p['rows'] and not p.get('comparison', {}).get('reason') for p in pages.values()) else 1


def _values(project, arguments):
    held = project.result_values(arguments.benchmark, arguments.subject, metric=arguments.metric,
                                 limit=arguments.limit)
    if arguments.json:
        _json(held)
        return 0
    if held['total'] == 0:
        print(f'This machine holds no per-case values for {arguments.subject} in benchmarks/{arguments.benchmark}'
              + (f' for metric {arguments.metric}' if arguments.metric else '') + '; import them with import-values.')
        return 0
    _columns([('case', 'metric', 'group', 'value'),
              *((row['case'], row['metric'], row['group'] or '-',
                 repr(row['value']) if row['value'] is not None else f'none ({row["reason"]})')
                for row in held['values'])])
    if held['total'] > len(held['values']):
        print(f'{len(held["values"])} of {held["total"]} values shown; use --limit to see more.')
    return 0


def _import_values(project, arguments):
    problems = [problem for path, text in arguments.texts for problem in project.check_values(text, path=path)]
    if problems:
        for problem in problems:
            print(_problem_line(problem), file=sys.stderr)
        print(f'Nothing was imported: {_plural(len(problems), "problem")} in the values files.', file=sys.stderr)
        return 1
    imported = [project.import_values(text, path=path) for path, text in arguments.texts]
    if arguments.json:
        _json(imported)
    else:
        _columns([(f'imported  benchmarks/{item["benchmark"]}', item['subject'], _plural(item['values'], 'value'),
                   _plural(item['summaries'], 'summary row')) for item in imported])
    return 0


def _write_output(path, text):
    """Write text to path through a temporary file in the same directory; the byte count, or None after printing why not."""
    data = text.encode('utf-8')
    directory = os.path.dirname(os.path.abspath(path))
    temporary = os.path.join(directory, f'.{os.path.basename(path)}.{os.getpid()}.tmp')
    try:
        with open(temporary, 'wb') as handle:
            handle.write(data)
        os.replace(temporary, path)
    except OSError as exc:
        try:
            os.unlink(temporary)
        except OSError:
            pass
        print(f'{path} cannot be written: {exc.strerror}.', file=sys.stderr)
        return None
    return len(data)


def _metric_words(metric, statistic):
    units = f' ({metric["units"]})' if metric.get('units') else ''
    better = {'lower': 'lower is better', 'higher': 'higher is better'}.get(metric['better'], 'no better direction')
    return f'{metric["id"]}: {statistic} {metric["title"]}{units}, {better}'


def _chart_lines(data):
    """The rows of the text form of a chart's data."""
    rows = [('chart', data['chart'], data['form']), ('title', data['title']), ('benchmark', data['benchmark']),
            ('metric', _metric_words(data['metric'], data['statistic']))]
    if data['metric_x']:
        rows.append(('x metric', _metric_words(data['metric_x'], data['statistic'])))
    if data['group']:
        rows.append(('group', data['group']))
    _columns(rows)
    if data['form'] == 'comparison':
        print()
        ids = [metric['id'] for metric in data['metrics']]
        grouped = bool(data['group'])
        _columns([('subject', *(('group',) if grouped else ()), *ids),
                  *((row['subject'], *((row['group'],) if grouped else ()), *(_number(row['values'][i]) for i in ids))
                    for row in data['rows'])])
    for series in data.get('series', []):
        print()
        if data['group']:
            print(f'{data["group"]} = {series["group"]}')
        if not series['points']:
            print('No subject has a value.')
            continue
        head = {'ranking': ('rank', 'subject', 'value', 'count'),
                'tradeoff': ('subject', 'x', 'value', 'frontier'),
                'progression': ('position', 'subject', 'value', 'best so far', 'trained')}[data['form']]
        lines = []
        for index, point in enumerate(series['points']):
            if data['form'] == 'ranking':
                lines.append((index + 1, point['subject'], _number(point['value']), point['count']))
            elif data['form'] == 'tradeoff':
                lines.append((point['subject'], _number(point['x']), _number(point['value']),
                              'yes' if point['frontier'] else '-'))
            else:
                lines.append((point['position'], point['subject'], _number(point['value']),
                              _number(point['best_so_far']), point['trained_at'] or '-'))
        _columns([head, *lines])
    print()
    if data['missing']:
        print(f'{len(data["missing"])} of {data["subject_count"]} subjects '
              + ('has' if len(data['missing']) == 1 else 'have') + ' no value: '
              + ', '.join(data['missing']) + '.')
    else:
        print(f'Every one of the {data["subject_count"]} subjects has a value.')


def _chart(project, arguments):
    from . import charts

    data = charts.chart_data(project, f'charts/{arguments.chart}')
    if arguments.json:
        _json(data)
    else:
        _chart_lines(data)
    if arguments.svg:
        written = _write_output(arguments.svg, charts.render_svg(data, theme=arguments.theme))
        if written is None:
            return 1
        if not arguments.json:
            print(f'Wrote {arguments.svg} ({written} bytes).')
    return 0


def _map(project, arguments):
    from . import workspace

    drawn = workspace.project_map(project)
    if arguments.json:
        _json(drawn)
        return 0

    def counted(title, models):
        kinds = [sum(1 for model in models if model['change'] == kind) for kind in CHANGES]
        return (title, len(models), *kinds, len(models) - sum(kinds))

    models = drawn['models']
    rows = [('group', 'models', *CHANGES, 'no kind')]
    rows += [counted(group['title'], [model for model in models if model['group'] == group['id']])
             for group in drawn['groups']]
    known = {group['id'] for group in drawn['groups']}
    outside = [model for model in models if model['group'] not in known]
    if outside:
        rows.append(counted('(no group)', outside))
    rows.append(counted('total', models))
    _columns(rows)
    print()
    derived = sum(1 for edge in drawn['edges'] if edge['kind'] == 'derived')
    print(f'{_plural(len(drawn["edges"]), "line")} ({derived} derived, {len(drawn["edges"]) - derived} input), '
          f'{_plural(len(drawn["comparisons"]), "comparison")}.')
    for model in models:
        if source := model.get('saved_origin'):
            kind = 'adopted' if source['adopted'] else 'scratch' if source['scratch'] else 'committed'
            print(f"{model['reference']} imported from {source['reference']} · {kind} run {source['run_id']} "
                  f"· project {source['project_id']}")
    track = drawn['track']
    if track is None:
        print('No track: tuldok.json names no chart of the form progression in map.chart.')
    else:
        valued = sum(1 for model in models if model['value'] is not None)
        print(f'Track {track["chart"]} on {track["benchmark"]}: {_metric_words(track["metric"], track["statistic"])}; '
              f'{valued} of {_plural(len(models), "model")} have a value.')
    return 0


def _export(arguments):
    """Reuse the reviewed export owner, binding its complete preview and scope before writing locally."""
    from . import snapshot, v1

    try:
        raw = folder_reader.read(None, arguments.review, folder_reader.DEFINITION_LIMIT)
        try:
            reviewed = documents.decode(raw)
        except (ValueError, RecursionError):
            raise ValueError('Use one intact JSON report from preview-export after reviewing it.') from None
        if (not isinstance(reviewed, dict) or type(reviewed.get('current_only')) is not bool
                or not isinstance(reviewed.get('revision'), str)):
            raise ValueError('Use the complete JSON from preview-export, after reviewing its inventory and warnings.')
        current = v1.preview(arguments.folder, current_only=reviewed['current_only'])
        if documents.canonical_value(reviewed) != documents.canonical_value(current):
            raise ValueError('The export preview changed or is incomplete. Preview and review the delivery again.')
        v1.export(arguments.folder, arguments.destination, reviewed=current)
    except RecursionError:
        print('Use one intact JSON report from preview-export after reviewing it.', file=sys.stderr)
        return 1
    except (ValueError, OSError, folder_reader.Unsafe, snapshot.SnapshotError) as exc:
        print(str(exc), file=sys.stderr)
        return 1
    if arguments.json:
        _json(dict(destination=os.path.abspath(arguments.destination), revision=current['revision'],
                   current_only=current['current_only'], exported=True, published=False))
    else:
        scope = 'snapshot' if current['current_only'] else 'history'
        print(f'Saved local {scope} bundle: {os.path.abspath(arguments.destination)}')
        print('Nothing was pushed or published. Share only after reviewing the destination and audience.')
    return 0


def _note(arguments):
    from .errors import ProjectError

    selected_lines = None
    if arguments.lines is not None:
        import re
        if (arguments.revision is None or len(arguments.lines) > 15
                or not re.fullmatch(r'[0-9]{1,7}:[0-9]{1,7}', arguments.lines)):
            print('Use --lines START:END with --revision and positive ASCII line numbers.', file=sys.stderr)
            return 1
        selected_lines = tuple(int(n) for n in arguments.lines.split(':'))
    if arguments.revision is not None:
        from . import snapshot
        try:
            raw = folder_reader.read_committed_note(arguments.folder, arguments.path, arguments.revision,
                                                    lines=selected_lines)
        except (ProjectError, snapshot.SnapshotError) as exc:
            print(str(exc), file=sys.stderr)
            return 1
        sys.stdout.buffer.write(raw)
        return 0

    try:
        shown = folder_reader.read_note(os.path.realpath(arguments.folder), arguments.path)
    except ProjectError as exc:
        print(str(exc), file=sys.stderr)
        return 1
    sys.stdout.write(shown['text'] if shown['text'].endswith('\n') or not shown['text'] else shown['text'] + '\n')
    return 0


def _report(project, arguments):
    from . import charts

    page = charts.render_report(project, theme=arguments.theme)
    written = _write_output(arguments.output, page)
    if written is None:
        return 1
    count = project.definition_count('chart')
    print(f'Wrote {arguments.output} ({_plural(count, "chart")}, {written} bytes).')
    return 0


def _figure(value, unit):
    return '?' if value is None else f'{value:.3g}{unit}'


def _gpu(step):
    if step['action'] in ('set-up', 'ready'):
        return '-'
    return 'yes' if step['resources']['gpu'] is True else '-'  # an absent gpu means none is needed


def _duration(seconds):
    """A measured time in the unit that reads best: seconds, minutes or hours."""
    if seconds < 100:
        return f'{seconds:.3g} s'
    if seconds < 6000:
        return f'{seconds / 60:.3g} min'
    return f'{seconds / 3600:.3g} h'


def _step_figures(step):
    """GPU, disk and time of a step: the declared figure, then any estimate marked '~... est.'."""
    if step['action'] in ('set-up', 'ready'):
        return '-', '-', '-'
    disk, time_ = _figure(step['resources']['disk_gb'], ' GB'), _figure(step['resources']['wall_hours'], ' h')
    measured = step.get('estimate') or {}
    if measured.get('disk_bytes') is not None:
        disk += f' ~{_size(round(measured["disk_bytes"]))} est.'
    if measured.get('wall_seconds') is not None:
        time_ += f' ~{_duration(measured["wall_seconds"])} est.'
    return _gpu(step), disk, time_


def _wrapped(text, indent, width=78):
    import textwrap

    return textwrap.wrap(text, width=width, initial_indent=indent, subsequent_indent=indent,
                         break_long_words=False, break_on_hyphens=False) or [indent]


def _launch_details(step):
    limits = step['limits']
    resources = step.get('trial_resources', step['resources'])
    seconds = limits['wall_seconds']
    wall = int(seconds) if isinstance(seconds, float) and seconds.is_integer() else seconds
    suffix = 'per trial' if step['kind'] == 'sweep' else 'per run'
    yield f'Launcher limits {suffix} (sampled)'
    yield f'  {wall} seconds' + (' (default)' if resources['wall_hours'] is None else '')
    if margin := limits.get('checkpoint_before_timeout_seconds'):
        yield f'  Request a checkpoint stop {margin} seconds before timeout. The trainer must support it.'
    yield f'  {limits["disk_bytes"]:,} bytes' + (' (default)' if resources['disk_gb'] is None else '')
    if resources['cpu_threads'] is not None:
        yield 'Requested ' + _plural(resources['cpu_threads'], 'CPU thread')
    if resources['memory_gb'] is not None:
        yield f'Requested {resources["memory_gb"]} GB memory'


def _step_details(step):
    """The short lines under a step: what it uses, where it runs, its subjects, what blocks it."""
    details = []
    for name, given in step['inputs'].items():
        output = f' ({given["output"]})' if given['output'] else ''
        details.append(f'{name}: {given["reference"]}{output}')
    for key, pin in step.get('local_inputs', {}).items():
        details.append(f'Local input at build time · --env {key}=PATH · definition expects {pin}')
    if step['environment']:
        details.append(f'in {step["environment"]}')
    if 'limits' in step:
        details.extend(_launch_details(step))
    if step['kind'] == 'environment' and step['state'] == 'failing':
        details.append('its last check failed; see environments')
    subjects = step.get('subjects')
    if subjects is not None:
        details.append(f'runs {_plural(len(subjects["run"]), "subject")}')
        skipped = [subject['name'] for subject in subjects['skipped']]
        if skipped:
            shown = ', '.join(skipped[:3]) + (f' and {len(skipped) - 3} more' if len(skipped) > 3 else '')
            details.append(f'skips {len(skipped)} whose recipe is blocked: {shown}')
    if step['action'] == 'built' and step.get('scratch'):
        details.append('built by a scratch run')
    if step['action'] == 'built' and step.get('adopted'):
        details.append('adopted, not built here')
    if step['action'] == 'build' and step['state'] in ('out-of-date', 'failed', 'running'):
        word = {'out-of-date': 'out of date', 'failed': 'failed', 'running': 'running'}[step['state']]
        details += [f'{word}: {reason}' for reason in step.get('reasons', [])] or [word]
    if step['action'] == 'blocked':
        own = [cause for cause in step['blocked_by'] if cause['reference'] == step['reference']]
        others = [cause['reference'] for cause in step['blocked_by'] if cause['reference'] != step['reference']]
        if own:
            details.append(f'blocked: its own label is rebuild {own[0]["rebuild"]}')
        if others:
            more = step['blocked_by_more']
            details.append(('also blocked by ' if own else 'blocked by ') + ', '.join(others) + (f' and {more} more' if more else ''))
        elif not own and not step['blocked_by']:
            details.append('blocked: no subject would run')
    return details


def _cause_lines(step):
    """Why a blocked target cannot be built, causes spelled out with their reasons."""
    lines = [f'{step["reference"]} cannot be built:']
    if not step['blocked_by']:
        subjects = step.get('subjects') or {'skipped': []}
        lines += _wrapped('No subject would run: ' + (
            f'each subject\'s recipe is blocked ({_plural(len(subjects["skipped"]), "subject")}).'
            if subjects['skipped'] else 'the benchmark has no subjects.'), '  ')
        return lines
    for cause in step['blocked_by']:
        lines.append(f'  {cause["rebuild"]}  {cause["reference"]}')
        lines += _wrapped(cause['reason'] or 'No reason given.', '    ')
    if step['blocked_by_more']:
        lines.append(f'  and {step["blocked_by_more"]} more.')
    return lines


def _opening(plan):
    """One sentence: the step counts first, so a long reference cannot push them away, then the verdict."""
    counts, targets = plan['counts'], plan['targets']
    if not plan['steps']:
        return f'Nothing to build for {targets[0] if len(targets) == 1 else _plural(len(targets), "target")}.'
    numbers = (f'{_plural(counts["build"], "step")} to build, {counts["set-up"]} to set up, '
               f'{counts["blocked"]} blocked' + (f', {counts["ready"]} ready' if counts['ready'] else '')
               + (f', {counts["built"]} built' if counts.get('built') else ''))
    every = ' (every dataset, recipe, step and benchmark)' if plan['every'] else ''
    if plan['buildable'] and not counts['build'] and not counts['set-up']:
        scope = targets[0] if len(targets) == 1 else f'these {len(targets)} targets'
        return f'{numbers}. No build needed for {scope}{every}.'
    blocked = len(plan['blocked_targets'])
    if len(targets) == 1 and not every:
        return f'{numbers}: {targets[0]} ' + ('can be built.' if plan['buildable'] else 'cannot be built.')
    if plan['buildable']:
        return f'{numbers}: all {len(targets)} targets{every} can be built.'
    return f'{numbers}: {blocked} of {len(targets)} targets{every} cannot be built.'


def _totals(plan):
    build = plan['counts']['build']
    if not build:
        return ['Nothing would be built, so there are no totals.']

    def declared(total, unknown, unit):
        if unknown == build:
            return 'no step declares it.'
        none = ('every step declares it' if not unknown else
                f'{unknown} of {build} declare' + ('s' if unknown == 1 else '') + ' none')
        return f'{total:.3g}{unit} declared; {none}.'

    lines = [f'To build: {_plural(build, "step")}, {plan["gpu_steps"]} on a GPU.',
             'Disk: ' + declared(plan['disk_gb'], plan['disk_unknown'], ' GB'),
             'Time: ' + declared(plan['wall_hours'], plan['wall_unknown'], ' h')]
    disk_steps, wall_steps = plan.get('estimated_disk_steps', 0), plan.get('estimated_wall_steps', 0)
    from .plan import launch_summary
    summary = launch_summary(plan['steps'])
    if summary:
        lines.append('The figures above count each build step once.')
        lines += _wrapped(summary, '')
    else:
        lines.append('Totals use declared figures only.')
    parts = []
    if disk_steps:
        parts.append(f'disk ~{_size(round(plan["estimated_disk_gb"] * 1000 ** 3))} ({disk_steps} of {build} steps)')
    if wall_steps:
        parts.append(f'time ~{_duration(plan["estimated_wall_hours"] * 3600)} ({wall_steps} of {build} steps)')
    if parts:
        lines.append('Estimated: ' + '; '.join(parts) + '.')
        lines.append('Figures marked est. come from earlier estimate commands.')
    return lines


def _plan_lines(plan, *, local_preview=False):
    """The text form of a plan, for a person deciding whether to start the build."""
    lines = _wrapped(_opening(plan), '')
    if local_preview and plan['buildable'] and plan['counts']['build']:
        lines += _wrapped(_CONFIRMATION, '')
    from .plan import launch_summary
    summary = launch_summary(plan['steps'])
    for note in plan['notes']:
        if note != summary:  # The CLI groups the combined limits with the totals.
            lines += _wrapped(note, '')
    if plan['steps']:
        lines.append('')
        rows = [('#', 'action', 'gpu', 'disk', 'time', 'reference')]
        rows += [(step['number'], step['action'], *_step_figures(step), step['reference']) for step in plan['steps']]
        widths = [max(len(str(row[index])) for row in rows) for index in range(5)]
        indent = ' ' * (sum(widths) + 2 * 5 + 2)
        for row, step in zip(rows, [None, *plan['steps']]):
            lines.append('  '.join(str(cell).ljust(widths[index]) for index, cell in enumerate(row[:5]))
                         + '  ' + str(row[5]))
            if step is not None:
                if step['action'] == 'build' and step.get('command'):
                    lines += _wrapped('command ' + json.dumps(step['command']), indent)
                lines += [indent + detail for detail in _step_details(step)]
    blocked = {step['reference']: step for step in plan['steps'] if step['action'] == 'blocked'}
    for reference in plan['blocked_targets']:
        lines.append('')
        lines += _cause_lines(blocked[reference])
    lines.append('')
    lines += _totals(plan)
    return lines


def _checkpoint_step(text):
    if not text.isascii() or not text.isdecimal() or len(text) > 19 or int(text) >= 2 ** 63:
        raise UsageError('Supply a nonnegative checkpoint step below 2**63.')
    return int(text)


def _plan_options(project, arguments):
    targets = arguments.targets
    continuation = None
    if arguments.command == 'plan' and arguments.check_latest is not None:
        targets = [arguments.checked['target']]
        continuation = arguments.checked['continuation']
    elif arguments.command == 'plan' and arguments.continue_at:
        from .continuation import select_step
        if targets or arguments.all or arguments.eligible or arguments.recover or arguments.scratch or arguments.continue_from:
            raise UsageError('Use --continue-at RUN STEP alone to select an interrupted committed recipe.')
        run, step = arguments.continue_at
        reference, continuation = select_step(project, run, _checkpoint_step(step))
        targets = [reference]
    elif arguments.continue_from:
        run, step, identity = arguments.continue_from
        continuation = dict(run=run, step=_checkpoint_step(step), identity=identity)
    if arguments.parent_commit is not None:
        if continuation is None:
            raise UsageError('Use --parent-commit with a checkpoint selection.')
        continuation['parent_commit'] = arguments.parent_commit
    return dict(continuation=continuation, targets=targets, every=arguments.all, eligible=arguments.eligible, recover=arguments.recover,
                targets_only=arguments.targets_only)


def _plan(project, arguments):
    from . import plan

    if arguments.impact and arguments.save_review is not None:
        raise UsageError('Read the full plan without --impact to save a build review.')
    if arguments.scratch and arguments.save_review is not None:
        raise UsageError('Save a committed plan or use build --scratch to review the working files in place.')
    if arguments.env and not arguments.scratch:
        raise UsageError('For committed work, preview without --env and supply local inputs with build --env. '
                         'Use plan --env only with --scratch for a working-file preview.')
    made = plan.review(project, **_plan_options(project, arguments), working_files=arguments.scratch,
                       extra_env=_extra_env(arguments.env))
    if arguments.impact:
        from . import plan_impact
        view = plan_impact.summarize(made)
        if arguments.json:
            _json(view)
        else:
            for line in plan_impact.lines(view):
                print(line)
        return 0
    return _show_plan(project, arguments, made)


def _show_plan(project, arguments, made):
    if arguments.save_review is not None:
        from . import operations
        if not made['targets']:
            raise UsageError('There are no selected targets to save.')
        if not folder_reader.allows_attachment(arguments.folder, arguments.save_review, private=True):
            raise UsageError('Keep the private review outside the project and Git.')
        choice = dict(format=operations.BUILD_REVIEW_FORMAT, project=project.project_id, targets=made['targets'],
                      every=made['every'], recover=made.get('recover', False), review=made['review'])
        if 'continuation' in made:
            choice['continuation'] = made['continuation']
        _write_comparison(arguments.save_review, choice, label='build review')
    if arguments.json:
        _json(made)
    else:
        for line in _plan_lines(made, local_preview=True):
            print(line.rstrip())
        if arguments.command == 'plan' and arguments.check_latest and arguments.save_review is None:
            print('Use the displayed run, step and identity with --continue-from and --save-review FILE '
                  'to pin this exact checkpoint.')
        if arguments.command == 'plan' and arguments.continue_at and arguments.save_review is None:
            print('To keep this selection, repeat the plan with --save-review FILE outside the project and Git.')
        if arguments.save_review is not None:
            import shlex
            print('To recheck and confirm this selection locally, run')
            print(shlex.join(['tu', 'build', _positional_path(arguments.folder),
                              '--review', _positional_path(arguments.save_review)]))
    return 0


# ----------------------------------------------------------------- builds

def _seconds(value):
    return '-' if value is None else f'{value:.1f} s'


def _run_code(row, *, detail=False):
    from . import builds

    if row['scratch']:
        if not detail:
            return 'scratch'
        head = f' at commit {row["commit"][:12]}' if row['commit'] else ''
        return 'scratch run, the code root as it was' + head
    if row['state'] == builds.ADOPTED:
        return 'none: adopted, not built here' if detail else 'adopted'
    revision = row['commit'][:12]
    return f'commit {revision}, from its snapshot' if detail else revision


def _runs(project, arguments):
    from . import builds

    rows = builds.runs(project, arguments.reference, summary=not arguments.json)
    if arguments.json:
        _json(rows)
        return 0
    if not rows:
        print('Nothing has been run' + (f' for {arguments.reference}.' if arguments.reference else '.'))
        return 0
    _columns([('run', 'reference', 'subject', 'state', 'started', 'seconds', 'revision'),
              *((row['id'], row['reference'], row['subject'] or '-', row['state'], _when(row['started_at']),
                 _seconds(row['seconds']), _run_code(row)) for row in rows)])
    return 0


def _size(count):
    for unit in ('B', 'KB', 'MB', 'GB'):
        if count < 1000 or unit == 'GB':
            return f'{count} {unit}' if unit == 'B' else f'{count:.3g} {unit}'
        count /= 1000


def _restore_evaluation(project, arguments):
    from . import replay

    reference = 'benchmarks/' + _bare(arguments.benchmark, 'benchmarks')
    report = replay.restore_evaluation(project, reference, expect_plan=arguments.expect_plan,
                                       from_plan=arguments.from_plan)
    if arguments.json:
        _json(report)
    else:
        changed = any(report['previous'].get(p['subject']) != p['run_id'] for p in report['products'])
        action = 'Restored' if changed else 'Selection already current for'
        print(f"{action} {reference} from plan {report['plan_id']}. No commands ran or Git files changed.")
        _columns([('subject', 'previous run', 'current run'),
                  *((p['subject'], report['previous'].get(p['subject'], '-'), p['run_id']) for p in report['products'])])
    return 0


def _products(project, arguments):
    from . import builds

    if arguments.with_inputs and arguments.from_run is None:
        rows = builds.benchmark_products(project, arguments.reference, matching=arguments.matching,
                                         from_plan=arguments.from_plan)
    elif arguments.matching or arguments.from_plan is not None:
        from . import replay
        result = replay.matching_evaluations(project, arguments.reference, from_plan=arguments.from_plan)
        if arguments.json:
            _json(result)
        else:
            print(f"Matched plan {result['plan_id']} after checking {result['checked']}. Current products unchanged.")
            _columns([('subject', 'run', 'commit', 'selection', 'directory'),
                      *((item['subject'], item['run_id'], item['commit'], 'current' if item['current'] else 'earlier',
                         item['directory']) for item in result['products'])])
        return 0
    elif arguments.from_run is not None:
        rows = builds.run_products(project, arguments.from_run, with_inputs=arguments.with_inputs)
    else:
        rows = builds.products(project, arguments.reference)
    if arguments.json:
        _json(rows)
        return 0
    if not rows:
        print('Nothing is built' + (f' for {arguments.reference}.' if arguments.reference else '.'))
        return 0
    _columns([('reference', 'subject', 'run', 'size', 'scratch', 'directory'),
              *((row['reference'], row['subject'] or '-', row['run_id'], _size(row['bytes']) if 'bytes' in row else '—',
                 'scratch' if row['scratch'] else '-',
                 row['directory'] + ('  (adopted)' if row['adopted'] else '')) for row in rows)])
    return 0


def _link_saved_runs(arguments):
    from . import v1

    if arguments.with_inputs or len(arguments.link_runs) != 1:
        print('Give --link-runs once, without --with-inputs. This copies all runs.', file=sys.stderr)
        return 1
    project, history = arguments.link_runs[0]
    try:
        report = v1.link_saved_runs(project, arguments.directory, history, arguments.save_to)
    except v1.Error as exc:
        print(exc, file=sys.stderr)
        return 1
    if arguments.json:
        _json(report)
    else:
        print(f"Linked {len(report['inventory']['products'])} products in {arguments.save_to}.")
        print(f"Source products.json SHA-256 {report['source_sha256']}")
        print(f"Run history SHA-256 {report['history_sha256']}")
        print(f"New products.json SHA-256 {report['inventory_sha256']}")
    return 0


def _saved_products(arguments, selection=None):
    from . import saved_products

    index = layout = None
    try:
        if arguments.command in ('restore-products', 'select-products'):
            if any(len(value or []) > 1 for value in (arguments.recover_from, arguments.expect_inventory)):
                raise ValueError('Supply --recover-from and --expect-inventory exactly once for recovery.')
            recovery = dict(fill_missing_files=arguments.fill_missing_files,
                            recover_from=arguments.recover_from[0] if arguments.recover_from else None,
                            expect_inventory=arguments.expect_inventory[0] if arguments.expect_inventory else None)
            path = arguments.save_to
        if arguments.command == 'restore-products':
            from . import product_layout
            inventory = product_layout.restore(arguments.directory, path, **recovery)
        elif arguments.command == 'select-products':
            if arguments.link_runs:
                if arguments.recover_from or arguments.expect_inventory or arguments.fill_missing_files:
                    raise ValueError('Use --link-runs on a complete export without recovery options.')
                return _link_saved_runs(arguments)
            if arguments.benchmark and len(arguments.benchmark) != 1:
                raise ValueError('Choose one --benchmark per copy.')
            inventory = saved_products.select(arguments.directory, path, runs=arguments.run, recipes=arguments.recipes,
                                              with_inputs=arguments.with_inputs,
                                              benchmark=arguments.benchmark[0] if arguments.benchmark else None,
                                              **recovery)
        elif selection is None:
            path = arguments.directory
            if arguments.expect_inventory and len(arguments.expect_inventory) != 1:
                raise ValueError('Supply --expect-inventory only once.')
            expect = arguments.expect_inventory[0] if arguments.expect_inventory else None
            if expect is not None and not arguments.diagnose and arguments.trace_benchmark is None:
                raise ValueError('--expect-inventory requires --trace-benchmark or --diagnose.')
            if arguments.trace is not None or arguments.trace_benchmark is not None:
                if arguments.trace_benchmark is not None:
                    report = saved_products.verify_benchmark_inputs(path, arguments.trace_benchmark,
                                                                   expect=expect)
                elif len(arguments.trace) == 1:
                    report = saved_products.verify_inputs(path, arguments.trace[0])
                else:
                    report = saved_products.verify_inputs_many(path, arguments.trace)
                if arguments.json:
                    _json(report)
                else:
                    print(report['scope'])
                    print('Project', report['project_id'])
                    if 'roots' in report:
                        print('Selected runs', *report['roots'])
                    for row in report['products']:
                        print(_run_name(row), row['run_id'], 'at', row['commit'])
                        for name, edge in row['inputs'].items():
                            print(f"  {name} → {edge['reference']} {edge['run_id']} · {edge['output'] or 'whole product'}")
                return 0
            if arguments.file:
                report = saved_products.verify_files(path, arguments.file)
                if arguments.json:
                    _json(report)
                else:
                    print(report['scope'])
                    print('Project', report['project_id'])
                    for row in report['products']:
                        print(_run_name(row), row['run_id'])
                        for name, digest in row['files'].items():
                            print(f'  {digest}  {name}')
                return 0
            if arguments.diagnose:
                report = saved_products.diagnose(path, expect=expect)
                if arguments.json:
                    _json(report)
                else:
                    print(report['scope'])
                    if expect is not None:
                        print('products.json SHA-256', report['inventory_sha256'])
                    print('Project', report['project_id'])
                    for row in report['products']:
                        print(_run_name(row), row['run_id'], '· output', row['tree'], '· inputs', row['inputs'])
                        if row['blocked_by']:
                            print('  Check input runs', *row['blocked_by'])
                    if report['unexpected_entries']:
                        print('Unexpected entries', report['unexpected_entries'])
                    if not report['complete']:
                        print('Check against the original export with --with-lineage before relying on these results.')
                return 0 if report['complete'] else 3
            if arguments.index:
                from . import product_index
                inventory, index = product_index.create(path)
            elif arguments.layout:
                from . import product_layout
                inventory, layout = product_layout.create(path)
            else:
                inventory = saved_products.verify(path)
        else:
            path = arguments.save_to
            inventory = saved_products.save(path, arguments.folder, *selection)
    except (OSError, ValueError, RecursionError, folder_reader.Unsafe) as exc:
        action = {'select-products': 'select', 'restore-products': 'restore'}.get(
            arguments.command, 'save' if selection else 'verify')
        print(f'Cannot {action} products: {exc}', file=sys.stderr)
        if (arguments.command == 'verify-products' and not arguments.layout and not arguments.file
                and arguments.trace is None and arguments.trace_benchmark is None
                and os.path.isfile(os.path.abspath(arguments.directory) + '.layout.json')):
            print('If Git omitted empty directories, use tu restore-products DIRECTORY --save-to NEW_DIRECTORY. '
                  'Missing or changed files still require the original copy.', file=sys.stderr)
        return 1
    if arguments.json:
        _json(inventory)
    else:
        print(f'Verified {len(inventory["products"])} products in {path}. See products.json for run IDs.')
        if layout is not None:
            print(f'Keep {layout} beside the private copy. After cloning, use tu restore-products.')
        if index is not None:
            print(f'Open {index} in a browser. Keep it private and beside the copy.')
    return 0


def _moment(value):
    return '-' if value is None else value.astimezone().strftime('%Y-%m-%d %H:%M:%S')


def _event_words(event):
    """A progress event in a few words: stage, completed of total, and the metrics."""
    if event is None:
        return 'none yet'
    share = f' ({100 * event["completed"] / event["total"]:.0f}%)' if event['total'] else ''
    metrics = ''.join(f'  {name}={value:.4g}' for name, value in event['metrics'].items())
    return f'{event["stage"]} {event["completed"]} of {event["total"]}{share}{metrics}'


def _run_name(row):
    return row['reference'] + (f' {row["subject"]}' if row['subject'] else '')


def _show_memory(report):
    from tuldok_log.memory import GROUPS

    if report.get('status') == 'invalid':
        print('Tensor storage unavailable. Check the private memory report.')
        return
    print('Observed tensor storage · Shared bytes count once · A dash means unreported')
    rows = [('phase', 'device', *GROUPS, 'total')]
    details = []
    for sample in report['samples']:
        phase = sample['phase']
        if sample['skipped_tensors']:
            details.append(f"{phase} · Partial observation · {_plural(sample['skipped_tensors'], 'tensor')} skipped")
        if not sample['devices']:
            details.append(f'{phase} · No measurable tensor storage')
        for device, record in sample['devices'].items():
            amounts = [record[group + '_bytes'] for group in GROUPS]
            rows.append((phase, device, *('-' if value is None else _size(value) for value in amounts),
                         _size(record['tensor_bytes'])))
            if device.startswith('cuda:'):
                stats = record['allocator']
                message = 'PyTorch allocator unavailable'
                if stats:
                    message = (f"PyTorch allocated {_size(stats['allocated_bytes'])}, reserved {_size(stats['reserved_bytes'])}"
                               f" · Peak allocated {_size(stats['peak_allocated_bytes'])},"
                               f" peak reserved {_size(stats['peak_reserved_bytes'])}")
                details.append(f'{phase} · {device} · {message}')
    _columns(rows)
    for line in details:
        print(line)


def _outside_time(item):
    profile = item.get('overhead')
    if not profile:
        return None
    total = item['outside_ns'] / 1e9 if 'outside_ns' in item else item['outside_seconds']
    details = [f"{name} {ns / 1e9:.5g} s" for name, ns in sorted(profile['sections_ns'].items())]
    details.append(f"unassigned {profile['unassigned_ns'] / 1e9:.5g} s")
    if profile['rounding_ns']:
        details.append(f"rounding −{profile['rounding_ns']} ns")
    return f"{total:.5g} s · " + " · ".join(details)


def _show_run(row, event, folder):
    import shlex
    from . import builds

    code = _run_code(row, detail=True)
    builder = '-' if row['owner_pid'] is None else (
        f'process {row["owner_pid"]}' + (' (running)' if row['builder_alive'] else ''))
    environment = row['environment']
    rows = [('run', row['id']), ('reference', row['reference']), ('subject', row['subject'] or '-'),
            ('state', row['state']), ('plan', row['plan_id']), ('code', code),
            ('environment', f'{environment["reference"]}  {environment["interpreter"]}' if environment else '-'),
            ('command', shlex.join(row['argv']) or '-'), ('directory', row['directory']), ('builder', builder),
            ('queued', _moment(row['queued_at'])), ('started', _moment(row['started_at'])),
            ('finished', _moment(row['finished_at'])),
            ('exit status', '-' if row['exit_status'] is None else row['exit_status']),
            ('seconds', _seconds(row['seconds'])), ('size', '-' if row['bytes'] is None else _size(row['bytes'])),
            ('strays', '-' if row['strays'] is None else row['strays'])]
    if work := row.get('work_report'):
        if work['status'] == 'measured':
            w = work['window']
            rows.extend([('measured work', f"{w['units']} {w['unit']} over {w['steps']} steps ({w['timing']})"),
                         ('throughput', f"{_rate(work['units_per_second'])} {w['unit']}/s"),
                         ('input wait', f"{w['data_wait_ns'] / 1e9:.5g} s"),
                         ('compute', f"{w['compute_ns'] / 1e9:.5g} s"),
                         ('8 h estimate', _capacity(work['overnight_units'], w['unit']))])
            if outside := _outside_time(work):
                rows.append(('outside training', outside))
            for name, p in w.get('phases', {}).items():
                kept = _size(p['retained_bytes']) if p['retained_bytes'] is not None else 'unknown'
                text = (f"{p['count']} observed in {p['elapsed_ns'] / 1e9:.5g} s, retained {kept}"
                        if p['count'] else 'unobserved, extend the pilot')
                policy = f"Every {_plural(p['every'], 'step')}"
                if p.get('offset'):
                    policy += f" · offset {p['offset']}"
                if p.get('skip_last'):
                    policy += ' · skip final step'
                if p.get('keep_last'):
                    policy += f" · keep last {p['keep_last']}"
                rows.append((name, f"{policy} · {text}"))
            if training := w.get('training'):
                rows.extend([('training estimate', f"{training['total_flops']} FLOPs · {training['convention']}"),
                             ('cost per update', f"{training['flops_per_step']} FLOPs · {training['variant']}"),
                             ('warmup included', _plural(training['warmup_steps'], 'update'))])
        else:
            rows.append(('work measurement', work['status']))
    if gpu := row.get('gpu_report'):
        def memory(value):
            return 'unavailable' if value is None else f'{value / 1048576:.2f}'.rstrip('0').rstrip('.') + ' MiB'

        policy = gpu['policy']
        limit = policy['limit_mib']
        utilization = gpu['peak_utilization_pct']
        rows.extend([('desktop reserve', f"{policy['reserve_mib']} MiB"),
                     ('compute limit', f'{limit} MiB' if limit else 'unset'),
                     ('GPU memory', memory(gpu['total_bytes'])),
                     ('initial free', memory(gpu['initial_free_bytes'])),
                     ('minimum free', memory(gpu['min_free_bytes'])),
                     ('GPU samples', gpu['samples']),
                     ('sampled peak compute', memory(gpu['peak_compute_bytes'])),
                     ('sampled peak GPU use', 'unavailable' if utilization is None else f'{utilization}%')])
        if allowance := policy.get('background_mib'):
            rows.extend([('background limit', f'{allowance} MiB'),
                         ('sampled peak background', memory(gpu.get('peak_background_bytes')))])
        if gpu['stop']:
            rows.append(('GPU stop', gpu['stop']))
        if refused := gpu.get('refused_compute'):
            cause = {
                'disabled': 'background sharing disabled',
                'new': 'client appeared after admission',
                'owner': 'different user',
                'replaced': 'client start time changed',
                'unavailable': 'process details unavailable',
                'exited': 'process had exited at inspection',
                'unattributed': 'live process outside the run or missing its identity',
            }[refused['reason']]
            size = refused['bytes']
            amount = memory(size) if size >= 1048576 else f'{size:,} bytes'
            rows.append(('refused GPU allocation', f'{amount} · {cause}'))
    inspect_parent = False
    if selected := row.get('continuation'):
        rows.append(('selected checkpoint', f"{selected['run']} step {selected['step']}  {selected['identity']}"))
        if 'parent_commit' in selected:
            rows.append(('original trainer commit', selected['parent_commit']))
        if report := row.get('restoration'):
            rows.append(('restoration', report['status']))
            if report['last_logged_step'] is not None:
                rows.append(('parent last logged step', report['last_logged_step']))
            gap = report['logged_step_gap']
            rows.append(('logged step gap', 'unknown' if gap is None else gap))
            if (interval := report.get('logged_interval_seconds')) is not None:
                rows.append(('parent logged interval', f'{interval:.4g} s'))
            for field, label in [('staging_seconds', 'staging'),
                                 ('construction_seconds', 'trainer-reported construction'),
                                 ('restore_seconds', 'trainer-reported restore'),
                                 ('verification_seconds', 'post-run verification')]:
                if field not in report:
                    continue
                duration = report[field]
                rows.append((label, 'unknown' if duration is None else f'{duration:.4g} s'))
            for field, label in [('first_after_checkpoint', 'checkpoint'), ('first_after_parent', 'parent')]:
                logged = f'first_logged_after_{label}'
                if logged in report:
                    point = report[logged]
                    value = (f"step {point['step']} at {point['log_seconds']:.4g} s on trainer log clock"
                             if point else 'unknown')
                    rows.append((f'first metric past {label}', value))
                if field in report:
                    point = report[field]
                    value = (f"step {point['step']} at {point['seconds']:.4g} s from staging (launcher sample)"
                             if point else 'unknown')
                    rows.append((f'first log seen past {label}', value))
            if report['status'] != 'confirmed':
                inspect_parent = True
                rows.append(('recovery', 'Use an earlier verified attempt.'))
        else:
            rows.append(('restoration', 'No verification result recorded.'))
    for name, used in sorted((row['inputs'] or {}).items()):
        label = 'subject recipe' if name == '{recipe}' else f'input {name}'
        output = f' ({used["output"]})' if used.get('output') else ''
        rows.append((label, f'{used["reference"]}{output}, run {used["run_id"]}'))
    for task, read in sorted((row.get('annotations') or {}).items()):
        rows.append((f'task {task}', f'{read["file"]}, sha256 {(read["sha256"] or "none (no file)")[:16]}'))
    product = row['product']
    if product is not None:
        inactive = 'in run history' if selected and selected.get('parent_commit') else 'no longer current'
        rows.append(('product', product['directory'] + ('  (adopted)' if product['adopted'] else '')
                     + ('' if product['current'] else f'  ({inactive})')))
        for name, output in sorted(product['outputs'].items()):
            rows.append((f'output {name}', f'{output["path"]}  {output["role"]}  {_size(output["bytes"])}'))
    rows.append(('progress', 'Waiting for the GPU' if row.get('waiting_for_gpu') else _event_words(event)))
    recovery = row.get('recovery')
    preview = None
    check = row.get('checkpoint_check')
    if check:
        rows.append(('checkpoint check', f"{check['status']}, {check['count']} published, {check['omitted']} omitted"))
        if pending := check.get('unpublished_writes'):
            noun = 'entry' if pending == 1 else 'entries'
            rows.append(('ignored', f'{pending} unpublished write {noun}. Cannot resume from these files.'))
        if 'last_logged_step' in check:
            rows.append(('last logged step', check['last_logged_step']))
        for item in check['checkpoints']:
            message = item['status']
            if message == 'verified':
                gap = item.get('logged_step_gap')
                message += f"  logged gap {gap if gap is not None else 'unknown'}"
                if (interval := item.get('logged_interval_seconds')) is not None:
                    message += f"  logged interval {interval:.4g} s"
                message += f"  {_size(item['bytes'])}  {item['identity']}"
                if not preview and not inspect_parent and (not selected or item['step'] > selected['step']):
                    preview = ['tu', 'plan', _positional_path(folder), row['reference'], '--continue-from',
                               row['id'], str(item['step']), item['identity']]
            rows.append((f"step {item['step']}", message))
        if selected and not preview:
            inspect_parent = True
    elif recovery and recovery['status'] == 'listed':
        latest = recovery['checkpoints'][-1]
        rows.append(('checkpoints', f'{recovery["count"]} listed, contents unchecked'))
        rows.append(('latest step', latest['step']))
        rows.append(('checkpoint id', latest['identity']))
        if (not inspect_parent and row['commit'] and not row['scratch']
                and row['state'] in (*builds.ENDED_BADLY, 'cancelled')):
            if 'last_logged_step' in recovery:
                rows.append(('last logged step', recovery['last_logged_step']))
            gap = latest.get('logged_step_gap')
            rows.append(('latest logged gap', gap if gap is not None else 'unknown'))
            if (interval := latest.get('logged_interval_seconds')) is not None:
                rows.append(('latest logged interval', f'{interval:.4g} s'))
            choices = [item for item in recovery['checkpoints'] if not selected or item['step'] > selected['step']]
            if choices:
                rows.append(('recent steps', ', '.join(str(item['step']) for item in choices[-8:])))
                preview = ['tu', 'plan', _positional_path(folder), '--continue-at', row['id'], str(choices[-1]['step'])]
            else:
                rows.append(('recovery', 'No listed checkpoint is later than the restored step.'))
                inspect_parent = True
    elif recovery and recovery['status'] != 'none':
        rows.append(('checkpoints', f'{recovery["status"]}. Check the run output before continuing.'))
    _columns(rows)
    if inspect_parent:
        print('Inspect the earlier attempt before choosing a checkpoint.')
        print(shlex.join(['tu', 'run', _positional_path(folder), selected['run']]))
    elif preview:
        if check:
            print('Only bytes and run identity were checked. To review the newest verified option:')
        else:
            print('Preview continuation from the latest listed step, or replace the step number.')
        print(shlex.join(preview))
    if not check and not inspect_parent and recovery and recovery['status'] != 'none' and (
            row['commit'] and not row['scratch'] and row['state'] in (*builds.ENDED_BADLY, 'cancelled')):
        print('Check recent state files first (up to 8 GiB) with')
        print(shlex.join(['tu', 'run', _positional_path(folder), row['id'], '--verify-checkpoints']))
    if row.get('memory_report'):
        _show_memory(row['memory_report'])
    if row['problem']:
        print()
        for line in _wrapped(row['problem'], ''):
            print(line)


def _log_section(name, text, size):
    if size is None:
        print(f'{name}.log: not written')
        return
    if not size:
        print(f'{name}.log: empty')
        return
    shown = len(text.encode('utf-8'))
    print(f'{name}.log: {_size(size)}' + (', the last part:' if size > shown else ':'))
    for line in text.rstrip('\n').split('\n'):
        print('  ' + line)


def _show_progress(found):
    _columns([('run', found['id']), ('reference', _run_name(found)), ('state', found['state']),
              ('progress', 'Waiting for the GPU' if found.get('waiting_for_gpu') else _event_words(found['event']))])
    _show_log_tails(found)


def _show_log_tails(found):
    for name in ('stdout', 'stderr'):
        _log_section(name, found[name], found[f'{name}_bytes'])


def _follow_pass(item, first):
    run = item['run']
    if first:
        print(f'run {run["id"]}  {_run_name(run)}  {run["state"]}', flush=True)
    for name, mark in (('stdout', 'out'), ('stderr', 'err')):
        if item[f'skipped_{name}'] and not first:
            print(f'{mark}  ... {_size(item[f"skipped_{name}"])} not shown')
        for line in item[name].rstrip('\n').split('\n') if item[name] else ():
            print(f'{mark}  {line}')
    if item['new_event'] and item['event'] is not None:
        print(f'progress  {_event_words(item["event"])}')
    if item['ended']:
        print(f'Run {run["id"]} ended {run["state"]}' + (f' after {_seconds(run["seconds"])}.'
                                                         if run['seconds'] is not None else '.'))
        if run['problem']:
            for line in _wrapped(run['problem'], ''):
                print(line)
    sys.stdout.flush()


def _check_restart_trace(arguments, dsn, options):
    from . import v1

    if (not arguments.check_trace or len(arguments.check_trace) != 1 or arguments.logs
            or arguments.lineage or arguments.verify_checkpoints or getattr(arguments, 'verify_restores', False)):
        raise UsageError('Use --check-trace CONTROL THROUGH once, separately from logs, lineage and checkpoint verification.')
    control, through = arguments.check_trace[0]
    if not through.isascii() or not through.isdecimal() or len(through) > 19 or not 1 <= int(through) < 2**63:
        raise UsageError('Supply a positive final training step below 2**63.')
    limits = {}
    for field, absolute, relative in arguments.trace_tolerance or ():
        if field in limits:
            raise UsageError('Give each --trace-tolerance field once.')
        try:
            limits[field] = [float(absolute), float(relative)]
        except ValueError:
            raise UsageError('Supply absolute and relative tolerances as numbers.') from None
    report = v1.check_restart_trace(arguments.folder, arguments.run, control, through=int(through),
                                    tolerances=limits, dsn=dsn, **options)
    if arguments.json:
        _json(report)
    else:
        if score := report.get('score'):
            print(f"Score {score['run']} · {score['reference']} · {score['subject']} · "
                  f"recorded fit {score['fit']} · {report['reference']}")
        print(f"Training trace · {report['status']} through step {report['through']} · "
              f"{report['repeated']} repeated updates")
        for row in report['attempts']:
            print(f"{row['run']} · kept steps {row['first_step']}–{row['retained_through']} · "
                  f"{row['mismatched_rows']} rows outside tolerance")
        if mismatch := report['first_mismatch']:
            kind = 'retained' if mismatch['retained'] else 'superseded'
            print(f"First mismatch at step {mismatch['step']} · {kind} · {mismatch['run']} · "
                  + ', '.join(mismatch['fields']))
            if not mismatch['retained']:
                if kept := report['first_retained_mismatch']:
                    print(f"First retained mismatch at step {kept['step']} · {kept['run']} · "
                          + ', '.join(kept['fields']))
                else:
                    print('Retained steps agree within the specified tolerances.')
        print(report['scope'])
    return 3 if report['first_mismatch'] else 0


def _single_run(arguments, dsn):
    """run, progress and cancel: open the project for a moment, close it, then read the run's files."""
    from . import builds, launcher

    options = {'rebind': arguments.rebind, 'on_conflict': arguments.on_conflict}
    if arguments.command == 'run' and (arguments.check_trace or arguments.trace_tolerance):
        return _check_restart_trace(arguments, dsn, options)
    if arguments.command == 'progress' and arguments.follow:
        first = True
        waiting = False
        for item in builds.follow(arguments.folder, arguments.run, dsn=dsn, **options):
            if arguments.json:
                print(json.dumps(item, ensure_ascii=False, default=str), flush=True)
            else:
                _follow_pass(item, first)
                if item['run'].get('waiting_for_gpu') and not waiting:
                    print('Waiting for the GPU', flush=True)
                    waiting = True
                elif waiting and not item['run'].get('waiting_for_gpu') and not item['ended']:
                    print('GPU wait ended', flush=True)
                    waiting = False
            first = False
        return 0
    with builds.opened(arguments.folder, dsn, **options) as project:
        if arguments.command == 'cancel':
            done = builds.cancel(project, arguments.run, checkpoint=arguments.checkpoint)
        else:
            row = builds.run_details(project, arguments.run)
            if arguments.command == 'run' and (arguments.lineage or arguments.verify_restores):
                from .run_lineage import recorded_lineage
                row['lineage'] = recorded_lineage(project, row, checkpoints=True)
                if arguments.verify_restores:
                    from . import continuation
                    sources = continuation.restore_sources(project, row['lineage'])
    if arguments.command == 'cancel':
        if arguments.json:
            _json(done)
        elif arguments.checkpoint:
            print(f'Checkpoint stop requested for {done["id"]}. The trainer may finish first. '
                  f'Check the run and verify the saved step before continuing.')
        elif done['already_asked']:
            print(f'Run {done["id"]} ({_run_name(done)}) was already asked to stop; its cancel file is there.')
        else:
            print(f'Asked run {done["id"]} ({_run_name(done)}) to stop: its build stops it within a second or so '
                  'and records it as cancelled.')
        return 0
    found = launcher.progress(row['directory'])
    if arguments.command == 'run':
        if builds.waiting_for_gpu(row):
            row['waiting_for_gpu'] = True
        if arguments.verify_restores:
            row['restore_check'] = continuation.verify_restores(row['id'], row['lineage'], sources)
        elif arguments.verify_checkpoints:
            from . import continuation
            row['checkpoint_check'] = continuation.verify_checkpoints(row)
        elif row['reference'].startswith('recipes/'):
            from . import training
            output = os.path.join(row['directory'], builds.OUTPUT) if row['directory'] else None
            row['recovery'] = training.recovery(training.Run(row['id'], row['state'], output))
        if arguments.json:
            if arguments.logs:
                row['logs'] = {key: found[key] for key in ('stdout', 'stderr', 'stdout_bytes', 'stderr_bytes')}
            _json({**row, 'event': found['event']})
        else:
            _show_run(row, found['event'], arguments.folder)
            if arguments.lineage or arguments.verify_restores:
                lineage = row['lineage']
                if lineage['state'] != 'complete':
                    print(lineage['description'])
                else:
                    print('Recorded Git producers')
                    table = [('run', 'reference', 'commit', 'input name → producer / output')]
                    for run in lineage['runs']:
                        uses = ', '.join(f'{name} → {edge["run_id"]} / {edge["output"] or "-"}'
                                         for name, edge in sorted(run['inputs'].items()))
                        table.append((run['run'], run['reference'], run['commit'], uses or '-'))
                    _columns(table)
                    _checkpoint_sources(lineage['runs'])
            if arguments.verify_restores:
                check = row['restore_check']
                print('Selected checkpoint files and restoration records · ' + check['status'])
                if check['status'] == 'empty':
                    print('No recorded restores in this lineage.')
                for issue in check['issues']:
                    print(f"Fit {issue['fit']} has {issue['state']} history. No files checked.")
                for item in check['checks']:
                    print(f"{item['run']} step {item['step']} for {item['child']} · "
                          f"file {item['status']} · restoration {item['restoration']} · "
                          f"confirmation {item['confirmation']}")
            if arguments.logs:
                _show_log_tails(found)
        if arguments.verify_restores and row['restore_check']['status'] != 'verified':
            return 1
        if arguments.verify_checkpoints and row['checkpoint_check']['status'] != 'verified':
            return 1
        return 0
    shown = {**builds.run_summary(row), **found}
    if arguments.json:
        _json(shown)
    else:
        _show_progress(shown)
    return 0


def _stop(arguments, dsn):
    from . import builds

    done = builds.stop(arguments.folder, arguments.run, dsn=dsn, rebind=arguments.rebind,
                       on_conflict=arguments.on_conflict)
    if arguments.json:
        _json(done)
        return 1 if done['remaining'] else 0
    def processes(count):
        return f'{count} process' + ('' if count == 1 else 'es')

    killed = ('No process of the run was left running' if not done['killed'] else
              f'Killed {processes(done["killed"])} of the run')
    print(f'{killed}: run {done["id"]} ({_run_name(done)}).')
    if done['remaining']:
        print(f'{processes(len(done["remaining"]))} could not be stopped: '
              + ', '.join(map(str, done['remaining'])) + '.')
    if done['marked_unknown']:
        print(f'It was {done["was"]}; it is now unknown, and is never restarted.')
    else:
        print(f'Its state, {done["state"]}, is unchanged.')
    return 1 if done['remaining'] else 0


def _rate(value):
    if value < 0.01:
        return f'{value:.4g}'
    return f'{value:,.2f}'.rstrip('0').rstrip('.')


def _capacity(units, unit):
    return 'unavailable' if units is None else f'{units} {unit}'


def _show_pilot_limits(item, hours, unit):
    limits = item['pilot_limits']
    wall = limits['wall_seconds']
    capacity = _capacity(limits['wall_units'], unit)
    prefix = item['run'][:12]
    print(prefix, f"Pilot wall limit {wall:g} s · estimated work at cutoff: {capacity}")
    if stop := limits.get('checkpoint_stop'):
        print(prefix, f"Checkpoint stop requested at {stop['seconds']:g} s · estimated work {_capacity(stop['units'], unit)}")
        if stop['target_fits'] is False:
            print(prefix, 'Target exceeds the work expected before the checkpoint request.')
    if limits['target_fits_wall'] is False:
        print(prefix, 'Target exceeds the pilot wall limit. Reduce the target or review wall_hours before launching.')
    elif hours * 3600 > wall:
        print(prefix, 'Requested time exceeds the pilot wall limit. Review wall_hours before launching.')
    if limits['scheduled_output_exceeds_disk']:
        print(prefix, f"Scheduled output alone exceeds the pilot disk limit of {limits['disk_bytes']:,} bytes."
              ' Review disk_gb and checkpoint retention.')
    elif limits.get('rotation_exceeds_disk'):
        print(prefix, f"Rotation may exceed the pilot disk limit of {limits['disk_bytes']:,} bytes."
              ' Review disk_gb before replacing a retained file.')


_BUDGET_LIMITS = {'hours': 'requested time', 'wall': 'pilot wall limit', 'disk': 'pilot disk limit',
                  'checkpoint': 'checkpoint request'}


def _show_schedule(item, unit, target):
    schedule = item['schedule']
    key = 'target' if target else 'budget'
    steps = schedule[key + '_steps']
    size = schedule[key + '_output_bytes']
    print(f"{item['run'][:12]} · Scheduled work")
    if steps is not None:
        print(f"{_plural(steps, 'whole step')} · {steps * schedule['units_per_step']} {unit} · Scheduled output",
              _size(size) if size is not None else 'unavailable')
    window = item['window']
    if 'step_output_bytes' in window:
        print(f"Growing output · {_size(window['step_output_bytes'])} across {_plural(window['steps'], 'measured step')}")
    if key + '_rotation' in schedule:
        reserve = schedule[key + '_rotation']
        if reserve is None or reserve['output_bytes'] is None:
            print('Rotation reserve unavailable. Check temporary space before launching.')
        elif reserve['phase']:
            print(f"Rotation reserve for {reserve['phase']} · {_size(reserve['extra_bytes'])} extra"
                  f" · {_size(reserve['output_bytes'])} including scheduled output")
    capacity = schedule['capacity']
    if capacity is None:
        print('Capacity under pilot limits unavailable. Check phase measurements and count range.')
    else:
        limit = _BUDGET_LIMITS[capacity['limit']]
        print(f"Estimated capacity under pilot limits · {_plural(capacity['steps'], 'timed step')}"
              f" · {capacity['units']} {unit} · limited by {limit}")
        print('Check free space and allow for temporary files before launching.')
    if not window['phases']:
        return
    rows = [('phase', 'every (steps)', 'observed', 'total (s)', 'retained', 'projected count')]
    for name, phase in item['window']['phases'].items():
        kept = phase['retained_bytes']
        counts = schedule['counts'][name]
        count = counts[key]
        if counts.get(key + '_kept') is not None:
            count = f"{count} ({counts[key + '_kept']} kept)"
        rows.append((name, phase['every'], phase['count'], f"{phase['elapsed_ns'] / 1e9:.5g}",
                     _size(kept) if kept is not None else 'unknown', count if count is not None else '-'))
    _columns(rows)
    if schedule['unobserved']:
        print('Extend the pilot to measure ' + ', '.join(schedule['unobserved']) + ' before estimating time.')


def _show_window_breakdown(actual):
    names = {'data_wait': 'Data wait', 'compute': 'Compute', 'other': 'Other inside window'}
    rows = [('measured window', 'estimate (s)', 'observed (s)', 'error (s)')]
    for part in actual['window_breakdown']:
        label = 'Phase ' + part['phase'] if part['component'] == 'phase' else names[part['component']]
        rows.append((label, f"{part['estimated_seconds']:.5g}", f"{part['observed_seconds']:.5g}",
                     f"{part['error_seconds']:+.5g}"))
    _columns(rows)


def _show_compute_budget(result):
    print(f"Training estimate · {result['convention']} · {result['target_flops']} FLOPs per run including warmup")
    print(f"Ceiling {result['ceiling_flops']} · Unused {result['unused_flops']} FLOPs per run")
    rows = [('pilot', 'variant', 'pilot FLOPs', 'FLOPs/update', 'warmup', 'timed steps', 'total steps',
             'timed ' + result['unit'])]
    for item in result['runs']:
        cost = item['window']['training']
        rows.append((item['run'][:12], cost['variant'], cost['total_flops'], cost['flops_per_step'],
                     cost['warmup_steps'], item['planned_steps'], item['total_steps'], item['planned_units']))
    _columns(rows)
    match = result['matched_capacity']
    if match['status'] == 'insufficient':
        print(f"No equal total fits the estimated limits. At least {match['minimum_flops']} FLOPs per run are needed.")
    elif match['status'] == 'unknown':
        print('Matched capacity unknown. Measure each scheduled phase and its retained output.')
    else:
        print(f"Estimated matched capacity · {match['flops']} FLOPs per run including warmup")
        if match['flops'] != result['target_flops']:
            print(f"To review this smaller plan, rerun with --flops {match['flops']} before training.")
    for pilot in match['runs']:
        line = f"{pilot['run'][:12]} · {pilot['limit']}"
        if pilot['max_steps'] is not None:
            line += f" · up to {pilot['max_steps']} timed steps"
        if 'planned_steps' in pilot:
            line += f" · matched {pilot['planned_steps']} timed steps · {pilot['planned_units']} {result['unit']}"
        if 'minimum_steps' in pilot:
            line += f" · smallest equal run {pilot['minimum_steps']} timed steps"
            if pilot['minimum_seconds'] is not None:
                line += f" · {pilot['minimum_seconds']:.6g} s"
            if pilot['minimum_output_bytes'] is not None:
                line += f" · {_size(pilot['minimum_output_bytes'])} including rotation"
        if pilot['run'] in match['unchecked_disk']:
            line += ' · disk use unmodeled'
        print(line)
    print('Hours apply to each launch separately. Check free space and temporary files.')
    if result['verified']:
        print('Verified declared training totals against these pilots')
        _columns([('pilot', 'observed', 'estimated FLOPs', 'elapsed (s)', 'forecast error (s)'),
                  *((r['pilot'][:12], r['run'][:12], r['window']['training']['total_flops'],
                     f"{r['seconds']:.5g}", f"{r['time_error_seconds']:+.5g}") for r in result['verified'])])
        for actual in result['verified']:
            print(f"Observed {actual['run'][:12]} · Estimate minus observed · Outside window "
                  f"{actual['outside_error_seconds']:+.5g} s · Measured window {actual['window_error_seconds']:+.5g} s")
            _show_window_breakdown(actual)
    print('These are trainer estimates. Check data, seeds, code and hardware before interpreting quality.')


def _session_bound(arguments):
    extra = {}
    if arguments.thread_time:
        if len(arguments.thread_time) != 1 or not arguments.cost_ceiling:
            raise UsageError('Use --thread-time once with --cost-ceiling.')
        metric, repeats = arguments.thread_time[0]
        try:
            extra['thread_time'] = (metric, int(repeats))
        except ValueError:
            raise UsageError('Give a metric and repeat count, for example --thread-time cpu_ms 6.') from None
    if not (arguments.rate_floor or arguments.cost_ceiling):
        return {}
    field = 'rate_floor' if arguments.rate_floor else 'cost_ceiling'
    option = '--' + field.replace('_', '-')
    values = getattr(arguments, field)
    if len(values) != 1 or not arguments.pair:
        raise UsageError(f'Use {option} once with an explicit --pair.')
    ratio, sessions = values[0]
    try:
        return {field: (float(ratio), int(sessions)), **extra}
    except ValueError:
        raise UsageError(f'Give a ratio and a whole number of sessions, for example {option} 0.9 3.') from None


def _show_clocks(report):
    clocks = report['clocks']
    metric = clocks['thread_metric']
    wall, cpu = report['costs'], clocks['thread_costs']
    print(f"Session totals · sum of case medians over {clocks['repeats']} repetitions per case "
          f"· {wall['measured']} of {wall['expected']} expected sessions · ceiling {wall['ceiling']}")
    if wall['complete']:
        rows = [('clock', 'baseline median', 'candidate median', 'ratio', 'ceiling', 'sessions above')]
        for label, check in [('Elapsed', wall), ('Calling thread', cpu)]:
            rows.append((label, f"{check['baseline_median']:.6g}", f"{check['candidate_median']:.6g}",
                         f"{check['median_ratio']:.6g}", 'met' if check['median_met'] else 'missed',
                         str(check['above'])))
        _columns(rows)
    else:
        print('Both median decisions unavailable. Check the expected session count.')
    print(f"Sessions with different ceiling decisions · {clocks['disagreements']}")
    print(f"Largest changes in elapsed minus thread medians ({metric['units']})")
    repeat = report['group_by'][1]
    rows = [('session', 'case', 'baseline gap', 'candidate gap', 'change', 'peak gap repeats (base / candidate)')]
    for row in clocks['examples']:
        a, b = row['baseline'], row['candidate']
        rows.append((row['session'], row['case'], f"{a['gap']:.6g}", f"{b['gap']:.6g}", f"{row['gap_change']:+.6g}",
                     f"{a['largest_gap']['group'][repeat]} / {b['largest_gap']['group'][repeat]}"))
    _columns(rows)
    if clocks['truncated']:
        print('Increase --limit to see more cases.')


def _show_session_ratios(rows):
    costs = 'ceiling' in rows
    metric, bound, missed = ('cost', 'ceiling', 'above') if costs else ('rate', 'floor', 'below')
    print(f"Observed session {metric}s · {rows['measured']} complete of {rows['expected']} expected · "
          f"{rows['partial']} incomplete · {bound} {rows[bound]}")
    if rows['complete']:
        decision = 'met' if rows['median_met'] else 'missed'
        if costs:
            direction = 'lower' if rows['lower_median'] else 'equal or higher'
        else:
            direction = 'higher' if rows['higher_median'] else 'equal or lower'
        print(f"Median {bound} {decision} · candidate / baseline {rows['median_ratio']} · "
              f"candidate median {metric} is {direction}")
    else:
        print(f'Median {bound} unknown. Check the expected count and missing readings.')
    if rows['all_met'] is True:
        print(f'Every observed session met the {bound}.')
    elif rows['all_met'] is False:
        print(f"Sessions {missed} {bound} · {rows[missed]} of {rows['measured']} measured")
    else:
        print('Check the session count before judging consistency.')
    for row in rows['examples']:
        status = 'met' if row['met'] else f'{missed} {bound}'
        print(f"Session {row['session']} · {row['candidate']:.6g} / {row['baseline']:.6g} = "
              f"{row['ratio']} · {status}")
    if rows['truncated']:
        print(f"Showing the {'highest' if costs else 'lowest'} ratios first. Increase --limit for more.")
    print(f'The interval describes the mean difference. {metric.title()} checks describe these observations only.')


def _paired_interval(interval):
    if interval['method'] == 'paired_t':
        print(f"95% paired t interval [{interval['low']:+.6g}, {interval['high']:+.6g}] "
              f"· df {interval['degrees_of_freedom']} · standard error {interval['standard_error']:.6g}")
    else:
        print(f"95% paired bootstrap interval [{interval['low']:+.6g}, {interval['high']:+.6g}]")


def _crossed_units(result):
    axes = result['axes']
    print(f"Paired fits crossed with panel units · {_plural(axes['fits'], 'fit pair')} × "
          f"{_plural(axes['panel_units'], axes['panel_unit'])}. Independence is a study assumption.")


def _sweep(arguments, dsn):
    from . import v1

    if arguments.name is None:
        if arguments.run is not None:
            raise UsageError('Supply a sweep name with --run.')
        result = v1.sweeps(arguments.folder, dsn=dsn)
    else:
        result = v1.sweep(arguments.folder, arguments.name, run=arguments.run, dsn=dsn)
    if arguments.json:
        _json(result)
    else:
        from .sweep_report import lines
        for line in lines(result):
            print(line)
    return 0


def _followup(plan):
    if 'reason' in plan:
        print('Fresh study unavailable.', plan['reason'])
        return
    print(plan['assumptions'])
    print(f"Target half width {plan['target_half_width']:.6g} · pilot SD {plan['pilot_sd']:.6g}")
    for key, label in [('half_width', 'Same spread'), ('cautious_half_width', 'Cautious')]:
        row = plan[key + '_plan']
        if row:
            print(f"{label} · {row['pairs']} fresh pairs · {2 * row['pairs']} fits · "
                  f"{row['training_flops']} estimated training FLOPs · half width {row[key]:.6g}")
        else:
            last = plan['grid'][-1]
            print(f"{label} · above target at the limit of {last['pairs']} pairs · half width {last[key]:.6g}")


def _factorial(arguments, dsn):
    from . import v1

    def level(text):
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            return text

    def setting(item):
        key, a, b = item
        return key, level(a), level(b)

    if len(arguments.block or []) > 1 or len(arguments.group_by or []) > 1:
        raise UsageError('Choose at most one --block and one --group-by field.')
    factors = [setting(item) for item in arguments.factor]
    block = setting(arguments.block[0]) if arguments.block else None
    field = arguments.group_by[0] if arguments.group_by else None
    report = v1.factorial(arguments.folder, arguments.benchmark, arguments.metric, factors,
                          block=block, group_by=field, dsn=dsn, rebind=arguments.rebind,
                          on_conflict=arguments.on_conflict)
    if arguments.json:
        _json(report)
        return 0
    if report['format'] == 'tuldok_factorial_blocks_v1':
        return _factorial_blocks(report)
    print(f"{report['benchmark']['reference']} · {arguments.metric} · {len(report['seeds'])} seeds "
          f"× {len(report['cells'])} fits · {report['cases']} cases")
    columns = [tuple(key for key, _, _ in factors) + ('mean',)]
    for cell, value in enumerate(report['cells']):
        levels = tuple(str(after if cell & (1 << i) else before) for i, (_, before, after) in enumerate(factors))
        columns.append((*levels, f'{value:.6g}'))
    _columns(columns)
    print('Changes from the first level to the second, in metric units')
    (a, _, _), (b, b0, b1) = factors[:2]
    labels = [('first', a), ('second', b)]
    if len(factors) == 2:
        labels.extend([('first_at_before', f'{a} at {b}={b0}'), ('first_at_after', f'{a} at {b}={b1}'),
                       ('interaction', 'Interaction')])
    else:
        c = factors[2][0]
        labels.append(('third', c))
        for key, pair, fixed in [('first_second', (a, b), factors[2]), ('first_third', (a, c), factors[1]),
                                 ('second_third', (b, c), factors[0])]:
            name = ' × '.join(pair)
            labels.extend([(key, name), (key+'_at_before', f'{name} at {fixed[0]}={fixed[1]}'),
                           (key+'_at_after', f'{name} at {fixed[0]}={fixed[2]}')])
        labels.append(('interaction', f'{a} × {b} × {c}'))
    for key, label in labels:
        effect = report['effects'][key]
        print(f"{label} {effect['mean']:+.6g}")
        if effect['interval']:
            _paired_interval(effect['interval'])
        else:
            print('No interval (constant contrast).')
    print(report['assumptions'])
    return 0


def _factorial_blocks(report):
    benchmark = report['benchmark']
    print(f"{benchmark['reference']} · {benchmark['metric']['id']} · {report['cases']} cases")
    print(report['assumptions'])
    factors = report['factors']
    print('Changes in metric units. ' + ', '.join(f'{name} from {a} to {b}' for name, a, b in factors))
    print('Each main effect averages over the other factors. Interaction uses all factors.')
    axes = ['first', 'second', 'third'][:len(factors)]
    grouping = ['seed']
    if report['block']:
        grouping.append(report['block'][0])
    if report['group_by']:
        grouping.append(report['group_by'])
    rows = [[*grouping, *(f[0] for f in factors), 'interaction']]
    for row in report['blocks']:
        for group in row['groups']:
            labels = [value for value in (row['seed'], row['level'], group['label']) if value is not None]
            rows.append([*labels, *(f"{group['effects'][key]:+.6g}" for key in [*axes, 'interaction'])])
    _columns(rows)
    print('Use --json for cells, conditional effects and run evidence.')
    return 0


def _sample_sensitivity(arguments, dsn):
    from . import v1

    result = v1.sample_sensitivity(arguments.folder, arguments.metric, arguments.pair, field=arguments.field,
                                   samples=arguments.samples, dsn=dsn, rebind=arguments.rebind,
                                   on_conflict=arguments.on_conflict)
    comparison = result['comparison']
    interval = comparison['interval']
    if arguments.json:
        _json(result)
    else:
        counts = result['counts']
        print(f"{comparison['benchmark']['reference']} · {arguments.metric} · {comparison['status']}")
        print(f"{counts['pairs']} fit pairs × {counts['samples']} samples × {counts['cases']} cases")
        _columns([(result['field'], 'candidate minus baseline', 'winner'),
                  *((row['label'], f"{row['difference']:+.6g}", row['winner']) for row in result['samples'])])
        if result['ranking_reversal']:
            print('The model ranking reverses across samples.')
        print(f"Mean difference {comparison['estimate']['difference']:+.6g}")
        if interval:
            _paired_interval(interval)
        else:
            print('Fit interval unavailable.')
        print('Root mean square effects, in metric units')
        _columns([(key.replace('_', ' × '), f'{value:.6g}') for key, value in result['rms'].items()])
        for message in result['warnings'] + comparison['issues'] + comparison['warnings']:
            print(message)
    return 3 if arguments.require_interval and interval is None else 0


def _matrix(arguments, dsn):
    from . import builds, matrix

    if arguments.save_review is not None and not arguments.plan:
        raise UsageError('Use --save-review with --plan to keep a build review.')
    design = _read_object(arguments.design, 'matrix design', regular=True, preserve_numbers=True)
    with builds.opened(arguments.folder, dsn, rebind=arguments.rebind, on_conflict=arguments.on_conflict) as project:
        result = matrix.run(project, design, save=arguments.save, report=arguments.report, finalist=arguments.finalist,
                            target_half_width=arguments.target_half_width, plan_only=arguments.plan)
        if arguments.plan:
            return _show_plan(project, arguments, result)
    if arguments.json:
        _json(result)
    else:
        print(f"{result['target']} · {result['action']} · {len(result['seeds'])} seeds · "
              f"{result['per_fit_flops']} estimated training FLOPs per fit")
        print(f"Total planned training FLOPs {result['training_flops']}. Final evaluation reuses fits.")
        if 'uncertainty' in result:
            analysis = result['uncertainty']
            labels = [analysis['unit'], *analysis.get('group_by', [])]
            if 'interval_method' in analysis:
                labels.append(analysis['interval_method'])
            print('Uncertainty', ' · '.join(labels))
        _columns([('arm', 'warmup', 'timed steps', 'FLOPs/update'),
                  *((name, p['training']['warmup_steps'], p['steps'], p['training']['flops_per_step'])
                    for name, p in result['plans'].items())])
        if 'review' in result:
            print('Definitions', ', '.join(result['definitions']))
            if result['action'] == 'preview':
                print('To save these definitions repeat with --save', result['review'])
            else:
                print('Review and commit the definitions, then plan and build', result['target'])
        for name, item in result.get('comparisons', {}).items():
            print(f"{name} minus {result['control']} · {result['metric']} · {item['status']}")
            if 'axes' in item:
                _crossed_units(item)
            if item['estimate']:
                estimate = item['estimate']
                print(f"Difference {estimate['difference']:+.6g} "
                      f"({estimate['candidate']:.6g} minus {estimate['baseline']:.6g})")
            if item['interval']:
                _paired_interval(item['interval'])
            if sensitivity := item.get('seed_sensitivity'):
                print(f"Candidate scores by seed · {sensitivity['lower']} lower · {sensitivity['tied']} tied · "
                      f"{sensitivity['higher']} higher")
                print('Omitting one seed pair at a time · descriptive only')
                labels = {'unchanged': '', 'reversal': ' · sign reverses',
                          'tie': ' · becomes a tie', 'break_tie': ' · breaks the tie'}
                for omission in sensitivity['omissions']:
                    print(f"  Seed {omission['seed']} · difference {omission['difference']:+.6g} · "
                          f"without this pair {omission['remaining_mean']:+.6g}{labels[omission['effect']]}")
            if arguments.target_half_width is not None:
                _followup(result['followup'][name])
            changes = result['regressions'][name]
            if changes and (losses := changes.get('group_losses')):
                print(f"Groups moved in opposite directions in {losses['mixed']} of {losses['repeated']} "
                      f"case and seed pairs with multiple readings. Tied or better mean in {losses['hidden']}.")
                for row in losses['examples']:
                    group = repr(row['group']) if row['group'] is not None else '(group key too long)'
                    print(f"  {row['case']!r}  seed {row['seed']}  {group}  {row['difference']:+.6g}  "
                          f"mean over {row['readings']} readings {row['mean']:+.6g}")
            if changes:
                print(f"Mean score worsened on {changes['worse']} of {changes['cases']} cases.")
                for example in changes['examples']:
                    print(f"  {example['case']!r}  {example['difference']:+.6g}")
                if agreement := changes.get('seed_agreement'):
                    print(f"Cases worse on every seed · {agreement['worse_every_seed']} · "
                          f"better on some and worse on others · {agreement['mixed']}")
                    if agreement['hidden']:
                        print(f"Regressions despite a tied or better mean · {agreement['hidden']} · worst seed first")
                        for example in agreement['examples']:
                            index = example['worst_index']
                            print(f"  {example['case']!r}  mean {example['difference']:+.6g} · "
                                  f"seed {result['seeds'][index]} {example['paired_differences'][index]:+.6g}")
            for note in item['issues'] + item['warnings']:
                print(note)
        for note in result['warnings']:
            print(note)
    return 0 if result.get('complete', True) else 3


def _tradeoff(primary, report):
    other = report['metric']['id']
    estimate = report['estimate']
    print(f"{other} · candidate minus baseline {estimate['difference']:+.6g} "
          f"({estimate['candidate']:.6g} minus {estimate['baseline']:.6g})")
    if report['interval']:
        _paired_interval(report['interval'])
    else:
        print('Interval unavailable.')
    for issue in report['issues']:
        print(issue)
    print('Paired changes by training seed')
    _columns([('seed', primary, other, 'outcomes in column order'),
              *((str(row['seed']), f"{row['primary']:+.6g}", f"{row['other']:+.6g}", row['outcome'].replace('_', ' / '))
                for row in report['rows'])])
    print('All seeds · ' + ' · '.join(f"{key.replace('_', ' / ')} {count}"
                                    for key, count in sorted(report['counts'].items())))


def _contributions(result):
    parts = result['components']
    for part in parts:
        values = part['estimate']
        print(f"Component {part['metric']['id']} · {values['difference']:+.6g} "
              f"({values['candidate']:.6g} minus {values['baseline']:.6g})")
        if part['interval']:
            _paired_interval(part['interval'])
        else:
            print('Interval unavailable.')
        for issue in part['issues']:
            print(issue)
    if result['unit'] in ('fit', 'within-fit', 'fit-case', 'fit-source'):
        print('Paired changes by training seed')
        columns = [('seed', result['benchmark']['metric']['id'], *(p['metric']['id'] for p in parts))]
        for total, *values in zip(result['examples'], *(p['examples'] for p in parts), strict=True):
            columns.append((str(total['baseline_seed']), f"{total['difference']:+.6g}",
                            *(f"{p['difference']:+.6g}" for p in values)))
        _columns(columns)
        if result['truncated']:
            print('More seeds available with --limit. Estimates use all pairs.')


def _comparison_set(arguments, result):
    reports = result['reports']
    if arguments.json:
        _compact_json(result, allow_nan=False)
    else:
        print(result['warning'])
        print(f"{arguments.unit} · candidate minus baseline · {len(result['evidence'])} distinct evaluations")
        print('Intervals show 95% bounds. Use --json for the matched seeds, evaluation IDs and fit history.')
        selection = result['selection']
        warnings = {}
        for i, report in enumerate(reports):
            left, right = selection['contrasts'][i // len(selection['outcomes'])]
            print(f"{left} → {right} · {report['units']} units · {report['status']}")
            for item in (report, report.get('tradeoff')):
                if not item:
                    continue
                metric = item.get('metric', report['benchmark']['metric'])
                estimate, interval = item['estimate'], item['interval']
                delta = f"{estimate['difference']:+.6g}" if estimate else 'unavailable'
                bounds = f"[{interval['low']:+.6g}, {interval['high']:+.6g}]" if interval else 'interval unavailable'
                direction = metric.get('better')
                label = f"{direction} is better" if direction in ('higher', 'lower') else 'direction unspecified'
                print(f"  {metric['id']} · {label} · {delta} · {bounds}")
                for issue in item['issues']:
                    print(' ', issue)
                if margins := item.get('margins'):
                    _show_margins(report['benchmark']['metric']['id'], metric['id'], margins)
            warnings.update(dict.fromkeys(report['warnings']))
        for message in warnings:
            print(message)
    return max(_interval_status(arguments, report) for report in reports)


def _uncertainty(arguments, dsn):
    from . import v1

    if arguments.pair_seeds:
        if len(arguments.pair_seeds) != 1:
            raise UsageError('Use --pair-seeds once to select two groups in one benchmark.')
        arguments.pair = v1.pair_seeds(*arguments.pair_seeds[0])
    design = None
    if arguments.matrix is not None:
        design = _read_object(arguments.matrix, 'matrix design', regular=True, preserve_numbers=True)
    comparisons = None
    if arguments.comparisons:
        if len(arguments.comparisons) != 1:
            raise UsageError('Use --comparisons once with all contrasts and outcomes.')
        comparisons = _read_object(arguments.comparisons[0], 'comparison selection', regular=True)
    result = v1.uncertainty(arguments.folder, arguments.metric, arguments.pair, unit=arguments.unit,
                            change=arguments.change, margins=arguments.require_margins, comparisons=comparisons,
                            group_by=arguments.group_by, limit=arguments.limit, interval_method=arguments.interval_method,
                            matrix_design=design, arm=arguments.arm, final=arguments.final, dsn=dsn,
                            secondary_metric=arguments.secondary_metric, tradeoff=arguments.tradeoff,
                            components=arguments.component, omit_one_fit=arguments.omit_one_fit, **_session_bound(arguments),
                            rebind=arguments.rebind, on_conflict=arguments.on_conflict)
    if comparisons is not None:
        return _comparison_set(arguments, result)
    interval = result['interval']
    if arguments.json:
        _json(result)
    else:
        label = arguments.metric
        if arguments.secondary_metric is not None:
            primary = result['matrix']
            print(f"Primary {arguments.metric} · candidate minus baseline "
                  f"{primary['primary_estimate']['difference']:+.6g}")
            _paired_interval(primary['primary_interval'])
            label = f'Secondary {arguments.secondary_metric}'
        print(f"{result['benchmark']['reference']} · {label} · {result['status']}")
        if arguments.pair_seeds:
            _columns([('seed', 'baseline subject', 'candidate subject'),
                      *((str(p['baseline']['fit']['seed']), p['baseline']['subject'], p['candidate']['subject'])
                        for p in result['pairs'])])
        if 'axes' in result:
            _crossed_units(result)
        else:
            print(f"Paired {arguments.unit} units: {result['units']}. Independence is a study assumption.")
        if 'condition_change' in result:
            order = result['condition_change']
            print(f"Change in each model for {order['field']} = {order['after']} minus {order['before']}")
            if levels := result['condition_estimates']:
                _columns([('condition', 'baseline', 'candidate', 'candidate minus baseline'),
                          *((order[key], f"{row['baseline']:.6g}", f"{row['candidate']:.6g}",
                             f"{row['difference']:+.6g}") for key, row in levels.items())])
        _columns([('baseline', 'candidate', 'paired changes' if arguments.change else 'paired rows', 'missing'),
                  *((pair['baseline']['run'][:12], pair['candidate']['run'][:12], pair['paired'], pair['missing'])
                    for pair in result['pairs'])])
        estimate = result['estimate']
        if estimate:
            contrast = 'Candidate change minus baseline change' if arguments.change else 'Candidate minus baseline'
            print(f"{contrast}: {estimate['difference']:+.6g} "
                  f"({estimate['candidate']:.6g} minus {estimate['baseline']:.6g})")
        if interval:
            _paired_interval(interval)
        else:
            print('Interval unavailable.')
        if checks := result.get('fit_sensitivity'):
            print('Omit one fit pair at a time on this fixed panel. These are descriptive means.')
            labels = result.get('condition_change', {})
            _columns([('Contrast', 'Omitted seed', 'Remaining mean', 'Sign effect'),
                      *((labels.get(key, key), str(row['seed']), f"{row['remaining_mean']:+.6g}", row['effect'])
                        for key, check in checks.items() for row in check['omissions'])])
        if 'clocks' in result:
            _show_clocks(result)
        elif 'rates' in result or 'costs' in result:
            _show_session_ratios(result.get('rates') or result['costs'])
        if 'components' in result:
            _contributions(result)
        if 'tradeoff' in result:
            other = result['tradeoff']
            _tradeoff(arguments.metric, other)
            if margins := other.get('margins'):
                _show_margins(arguments.metric, arguments.tradeoff, margins)
        for message in result['issues'] + result['warnings']:
            print(message)
    return _interval_status(arguments, result)


def _show_margins(primary, other, margins):
    print(f"Margins · {margins['status'].replace('_', ' ')}")
    for label, bound, sign, target in [
            (primary+' gain lower bound', margins['gain_lower'], '>', margins['min_gain']),
            (other+' loss upper bound', margins['loss_upper'], '<', margins['max_loss'])]:
        if bound is None:
            print(f'{label} unavailable · requires {sign} {target}')
        else:
            passed = bound > target if sign == '>' else bound < target
            print(f"{label} {bound} · requires {sign} {target} · {'met' if passed else 'not met'}")


def _interval_status(arguments, result):
    interval = result['interval']
    if arguments.require_margins and result['tradeoff']['margins']['status'] != 'met':
        return 3
    missing = interval is None or ('tradeoff' in result and result['tradeoff']['interval'] is None)
    missing = missing or any(p['interval'] is None for p in result.get('components', ()))
    return 3 if arguments.require_interval and missing else 0


def _compare_weights(arguments, dsn):
    from . import v1

    result = v1.compare_weights(arguments.folder, arguments.run, arguments.path,
                                arguments.other_run, arguments.other_path, select_layers=arguments.layer,
                                engine=arguments.engine, dsn=dsn, rebind=arguments.rebind,
                                on_conflict=arguments.on_conflict)
    return _weight_report(arguments, result)


def _product_origin(item):
    if not item:
        return '-'
    origin = 'scratch' if item['scratch'] else 'adopted' if item['adopted'] else item['commit'][:12]
    return f"{item['run_id']} ({origin})"


def _audit_benchmark(arguments):
    from . import v1

    options = {}
    for key, values in [('against', arguments.against), ('fit_file', arguments.fit_file),
                        ('expect', arguments.expect_inventory),
                        ('expect_against', arguments.expect_against)]:
        if values:
            if len(values) != 1:
                raise UsageError('Supply each audit option only once.')
            options[key] = values[0]
    try:
        report = v1.audit_saved_benchmark(arguments.directory, arguments.benchmark, **options)
    except v1.Error as exc:
        print(exc, file=sys.stderr)
        return 1
    if arguments.json:
        _compact_json(report, ensure_ascii=True, allow_nan=False)
        return 0
    print(f"{report['benchmark']} · {len(report['subjects'])} scores · {len(report['products'])} distinct runs")
    for key, row in report['subjects'].items():
        print(f"{key} · evaluation {row['evaluation']} · fit {row['fit']}")
    for run in report['repeated_evaluations']:
        print('Repeated evaluation', run)
    for run in report['shared_fits']:
        print('Shared fit', run)
    for group in report['matching_evaluation_trees']:
        print('Matching evaluation trees', *group)
    if report['fit_file'] is not None:
        print(f"Checked {ascii(report['fit_file'])} in {len(report['fit_digests'])} distinct fits")
        for group in report['matching_fit_files']:
            print('Matching fit files', *group)
    for group in report['matching_fit_trees']:
        print('Matching fit trees', *group)
    for role in report['roles']:
        print(f"{role['stage']} input {role['name']}")
        if role['missing']:
            print('  Missing for', *role['missing'])
        for variant in role['variants']:
            print(' ', variant['output'] or 'whole product', variant['content_sha256'], *variant['members'])
    print(report['scope'])
    return 0


def _comparison_pins(arguments):
    options = {}
    for key in ('expect_inventory', 'expect_other_inventory'):
        values = getattr(arguments, key)
        if values:
            if len(values) != 1:
                raise ValueError(f"Supply --{key.replace('_', '-')} only once.")
            options[key] = values[0]
    return options


def _compare_products(arguments):
    from . import v1
    try:
        report = v1.compare_saved_products(arguments.before, arguments.after, limit=arguments.limit,
                                           check_weights=arguments.check_weights, **_comparison_pins(arguments))
    except (ValueError, v1.Error) as exc:
        print(exc, file=sys.stderr)
        return 1
    if arguments.json:
        _compact_json(report, ensure_ascii=True, allow_nan=False)
    else:
        print(f"Verified both exports · {report['changed_products']} of {len(report['products'])} products differ · "
              f"{report['differences']} of {report['paths']} paths differ · {report['shared_runs']} shared run IDs")
        for row in report['products']:
            if row['state'] == 'unchanged':
                continue
            ids = [_product_origin(item) for item in (row['before'], row['after'])]
            print(f"{row['state']} {_run_name(row)} · {ids[0]} → {ids[1]}")
            for item in row['changes']:
                state = 'added' if not item['before'] else 'removed' if not item['after'] else 'changed'
                line = f"  {state} {ascii(item['path'])}"
                if scan := item.get('weights'):
                    verdict = {True: 'values match', False: 'values differ', None: 'inconclusive'}
                    line += f" · {verdict[scan['values_equal']]} · {scan['coverage']['compared_parameters']} parameters"
                print(line)
        if report['truncated']:
            print('More paths differ. Increase --limit to inspect them.')
        print('Output bytes alone cannot establish independent training or scientific agreement.')
    return 3 if arguments.require_identical and not report['identical'] else 0


def _compare_saved_cases(arguments):
    from . import v1

    if arguments.baseline_metric and len(arguments.baseline_metric) > 1:
        print('Give --baseline-metric once.', file=sys.stderr)
        return 2
    if (arguments.baseline is None) == (arguments.baseline_metric is None):
        print('Give a baseline subject or use --baseline-metric for one evaluation.', file=sys.stderr)
        return 2
    if arguments.trace_over and len(arguments.trace_over) > 1:
        print('Use --trace-over once with a group field and all its levels in order.', file=sys.stderr)
        return 2
    if arguments.average_over and len(arguments.average_over) > 1:
        print('Use --average-over once with one group field and all its levels.', file=sys.stderr)
        return 2
    try:
        report = v1.compare_saved_cases(arguments.project, arguments.directory, arguments.benchmark,
                                        arguments.candidate, arguments.baseline, arguments.metric,
                                        limit=arguments.limit, also=arguments.also,
                                        baseline_metric=arguments.baseline_metric[0] if arguments.baseline_metric else None,
                                        trace_over=arguments.trace_over[0] if arguments.trace_over else None,
                                        average_over=arguments.average_over[0] if arguments.average_over else None)
    except v1.Error as exc:
        print(exc, file=sys.stderr)
        return 1
    within = 'baseline_metric' in report
    metrics = [report['ranking']] if within else report.get('metrics', [report])
    if arguments.json:
        _json(report)
    else:
        if within:
            row = report['evaluation']
            print(f"{report['benchmark']} · {report['metric']} minus {report['baseline_metric']} · "
                  f"{report['better']} is better · {report['units'] or 'units undeclared'}")
            print(f"{row['subject']} · evaluation {row['run_id']} · commit {row['commit']}")
            print('Checked one saved evaluation. Training inputs and fit lineage remain unverified.')
        else:
            print(report['benchmark'] if 'metrics' in report else
                  f"{report['benchmark']} · {report['metric']} · {report['better']} is better")
            for role in ('candidate', 'baseline'):
                row = report[role]
                print(f"{role.capitalize()} {row['subject']} · evaluation {row['run_id']} · commit {row['commit']}")
            print('Checked the two saved evaluations. Training inputs and fit lineage remain unverified.')
        if report.get('average_over'):
            spec = report['average_over']
            print(f"Equal-weight means over {spec['field']} · {spec['levels']!r} within each case and remaining group")
        for result in metrics:
            if 'metrics' in report:
                print(f"{result['metric']} · {result['better']} is better")
            if report.get('trace_over'):
                _print_saved_traces(result, report['trace_over'])
            else:
                _print_saved_case_ranking(result)
    return 0 if all(m['complete'] for m in metrics) else 3


def _print_saved_traces(report, spec):
    print(f"{report['cases']} cases · {report['pairs']} pairs per {spec['field']} level")
    print('A persistent decline is worse here and at every later listed level.')
    for point in report['levels']:
        print(f"{point['level']!r} · {point['regressed']} worse · {point['improved']} better · "
              f"{point['tied']} tied · {point['persistent']} persistent")
    print(f"Ranked at {spec['levels'][-1]!r} · candidate minus baseline")
    for row in report['rows']:
        print(f"{row['case']!r} {row['group']!r}")
        for point in row['trace']:
            print(f"  {point['level']!r} · {point['candidate']:.6g} vs {point['baseline']:.6g} "
                  f"· {point['difference']:+.6g}")
    if report['omitted']:
        print(f"{report['omitted']} more pairs")


def _print_saved_case_ranking(report):
    cases = report['cases']
    declared = 'unknown' if cases['declared'] is None else cases['declared']
    print(f"Distinct cases · {cases['candidate']} candidate · {cases['baseline']} baseline · {declared} declared")
    counts = report['counts']
    print(f"{counts['regressed']} worse · {counts['improved']} better · {counts['tied']} tied")
    if not report['complete']:
        print(f"Incomplete coverage · {counts['candidate_only']} candidate only · "
              f"{counts['baseline_only']} baseline only · {counts['unavailable']} unavailable")
        for example in report['missing_examples']:
            label = f"{example['case']!r} · {example['group']!r}" if example['group'] else repr(example['case'])
            for side in ('candidate', 'baseline'):
                if reason := example[side + '_reason']:
                    print(f"  {label} · {side} unavailable · {reason!r}")
    if report['rows']:
        print('Largest declines first · difference is candidate minus baseline')
    for row in report['rows']:
        group = f" · {row['group']!r}" if row['group'] else ''
        print(f"{row['case']!r}{group} · {row['candidate']:.6g} vs {row['baseline']:.6g} "
              f"· {row['difference']:+.6g}")
    if report['omitted']:
        print(f"{report['omitted']} more measured pairs")


def _fit_scope(report):
    return 'independence unproven' if report.get('verified_inputs') else 'fit lineage unverified'


def _print_verified_inputs(report):
    if trace := report.get('verified_inputs'):
        print(f"Verified {len(trace['products'])} output trees and checked fit settings · "
              f"products.json SHA-256 {trace['inventory_sha256']}")
        for group in report['fit_inputs']['identical_fit_trees']:
            print(f"  {len(group)} fits with identical output trees · {', '.join(group)}")


def _compare_saved_seeds(arguments, pin):
    from . import v1

    if arguments.metrics and len(arguments.metrics) != 1:
        print('Give all outcomes together in one --metrics option.', file=sys.stderr)
        return 1
    if arguments.matrix:
        if (len(arguments.matrix) != 1 or arguments.arms or arguments.seed_key is not None or arguments.arm_type
                or arguments.pair or arguments.paired_change or arguments.case_prefix):
            print('Use one --matrix design without manual settings, subsets or metric selections.', file=sys.stderr)
            return 1
    elif not arguments.benchmark or not arguments.arms:
        print('Give a benchmark and --arms, or use --matrix DESIGN.', file=sys.stderr)
        return 1
    options = {}
    if arguments.case_prefix:
        if len(arguments.case_prefix) != 1:
            print('Give --case-prefix once.', file=sys.stderr)
            return 1
        prefix, count = arguments.case_prefix[0]
        try:
            options['case_subset'] = dict(prefix=prefix, count=int(count))
        except ValueError:
            print('Give the expected number of cases after the prefix.', file=sys.stderr)
            return 1
    if arguments.paired_prefix:
        if len(arguments.paired_prefix) != 1 or not arguments.case_prefix or arguments.paired_change != ['within-arm']:
            print('Use --paired-prefix once with --case-prefix and --paired-change within-arm.', file=sys.stderr)
            return 1
        options['case_subset']['paired_prefix'] = arguments.paired_prefix[0]
    if arguments.pair:
        if not arguments.paired_change:
            print('Use --pair with --paired-change describe, by-arm, within-arm or independent-seeds.', file=sys.stderr)
            return 1
        options['metric_pairs'] = arguments.pair
    if arguments.paired_change:
        if not arguments.metrics or len(arguments.paired_change) != 1:
            print('Use --paired-change once with --metrics BEFORE AFTER or selected pairs.', file=sys.stderr)
            return 1
        options['paired_change'] = arguments.paired_change[0]
    if arguments.reading_limit:
        if not arguments.metrics or len(arguments.reading_limit) != 1:
            print('Use --reading-limit once with --metrics.', file=sys.stderr)
            return 1
        options['reading_limit'] = arguments.reading_limit[0]
    try:
        if arguments.matrix:
            report = v1.compare_saved_matrix(
                arguments.project, arguments.directory, arguments.matrix[0],
                benchmark=arguments.benchmark, limit=arguments.limit,
                case_ids=arguments.case_ids, follow=arguments.follow, expect_inventory=pin)
        else:
            compare = v1.compare_saved_seed_metrics if arguments.metrics else v1.compare_saved_seeds
            report = compare(arguments.project, arguments.directory, arguments.benchmark,
                             arguments.metrics[0] if arguments.metrics else arguments.metric,
                             arms=arguments.arms, seed_key='seed' if arguments.seed_key is None else arguments.seed_key,
                             case_ids=arguments.case_ids, follow=arguments.follow,
                             limit=arguments.limit, arm_type=arguments.arm_type or 'string',
                             verify_inputs=arguments.verify_inputs,
                             expect_inventory=pin,
                             **options)
    except v1.Error as exc:
        print(exc, file=sys.stderr)
        return 1
    if arguments.json:
        _compact_json(report, ensure_ascii=True, allow_nan=False)
        return 0
    _print_verified_inputs(report)
    if selection := report.get('case_subset'):
        print(f"Selected {report['cases']} of {selection['declared_cases']} cases "
              f"with prefix {selection['prefix']!r}")
    changes = [report['paired_change']] if 'paired_change' in report else report.get('paired_changes', [])
    for change in changes:
        if change['positive_means'] == 'improvement':
            _print_within_arm(report, change)
            if paired := change.get('paired_subset'):
                _print_paired_subset(report, paired)
            continue
        _, base, candidate = report['arms']
        counts = change['seed']
        print(f"Paired change · {change['before']} to {change['after']} · "
              f"mean improvement of {candidate} minus {base} {change['mean']:+.6g}")
        print(f"  {candidate} improved more on {counts['positive']} seeds · "
              f"{base} improved more on {counts['negative']} · {counts['tied']} tied")
        for label, improvement in change.get('by_arm', {}).items():
            signs = improvement['seed']
            print(f"  {label} · mean improvement {improvement['mean']:+.6g} · "
                  f"{signs['positive']} improved · {signs['negative']} worsened · {signs['tied']} tied")
        _print_seed_sensitivity(report['runs'], counts)
        if test := change.get('sign_test'):
            p = test['p_two_sided']
            result = 'no non-ties' if p is None else f"two-sided p = {p:.6g}"
            if test.get('p_holm') is not None:
                result += f" · Holm p = {test['p_holm']:.6g} over {len(changes)} requested pairs"
            print(f"  Assuming independent seed pairs · exact sign test on {test['non_ties']} non-ties · {result}")
    if 'metrics' in report:
        for metric in report['metrics']:
            _print_seed_comparison(dict(report, **metric))
    else:
        _print_seed_comparison(report)
    return 0


def _print_seed_sensitivity(runs, counts):
    if 'omit_two_range' not in counts:
        return
    bounds = []
    for mean, pair in zip(counts['omit_two_range'], counts['omit_two_indices'], strict=True):
        names = ', '.join(str(runs[i]['seed']) for i in pair)
        bounds.append(f'{mean:+.6g} (omit {names})')
    print(f"  Seed median {counts['median']:+.6g} · mean after omitting two seeds ranges from {bounds[0]} to {bounds[1]}")


def _followed_cases(ranking):
    yield from ranking.get('case_details', [])
    if 'hidden_case_detail' in ranking:
        print('  Largest loss hidden by the primary mean · same case across outcomes')
        yield ranking['hidden_case_detail']


def _print_within_arm(report, change):
    counts = change['seed']
    print(f"{report['arms'][1]} · {change['before']} to {change['after']} · mean improvement {change['mean']:+.6g}")
    print(f"  {counts['positive']} improved · {counts['negative']} worsened · {counts['tied']} tied")
    _print_seed_sensitivity(report['runs'], counts)
    if bounds := counts['omit_one_range']:
        print(f"  Omit one seed · [{bounds[0]:+.6g}, {bounds[1]:+.6g}]")
    _print_case_counts(report['runs'], change['case_counts'])
    ranking = change['ranking']
    print(f"  {ranking['regressed_cases']} cases worse on average · after minus before, {change['better']} is better")
    for row in ranking['regressions']:
        print(f"  {row['case']!r} · {row['mean']:+.6g} · worse on {row['worse']} of {len(report['runs'])} seeds")
    _print_seed_disagreement(report['runs'], ranking, change['better'])
    for case in _followed_cases(ranking):
        print(f"  Case {case['case']!r} · mean difference {case['mean']:+.6g}")
        for run, a, b in zip(report['runs'], case['baseline'], case['candidate'], strict=True):
            print(f"    seed {run['seed']} · {a:.6g} to {b:.6g}")


def _print_case_counts(runs, counts):
    rows = counts['by_seed']
    wins = sum(row['improved'] for row in rows)
    losses = sum(row['worsened'] for row in rows)
    ties = sum(row['tied'] for row in rows)
    gain = f" (mean gain {counts['mean_gain']:.6g})" if wins else ''
    loss = f" (mean loss {counts['mean_loss']:.6g})" if losses else ''
    print(f"  Case and seed pairs · {wins} improved{gain} · {losses} worsened{loss} · {ties} tied")
    more = sum(row['improved'] > row['worsened'] for row in rows)
    fewer = sum(row['improved'] < row['worsened'] for row in rows)
    print(f"  By case count · {more} seeds improved more often · {fewer} worsened more often · "
          f"{len(rows)-more-fewer} tied")
    if counts['opposite_indices']:
        names = ', '.join(str(runs[i]['seed']) for i in counts['opposite_indices'])
        print(f"  Case count and mean point in opposite directions on seeds {names}")


def _print_seed_outcomes(report, row):
    higher = report['better'] == 'higher'
    counts = row['seed']
    gains = counts['positive' if higher else 'negative']
    losses = counts['negative' if higher else 'positive']
    print(f"  Matched seeds · {gains} better · {losses} worse · {counts['tied']} tied")
    changes = list(zip(row['by_seed'], report['runs'], strict=True))
    for label, count, choose in [('gain', gains, max if higher else min),
                                 ('loss', losses, min if higher else max)]:
        if count:
            delta, run = choose(changes, key=lambda change: change[0])
            print(f"  Largest {label} · seed {run['seed']} · {delta:+.6g}")


def _print_seed_disagreement(runs, row, better):
    evidence = row.get('seed_disagreement')
    if not evidence or not evidence['losses_without_mean_regression']:
        return
    print(f"  {evidence['worse_on_any_seed']} cases worse on at least one seed · "
          f"{evidence['losses_without_mean_regression']} without a mean loss")
    case = evidence['largest_hidden_loss']
    worst = max if better == 'lower' else min
    delta, run = worst(zip(case['by_seed'], runs, strict=True), key=lambda item: item[0])
    print(f"  Case {case['case']!r} · seed {run['seed']} · {delta:+.6g} · case mean {case['mean']:+.6g}")


def _print_seed_comparison(report):
    print(f"{report['benchmark']} · {report['metric']} · {report['better']} is better")
    scope = _fit_scope(report)
    print(f"{len(report['runs'])} matched seeds · {report['cases']} cases · descriptive only, {scope}")
    matrix = report['format'] == 'tuldok_saved_matrix_v1'
    if matrix:
        print(f"Validation design {report['design_path']} at {report['commit']} · compute compliance unchecked")
    baseline = report['arms'][0 if matrix else 1]
    if matrix and any(row.get('case_details') or 'hidden_case_detail' in row for row in report['comparisons']):
        fits = report['fit_inputs']['by_evaluation']
        for run in report['runs']:
            for arm, item in run['arms'].items():
                key = item['run_id']
                print(f"  seed {run['seed']} · {arm} · evaluation {key} · fit {fits[key]['run_id']}")
    for arm, level in report['levels'].items():
        print(f"  {arm} · mean {level['mean']:.6g}")
    for row in report['comparisons']:
        print(f"{row['candidate']} minus {baseline} · mean {row['mean']:+.6g}")
        _print_seed_outcomes(report, row)
        _print_seed_sensitivity(report['runs'], row['seed'])
        for axis in ('seed', 'case'):
            bounds = row[axis]['omit_one_range']
            if bounds:
                print(f"  Omit one {axis} · [{bounds[0]:+.6g}, {bounds[1]:+.6g}]")
        print(f"  {row['regressed_cases']} cases worse on average")
        if 'unanimous_regressions' in row:
            print(f"  {row['unanimous_regressions']} cases worse on every seed")
        _print_seed_disagreement(report['runs'], row, report['better'])
        if overlap := row.get('primary_overlap'):
            first = report['metrics'][0]['metric']
            print(f"  On mean losses for {first} · {overlap['worse']} worse · {overlap['better']} better · "
                  f"{overlap['tied']} tied · {overlap['unanimous_both']} worse on every seed for both")
        for item in row['regressions']:
            print(f"  {item['case']!r} · {item['mean']:+.6g} · worse on {item['worse']} of {len(report['runs'])} seeds")
        prefix = '' if matrix else report['arms'][0]+'='
        for case in _followed_cases(row):
            rank = case['regression_rank']
            position = 'no mean loss' if rank is None else f'loss rank {rank}'
            print(f"  Case {case['case']!r} · {position} · mean {case['mean']:+.6g}")
            for run, base, candidate, gap in zip(report['runs'], case['baseline'], case['candidate'],
                                                  case['by_seed'], strict=True):
                print(f"    seed {run['seed']} · {prefix}{baseline} {base:.6g} · "
                      f"{prefix}{row['candidate']} {candidate:.6g} · difference {gap:+.6g}")


def _print_paired_subset(report, paired):
    prefix = report['case_subset']['paired_prefix']
    print(f"  Matched {prefix!r} · mean improvement {paired['mean']:+.6g} · "
          f"difference in improvement {paired['difference']['mean']:+.6g}")
    if paired['opposite_indices']:
        names = ', '.join(str(report['runs'][i]['seed']) for i in paired['opposite_indices'])
        print(f"  Winner changed on seeds {names}")
    ranking = paired['difference']['ranking']
    print(f"  {ranking['regressed_cases']} cases with less improvement · negative means less benefit")
    for item in ranking['regressions']:
        print(f"  {item['case']!r} to {item['paired_case']!r} · {item['mean']:+.6g} · "
              f"less on {item['worse']} of {len(report['runs'])} seeds")
    _print_seed_disagreement(report['runs'], ranking, 'higher')
    for item in _followed_cases(ranking):
        print(f"  Improvement on {item['case']!r} and {item['paired_case']!r}")
        for run, first, second, gap in zip(report['runs'], item['baseline'], item['candidate'],
                                           item['by_seed'], strict=True):
            print(f"    seed {run['seed']} · {first:+.6g} to {second:+.6g} · difference {gap:+.6g}")


def _switch_scores(report):
    """A more favorable gap can come from a worse baseline. Show both absolute means."""
    _, baseline, candidate = report['arms']
    first, second = report['factors']
    anchor = report['anchor']
    cells = {(r['first'], r['second']): (r['baseline_mean'], r['candidate_mean']) for r in report['cells']}
    left, right = cells[anchor, anchor]
    print(f'Arm means · {first} · {second} · {baseline} · {candidate} · compared with anchor')
    print(f'Anchor · {anchor} · {anchor} · {left:.6g} · {right:.6g}')
    higher = report['better'] == 'higher'
    for change in report['changes']:
        k = change['alternative']
        for a, b in ((k, anchor), (anchor, k), (k, k)):
            x, y = cells[a, b]
            note = ''
            if x > left and y > right:
                note = ' · both better' if higher else ' · both worse'
            elif x < left and y < right:
                note = ' · both worse' if higher else ' · both better'
            print(f'Switch · {a} · {b} · {x:.6g} · {y:.6g}{note}')


def _print_saved_grid(report):
    def share(value):
        return 'undefined' if value is None else f'{value:.1%}'

    _, baseline, candidate = report['arms']
    summary = report['summary']
    print(f"{report['metric']} · {report['better']} is better · {report['cases']} cases · {len(report['cells'])} cells")
    print(f"{candidate} minus {baseline} · mean {summary['mean']:+.6g} · descriptive only, {_fit_scope(report)}")
    print('Share of variation in the gap · expected if shuffled · range after leaving out one level')
    for i, row in enumerate(summary['components']):
        shares = [o['components'][i]['share'] for o in report['omissions']]
        valid = [v for v in shares if v is not None]
        bounds = f'{share(min(valid))} to {share(max(valid))}' if valid else 'undefined'
        print(f"  {' × '.join(row['factors'])} · {share(row['share'])} · {share(row['shuffled_mean'])}"
              f" · {bounds} · {len(valid)}/{len(shares)} defined")
    print(f"All interactions · {share(summary['interaction_share'])} · {share(summary['interaction_shuffled_mean'])}")
    print('The shuffle reference accounts for grid size. It is not a significance test.')
    for row in summary['changes']:
        print(f"  {row['factor']} · {row['reversals']}/{row['pairs']} single-factor changes reversed the winner")


def _compare_saved_switches(arguments, pin):
    from . import v1

    if arguments.average_over and len(arguments.average_over) != 1:
        print('Give one group field and all levels together in --average-over.', file=sys.stderr)
        return 2
    if arguments.grid and len(arguments.grid) != 1:
        print('Give all factors together in one --grid option.', file=sys.stderr)
        return 2
    if arguments.grid and (arguments.anchor is not None or arguments.majority):
        print('Use --anchor and --majority only with --factors.', file=sys.stderr)
        return 2
    if arguments.factors and arguments.anchor is None:
        print('Give --anchor with --factors.', file=sys.stderr)
        return 2
    args = arguments.project, arguments.directory, arguments.benchmark, arguments.metric
    options = dict(arms=arguments.arms, arm_type=arguments.arm_type, verify_inputs=arguments.verify_inputs,
                   expect_inventory=pin,
                   average_over=arguments.average_over[0] if arguments.average_over else None)
    try:
        if arguments.grid:
            report = v1.compare_saved_grid(*args, factors=arguments.grid[0], **options)
        else:
            report = v1.compare_saved_switches(*args, factors=arguments.factors, anchor=arguments.anchor,
                                               majority=arguments.majority, **options)
    except v1.Error as exc:
        print(exc, file=sys.stderr)
        return 1
    if arguments.json:
        _compact_json(report, ensure_ascii=True, allow_nan=False)
        return 0
    _print_verified_inputs(report)
    if arguments.grid:
        _print_saved_grid(report)
        return 0
    _, baseline, candidate = report['arms']
    first, second = report['factors']
    print(f"{report['metric']} · {report['better']} is better · {report['cases']} cases")
    print(f"{candidate} minus {baseline} at {report['anchor']} · {report['anchor_gap']:+.6g}")
    print(f"Change in gap · {first} alone · {second} alone · both · interaction")

    def show(label, row):
        print(f"{label} · {row['first']:+.6g} · {row['second']:+.6g} · {row['both']:+.6g} · {row['interaction']:+.6g}")

    for row in report['changes']:
        show(row['alternative'], row)
    show('Mean', report['mean'])
    for row in report['omissions']:
        show(f"Omit {row['omitted']}", row)
    if check := report['majority']:
        verdict = {True: 'passes', False: 'fails', None: 'needs more alternatives'}
        print(f"Strict majority of joint {check['direction']}")
        for label, result in ((first, check['first']), (second, check['second'])):
            print(f"  {label} · {verdict[result['passed']]}")
            if not result['overall_majority']:
                print('    Mean fails the majority rule')
            if result['wrong_direction']:
                print(f"    Opposite direction or tied at {result['wrong_direction']}")
            if result['failed_omissions']:
                print(f"    Majority rule fails when omitting any one of {result['failed_omissions']}")
    _switch_scores(report)
    scope = 'Training independence unproven.' if report.get('verified_inputs') else 'Fit lineage is unverified.'
    print(f'Descriptive only. Alternatives share an anchor. {scope}')
    return 0


def _compare_saved_conditions(arguments, pin):
    from . import v1

    try:
        report = v1.compare_saved_conditions(arguments.project, arguments.directory, arguments.benchmark,
                                             arguments.metric, arms=arguments.arms, seed_key=arguments.seed_key,
                                             change=arguments.change, split=arguments.split, arm_type=arguments.arm_type,
                                             case_ids=arguments.case_ids, all_cases=arguments.all_cases,
                                             verify_inputs=arguments.verify_inputs,
                                             expect_inventory=pin)
    except v1.Error as exc:
        print(exc, file=sys.stderr)
        return 1
    if arguments.json:
        _compact_json(report, ensure_ascii=True, allow_nan=False)
        return 0
    _print_verified_inputs(report)
    _, baseline, candidate = report['arms']
    _, before, after = report['change']
    field, first, second = report['split']
    print(f"{report['benchmark']} · {report['metric']} · {report['better']} is better · {candidate} minus {baseline}")
    print(f"{len(report['pairs'])} paired seeds · {report['cases']} cases · {after} minus {before}")
    for row in (report['pooled'], *report['levels']):
        label = 'Pooled' if row['level'] is None else f"{field}={row['level']}"
        print(f"{label} · {before} {row['before']['mean']:+.6g} · {after} {row['after']['mean']:+.6g}"
              f" · change {row['change']['mean']:+.6g}")
        for axis in ('seed', 'case'):
            bounds = [row[key][axis]['omit_one_range'] for key in ('before', 'after')]
            if all(bounds):
                print(f"  Omit one {axis} · {before} [{bounds[0][0]:+.5g}, {bounds[0][1]:+.5g}]"
                      f" · {after} [{bounds[1][0]:+.5g}, {bounds[1][1]:+.5g}]")
    reversals = report['pooled']['reversals']
    print(f"Pooled winner changes from {before} to {after} · ties excluded from wins")
    for start, end, counts in ((candidate, baseline, reversals['candidate_to_baseline']),
                               (baseline, candidate, reversals['baseline_to_candidate'])):
        per_seed = counts['by_seed']
        print(f"  {start} to {end} · {counts['case_mean']} cases by mean,"
              f" {counts['strict_majority']} by strict seed majority, {counts['both']} both"
              f" · {min(per_seed)}–{max(per_seed)} cases per seed")
    interaction = report['interaction']
    counts = interaction['seed']
    print(f"Change in {second} minus change in {first} · {interaction['mean']:+.6g}"
          f" · seeds {counts['positive']} positive, {counts['negative']} negative, {counts['tied']} tied")
    for axis in ('seed', 'case'):
        if bounds := interaction[axis]['omit_one_range']:
            print(f"Omit one {axis} · {bounds[0]:+.6g} to {bounds[1]:+.6g}")
    for detail in report.get('case_details', []):
        print(f"Case {detail['case']!r} · {baseline}, {candidate}, paired gap")
        for row in (detail['pooled'], *detail['levels']):
            label = 'Pooled' if 'level' not in row else f"{field}={row['level']}"
            for key, method in [('before', before), ('after', after)]:
                cell = row[key]
                print(f"  {label} · {method} · {cell['baseline']:.6g}, {cell['candidate']:.6g}, {cell['gap']:+.6g}")
    if report.get('verified_inputs'):
        print('Descriptive only. Training independence unproven.')
    else:
        print('Descriptive only. Checked the saved evaluations. Fit lineage and independence remain unverified.')
    return 0


def _compare_saved_weights(arguments):
    from . import v1

    try:
        result = v1.compare_saved_weights(arguments.directory, arguments.run, arguments.path,
                                          arguments.other_run, arguments.other_path,
                                          other_directory=arguments.other_directory,
                                          select_layers=arguments.layer, engine=arguments.engine,
                                          **_comparison_pins(arguments))
    except (ValueError, v1.Error) as exc:
        print(exc, file=sys.stderr)
        return 1
    return _weight_report(arguments, result)


def _weight_identity(result):
    total = result['total']
    verdict = {True: 'identical', False: 'different', None: 'inconclusive'}[total['identical']]
    print(f"Tensor bytes {verdict} · {total['changed_tensors']} changed among compared tensors")
    print('This check does not test for nonfinite values.')
    changed = [row for row in result['tensors'] if not row['identical']]
    for row in changed[:20]:
        name = row['array']
        print('  ' + (ascii(name) if len(name) <= 100 else ascii(name[:97] + '…')))
    if len(changed) > 20:
        print('Showing 20 changed tensors. Use --json for all rows.')


def _weight_report(arguments, result):
    coverage, total = result['coverage'], result['total']
    complete = coverage['selection_complete']
    exact = result['engine'] == 'exact'
    if exact:
        status = {True: 0, False: 4, None: 3}[total['identical']]
    else:
        status = 0 if complete and not total['nonfinite'] and total['difference_norm'] is not None else 3
    if arguments.json:
        _json(result)
    else:
        source = result['source']
        print(f"Candidate {source['run']} against baseline {source['other_run']} ({result['engine']})")
        if 'saved_products' in result:
            for role, key in (('candidate', 'path'), ('baseline', 'other_path')):
                item = result['saved_products'][role]
                origin = 'scratch' if item['scratch'] else 'adopted' if item['adopted'] else item['commit']
                reference = ' '.join(filter(None, (item['reference'], item['subject'])))
                print(f"Saved {role} · {reference} · {source[key]!r} · {origin} · project {item['project_id']}")
        print(f"Compared {total['parameters']} of {coverage['here_parameters']} candidate parameters "
              f"and {total['parameters']} of {coverage['other_parameters']} baseline parameters")
        if arguments.layer:
            print('Selected layers only')
        if not complete:
            print(f"Incomplete selection · candidate only {len(result['only_here'])} · "
                  f"baseline only {len(result['only_there'])} · reshaped {len(result['reshaped'])} · "
                  f"unread {len(result['unread'])}")
        if exact:
            _weight_identity(result)
            return status
        print(f"Matched L2 difference {_number(total['difference_norm'])} · "
              f"relative change {_number(total['relative_change'])} · nonfinite values {total['nonfinite']}")
        # Put undefined results first. Bound both dimensions before padding the table.
        ranked = sorted(result['tensors'], key=lambda row: (row['difference_norm'] is not None,
                                                            -(row['difference_norm'] or 0)))
        if len(ranked) > 20:
            print('Showing 20 tensors by L2 difference, undefined first. Use --json for all rows.')
        rows = [('tensor', 'parameters', 'L2 difference', 'largest change', 'nonfinite')]
        for row in ranked[:20]:
            name = row['array']
            label = repr(name) if len(name) <= 100 else repr(name[:97] + '…')
            rows.append((label, row['parameters'], _number(row['difference_norm']),
                         _number(row['largest_change']), row['nonfinite']))
        _columns(rows)
    return status


def _contamination(arguments, dsn):
    from . import builds, contamination

    with builds.opened(arguments.folder, dsn, rebind=arguments.rebind, on_conflict=arguments.on_conflict) as project:
        products = contamination.products(project, arguments.training, arguments.benchmark)
    result = contamination.compare(*products, train_split=arguments.train_split, benchmark_split=arguments.benchmark_split,
                                   group_by=arguments.group_by, phrase_words=arguments.phrase_words,
                                   corpus_mib=arguments.corpus_mib, phrase_details=arguments.phrase_details,
                                   image_pixels=not arguments.skip_image_pixels, image_rmse=arguments.image_rmse,
                                   image_review=arguments.image_review, image_offset=arguments.image_offset,
                                   limit=arguments.limit)
    if arguments.json:
        _json(result)
    else:
        print(f'Corpus budget  {result["corpus_mib"]} MiB per manifest and separately for text files per product')
        for side in ('training', 'benchmark'):
            data = result[side]
            scope = 'all splits' if data['split'] is None else data['split']
            print(f"{side.title()} {data['run']} ({scope}) · {data['selected']} of {data['records']} records, "
                  f"{data['with_text']} with text")
            print(f"  {data['manifest_bytes']} manifest bytes, {data['file_text_bytes']} referenced text bytes")
            if arguments.phrase_words:
                print(f"  {data['phrase_windows']} phrase windows in {data['with_phrase']} records "
                      f"with at least {arguments.phrase_words} consecutive words")
            if pixels := data.get('image_pixels'):
                if pixels['method'] == 'bytes_only':
                    print('  Image pixel checks disabled. Re-encoded copies can go undetected.')
                else:
                    print(f"  Compared oriented RGB pixels for {pixels['selected']} selected image records "
                          f"({pixels['records']} including unselected records).")
        print(f"{result['matched']} of {result['benchmark']['selected']} benchmark records matched training data.")
        if coverage := result.get('phrase_coverage'):
            print(f"Shared phrases cover {coverage['covered_words']} of {coverage['words']} normalized benchmark words "
                  f"across {coverage['matched_windows']} matching windows. Word positions start at zero.")
        for example in result['examples']:
            matches = ', '.join(f'{reason} → {key}' for reason, key in sorted(example['training_by_reason'].items()))
            print(f"  {example['benchmark']}  {matches}")
            if detail := example.get('phrase_detail'):
                left, right = detail['benchmark'], detail['training']
                print(f"    {detail['covered_words']} of {detail['words']} words covered. "
                      f"Example starts in benchmark {left['passage']} at {left['start']} "
                      f"and training {right['passage']} at {right['start']}.")
        if result['truncated']:
            print('More matches found. Raise --limit for additional examples.')
        if near := result.get('near_images'):
            print(f"Image review · {near['candidates']} candidates among {near['searched']} benchmark images "
                  f"without exact pixel matches (smoothed 16 × 16 RGB thumbnail RMSE ≤ {near['max_rmse']}).")
            if near['ambiguous']:
                print(f"  {near['ambiguous']} have multiple training records within the threshold.")
            for item in near['examples']:
                tied = f" ({item['tied_records']} tied)" if item['tied_records'] > 1 else ''
                print(f"  {item['benchmark']} → {item['training']}  RMSE {item['rmse']:.4f}{tied}")
                if item['alternatives']:
                    others = ', '.join(f"{r['training']} ({r['rmse']:.4f})" for r in item['alternatives'])
                    print(f"    {item['within_threshold']} within threshold. Also check {others}")
            end = near['offset'] + len(near['examples'])
            if near['offset']:
                print(f"    Skipped the first {near['offset']} image cases.")
            if end < near['candidates']:
                print(f'    Continue with --image-offset {end} for the next image cases.')
            print('Inspect the original images. Similar thumbnails alone cannot establish a shared source.')
            if arguments.image_review:
                print(f'Open {arguments.image_review} locally to review the pairs. It contains private image previews.')
        print('Independence remains unknown. Review the selected records and any undeclared source relationships.')
    return 3 if arguments.fail_on_overlap and result['status'] in ('overlap', 'review') else 0


def _budget(arguments, dsn):
    from . import builds, work_budget

    if arguments.step_setting and len(arguments.step_setting) != 1:
        raise UsageError('Supply --step-setting once.')
    if arguments.evaluation_jobs and len(arguments.evaluation_jobs) != 1:
        raise UsageError('Supply --evaluation-jobs once.')
    with builds.opened(arguments.folder, dsn, rebind=arguments.rebind, on_conflict=arguments.on_conflict) as project:
        result = work_budget.budget(project, arguments.runs, hours=arguments.hours,
                                    units=arguments.units, actual=arguments.actual,
                                    flops=arguments.flops, verify=arguments.verify, repeats=arguments.repeats,
                                    step_setting=arguments.step_setting[0] if arguments.step_setting else None,
                                    checkpoint_every=arguments.checkpoint_every,
                                    evaluation_jobs=arguments.evaluation_jobs[0] if arguments.evaluation_jobs else None)
    if arguments.json:
        _json(result)
        return 0
    if 'evaluation_jobs' in result:
        estimate = result['forecast']
        print(f"{result['reference']} · {result['subjects']} subjects · {result['evaluation_jobs']} jobs")
        print(f"Estimated {_duration(estimate['seconds'])} and {_size(estimate['bytes'])} output per panel, "
              f"{estimate['repeats']} complete repeats in {result['hours']:g} h.")
        groups = result['group_seconds']
        print(f"Pilot grouped into {groups['count']} batches of jobs. Median {_duration(groups['median'])}, "
              f"slowest {_duration(groups['maximum'])}.")
        print('One pilot only. Assumes unchanged durations and excludes gaps between groups and build setup.')
        if not result['pilot_matches_schedule']:
            print('Pilot timing differs from this schedule. Parallel contention may change.')
        if 'actual' in result:
            seen = result['actual']
            print(f"Observed {_duration(seen['seconds'])} and {_size(seen['bytes'])} output. "
                  f"Forecast minus actual {seen['seconds_error']:+.3g} s and {seen['bytes_error']:+d} bytes.")
            if seen['sources_changed']:
                print('Recorded source files changed between evaluations.')
        return 0
    unit = result['unit']
    compute = 'target_flops' in result
    target = compute or result['target_units'] is not None
    if compute:
        _show_compute_budget(result)
    print(f"{result['workload']} · {result['hours']:g} h estimate with one fixed overhead")
    if result.get('differences'):
        print('Controls differ across pilots. Check ' + ', '.join(result['differences']) + ' before comparing rates.')
    rows = [('run', 'device', 'batch', 'context', 'precision', unit + '/s', 'wait', 'compute', 'estimated work')]
    for item in result['runs']:
        w = item['window']
        rows.append((item['run'][:12], item['device'], w['batch_size'] or '-', w['context_length'] or '-',
                     w['precision'] or '-', _rate(item['units_per_second']),
                     f"{w['data_wait_ns'] / 1e9:.4g} s", f"{w['compute_ns'] / 1e9:.4g} s",
                     _capacity(item['budget_units'], unit)))
    _columns(rows)
    observations = list(result.get('verified') or [])
    if result.get('actual'):
        observations.append(result['actual'])
    for item in [*result['runs'], *observations]:
        if outside := _outside_time(item):
            print(item['run'][:12], 'outside training', outside)
    if compute:
        print('Time and output estimates at the common training target')
    elif target:
        print(f"Target of {result['target_units']} {unit} · two output size scenarios")
        for item in result['runs']:
            if 'planned_units' in item and item['planned_units'] != result['target_units']:
                print(item['run'][:12], 'rounded to', item['planned_units'], unit)
    else:
        print('Output size scenarios at the estimated work count')
    sizes = [('run', 'time estimate', 'within requested hours', 'fixed output', 'linear growth') if target
             else ('run', 'fixed output', 'linear growth')]
    for item in result['runs']:
        linear = item['linear_output_bytes'] if target else item['budget_linear_output_bytes']
        timing = ()
        if target:
            fits = {True: 'yes', False: 'no', None: 'unknown'}[item['target_fits']]
            seconds = item['target_seconds']
            timing = (f"{seconds:.5g} s" if seconds is not None else 'unavailable', fits)
        sizes.append((item['run'][:12], *timing, _size(item['fixed_output_bytes']),
                      _size(linear) if linear is not None else 'unavailable'))
    _columns(sizes)
    for item in result['runs']:
        _show_pilot_limits(item, result['hours'], unit)
        if 'schedule' in item:
            _show_schedule(item, unit, target)
        if item.get('memory_report'):
            print(item['run'][:12], item['reference'])
            _show_memory(item['memory_report'])
    if intervals := result.get('checkpoint_intervals'):
        print('Checkpoint estimates in updates · pilot interval first · no settings changed')
        table = [('every', 'saves', 'kept', 'last save', 'max replay', 'saving', 'total', 'output', 'with rotation')]
        for p in intervals:
            table.append((p['every'], p['saves'], p['retained'], p['last_save_step'] or 'none',
                          p['max_replay_steps'], f"{p['saving_seconds']:.4g} s", f"{p['target_seconds']:.5g} s",
                          *(_size(p[k]) if p[k] is not None else 'unknown'
                            for k in ('output_bytes', 'with_rotation_bytes'))))
        _columns(table)
        limits = [('every', f'capacity ({unit})', 'limited by', 'target under limits')]
        for p in intervals:
            cap = p['capacity']
            verdict = 'fits' if p['fits_limits'] else 'unknown'
            if p['exceeded_limits']:
                verdict = 'over ' + ', '.join(_BUDGET_LIMITS[key] for key in p['exceeded_limits'])
            if not p['saves']:
                verdict += ' · no periodic save before target'
            limits.append((p['every'], cap['units'] if cap else 'unknown',
                           _BUDGET_LIMITS[cap['limit']] if cap else 'unknown', verdict))
        _columns(limits)
        print('Max replay includes warmup and failure before publication. Assumes blocking saves and readable history.')
    if repeat := result.get('repeats'):
        print(f"Median {repeat['median_seconds']:.5g} s · range {repeat['min_seconds']:.5g} to "
              f"{repeat['max_seconds']:.5g} s · {repeat['within_time']} of {len(result['runs'])} estimates within requested hours.")
        if 'step_setting' in repeat:
            print('Verified measured step setting', repeat['step_setting'], '· excludes warmup')
        print('The range describes these pilots only. Forecast errors use the median estimate.')
    if actual := result.get('actual'):
        print(f"Observed {actual['run'][:12]} · {actual['seconds']:.5g} s · {_size(actual['output_bytes'])}")
        fraction = actual['time_error_fraction']
        relative = f'{fraction:+.1%} of observed time' if fraction is not None else 'relative error unavailable'
        print(f"Estimate minus observed · {relative} · Measured window {actual['window_error_seconds']:+.5g} s"
              f" · Outside window {actual['outside_error_seconds']:+.5g} s")
        _show_window_breakdown(actual)
        _columns([('estimate minus observed', 'time (s)', 'fixed output (B)', 'linear growth (B)'),
                  ('error', f"{actual['time_error_seconds']:+.5g}", actual['fixed_output_error_bytes'],
                   actual['linear_output_error_bytes'] if actual['linear_output_error_bytes'] is not None else 'unavailable')])
        if 'scheduled_output_error_bytes' in actual:
            error = actual['scheduled_output_error_bytes']
            print('Scheduled output minus observed', f'{error:+} B' if error is not None else 'unavailable')
    print('Assumes steady work after warmup. Review workload and device differences before comparing runs.')
    return 0


def _estimate(arguments, dsn):
    from . import builds

    if not arguments.targets and not arguments.all:
        raise UsageError('Name at least one definition to estimate, or pass --all.')
    extra_env = _extra_env(arguments.env)
    done = builds.estimate(arguments.folder, arguments.targets, every=arguments.all, scratch=arguments.scratch,
                           extra_env=extra_env, dsn=dsn)
    failed = sum(item['result'] == 'failed' for item in done['steps'])
    if arguments.json:
        _json(done)
        return 1 if failed else 0
    if not done['steps']:
        print('Nothing would be built, so there is nothing to estimate.')
        return 0
    if done['commit'] is not None:
        print(('Ran from the code root as it is (scratch)' if done['scratch'] else
               f'Ran from the code at commit {done["commit"][:12]}') + '.')
        print()
    rows = [('step', 'estimate', 'disk', 'time', 'items')]
    for item in done['steps']:
        values = item['values'] or {}
        rows.append((item['reference'], item['result'],
                     '-' if values.get('disk_bytes') is None else _size(round(values['disk_bytes'])),
                     '-' if values.get('wall_seconds') is None else _duration(values['wall_seconds']),
                     '-' if values.get('items') is None else f'{values["items"]:g}'))
    widths = [max(len(row[index]) for row in rows) for index in range(4)]
    for row, item in zip(rows, [None, *done['steps']]):
        print(('  '.join(cell.ljust(widths[index]) for index, cell in enumerate(row[:4])) + '  ' + row[4]).rstrip())
        if item is not None and item['reason']:
            for line in _wrapped(item['reason'], '  '):
                print(line)
    counts = {result: sum(item['result'] == result for item in done['steps'])
              for result in ('measured', 'skipped', 'failed')}
    print()
    print(f'{counts["measured"]} measured, {counts["skipped"]} skipped, {counts["failed"]} failed. '
          'plan shows each estimate while its definition is unchanged.')
    return 1 if failed else 0


def _extra_env(pairs):
    import re

    found = {}
    for pair in pairs:
        name, equals, value = pair.partition('=')
        if not equals or not re.fullmatch(r'[A-Za-z_][A-Za-z0-9_]*', name):
            raise UsageError(f'--env {pair!r} is not NAME=VALUE.')
        found[name] = value
    return found


_CONFIRMATION = ('Use an interactive terminal to confirm. Closed input declines the build. '
                 'Use --yes only if you have reviewed and are authorized to run this exact plan.')


def _ask(plan):
    print()
    sys.stdout.write('Build this? [y/N] ')
    sys.stdout.flush()
    answer = sys.stdin.readline()
    if not answer:
        print('Standard input ended before confirmation.', _CONFIRMATION, file=sys.stderr)
    if not sys.stdin.isatty():
        print()  # the answer was not echoed: end the question's line
    if answer.strip().lower() not in ('y', 'yes'):
        print('Nothing was built.')
        return False
    return True


def _build_event(kind, item):
    subject = f' {item["subject"]}' if item['subject'] else ''
    if kind == 'start':
        print(f'start  {item["reference"]}{subject}  run {item["run_id"]}', flush=True)
        return
    print(f'end    {item["reference"]}{subject}  run {item["run_id"]}  {item["state"]}  {_seconds(item["seconds"])}',
          flush=True)
    if item['problem']:
        for line in _wrapped(item['problem'], '       '):
            print(line)


def _count_above(arguments):
    try:
        return [dict(benchmark=name, subject=subject, metric=metric,
                     above=int(limit) if limit.lstrip('+-').isdecimal() else float(limit))
                for name, subject, metric, limit in arguments.count_above]
    except ValueError:
        raise UsageError('Use a finite number for the --count-above limit.') from None


def _evidence(project, arguments):
    from . import replay
    _json(replay.evidence(project, arguments.validation, arguments.final, trials=arguments.trial,
                          count_above=_count_above(arguments)))
    return 0


def _handoff(project, arguments):
    from . import replay
    fields = {key: getattr(arguments, key) for key in STUDY_NOTE['required'] if getattr(arguments, key) is not None}
    if arguments.view is not None:
        fields['view'] = _read_object(arguments.view, 'study view')
    review = None
    if arguments.review is not None:
        from . import schema_match
        from . import operations

        review = _read_object(arguments.review, 'handoff review')
        if not schema_match.validator(operations.HANDOFF_REVIEW).is_valid(review):
            raise UsageError('Use the private JSON from table --save-review or study_review from resume --json.')
    result = replay.handoff(project, arguments.validation, arguments.final, arguments.variable,
                            study=fields or None, note=arguments.note, review=review, trials=arguments.trial,
                            count_above=_count_above(arguments))
    print(result['markdown'], end='')
    return 0


def _local_runtime(project, binding, *, quiet=False):
    if binding is None:
        return None
    from . import environments
    name, separator, executable = binding.partition('=')
    if not separator or not name or not executable:
        raise UsageError('Use --connect ENVIRONMENT=INTERPRETER.')
    current = environments.ensure_connected(project, name, executable)
    if not quiet:
        print(f'Using {current["interpreter"]} for {current["reference"]}.')
    return current


def _read_receipt(path):
    from . import operations
    try:
        with open(path, 'rb') as source:
            return source.read(operations.RECEIPT_LIMIT + 1)
    except OSError as exc:
        raise UsageError(f'Cannot read the receipt. {exc.strerror}') from None


def _write_comparison(path, receipt, *, label='receipt'):
    """Publish complete bytes only, with no replacement even if another writer won the race."""
    import tempfile

    try:
        with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8', dir=os.path.dirname(os.path.abspath(path))) as out:
            json.dump(receipt, out, indent=2)
            out.write('\n')
            out.flush()
            os.fsync(out.fileno())
            os.link(out.name, path)
    except OSError as exc:
        raise UsageError(f'Cannot save the {label}. {exc.strerror}. Choose a new file and repeat the check.') from None


def _trial_selection(arguments):
    if arguments.review is not None:
        from . import schema_match
        from . import operations

        if arguments.run is not None or arguments.control is not None or arguments.save_review is not None:
            raise UsageError('Use --review alone to select a trial comparison.')
        review = _read_object(arguments.review, 'trial review')
        if not schema_match.validator(operations.TRIAL_REVIEW).is_valid(review):
            raise UsageError('Use the private JSON from --save-review for this project.')
        return dict(review=review)
    if not arguments.run:
        raise UsageError('Choose an original run ID, steps/NAME or --review FILE.')
    if arguments.save_review is not None:
        if arguments.build or arguments.receipt is not None:
            raise UsageError('Use --save-review for a preview, then --review FILE for the approved build.')
        if os.path.lexists(arguments.save_review):
            raise UsageError('Choose a new private review file. Existing files are never replaced.')
        if not folder_reader.allows_attachment(arguments.folder, arguments.save_review, private=True):
            raise UsageError('Keep the private review outside the project and Git.')
    return dict(run=arguments.run, control=arguments.control)


def _table_options(arguments, identity):
    options = {key: getattr(arguments, key) for key in ('case', 'offset', 'outcome')
               if getattr(arguments, key, None) is not None}
    if arguments.compare:
        keys = (identity, 'output', 'key', 'truth', 'prediction', 'baseline')
        options['compare'] = dict(zip(keys, arguments.compare, strict=True))
    conditions = [dict(column=column, value=value) for column, value in getattr(arguments, 'where', None) or ()]
    conditions.extend(dict(column=left, different_from=right)
                      for left, right in getattr(arguments, 'different', None) or ())
    if conditions:
        if options.keys() & {'compare', 'case', 'outcome'} or getattr(arguments, 'save_review', None) is not None:
            raise UsageError('Use --where and --different on one CSV without pairing or saving a review.')
        options['where'] = conditions
    return options


def _replay_table(arguments):
    options = _table_options(arguments, 'target')
    if arguments.view:
        if arguments.table or options.keys() - {'offset'} or options.get('offset', 0) < 0:
            raise UsageError('Use --view alone or with a nonnegative --offset. Omit manual table options.')
        return dict(saved=arguments.view, **options)
    if not arguments.table:
        if options:
            raise UsageError('Choose --table STEP OUTPUT before comparing or filtering a replay.')
        return None
    from . import schema_match
    from . import operations

    table = dict(target=arguments.table[0], output=arguments.table[1], **options)
    if not schema_match.validator(operations.REPLAY_TABLE).is_valid(table):
        raise UsageError('Check table names and offset. Use --compare for case or outcome filters.')
    return table


def _positional_path(path):
    # A relative ./ protects an option-like operand without moving later flags.
    return './' + path if path.startswith('-') else path


def _resume_command(folder, receipt):
    return ['tu', 'resume', _positional_path(folder), _positional_path(receipt)]


def _receipt_preview(arguments, *, final=False, stream=None):
    import shlex

    paths = [arguments.folder, arguments.receipt]
    if not all(path.isprintable() for path in paths):
        print('Use printable paths for a copyable preview.', file=stream)
        return
    command = _resume_command(*paths)
    if final:
        print('For authorized replication of the frozen result, preview all declared targets.', file=stream)
        command.append('--include-final')
    print(shlex.join(command), file=stream)


def _print_counts(result):
    from . import receipt_review
    for check in result.get('count_checks', ()):
        total = check['measured']
        suffix = f" · measured {total['count']}/{total['cases']}" if total else ''
        print('Count', check['state'], '·', receipt_review.count_line(check['recorded']) + suffix)


def _print_comparison(result, arguments, *, trials=False):
    coverage = result['coverage']
    print('File comparison', result['state'], '· Validation', coverage['validation'], '· Final', coverage['final'])
    if check := result.get('receipt_check'):
        if check['all_files_matched']:
            print('All declared files matched under the receipt comparison rules.')
        elif coverage['final'] == 'omitted':
            print('Partial replay. Validation alone cannot confirm the frozen final result.')
        if 'matched_observation_rows' in check:
            print(_plural(check['matched_observation_rows'], 'observation row'),
                  'matched in the selected results, including any unavailable entries.')
            print('For analysis, preview with --json --observations to get these rows in files[].values (2 MiB).')
        print('Selected input fingerprint matched · committed definitions and tracked sources · SHA-256',
              check['inputs_sha256'])
        print('The fingerprint alone cannot verify prior runs or local data on disk.')
    _print_counts(result)
    for ref, match in result.get('trial_matches', {}).items():
        print('Author recorded matching files for', ref, '· trial', match['trial'], '· Git run', match['run'])
        print('  Original trial files remain private. Replay checks the committed outputs.')
    if coverage['final'] == 'omitted':
        print('Final targets left unchecked:', ', '.join(result['final']))
        if not trials and not arguments.from_plan and arguments.followup is None and result['state'] == 'matched':
            _receipt_preview(arguments, final=True)
    elif coverage['final'] == 'undeclared':
        print('This comparison covers validation only. No final targets were declared.')
    if result['state'] == 'needs-build':
        print('No files compared. Review the plan before building.')
        if not trials:
            print('To check earlier local runs, find plan_id in tu runs PROJECT --json and use resume --from-plan ID.')
        return
    print('Check the scientific claim separately.')
    if not trials:
        print('A file match alone cannot establish independent reproduction.')
    if inputs := result.get('shared_inputs'):
        print('Inputs across selected runs ·', inputs['description'])
        files = {f['run']: f for f in result['files']}
        for item in inputs['shared']:
            label = '  Selected result used as input ·' if item.get('selected') else ' '
            print(label, item['reference'], '· run', item['run'])
            for use in item['consumers']:
                f = files[use['run']]
                print('   ', f['target'], f['subject'] or '-', '· run', f['run'], '· input depth', use['depth'])
        for run in inputs['without_inputs']:
            f = files[run]
            print('  No recorded input runs ·', f['target'], f['subject'] or '-', '· run', run)
    for row in result.get('input_history', ()):
        print('Input history', row['target'], row['subject'] or '-', '· local', row['run'], '· cited', row['cited_run'])
        print(' ', row['description'])
        for shared in row['shared']:
            print('   ', shared['reference'], '· run', shared['run'],
                  '· input depth (local, cited)', shared['selected_depth'], shared['cited_depth'])
    if any(item['comparison'] == 'observations' for item in result['files']):
        print('Observations compare normalized JSON excluding commit and produced at the top level.')
    sources = {'receipt': 'Receipt', 'working-files': 'Working files', 'git': 'Original Git'}
    for item in result['files']:
        original = item['original']
        method = 'Observations' if item['comparison'] == 'observations' else 'File bytes'
        print(item['state'], item['target'], item['subject'] or '-', item['name'], '·', method)
        producer = sources[original['source']] + ' run ' + original['run']
        if original['commit']:
            producer += ' at ' + original['commit']
        if identity := item.get('producer'):
            print('  Cited run · rechecking the recorded output' if identity == 'cited-run'
                  else '  Different run · check shared inputs before claiming independence')
        print('  ' + producer)
        if original['path']:
            print('   ', original['path'])
        print('  Local Git run', item['run'], 'at', item['commit'])
        print('   ', item['path'])
        if item['state'] == 'matched':
            print('  Same SHA-256', item['sha256'])
        else:
            print('  Expected SHA-256', item['expected'])
            print('  Local SHA-256', item['sha256'])


def _comparison(arguments, dsn):
    from . import builds, replay

    trials = arguments.command == 'check-trials'
    selection = _trial_selection(arguments) if trials else None
    table = None if trials else _replay_table(arguments)
    if not trials and arguments.report and arguments.build:
        raise UsageError('Use --report for inspection only. Review the receipt separately before building.')
    if not trials and arguments.observations and not arguments.json:
        raise UsageError('Use --observations with --json for inspection only.')
    if not trials and arguments.from_plan and arguments.build:
        raise UsageError('Historical inspection cannot build. Remove --build to compare earlier files.')
    if trials and arguments.cite_trials and not (arguments.receipt or arguments.json):
        raise UsageError('Choose --receipt FILE or --json for the trial citations.')
    if trials and arguments.receipt is not None:
        if os.path.lexists(arguments.receipt):
            raise UsageError('Choose a new receipt file. Existing files are never replaced.')
        if not folder_reader.allows_attachment(arguments.folder, arguments.receipt):
            raise UsageError('Save the receipt outside the project folder or under its notes/ directory.')
    if arguments.json and arguments.build:
        raise UsageError('Use --json for inspection or --build for an interactive replay.')
    if not arguments.build and (arguments.env or arguments.yes or arguments.connect is not None):
        if trials:
            raise UsageError('Preview with tu check-trials PROJECT RUN [--control RUN]. '
                             'Use --yes, --env and --connect only with --build.')
        raise UsageError('For a preview use tu resume PROJECT RECEIPT with optional --include-final or --json. '
                         'Use --yes, --env and --connect only with --build.')
    extra_env = _extra_env(arguments.env)
    receipt = None if trials else _read_receipt(arguments.receipt)

    def inspect(binding=None, *, selected=None):
        with builds.opened(arguments.folder, dsn, wait=OPEN_WAIT_SECONDS) as project:
            if trials:
                return replay.check_trials(project, **selected, cite_trials=arguments.cite_trials,
                                           connect=lambda: _local_runtime(project, binding))
            return replay.resume(project, receipt, arguments.include_final, followup=arguments.followup, table=table,
                                 from_plans=arguments.from_plan, observations=arguments.observations, report=arguments.report,
                                 connect=(lambda: _local_runtime(project, binding)) if binding is not None else None)

    result = inspect(arguments.connect, selected=selection)
    if trials and arguments.save_review is not None:
        _write_comparison(arguments.save_review, result['review'], label='trial review')
    if arguments.json:
        _json(result)
    else:
        made = result['plan']
        if 'citation' in result:
            print('Follow-up', arguments.followup, '·', result['citation']['path'], '· author interpretation unchecked')
        if trials:
            if arguments.save_review is not None:
                import shlex
                print('Private review saved. To build later, add any required --env options to this command.')
                print(shlex.join(['tu', 'check-trials', _positional_path(arguments.folder),
                                  '--review', _positional_path(arguments.save_review), '--build']))
            for note in result['notes']:
                print(note)
            for original in result['trials']:
                role = 'Control' if original['run'] == result['review'].get('control') else 'Selected'
                print(role, original['target'], 'original run', original['run'],
                      'extra variables', json.dumps(original['variables']))
        if result['coverage']['final'] not in ('omitted', 'undeclared'):
            print('Including frozen final steps.')
        else:
            print('Validation only.')
        for line in _plan_lines(made, local_preview=not arguments.build):
            print(line.rstrip())
        if arguments.build and result['state'] == 'matched' and extra_env:
            from . import local_inputs
            local_inputs.verify_selection(made['steps'], extra_env)
        if arguments.build and result['state'] == 'needs-build':
            done = builds.execute(arguments.folder, made, confirm=(lambda _: True) if arguments.yes else _ask,
                                  extra_env=extra_env, dsn=dsn, on_event=_build_event)
            if not done['ok']:
                return 1
            result = inspect(selected=dict(review=result['review']) if trials else None)
        _print_comparison(result, arguments, trials=trials)
        if not trials and not arguments.from_plan and result['state'] in ('matched', 'needs-build'):
            validation = result['validation'] if result['state'] == 'matched' else ()
            for line in replay.extension_advice(validation):
                print(line)
            if any(ref.startswith('steps/') for ref in validation):
                print('For CSV comparisons, tu table accepts steps/name on either side for the current product.')
        for report in result['assessments']:
            _print_assessment(report, with_receipt=True)
        if page := result.get('table') or result.get('decision', {}).get('page'):
            source = page['source']
            print('Matched CSV', source['reference'], source['output'], 'run', source['run'])
            print('The file bytes match. Your choice of columns and interpretation remain exploratory.')
            if control := page['baseline']:
                print('Control CSV', control['reference'], control['output'], 'run', control['run'])
                summary = page['summary']
                print('Columns', json.dumps(summary['columns']))
                print('All paired rows', summary['matched'], '· Control errors', summary['baseline_errors'],
                      '· Selected errors', summary['selected_errors'])
                print('Outcomes before filtering', json.dumps(page['counts']))
            if 'study' in result:
                view = result['study']['view']
                if page.get('controls'):
                    print('Controls before filtering · author criteria')
                    for item in page['controls']:
                        print(' ', item['description'])
                if 'outcome' in view:
                    print('Showing', view['outcome'], '·', page['total'], 'rows')
                display = page.get('display', page)
                # CSV text can contain terminal control sequences and embedded newlines.
                _columns([[json.dumps(cell) for cell in row] for row in [display['columns'], *display['rows']]])
            else:
                print(json.dumps(page['columns']))
                for row in page['rows']:
                    print(json.dumps(row))
            if page['next'] is not None:
                print('Repeat with --offset', page['next'], 'for more rows.')
    if trials and arguments.receipt is not None:
        if result['receipt'] is None:
            return 1
        _write_comparison(arguments.receipt, result['receipt'])
    checks = result.get('count_checks', ())
    if not trials and arguments.require_final_match:
        coverage = result['coverage']
        return int(not (result['state'] == 'matched' and result['final']
                        and coverage['validation'] == coverage['final'] == 'matched'
                        and result.get('receipt_check', {}).get('all_files_matched') is True
                        and all(check['state'] == 'matched' for check in checks)))
    conflict = any(check['state'] == 'different' for check in checks)
    return int(conflict or result['state'] == 'different' or (arguments.build and result['state'] != 'matched'))


def _build_selection(arguments):
    if arguments.json and not arguments.yes:
        raise UsageError('Review with tu plan first, then pass --yes with build --json to confirm execution.')
    if arguments.review is None:
        if not arguments.targets and not arguments.all and not arguments.eligible:
            raise UsageError('Name at least one definition to build, or pass --all, --eligible or --review FILE.')
        return None
    if (arguments.targets or arguments.all or arguments.eligible or arguments.recover or arguments.scratch
            or arguments.continue_from or arguments.parent_commit is not None):
        raise UsageError('Use --review alone to select a committed build.')
    from . import schema_match
    from . import operations

    choice = _read_object(arguments.review, 'build review')
    if not schema_match.validator(operations.BUILD_REVIEW).is_valid(choice):
        raise UsageError('Use the private JSON from plan --save-review.')
    return choice


def _build(arguments, dsn):
    from . import builds, plan, store

    choice = _build_selection(arguments)
    extra_env = _extra_env(arguments.env)
    project = store.open_project(arguments.folder, rebind=arguments.rebind, on_conflict=arguments.on_conflict,
                                 dsn=dsn)
    try:
        if choice is None:
            selection = _plan_options(project, arguments)
        else:
            if choice['project'] != project.project_id:
                raise UsageError('This build review belongs to another project.')
            selection = dict(targets=choice['targets'], every=choice['every'], recover=choice['recover'],
                             expected=choice['review'], targets_only=arguments.targets_only,
                             continuation=choice.get('continuation'))
        current = _local_runtime(project, arguments.connect, quiet=arguments.json)
        made = plan.review(project, **selection, working_files=arguments.scratch, runtime=current, extra_env=extra_env)
        if choice is not None and choice['targets'] != made['targets']:
            raise UsageError('The resolved targets differ. Save a fresh plan before building.')
    finally:
        project.close()
    if not arguments.json:
        for line in _plan_lines(made):
            print(line.rstrip())
        if arguments.checkpoint_on_interrupt:
            print('Ctrl+C gives a registered trainer up to 10 seconds to checkpoint. Press again to stop immediately.')
        if arguments.recipe_jobs > 1:
            print(f'Up to {arguments.recipe_jobs} CPU recipes at once. Allow memory and threads for each. '
                  'Use separate output directories. GPU commands stay sequential.')
        if arguments.evaluation_jobs > 1:
            print(f'Up to {arguments.evaluation_jobs} CPU evaluations at once. Allow memory and threads for each. '
                  'GPU commands stay sequential.')
    nothing = made['counts']['build'] == 0
    confirm = (lambda _plan: True) if arguments.yes or nothing else _ask
    done = builds.execute(arguments.folder, made, confirm=confirm, extra_env=extra_env, scratch=arguments.scratch,
                          dsn=dsn, on_event=None if arguments.json else _build_event,
                          evaluation_jobs=arguments.evaluation_jobs, recipe_jobs=arguments.recipe_jobs,
                          checkpoint_on_interrupt=arguments.checkpoint_on_interrupt, with_products=arguments.json)
    if not done['confirmed']:
        return 1
    if arguments.json:
        # Keep trainer text, launch arguments and environment values out of this local result.
        steps = [{key: row.get(key) for key in ('reference', 'subject', 'run_id', 'state', 'seconds')}
                 for row in done['steps']]
        products = done.get('products', [])
        exploratory = arguments.scratch or any(row['scratch'] or row['adopted'] for row in products)
        result = dict(format='tuldok_build_result_v1', project=project.project_id, plan_id=done['plan_id'],
                      targets=made['targets'], scratch=arguments.scratch, ok=done['ok'], steps=steps,
                      skipped=done['skipped'], exploratory=exploratory, products=products)
        if made.get('sweep'):
            result['sweep_run'] = done.get('sweep_run')
        print(json.dumps(result, default=str, allow_nan=False))
        return 0 if done['ok'] else 1
    if done.get('sweep_run'):
        import shlex
        # A finished schedule can include failed, cancelled and reused fits.
        print('Sweep finished.' if done['ok'] else 'Sweep stopped.')
        print('Inspect trials with', shlex.join(['tu', 'sweep', _positional_path(arguments.folder),
                                                made['sweep'], '--run', done['sweep_run']]))
        return 0 if done['ok'] else 1
    ran = len(done['steps'])
    if done['ok']:
        benchmarks = [ref for ref in made['targets'] if ref.startswith('benchmarks/')]
        if benchmarks and not arguments.scratch:
            if plan.reuses_exploratory_work(made):
                import shlex
                folder = _positional_path(arguments.folder) if arguments.folder.isprintable() else 'PROJECT'
                print('Keep these exploratory outputs privately with',
                      shlex.join(['tu', 'products', folder, '--save-to', 'NEW_DIRECTORY']))
                print('Verified evidence may require retraining. Preview the work before spending compute with',
                      shlex.join(['tu', 'plan', folder, *benchmarks, '--recover']))
            else:
                print('Use tu handoff to let others verify every unrounded observation and measured count in HANDOFF.md. '
                      'Select --validation and any frozen --final targets. See tu handoff --help.')
        if nothing:
            print('Nothing was run: everything asked for is built.')
        else:
            print(f'Done: {_plural(ran, "run")} succeeded, {len(done["skipped"])} already built.')
        return 0
    if arguments.evaluation_jobs > 1 or arguments.recipe_jobs > 1:
        print('Build stopped. Check individual run outcomes before retrying.')
        return 1
    stopped = done['steps'][-1]['reference'] if done['steps'] else made['targets'][0]
    print(f'Stopped: {stopped} did not succeed; later steps were not run.')
    return 1


# ---------------------------------------------------------- build requests

def _request_targets(row):
    return ' '.join(row['targets']) + (' (all)' if row['every'] else '') if row['targets'] or row['every'] else '-'


def _read_decision(arguments):
    from . import v1

    if arguments.history or arguments.from_plan or arguments.against_plan or arguments.text:
        print('Use --check CHECKSUM with --text, --history or --from-plan ID.', file=sys.stderr)
        return 2
    if arguments.view or arguments.followup is not None or arguments.offset is not None:
        print('Use --check CHECKSUM with --view [--offset N] or --followup.', file=sys.stderr)
        return 2
    try:
        if arguments.protocol:
            if len(arguments.protocol) != 1:
                print('Choose one protocol filename.', file=sys.stderr)
                return 2
            record = v1.read_decision(arguments.folder, note=arguments.note, protocol=arguments.protocol[0])
        elif arguments.summary:
            from . import receipt_review
            record = receipt_review.discover(*v1._checkout(arguments.folder), note=arguments.note,
                                             include_handoff=arguments.note is None, summary_hints=True)
        else:
            record = v1.read_decision(arguments.folder, note=arguments.note)
    except v1.Error as exc:
        print(str(exc), file=sys.stderr)
        return 1
    if arguments.summary:
        _decision_summary(arguments.folder, record, listed_commit=record.get('commit'))
        if arguments.protocol:
            _protocol_summary(record)
    else:
        _json(record)
    return 0


def _print_study_checks(folder, studies, *, stream=None):
    import shlex
    for study in studies:
        command = ['tu', 'saved-case', _positional_path(folder), '--note', study['note'], '--check', study['check']]
        if study.get('view'):
            command.append('--view')
        print('Cited study · check separately', file=stream)
        print(shlex.join(command), file=stream)


def _protocol_summary(record):
    protocol = record['protocol']
    print(protocol['scope'])
    print('Delivery', record['commit'], '· notes/' + protocol['path'])
    print('Delivery protocol', protocol['sha256'])
    for commit, entry in protocol['history'].items():
        print('Cited commit', commit, '·', entry['state'], entry['sha256'] or '')
    for digest, text in protocol['versions'].items():
        print('Protocol', digest, json.dumps(text))


def _decision_summary(folder, record, *, listed_commit=None):
    """Render the unchecked note alone. Only the reader can choose a comparison to inspect."""
    import re
    import shlex
    from .case_notes import SAVED_PATH

    def print_check(decision):
        command = ['tu', 'saved-case', _positional_path(folder), '--note', record['path'], '--check', decision['checksum']]
        if decision.get('view'):
            command.append('--view')
        print('Check this decision as JSON, or use a preview below.')
        print(shlex.join(command))

    preview = _resume_command(folder, os.path.join(folder, 'notes', record['path']))
    if study := record.get('study'):
        print('Validation study · author interpretation unchecked')
        if listed_commit is not None:
            if (re.fullmatch(r'(?:[0-9a-f]{40}|[0-9a-f]{64})', listed_commit)
                    and folder.isprintable() and documents.is_name(record['path'])
                    and record['path'].endswith('.md')):
                command = shlex.join(['tu', 'note', '--revision', listed_commit, '--', folder, record['path']])
                if _stdout_exact(command):
                    print('Read this exact committed study without checking results:')
                    print(command)
            print('The decision check and validation preview below use the working-copy study.')
        for key in STUDY_NOTE['required']:
            print(key.replace('_', ' ').capitalize(), json.dumps(study[key]))
        for target, cited in study['cited_runs'].items():
            print('Cited run', json.dumps(target), cited['run'], 'at', cited['commit'])
        if problem := record.get('study_citation_problem'):
            print('Validation citation problem: ' + problem)
            print('Restore the original receipt before checking evidence or replaying this study.')
            print('With a private profile, inspect local run history (metadata only; no verification or build):')
            print(shlex.join(['tu', 'saved-case', _positional_path(folder), '--note', record['path'],
                              '--check', study['checksum'], '--history', '--text']))
            return
        for line in study.get('input_advice', ()):
            print(line)
        if view := study.get('view'):
            print('Exploratory CSV view on a match ·', json.dumps(view))
            preview.append('--view')
        else:
            print('File comparison only. This study has no saved CSV view.')
        option = 'replace --view with --history' if view else 'add --history'
        print(f'To see local dates and which runs the study cites, {option} in the check command. '
              'To verify a selection, add --from-plan ID to the original command.')
        print(f'To read the checked study, {"replace --view with" if view else "add"} --text. '
              'Use --history --text for local plans, or --from-plan FIRST --against-plan SECOND --text '
              'to compare two builds.')
        print_check(study)
        if record['path'] != SAVED_PATH:
            case = os.path.join(folder, 'notes', SAVED_PATH)
            print('If this answers the saved case, draft a separate copy for review.')
            print(shlex.join(['tu', 'case-followup', _positional_path(folder), _positional_path(case),
                              '--from-study', record['path'], '--check', study['checksum']]))
        print('Preview validation only ·', ', '.join(study['validation']))
        print(shlex.join(preview))
        return
    note = record['decision']
    if note is None and (handoff := record.get('handoff')):
        if 'text' in handoff:
            path = handoff.get('path', 'HANDOFF.md')
            print(path, '· Git', handoff['commit'], '· author report unchecked')
            if 'validation' in handoff:
                print('Declared validation ·', ', '.join(handoff['validation']))
                print('Declared final ·', ', '.join(handoff['final']) or 'none')
            if ('path' in handoff or handoff.get('split_code_root')) and re.fullmatch(
                    r'(?:[0-9a-f]{40}|[0-9a-f]{64})', handoff['commit']):
                print('Read the exact committed handoff in a shell from the repository root:')
                print('GIT_NO_REPLACE_OBJECTS=1 GIT_NO_LAZY_FETCH=1 '
                      + shlex.join(['git', '--no-pager', 'show', handoff['commit'] + ':' + path]))
                if 'path' not in handoff:
                    print('Use tu resume PROJECT HANDOFF.md --summary only to read a working-copy receipt.')
            print(handoff['text'][:1200])
            if len(handoff['text']) > 1200:
                print(f'Read the full {path} at this revision.')
        if 'problem' in handoff:
            print(handoff['problem'])
        return
    if note is None:
        print('No saved validation decision. Check the delivery commit for replay instructions such as REPLAY.md.')
        print('Replace RECEIPT with the file for your question. To read citations without a database, use')
        print(shlex.join([*_resume_command(folder, 'RECEIPT'), '--summary']))
        print('With a private profile, preview validation only with')
        print(shlex.join(_resume_command(folder, 'RECEIPT')))
        print('If the author shared proposals instead, list committed proposals at the exact delivery Git commit:')
        print(shlex.join(['tu', 'decision-proposal', 'list', '--revision', 'FULL_COMMIT', '--', folder]))
        return
    print('Recorded by the author · unchecked.')
    print_check(note)
    reports = note['followups']
    for number, entry in reversed(list(enumerate(reports, 1))):
        link = entry.get('comparison')
        print('Report', number, '·', link['path'] if link else 'no linked comparison')
        print('  Outcome', json.dumps(entry['outcome']))
        print('  Limitation', json.dumps(entry['limitation']))
        if number == len(reports):
            print('  Next question ·', json.dumps(entry['next_experiment']))
        if link:
            print(shlex.join([*preview, '--followup', str(number)]))
    _print_study_checks(folder, note['selection'].get('studies', ()))
    print('Original case ·', json.dumps(note['selection']['reasoning']))
    print('Limitation ·', json.dumps(note['selection']['limitation']))
    label = 'Original proposal' if reports else 'Next experiment'
    print(label, '·', json.dumps(note['selection']['next_experiment']))
    print(shlex.join(preview))


def _print_study_receipt(receipt):
    def counts(values):
        return ' · '.join(f'{key} {n}' for key, n in sorted(values.items()))

    print('Validation study ·', receipt['checksum'])
    if receipt['from_plans']:
        print('Selected plans ·', ' '.join(receipt['from_plans']))
    state = receipt['files_state']
    if state == 'needs-build':
        print('Validation incomplete · all files unchecked · steps to build', receipt['plan_counts']['build'])
        runs = receipt.get('pending_producers')
    else:
        print(f"Validation files · {receipt['file_count']} checked · {receipt['different_files']} different")
        print('Comparison method ·', counts(receipt['comparisons']))
        if state == 'matched':
            print('All validation files match under the recorded comparison methods.')
        runs = receipt['producers']

    if runs is None:
        print('Run identities unavailable in this check. Use --history to inspect local plans.')
    elif not runs:
        print('No available validation runs identified.')
    else:
        cited, other = runs.get('cited-run', 0), runs.get('different-run', 0)
        if cited and other:
            print(f'Available producers are mixed · {cited} cited and {other} different.')
        elif cited:
            print('All available validation runs are the original runs cited in the study ·', cited)
        else:
            print('All available validation runs differ from those cited in the study ·', other)
    for key, label in (('count_checks', 'Recorded counts'), ('reproduction', 'Reproduction'),
                       ('objectives', 'Objectives'), ('input_history', 'Input history')):
        if receipt[key]:
            print(label, '·', counts(receipt[key]))
    if shared := receipt.get('shared_inputs'):
        print('Shared input runs ·', shared['state'], '·', shared['count'])
        if shared.get('selected_sources'):
            print('Selected results also used as inputs ·', shared['selected_sources'])
    print('File checks alone cannot establish scientific success or independent replication.')
    print('Full report SHA-256 ·', receipt['report_sha256'])


def _print_history(result):
    if 'history' in result:
        print('Local validation plans · files unchecked')
        for plan in result['history']:
            print('Plan', plan['plan_id'], '· Git', plan['commit'], '·', plan['finished_at'])
            for row in plan['runs']:
                print(' ', row['reference'], row['subject'] or '-', row['run'], row['producer'])
        if not result['history']:
            print('No successful committed builds for this study in this store.')
        return
    study = result['study']
    pair = study['pair']
    print('Validation only ·', 'Selections agree' if pair['agree'] else 'Selections differ')
    print('File agreement alone cannot establish independent reproduction.')
    for key in ('first', 'second'):
        side = pair[key]
        print(key.capitalize(), '· plans', *side['plans'], '· receipt', side['state'])
        _print_counts(side)
        for report in side['assessments']:
            _print_assessment(report, with_receipt=True)
    for item in pair['files']:
        print(item['target'], item['subject'] or '-', item['name'], '·', item['comparison'],
              'agree' if item['agree'] else 'differ')
        print('  Receipt SHA-256', item['expected'])
        for key in ('first', 'second'):
            row = item[key]
            print(' ', key.capitalize(), row['run'], row['producer'], '· Git', row['commit'])
            print('   ', row['state'], '· SHA-256', row['sha256'])
        if item['first']['run'] == item['second']['run']:
            print('  Both selections use the same run.')
    for row in pair['inputs']:
        print(row['target'], row['subject'] or '-', '·', row['description'])
        for shared in row['shared']:
            print(' ', shared['reference'], shared['run'], '· input depth (first, second)',
                  shared['first_depth'], shared['second_depth'])
    if not pair['first']['assessments']:
        print('No scientific objective was assessed.')
    print('Author interpretation unchecked ·', json.dumps(study['outcome']))
    print('Limitation ·', json.dumps(study['limitation']))


def _inspection(arguments, dsn):
    from . import v1

    keeping = arguments.command == 'case-variant' and arguments.keep is not None
    with v1.Project(arguments.folder, dsn=dsn, edit=keeping) as client:
        if arguments.command == 'figure':
            _json(client.figure(arguments.run, arguments.output, sha256=arguments.sha256))
            return 0
        if arguments.command == 'saved-case':
            if arguments.text and not (arguments.history or arguments.against_plan):
                if arguments.view or arguments.offset is not None or arguments.followup is not None:
                    raise UsageError('Omit --text to request a CSV view or follow-up.')
                result = client.saved_case(note=arguments.note, check=arguments.check,
                                           from_plans=arguments.from_plan, receipt_only=True)
                _print_study_receipt(result['receipt'])
                return 0
            result = client.saved_case(note=arguments.note, check=arguments.check, followup=arguments.followup,
                                       view=arguments.view or None, offset=arguments.offset, history=arguments.history,
                                       from_plans=arguments.from_plan, against_plans=arguments.against_plan,
                                       receipt_only=arguments.receipt_only or None)
            if arguments.text:
                _print_history(result)
            else:
                _json(result)
            return 0
        if arguments.command in ('open-case-note', 'case-variant', 'case-followup', 'case-link'):
            try:
                text = _read_receipt(arguments.receipt).decode('utf-8')
            except UnicodeError:
                raise UsageError('Choose a UTF-8 Markdown case note.') from None
            if arguments.command == 'case-link':
                print(client.case_link(text, arguments.followup, arguments.path)['markdown'], end='')
            elif arguments.command == 'case-followup':
                print(client.case_followup(text, outcome=arguments.outcome, evidence=arguments.evidence,
                                           limitation=arguments.limitation, next_experiment=arguments.next_experiment,
                                           comparison=arguments.comparison), end='')
            elif arguments.command == 'case-variant':
                try:
                    command = json.loads(arguments.argv)
                except (ValueError, RecursionError):
                    raise UsageError('Use --argv with a JSON array of strings.') from None
                _json(client.case_variant(text, arguments.reference, question=arguments.question,
                                          command=command, review=arguments.keep))
            else:
                _json(client.open_case_note(text))
            return 0
        options = _table_options(arguments, 'run')
        if arguments.command == 'case-note':
            if arguments.cite_study:
                options['studies'] = [dict(note=name, check=check) for name, check in arguments.cite_study]
            print(client.case_note(arguments.run, arguments.output, **options, reasoning=arguments.reasoning,
                                   limitation=arguments.limitation, next_experiment=arguments.next_experiment), end='')
        else:
            for key in ('columns', 'percent', 'include', 'limit'):
                if getattr(arguments, key) is not None:
                    options[key] = getattr(arguments, key)
            if arguments.controls is not None:
                options['controls'] = _read_object(arguments.controls, 'study controls')
            if arguments.save_review is not None:
                options['review'] = True
            elif any(key in options for key in ('columns', 'percent', 'include', 'controls')):
                raise UsageError('Use --save-review FILE with study columns, controls or extra targets.')
            page = client.table(arguments.run, arguments.output, **options)
            if arguments.save_review is not None:
                _write_comparison(arguments.save_review, page['review'], label='table review')
            _json(page)
    return 0


def _print_request_preview(shown):
    if shown.get('preview_problem'):
        print(shown['preview_problem'])
    elif shown.get('preview'):
        for line in _plan_lines(shown['preview']):
            print(line.rstrip())


def _inspect_case(arguments, dsn):
    from . import v1

    selection = _read_object(arguments.selection, 'case selection')
    with v1.Project(arguments.folder, dsn=dsn) as client:
        result = client.inspect_case(selection)
    if arguments.json:
        _json(result)
        return 0
    row, = result['rows']
    print(selection['benchmark'], row['case'], row['group'], selection['metric'])
    for key, source, field in [('subject', result, 'value'), ('baseline', result.get('comparison'), 'baseline')]:
        if source is None:
            continue
        producer = source['lineage'][0]
        print(selection[key], row[field], 'run', producer['run'], 'commit', producer['commit'])
        if source['trace']:
            for item in source['trace']:
                print('  step', item.get('step'), 'reference', item['target'], 'prediction', item['prediction'])
        else:
            print(' ', source.get('trace_reason') or source.get('reason'))
    return 0


def _request_status(arguments, dsn):
    from . import build_requests, v1
    from .store import PROJECT_ID

    # Resolve the trusted local manifest only; Project construction would sync definitions.
    _, project_id = v1._checkout(arguments.folder)
    if not isinstance(project_id, str) or not PROJECT_ID.fullmatch(project_id):
        raise v1.Error('Choose a project with an exact project ID in tuldok.json.', 'invalid')
    shown = build_requests.status(project_id, arguments.request, dsn=dsn)
    if arguments.json:
        print(json.dumps(shown, ensure_ascii=True, allow_nan=False))
    else:
        print(shown['id'], shown['state'], 'in project', shown['project_id'])
        if shown['cancel_requested']:
            print('Cancellation requested.')
        for run in shown['runs']:
            print('  ', run['id'], run['state'], 'exit status',
                  run['exit_status'] if run['exit_status'] is not None else '-')
        if shown['runs_truncated']:
            print('Only the newest 32 runs are shown.')
    return 0


def _pending_committed_preview(shown):
    """Whether this existing review needs the human-only checkout scope note."""
    import re

    if (shown['state'] != 'awaiting-approval' or shown.get('ended') is True
            or shown.get('scratch') is not False or shown.get('preview_problem', False) is not None):
        return False
    covers, preview = shown.get('covers'), shown.get('preview')
    if (not isinstance(covers, dict) or covers.get('scratch') is not False
            or not isinstance(preview, dict) or preview.get('scratch', False) is not False):
        return False
    revision, counts = covers.get('commit'), preview.get('counts')
    count = counts.get('build') if isinstance(counts, dict) else None
    if (type(count) is not int or count <= 0 or not isinstance(revision, str)
            or re.fullmatch(r'(?:[0-9a-f]{40}|[0-9a-f]{64})', revision) is None):
        return False
    notes, steps, covered = preview.get('notes'), preview.get('steps'), covers.get('steps')
    if (not isinstance(notes, list) or not all(isinstance(note, str) for note in notes)
            or not isinstance(steps, list) or not all(isinstance(step, dict) for step in steps)
            or not isinstance(covered, list) or not all(isinstance(step, dict) for step in covered)):
        return False
    from .plan import ACTIONS

    if set(counts) != set(ACTIONS) or any(type(value) is not int or value < 0 for value in counts.values()):
        return False
    actual = dict.fromkeys(ACTIONS, 0)
    seen, planned = set(), []
    for step in steps:
        action, reference = step.get('action'), step.get('reference')
        if action not in ACTIONS or not documents.parse_reference(reference) or reference in seen:
            return False
        seen.add(reference)
        actual[action] += 1
        if action == 'build':
            planned.append(reference)
    return actual == counts and planned == [step.get('reference') for step in covered]


def _request(arguments, dsn):
    from . import v1

    if arguments.experiment:
        shown = v1.review_request(arguments.folder, arguments.request, dsn=dsn)
    else:
        with v1.Project(arguments.folder, dsn=dsn) as client:
            if arguments.wait is None:
                shown = client.status(arguments.request, preview=arguments.preview)
            else:
                shown = client.wait(arguments.request, seconds=arguments.wait)
    if arguments.json:
        _json(shown)
        return 0
    print(shown['id'], shown['state'], _request_targets(shown))
    _print_request_preview(shown)
    if (arguments.preview or arguments.experiment) and _pending_committed_preview(shown):
        print('This preview does not confirm that the selected code paths are clean. '
              'Tuldok checks them before starting a committed build.')
    if experiment := shown.get('experiment'):
        print('Committed experiment at', experiment['commit'], '· review imports separately')
        if 'problem' in experiment:
            print(experiment['problem'])
        for file in experiment.get('files', {}).values():
            print(file['path'])
            print(file.get('text', file.get('problem')))
    if shown.get('ended') is False:
        print('Still pending. Check the same request again.')
    if shown['cancel_requested']:
        print('Cancellation requested.')
    if shown['problem']:
        print(shown['problem'])
    if shown['recovery']:
        print(shown['recovery']['message'])
        if shown['recovery']['run']:
            print('Inspect run', shown['recovery']['run'])
    for run in shown['runs']:
        print('  ', run['id'], run['state'], run['reference'])
    return 0


def _requests(project, arguments):
    from . import build_requests

    rows = build_requests.listing(project, limit=500)
    if arguments.json:
        _json(rows)
        return 0
    if not rows:
        print('No build has been requested.')
        return 0
    _columns([('request', 'state', 'asked', 'by', 'targets'),
              *((row['id'], row['state'], _when(row['requested_at']), row['requested_by'].get('label') or '-',
                 _request_targets(row)) for row in rows)])
    return 0


def _covers_lines(shown):
    covers = shown['covers']
    asker = shown['requested_by']
    code = ('the code root as it is (scratch)' if covers['scratch'] else
            f'commit {covers["commit"][:12]}' if covers['commit'] else 'no commit (the code root is not in Git)')
    lines = [f'Build request {shown["id"]}, {shown["state"]}',
             f'asked by {asker.get("label") or "-"} ({asker.get("kind")}) at {_moment(shown["requested_at"])}',
             f'targets: {_request_targets(shown)}', f'code: {code}', '',
             f'It builds {_plural(len(covers["steps"]), "step")}, in this order:']
    for step in covers['steps']:
        lines.append(f'  {step["reference"]}' + (f'  subjects {", ".join(step["subjects"])}' if step['subjects'] else ''))
    lines.append(f'and holds to the text of {_plural(len(covers["definitions"]), "definition")}: if any of them or '
                 'the commit changes, it is not run.')
    return lines


def _record(project, operation, target, outcome, detail=''):
    from . import activity

    activity.record(project._connection, project.schema, COMMAND_LINE, operation, target, outcome, detail)


def _decided(arguments, dsn, operation, decide, *, record_done=True):
    """Run decide(project) with the project open for a moment, writing the activity row of section 5.

    A refusal is always recorded; success only with record_done (approve
    reads the request first, and records once, when it approves).
    """
    from . import builds
    from .store import ProjectError

    with builds.opened(arguments.folder, dsn, rebind=arguments.rebind, on_conflict=arguments.on_conflict) as project:
        try:
            done = decide(project)
        except ProjectError as exc:
            _record(project, operation, arguments.request, exc.code, str(exc))
            raise
        if record_done:
            _record(project, operation, arguments.request, 'done')
    return done


def _approve(arguments, dsn):
    from . import build_requests

    shown = _decided(arguments, dsn, 'approve_build', lambda project: build_requests.show(
        project, arguments.request, preview=not arguments.yes), record_done=False)
    for line in _covers_lines(shown):
        print(line)
    if shown['state'] == 'awaiting-approval' and not arguments.yes:
        _print_request_preview(shown)
        problem = shown.get('preview_problem')
        if 'preview' in shown and shown['preview'] is None and isinstance(problem, str) and problem.strip():
            raise UsageError('No approval was attempted. Review a fresh plan for the recorded scope '
                             'before deciding whether to request work.')
        print()
        sys.stdout.write('Approve this? [y/N] ')
        sys.stdout.flush()
        answer = sys.stdin.readline().strip().lower()
        if not sys.stdin.isatty():
            print()
        if answer not in ('y', 'yes'):
            print('Nothing was approved.')
            return 1
    done = _decided(arguments, dsn, 'approve_build',
                    lambda project: build_requests.approve(project, shown['id'], actor=COMMAND_LINE))
    print(f'Approved: request {done["id"]} is queued. The app serving this folder runs it; '
          'the approval expires after an hour.')
    return 0


def _decline(arguments, dsn):
    from . import build_requests

    if len(arguments.reason) > REASON_CHARACTERS:
        raise UsageError(f'--reason is {len(arguments.reason)} characters long; at most {REASON_CHARACTERS} are kept.')
    done = _decided(arguments, dsn, 'decline_build',
                    lambda project: build_requests.decline(project, arguments.request, actor=COMMAND_LINE,
                                                           reason=arguments.reason))
    print(f'Declined: request {done["id"]}.')
    return 0


# ------------------------------------------------------------ environments

def _when(value):
    return '-' if value is None else value.astimezone().strftime('%Y-%m-%d %H:%M')


def _cuda_label(cuda, prefix):
    version = cuda.get('version') or '?'
    label = f'JAX ({version})' if cuda.get('backend') == 'jax' else f'{prefix} {version}'
    return f'{label} on {cuda.get("device") or "an unnamed device"}'


def _found_lines(shown):
    """What the last check saw, one short line each: Python, each package, and CUDA when it was looked at."""
    found = shown['found']
    if not found:
        return []
    lines = [f'python {found.get("python")} (asks {shown["python"]})']
    for name, asked in shown['packages'].items():
        installed = (found.get('packages') or {}).get(name)
        lines.append(f'{name} {installed or "not installed"}' + ('' if installed == asked else f' (asks {asked})'))
    cuda = found.get('cuda')
    if isinstance(cuda, dict):
        if cuda.get('available'):
            lines.append(_cuda_label(cuda, 'cuda'))
        else:
            lines.append('cuda not available')
        if cuda.get('driver'):
            lines.append(f'driver: {cuda["driver"]}')
    return lines


def _environment_lines(shown):
    """One environment for a person: a header row, then what was found and why it is not ready."""
    lines = []
    if shown['state'] == 'not-set-up':
        how = 'run set-up or connect an interpreter' if shown['installable'] else 'connect an interpreter'
        lines.append(f'not set up on this machine; {how}')
    else:
        lines += _found_lines(shown)
        lines += [f'problem: {problem}' for problem in shown['problems']]
    return lines


def _environment_header(shown):
    return (shown['reference'], shown['state'], shown['origin'] or '-', _when(shown['checked_at']),
            shown['interpreter'] or '-')


def _show_environments(shown_list):
    rows = [('environment', 'state', 'origin', 'last check', 'interpreter')]
    rows += [_environment_header(shown) for shown in shown_list]
    widths = [max(len(str(row[index])) for row in rows) for index in range(4)]
    for index, row in enumerate(rows):
        print(('  '.join(str(cell).ljust(widths[column]) for column, cell in enumerate(row[:4])) + '  ' + row[4]).rstrip())
        if index:
            for line in _environment_lines(shown_list[index - 1]):
                print('    ' + line)


def _environments(project, arguments):
    from . import environments

    shown = environments.listing(project)
    if arguments.json:
        _json(shown)
        return 0
    if not shown:
        print('The project defines no environment.')
        return 0
    _show_environments(shown)
    ready = sum(item['state'] == 'ready' for item in shown)
    print()
    print(f'{ready} of {_plural(len(shown), "environment")} ready on this machine.')
    return 0


def _checked_line(shown):
    if shown['ok']:
        return f'{shown["reference"]} is ready: the check passed.'
    return (f'{shown["reference"]} is failing: the check found '
            f'{_plural(len(shown["problems"]), "problem")}.')


def _connect(project, arguments):
    from . import environments

    shown = environments.connect(project, arguments.environment, arguments.interpreter)
    if arguments.json:
        _json(shown)
    else:
        print(f'Recorded {shown["interpreter"]} for {shown["reference"]}.')
        print(_checked_line(shown))
        for line in _environment_lines(shown):
            print('  ' + line)
    return 0 if shown['ok'] else 1


def _check_environment(project, arguments):
    from . import environments

    names = arguments.environments or environments.recorded(project)
    checked = [environments.check(project, reference) for reference in names]
    if arguments.json:
        _json(checked)
    elif not checked:
        print('No environment is recorded on this machine; connect an interpreter or run set-up first.')
    else:
        for index, shown in enumerate(checked):
            if index:
                print()
            print(_checked_line(shown))
            for line in _environment_lines(shown):
                print('  ' + line)
    return 0 if all(shown['ok'] for shown in checked) else 1


def _set_up(project, arguments):
    import shlex

    from . import environments

    done = environments.set_up(project, arguments.environment, dry_run=arguments.dry_run, replace=arguments.replace,
                               compile_bytecode=arguments.compile_bytecode)
    if arguments.json:
        _json(done)
        return 0 if done['dry_run'] or done['ok'] else 1
    if done['dry_run']:
        print(f'Would set up {done["reference"]} by running, in {done["cwd"]}:')
        for command in done['commands']:
            print(shlex.join(command))
        if done['replaces']:
            print(f'after removing the existing {done["target"]}.')
        _columns([('target', done['target']), ('log', done['log'])])
        print('Nothing was run.')
        return 0
    print(f'Installed {done["reference"]} in {done["target"]}; the log is {done["log"]}.')
    print(_checked_line(done))
    for line in _environment_lines(done):
        print('  ' + line)
    return 0 if done['ok'] else 1


def _disconnect(project, arguments):
    from . import environments

    done = environments.disconnect(project, arguments.environment)
    print(f'{done["reference"]} is no longer connected to {done["interpreter"]}.')
    if done['directory']:
        print(f'The installed environment in {done["directory"]} was kept; delete it yourself when it is not needed.')
    return 0


# ------------------------------------------------- the local home, new, adopt

_SOURCE_WORDS = {'environment': 'the environment variable TULDOK_PROJECT_HOME',
                 'settings': 'the settings file {settings}', 'default': 'the default; no setting is saved in {settings}'}


def _home(arguments):
    from . import local

    if arguments.set is not None:
        try:
            done = local.set_project_home(arguments.set)
        except ValueError as exc:
            raise UsageError(f'--set {exc}') from None
        if arguments.json:
            _json(done)
            return 0
        print(f'Saved {done["project_home"]} as the project directory in {done["settings"]}.')
        count = done['before_projects']
        if count:
            print(f'The directory used before, {done["before"]}, holds {count} project '
                  + ('directory; it was' if count == 1 else 'directories; they were') + ' not moved.')
        if done['overridden']:
            print(f'{local.HOME_VARIABLE} is set, so it overrides this setting while it is set.')
        return 0
    directory, source = local.projects_home_source()
    shown = {'directory': directory, 'source': source, 'settings': local.settings_path(),
             'exists': os.path.isdir(directory), 'free_bytes': local.free_bytes(directory),
             'projects': local.project_directories(directory)}
    if arguments.json:
        _json(shown)
        return 0
    free = '?' if shown['free_bytes'] is None else _size(shown['free_bytes'])
    _columns([('directory', directory + ('' if shown['exists'] else '  (not made yet)')),
              ('from', _SOURCE_WORDS[source].format(settings=shown['settings'])),
              ('free', f'{free} on its disk'), ('projects', shown['projects'])])
    return 0


def _new(arguments):
    folder = os.path.abspath(arguments.folder)
    try:
        document = folder_reader.create(folder, arguments.name, arguments.code_root)
    except ValueError as exc:
        raise UsageError(str(exc)) from None
    except OSError as exc:
        print(f'{folder} cannot be made: {exc.strerror}.', file=sys.stderr)
        return 1
    if arguments.json:
        _json({'folder': folder, 'project_id': document['id'], 'name': document['name'],
               'code_root': document['code_root']})
        return 0
    print(f'Made project {document["name"]} ({document["id"]}) in {folder}; it holds {folder_reader.PROJECT_FILE} '
          'alone.')
    return 0


def _adoption_lines(done, dry_run):
    counts = done['counts']
    entries = f'{counts["adopt"]} ' + ('entry' if counts['adopt'] == 1 else 'entries')
    missing = (f'; {_plural(counts["missing"], "declared output")} ' + ('has' if counts['missing'] == 1 else 'have')
               + ' no file' if counts['missing'] else '')
    lines = [(f'Would adopt {entries}' if dry_run else f'Adopted {entries}')
             + f', skip{"" if dry_run else "ped"} {counts["skip"]} that already '
             + ('has' if counts['skip'] == 1 else 'have') + f' a product{missing}.',
             f'{_plural(counts["files"], "file")}, {_size(counts["bytes"])}: {counts["linked"]} '
             + ('to be ' if dry_run else '') + f'linked, {counts["copied"]} copied.', '']
    rows = []
    for entry in done['entries']:
        if entry['action'] == 'skip':
            rows.append(('skip' if dry_run else 'skipped', entry['reference'],
                         f'has a current product, run {entry["current_run"]}'))
            continue
        hows = sorted({item['how'] for item in entry['files']})
        rows.append(('adopt' if dry_run else 'adopted', entry['reference'],
                     f'{_plural(len(entry["files"]), "file")}  {_size(entry["bytes"])}  '
                     + ' and '.join({'link': 'linked', 'copy': 'copied'}[how] for how in hows)
                     + ('' if dry_run else f'  run {entry["run_id"]}')))
        rows += [('', '', f'missing: output {item["name"]} ({item["path"]})') for item in entry['missing']]
        if 'saved_product' in entry:
            rows.append(('', '', entry['note']))
    return lines, rows


def _adopt(project, arguments):
    from . import adoption

    try:
        if arguments.from_products is not None:
            made = adoption.make_saved_plan(project, arguments.manifest_document, replace=arguments.replace)
        else:
            made = adoption.make_plan(project, arguments.manifest_document, copy=arguments.copy, replace=arguments.replace)
    except adoption.AdoptionError as exc:
        for problem in exc.problems:
            print(problem, file=sys.stderr)
        print(str(exc), file=sys.stderr)
        return 1
    if not arguments.dry_run:
        try:
            adoption.adopt(project, made)
        except (OSError, adoption.AdoptionError) as exc:
            print(f'Adopting stopped. {exc} Check products for any entries already adopted.', file=sys.stderr)
            return 1
    if arguments.json:
        _json({**made, 'dry_run': arguments.dry_run})
        return 0
    lines, rows = _adoption_lines(made, arguments.dry_run)
    for line in lines:
        print(line)
    _columns(rows)
    if arguments.dry_run:
        print()
        print('Nothing was changed (--dry-run).')
    return 0


_STORE_COMMANDS = {'open': _open, 'list': _list, 'show': _show, 'graph': _graph, 'status': _status, 'map': _map,
                   'set': _set, 'remove': _remove, 'branch': _branch, 'revert': _revert, 'save': _save, 'results': _results, 'values': _values,
                   'cases': _cases, 'import-values': _import_values, 'chart': _chart, 'report': _report, 'plan': _plan, 'assess': _assess,
                   'environments': _environments, 'connect': _connect, 'check-environment': _check_environment,
                   'set-up': _set_up, 'disconnect': _disconnect, 'runs': _runs, 'products': _products,
                   'restore-evaluation': _restore_evaluation,
                   'requests': _requests, 'adopt': _adopt, 'evidence': _evidence, 'handoff': _handoff}


def _project_id(folder):
    """The id in the folder's tuldok.json, without opening or checking anything else."""
    from .store import PROJECT_ID

    path = os.path.join(os.fspath(folder), folder_reader.PROJECT_FILE)
    try:
        root_fd = os.open(os.fspath(folder), os.O_RDONLY | os.O_DIRECTORY | os.O_CLOEXEC)
    except OSError as exc:
        raise UsageError(f'The project folder {folder} cannot be opened: {exc.strerror}.') from None
    try:
        document = documents.decode(folder_reader.read(root_fd, folder_reader.PROJECT_FILE, folder_reader.PROJECT_LIMIT))
    except (folder_reader.Unsafe, documents.DocumentError) as exc:
        raise UsageError(f'{path} cannot be read: {exc}') from None
    finally:
        os.close(root_fd)
    project_id = document.get('id')
    if not isinstance(project_id, str) or not PROJECT_ID.fullmatch(project_id):
        raise UsageError(f'{path} has no valid id; run check on the folder.')
    return project_id


def _read_values(path):
    """The bytes of a values file, at most the size limit plus one so the check can report an oversize file."""
    from .result_rows import VALUES_LIMIT

    try:
        with open(path, 'rb') as handle:
            return handle.read(VALUES_LIMIT + 1)
    except OSError as exc:
        raise UsageError(f'{path} cannot be read: {exc.strerror}.') from None


def _values_key(raw):
    """(benchmark, subject) of a values file, or None when it cannot be read that far (the check will say why)."""
    try:
        document = documents.decode(raw)
    except documents.DocumentError:
        return None
    key = (document.get('benchmark'), document.get('subject'))
    return key if all(isinstance(part, str) for part in key) else None


def _forget(arguments, dsn):
    from . import store

    project_id = _project_id(arguments.folder)
    store.drop_project(project_id, dsn)
    print(f'The database holds no copy of project {project_id} now; the folder was not touched.')
    return 0


def _run_store(arguments, dsn):
    from . import builds

    if arguments.command == 'products':
        if arguments.with_lineage and arguments.save_to is None:
            raise UsageError('Use --with-lineage with --save-to DIRECTORY to preserve recorded inputs.')
        if arguments.with_inputs and arguments.from_run is None and not arguments.reference:
            raise UsageError('Use --with-inputs with benchmarks/NAME or --from-run RUN.')
        if arguments.from_run is not None and (arguments.reference is not None or arguments.matching
                                               or arguments.from_plan is not None):
            raise UsageError('Use --from-run without a reference, --matching or --from-plan.')
    if arguments.command == 'set':
        try:
            with open(arguments.file, 'rb') as handle:
                arguments.text = handle.read().decode('utf-8')
        except OSError as exc:
            raise UsageError(f'{arguments.file} cannot be read: {exc.strerror}.') from None
        except UnicodeDecodeError as exc:
            raise UsageError(f'{arguments.file} is not UTF-8 text (bad byte at offset {exc.start}).') from None
    if arguments.command == 'import-values':
        arguments.texts = [(path, _read_values(path)) for path in arguments.files]
        keys = [_values_key(text) for _, text in arguments.texts]
        twice = [path for (path, _), key in zip(arguments.texts, keys) if key is not None and keys.count(key) > 1]
        if twice:
            raise UsageError('These files are for the same benchmark and subject; import one of them: '
                             + ', '.join(twice) + '.')
    if arguments.command in ('results', 'values', 'cases', 'assess') and arguments.benchmark is not None:
        arguments.benchmark = _bare(arguments.benchmark, 'benchmarks')
    if arguments.command == 'chart':
        arguments.chart = _bare(arguments.chart, 'charts')
    if arguments.command == 'branch':
        arguments.recipe = 'recipes/' + _bare(arguments.recipe, 'recipes')
    if arguments.command in ('connect', 'set-up', 'disconnect'):
        arguments.environment = 'environments/' + _bare(arguments.environment, 'environments')
    if arguments.command == 'check-environment':
        arguments.environments = ['environments/' + _bare(name, 'environments') for name in arguments.environments]
    if arguments.command == 'adopt':
        from .adoption import AdoptionError, read_manifest, saved_manifest

        try:
            if arguments.from_products is not None and arguments.take and arguments.manifest is None:
                arguments.manifest_document = saved_manifest(arguments.from_products, arguments.take)
            elif arguments.manifest is not None and arguments.from_products is None and not arguments.take:
                arguments.manifest_document = read_manifest(arguments.manifest)
            else:
                raise UsageError('Provide a manifest or use --from-products DIRECTORY with one or more --take entries.')
        except OSError as exc:
            raise UsageError(f'{arguments.manifest} cannot be read: {exc.strerror}.') from None
        except AdoptionError as exc:
            print(str(exc), file=sys.stderr)
            return 1
    if arguments.command == 'plan' and arguments.check_latest is not None:
        from . import v1

        if (arguments.targets or arguments.all or arguments.eligible or arguments.recover or arguments.scratch
                or arguments.continue_at or arguments.continue_from or arguments.env or arguments.impact):
            raise UsageError('Use --check-latest RUN alone to review the newest published checkpoint.')
        arguments.checked = v1.latest_checkpoint(arguments.folder, arguments.check_latest, dsn=dsn,
                                                 rebind=arguments.rebind, on_conflict=arguments.on_conflict)
    if (arguments.command == 'plan' and not arguments.targets and not arguments.all and not arguments.eligible
            and not arguments.continue_at and arguments.check_latest is None):
        raise UsageError('Name a definition to plan or pass --all, --eligible, --continue-at RUN STEP or --check-latest RUN.')
    # The app that serves a folder, and a build, open the project for a moment at a time: wait for them.
    started = time.monotonic()
    with builds.opened(arguments.folder, dsn, rebind=arguments.rebind, on_conflict=arguments.on_conflict,
                       wait=OPEN_WAIT_SECONDS) as project:
        arguments.seconds = time.monotonic() - started
        if arguments.command != 'products' or arguments.save_to is None:
            return _STORE_COMMANDS[arguments.command](project, arguments)
        selection = builds.products_for_copy(project, arguments.reference, matching=arguments.matching,
                                             from_plan=arguments.from_plan, with_lineage=arguments.with_lineage,
                                             from_run=arguments.from_run, with_inputs=arguments.with_inputs)
    # A large copy must not keep the project locked.
    return _saved_products(arguments, selection)


def _trial(arguments, options):
    import re
    import shlex
    from . import scripts, v1

    preview = getattr(arguments, 'saved_preview', None)

    def uses_default():
        return preview is not None and 'wall_hours' not in preview['definition']['run']['resources']

    def confirm(review):
        print(f'Exploratory working files. Saved {review["target"]}.')
        if preview is not None:
            print('Command', json.dumps(preview['definition']['run']['command']))
            print(f'Wall limit {review["seconds"]:g} s')
            if uses_default():
                print('This step uses the project default. For a shorter limit or tu vary, '
                      'capture a new name with --seconds 60 before running.')
        if 'variant' in review:
            proposal = review['variant']
            print('Changes from', proposal['parent'], json.dumps(proposal['changes']))
        print(f'Using {review["interpreter"]} with Python {review["python"]}', json.dumps(review['packages']))
        if review['device'] == 'cuda':
            cuda = review['cuda']
            print(f'{_cuda_label(cuda, "CUDA")}. '
                  'The command waits for the shared GPU slot and checks CUDA before launch.')
        print('Sources', json.dumps(review['sources']), 'Local variable names', json.dumps(review['variables']))
        print('Named outputs', json.dumps(review['outputs']))
        print(scripts.SOURCE_ADVICE)
        for line in _plan_lines(review['plan']):
            print(line.rstrip())
        return arguments.yes or _ask(review['plan'])

    execution = dict(extra_env=_extra_env(arguments.env), confirm=confirm, on_event=_build_event)
    if arguments.command == 'vary':
        answer = v1.vary(arguments.folder, arguments.parent, arguments.name, review=arguments.review,
                         **execution, **options)
    elif preview is not None:
        answer = v1.trial_from_preview(arguments.folder, preview,
                                       interpreter=arguments.cpu if arguments.cuda is None else arguments.cuda,
                                       local_files=_script_local_files(arguments.pin_local_file),
                                       **execution, **options)
    else:
        answer = v1.trial(arguments.folder, arguments.name, arguments.argv,
                          interpreter=arguments.cpu if arguments.cuda is None else arguments.cuda,
                          use=arguments.use, stdlib=arguments.stdlib,
                          seconds=arguments.seconds if arguments.seconds is not None else 60,
                          **execution, **options)
    for name, stream in [('stdout', sys.stdout), ('stderr', sys.stderr)]:
        log = answer[name]
        if log and log['skipped']:
            print(f'Earlier {name} omitted. Inspect the run for full logs.', file=stream)
        if log and log['text']:
            print(log['text'].rstrip(), file=stream)
    for name, path in answer['outputs'].items():
        print(name, path)
    if answer['state'] == 'succeeded':
        print('Exploratory only. Commit the project manifest, definitions and reviewed code. Keep local data private.')
        if not uses_default():
            print('To change this command in a new trial, see tu vary --help.')
        print('For validation, preview the committed comparison. Add --control RUN_ID for a separate control.')
        print(shlex.join(['tu', 'check-trials', _positional_path(arguments.folder), answer['run']]))
        return 0
    if answer['state'] == 'declined' and answer['run'] is None:
        print(f'Saved {answer["target"]}. No run started. Preview the saved step before asking to run it:',
              file=sys.stderr)
        print(shlex.join(['tu', 'plan', _positional_path(arguments.folder), answer['target'], '--scratch']),
              file=sys.stderr)
        return 1
    advice = {
        'timed-out': 'Inspect the stopped run (does not start work):',
        'cancelled': 'Inspect the stopped run (does not start work):',
        'over-disk': 'Inspect the run that exceeded its disk limit.',
        'failed': 'Inspect the failed run.',
        'unknown': 'The outcome is unknown. Inspect the run before starting more work.',
    }.get(answer['state'])
    run_id = answer.get('run')
    if (advice and isinstance(run_id, str) and re.fullmatch(r'[0-9a-f]{32}', run_id)
            and arguments.folder.isprintable()):
        print(f'Saved {answer["target"]}. {advice}', file=sys.stderr)
        print(shlex.join(['tu', 'run', _positional_path(arguments.folder), run_id, '--logs']), file=sys.stderr)
    else:
        print(f'Saved {answer["target"]}. Review the project runs before starting more work.', file=sys.stderr)
    return 1


def _read_object(path, label, *, regular=False, preserve_numbers=False):
    if path is None:
        return None
    limit = folder_reader.DEFINITION_LIMIT
    try:
        if path == '-':
            raw = sys.stdin.buffer.read(limit + 1)
        elif regular:
            raw = folder_reader.read(None, path, limit)
        else:
            with open(path, 'rb') as source:
                raw = source.read(limit + 1)
        if len(raw) > limit:
            raise UsageError(f'The {label} exceeds the project definition size limit.')
        return documents.decode(raw, preserve_numbers=preserve_numbers)
    except (OSError, ValueError, RecursionError, folder_reader.Unsafe) as exc:
        raise UsageError(f'Cannot read the {label}. {exc}') from None


def _read_script_preview(path):
    try:
        return _read_object(path, 'saveable script preview', regular=True)
    except UsageError:
        raise UsageError('Cannot read the saveable script preview. Supply bounded regular JSON or standard input.') from None


def _script(arguments, dsn):
    from . import v1

    def pairs(values):
        result = {}
        for value in values:
            key, equal, item = value.partition('=')
            if not key or not equal or not item or key in result:
                raise UsageError('Use NAME=VALUE with each name appearing once.')
            result[key] = item
        return result

    if arguments.command == 'vary':
        metadata = {key: getattr(arguments, key) for key in ('title', 'description', 'cases')
                    if getattr(arguments, key) is not None}
        if arguments.save_only and (arguments.yes or arguments.env or arguments.preview):
            raise UsageError('Use --save-only without --yes, --env or --preview. No command will run.')
        if arguments.from_preview is not None:
            if (arguments.parent is not None or arguments.name is not None or arguments.review is not None
                    or arguments.script is not None or arguments.module is not None
                    or arguments.replace or arguments.drop or arguments.append
                    or arguments.output or arguments.preview or metadata):
                raise UsageError('Use --from-preview without names, edits, --review or --preview.')
            options = dict(proposal=_read_object(arguments.from_preview, 'variant preview'), dsn=dsn)
        else:
            if arguments.parent is None or arguments.name is None:
                raise UsageError('Name the parent and new definition, or supply --from-preview FILE.')
            options = dict(replace=pairs(arguments.replace), drop=arguments.drop, append=arguments.append,
                           outputs=pairs(arguments.output), script=arguments.script, module=arguments.module, dsn=dsn)
            if arguments.cases is not None and not (arguments.preview or arguments.save_only):
                raise UsageError('Use --cases with --preview or --save-only for a benchmark.')
            options.update(metadata)
        if arguments.preview:
            if arguments.yes or arguments.review is not None or arguments.env:
                raise UsageError('Preview without --yes, --review or local --env bindings.')
            _json(v1.preview_variant(arguments.folder, arguments.parent, arguments.name, **options))
            return 0
        if arguments.save_only:
            _json(v1.save_variant(arguments.folder, arguments.parent, arguments.name, review=arguments.review, **options))
            return 0
        return _trial(arguments, options)

    if arguments.command == 'script' and arguments.from_preview is not None:
        local_files = _script_local_files(arguments.pin_local_file)
        preview = arguments.saved_preview
        _json(v1.save_script_preview(arguments.folder, preview, local_files=local_files, dsn=dsn))
        return 0
    inputs = {key: value.split(':', 1) for key, value in pairs(arguments.input).items()}
    preview = arguments.command == 'script' and arguments.preview
    paths = []
    if arguments.command != 'capture' and arguments.sources_from is not None:
        review = _read_object(arguments.sources_from, 'source review', regular=preview)
        paths = review.get('sources') if isinstance(review, dict) else None
        if not isinstance(paths, list) or not all(isinstance(path, str) for path in paths):
            raise UsageError('Use a reviewed JSON object with a sources array of paths.')
    device = arguments.device or 'cpu'
    if arguments.command == 'trial':
        if arguments.cuda is not None:
            if arguments.device == 'cpu':
                raise UsageError('Choose --cuda or --device cpu, not both.')
            device = 'cuda'
        if arguments.cpu is not None and device == 'cuda':
            raise UsageError('Use --cuda PYTHON to select a trusted CUDA interpreter.')
        if arguments.from_preview is not None:
            return _trial(arguments, dict(device=device, dsn=dsn))
    options = dict(environment=arguments.environment, device=device, sources=paths + arguments.source,
                   outputs=pairs(arguments.output), inputs=inputs)
    if arguments.command == 'capture':
        _json(v1.capture_script(arguments.folder, arguments.name, arguments.argv, interpreter=arguments.interpreter,
                                use=arguments.use, mapping=pairs(arguments.mapping), ignore=arguments.ignore_import,
                                seconds=arguments.seconds, **options))
        return 0
    if arguments.command == 'trial':
        return _trial(arguments, dict(options, dsn=dsn))
    options.update(python=arguments.python, packages={} if arguments.stdlib else pairs(arguments.package) or None,
                   seconds=arguments.seconds, title=arguments.title,
                   study=_read_object(arguments.study, 'study', regular=preview),
                   local_inputs=pairs(arguments.local_input) or None)
    if preview:
        return _script_preview(arguments, options, paths)
    _json(v1.script(arguments.folder, arguments.name, arguments.argv, dsn=dsn, **options))
    return 0


def _script_preview(arguments, options, reviewed_sources):
    from . import v1

    try:
        _json(v1.preview_script(arguments.folder, arguments.name, arguments.argv,
                                local_files=_script_local_files(arguments.pin_local_file),
                                for_save=arguments.for_save, **options))
    except v1.Error as exc:
        print(str(exc), file=sys.stderr)
        if (arguments.argv[:1] == ['python3'] and exc.code == 'invalid'
                and str(exc) == 'Supply an argument array beginning with python.'):
            print('Source review accepts python3 without choosing an interpreter. For this managed preview, '
                  'use python as the first argument and keep the script and its arguments unchanged.',
                  file=sys.stderr)
        for problem in exc.problems:
            print(_problem_line(problem), file=sys.stderr)
        if exc.code == 'invalid' and reviewed_sources:
            missing = {missing_code_path_message(path) for path in reviewed_sources}
            if any(problem.severity == 'error' and problem.pointer.startswith('/run/sources/')
                   and problem.message in missing for problem in exc.problems):
                print('From the project code root (see code_root in tuldok.json if configured), '
                      'rerun tu sources . -- <same command>, review the new list, and retry with --sources-from.',
                      file=sys.stderr)
        return 1
    return 0


def _script_local_files(selected):
    files = dict(selected)
    if len(files) != len(selected):
        raise UsageError('Use --pin-local-file only once for each name.')
    return files


def _script_options(arguments):
    trial = arguments.command == 'trial'
    if arguments.from_preview is not None:
        overrides = arguments.use if trial else (
            arguments.preview or arguments.for_save or arguments.local_input or arguments.package
            or any(getattr(arguments, key) is not None for key in ('device', 'title', 'study', 'python')))
        if (overrides or arguments.name is not None or arguments.argv or arguments.input or arguments.output
                or arguments.source or arguments.stdlib or arguments.environment is not None
                or arguments.seconds is not None or arguments.sources_from is not None):
            raise UsageError('Use --from-preview without a name, command or declaration overrides.')
        _script_local_files(arguments.pin_local_file)
    elif not trial and arguments.for_save and not arguments.preview:
        raise UsageError('Use --for-save only with script --preview. Nothing was saved or run.')
    elif trial and arguments.pin_local_file:
        raise UsageError('Use --pin-local-file with trial --from-preview, or --env for a new trial.')
    elif arguments.pin_local_file and not arguments.preview:
        raise UsageError('Use --pin-local-file only with script --preview or --from-preview; nothing was saved or run.')
    elif arguments.name is None or not arguments.output or not arguments.argv:
        raise UsageError('Declare a name, at least one --output and a Python command, or use --from-preview.')


def _receipt_only(arguments):
    return not (arguments.build or arguments.yes or arguments.connect is not None or arguments.env
                or arguments.followup is not None or arguments.from_plan or arguments.table or arguments.view
                or arguments.observations or arguments.report
                or _table_options(arguments, 'target'))


def _receipt_summary(arguments, *, diagnostic=False):
    from . import receipt_review, v1

    try:
        record = v1.read_receipt(arguments.folder, arguments.receipt)
    except v1.Error as exc:
        print(str(exc), file=sys.stderr)
        return 1
    if arguments.json:
        _json(record)
        return 0
    stream = sys.stderr if diagnostic else sys.stdout
    print('Named receipt · recorded citations only · inputs, revisions and outputs unchecked', file=stream)
    print('Receipt SHA-256', record['sha256'], file=stream)
    for line in receipt_review.lines(record, files=True):
        print(line, file=stream)
    for name, kind in record['prerequisites'].items():
        print('  Local input', name, '·', kind, file=stream)
    _print_study_checks(arguments.folder, record.get('studies', ()), stream=stream)
    for number in record['linked_followups']:
        print('  Follow-up', number, '· linked receipt unchecked', file=stream)
    print('No plan or comparison was run. Use a private profile to check validation.', file=stream)
    _receipt_preview(arguments, stream=stream)
    if record['final']:
        print('Keep new experiments on validation. A validation match leaves final unchecked.', file=stream)
        _receipt_preview(arguments, final=True, stream=stream)
    print(_CONFIRMATION, file=stream)
    if diagnostic:
        print('For a standalone read, use --summary without build or comparison options.', file=stream)
    return 0


def _decision_review(arguments, dsn):
    from . import v1

    if not arguments.rule and any((arguments.comparison, arguments.group_membership, arguments.group_csv)):
        raise UsageError('Use --rule with an explicit comparison or group selection.')
    check = None
    if arguments.rule:
        check = {'directory': arguments.folder, 'rule': arguments.rule}
        for name, value in (('comparison_path', arguments.comparison),
                            ('membership', arguments.group_membership),
                            ('csv_membership', arguments.group_csv)):
            if value is not None:
                check[name] = value
    reference = arguments.reference
    if documents.is_name(reference):
        reference = documents.reference('steps', reference)
    with v1.Project(arguments.folder, dsn=dsn) as client:
        result = client.decision_review(
            reference, output=arguments.output, input_check=check,
            next_step=arguments.next_step, expected_producer=arguments.expected_producer,
            expected_latest=arguments.expected_latest)
    if arguments.json:
        # This new surface must remain machine-readable even in an ASCII-only terminal.
        print(json.dumps(result, ensure_ascii=True, allow_nan=False))
    else:
        print('Decision review: read-only; scientific verification not established')
        retained = result.get('retained', {})
        latest = result.get('latest_attempt', {})
        print('Retained:', retained.get('state', 'unknown'),
              'producer', (retained.get('producer') or {}).get('run') or 'unavailable')
        print('Latest attempt:', latest.get('state', 'unknown'), 'run', latest.get('run') or 'unavailable')
        print('Relationship:', result.get('relation', 'unknown'))
        input_check = result.get('input_check', {})
        check_result = input_check.get('result') or {}
        print('Input check:', input_check.get('state', 'not-requested'),
              'declaration', check_result.get('state', 'not-checked'))
        groups = check_result.get('group_membership') or {}
        if groups:
            print('Supplied groups:', groups.get('state', 'unknown'),
                  'overlap', groups.get('overlap_groups', 'unknown'))
            if input_check.get('state') == 'checked' and input_check.get('run_association') == 'not-established':
                print('The group-overlap check covers only the supplied groups. '
                      'Their association with either run was not established.')
        proposal = result.get('proposed_next_step', {})
        print('Next action:', proposal.get('state', 'absent'),
              json.dumps(proposal.get('text', ''), ensure_ascii=True))
        print('Use --json for revisions, citations and scoped input-check details.')
    return 0


def _relocate_runs(arguments, dsn):
    from . import v1

    result = v1.relocate_runs(arguments.folder, dsn=dsn, apply=arguments.apply)
    if arguments.json:
        _json(result)
        return 0
    print('Updated recorded directories.' if result['applied'] else 'Preview only. No changes made.')
    print('Project', result['project'])
    for home in result['previous_homes']:
        print('Recorded home', json.dumps(home))
    print('Selected home', json.dumps(result['home']))
    print(f"Checked {_plural(result['runs'], 'run')}, {_plural(result['products'], 'product')} and "
          f"{_plural(result['checkpoints'], 'checkpoint')} from interrupted training.")
    if result['without_output_digest']:
        print('No original output digest for', ', '.join(result['without_output_digest']))
        print('Compare these attempts with the archive. An omitted checkpoint or log may go undetected.')
    print('The checkout binding, environments and files remain unchanged.')
    if not result['applied']:
        print('Keep a database backup. To update the recorded paths in this database, repeat with --apply',
              result['review'])
    return 0


def _database_command(arguments):
    if arguments.command == 'decision-review' and arguments.comparison is not None and not arguments.rule:
        print('To inspect the saved comparison without a database or rule:\n'
              '  tu compare-saved-evidence PROJECT --check-review FILE\n'
              'Use --rule only when checking an existing authored rule.', file=sys.stderr)
        return 2
    status_only = arguments.command == 'request' and arguments.status_only
    if status_only:
        import re
        from .operations import FULL_REQUEST_ID

        if not re.fullmatch(FULL_REQUEST_ID, arguments.request):
            print('Use the full lowercase build request ID returned by submission.', file=sys.stderr)
            return 2
    dsn = arguments.database_url or os.environ.get(DATABASE_VARIABLE)
    if not dsn:
        if arguments.command == 'resume' and not arguments.json and _receipt_only(arguments):
            _receipt_summary(arguments, diagnostic=True)
        print(f'No database is set: pass --database-url or set {DATABASE_VARIABLE}.', file=sys.stderr)
        return 2
    try:
        with usage.stage('startup'), _loading():
            import psycopg
    except ModuleNotFoundError as exc:
        if exc.name != 'psycopg':
            raise
        print('The PostgreSQL Python client is not installed. Use an installed Tuldok profile; '
              'see docs/research-projects.md.', file=sys.stderr)
        return 2
    with usage.stage('startup'), _loading():
        from metadata import StorageError
        from .local import SettingsError
        from .store import ProjectError
    usage.database_loaded()

    if status_only:
        try:
            return _request_status(arguments, dsn)
        except ProjectError as exc:
            if exc.code == 'not-found':
                print('No build request has that ID in this project store.', file=sys.stderr)
            elif exc.code == 'invalid':
                print('Choose a project with a valid manifest and an exact project ID.', file=sys.stderr)
            else:
                print('Request status is unavailable. Check the configured local project profile.', file=sys.stderr)
            return 1
        except (StorageError, SettingsError, psycopg.Error):
            print('Request status is unavailable. Check the configured local project profile.', file=sys.stderr)
            return 1

    try:
        if arguments.command == 'relocate-runs':
            return _relocate_runs(arguments, dsn)
        if arguments.command == 'decision-review':
            return _decision_review(arguments, dsn)
        if arguments.command == 'recover-project':
            return _recover_project(arguments, dsn)
        if arguments.command in ('resume', 'check-trials'):
            return _comparison(arguments, dsn)
        if arguments.command in ('script', 'trial', 'vary'):
            return _script(arguments, dsn)
        if arguments.command == 'backup-project':
            from . import v1
            report = v1.backup_project(arguments.folder, arguments.destination,
                                       library=arguments.include_library, dsn=dsn)
            return _backup_report(report, arguments.json, saved=True)
        if arguments.command == 'forget':
            return _forget(arguments, dsn)
        if arguments.command == 'build':
            return _build(arguments, dsn)
        if arguments.command in ('run', 'progress', 'cancel'):
            return _single_run(arguments, dsn)
        if arguments.command == 'stop':
            return _stop(arguments, dsn)
        if arguments.command == 'sweep':
            return _sweep(arguments, dsn)
        if arguments.command == 'factorial':
            return _factorial(arguments, dsn)
        if arguments.command == 'sample-sensitivity':
            return _sample_sensitivity(arguments, dsn)
        if arguments.command == 'matrix':
            return _matrix(arguments, dsn)
        if arguments.command == 'uncertainty':
            return _uncertainty(arguments, dsn)
        if arguments.command == 'compare-weights':
            return _compare_weights(arguments, dsn)
        if arguments.command == 'contamination':
            return _contamination(arguments, dsn)
        if arguments.command == 'budget':
            return _budget(arguments, dsn)
        if arguments.command == 'estimate':
            return _estimate(arguments, dsn)
        if arguments.command in ('figure', 'table', 'case-note', 'saved-case', 'open-case-note', 'case-variant', 'case-followup', 'case-link'):
            return _inspection(arguments, dsn)
        if arguments.command == 'inspect-case':
            return _inspect_case(arguments, dsn)
        if arguments.command == 'request':
            return _request(arguments, dsn)
        if arguments.command == 'approve':
            return _approve(arguments, dsn)
        if arguments.command == 'decline':
            return _decline(arguments, dsn)
        return _run_store(arguments, dsn)
    except UsageError as exc:
        print(str(exc), file=sys.stderr)
        return 2
    except StorageError as exc:
        print(f'The database setting is not usable: {exc}', file=sys.stderr)
        return 2
    except SettingsError as exc:
        print(str(exc), file=sys.stderr)
        return 2
    except ProjectError as exc:
        print(str(exc), file=sys.stderr)
        for problem in exc.problems:
            print(_problem_line(problem), file=sys.stderr)
        for path in exc.files:
            print(f'changed  {path}', file=sys.stderr)
        return 1
    except psycopg.Error as exc:
        print(f'The database failed: {str(exc).strip() or type(exc).__name__}', file=sys.stderr)
        return 1


def _recover_project(arguments, dsn):
    from . import v1

    report = v1.recover_project(arguments.archive, arguments.destination, expect=arguments.expect, dsn=dsn)
    if arguments.json:
        print(json.dumps(report, ensure_ascii=True))
    else:
        def count(key, name):
            return f"{report[key]} {name}{'' if report[key] == 1 else 's'}"

        print(f"Recovered {count('runs', 'run')}, {count('products', 'product')} and "
              f"{count('checkpoints', 'interrupted checkpoint')}.")
        position = f"on branch {report['branch']}" if report['branch'] is not None else 'with detached HEAD'
        print(f"Open {report['folder']} {position} with this profile.")
        print("Review environments and external data before starting work.")
        for warning in report['warnings']:
            print(warning)
    return 0


def _print_experiment(arguments, item):
    if arguments.json:
        _json(item)
    elif arguments.name_only:
        print(item['name'])
    else:
        print(f"Created {item['name']}/ under the code root. No definition saved.")
        print(f"Write {item['model']} and {item['test']}. Record the protocol and findings in {item['note']}.")
        from . import scripts
        if filename := scripts.experiment_study(item['name']):
            print(f"To share a validation study, use tu handoff PROJECT --note {filename} with the study fields "
                  f"and commit its output in PROJECT/notes/{filename}. Find it with tu experiment-notes PROJECT.")
        print(f"Use {item['name']} as the name in tu script for {item['target']}.")
        print(f"To adapt a saved step, use tu vary PROJECT PARENT {item['name']} "
              f"--module {item['command'][-1]} --preview")
        print(f"After writing the evaluator, use tu vary PROJECT benchmarks/PARENT {item['name']} "
              f"--module {item['command'][-1]} --preview")
        print("If the evaluator takes a literal result name, add --replace 'OLD={benchmark.name}' to the preview. "
              "Check panel arguments separately.")
        print('Review local imports from the code root with tu sources . --', *item['command'])
    return 0


def _proposal_plan(arguments):
    from . import v1

    dsn = arguments.database_url or os.environ.get(DATABASE_VARIABLE)
    if not dsn:
        raise v1.Error('Connect a local project profile to preview a proposal plan.', 'profile-required')
    try:
        import psycopg
    except ModuleNotFoundError as exc:
        if exc.name != 'psycopg':
            raise
        raise v1.Error('Use an installed Tuldok profile to preview a proposal plan.',
                       'profile-driver-unavailable') from None
    from metadata import StorageError

    try:
        with v1.Project(arguments.folder, dsn=dsn) as client:
            return client.preview_decision_proposal_plan(arguments.name, revision=arguments.revision)
    except (StorageError, psycopg.Error):
        raise v1.Error('The configured database is unavailable for proposal planning.',
                       'profile-unavailable') from None


def _decision_proposal(arguments):
    from . import v1

    compact = arguments.proposal_action == 'open-many' and (arguments.compact or arguments.brief)
    try:
        if arguments.proposal_action == 'preview':
            result = v1.preview_decision_proposal(
                arguments.folder, revision=arguments.revision, question=arguments.question,
                rationale=arguments.rationale, next_test=arguments.next_test, rule=arguments.rule,
                evidence=[{'scope': scope, 'path': path} for scope, path in arguments.evidence],
                inputs=[{'scope': scope, 'path': path} for scope, path in arguments.input],
                **{key: value for key, value in (('target', arguments.target),
                                                      ('comparison_report', arguments.comparison_report))
                   if value is not None})
        elif arguments.proposal_action == 'plan':
            result = _proposal_plan(arguments)
        elif arguments.proposal_action == 'list':
            result = v1.list_decision_proposals(arguments.folder, revision=arguments.revision)
        else:
            options = {'revision': arguments.revision, 'compare_to': arguments.compare_to}
            if arguments.absolute_summary_side is not None:
                options['absolute_summary_side'] = arguments.absolute_summary_side
            if arguments.proposal_action == 'open-many':
                if arguments.brief:
                    from . import decision_proposal
                    try:
                        result = decision_proposal.reopen_many(arguments.folder, arguments.notes, brief=True, **options)
                    except decision_proposal.Refused as exc:
                        raise v1.Error('Proposal briefing could not be rechecked.', exc.code) from None
                else:
                    result = v1.open_decision_proposals(arguments.folder, arguments.notes, **options)
            else:
                result = v1.open_decision_proposal(arguments.folder, arguments.note, **options)
    except v1.Error as exc:
        # Do not echo authored text, paths or lower-level diagnostic details on refusal.
        error = {'code': exc.code}
        if arguments.proposal_action == 'list':
            error['next_action'] = str(exc)  # Fixed public v1 message, never the Git diagnostic.
        if compact:
            _compact_json({'error': error}, ensure_ascii=True, allow_nan=False, default=None)
        else:
            print(json.dumps({'error': error}, ensure_ascii=True))
        return 1
    if compact:
        _compact_json(result, ensure_ascii=True, allow_nan=False, default=None)
    else:
        print(json.dumps(result, ensure_ascii=True, allow_nan=False, indent=2))
    return 0


def _backup_report(report, as_json, *, saved=False):
    if as_json:
        _json(report)
    else:
        print('Saved private backup.' if saved else 'Backup contents match the receipt.')
        print(f"{_plural(report['runs'], 'run')}, {_plural(report['products'], 'product')}, "
              f"{_plural(report['checkpoints'], 'checkpoint')} from interrupted training.")
        if 'library' in report:
            print(f"Private library with {_plural(report['library']['studies'], 'saved study record')} in "
                  "payload/research.map.json. Open a copy in Map → Research library. Linked files need separate copies.")
        print('Backup SHA-256', report['sha256'])
        if saved:
            print('Keep the checksum separately. Protect the database, history and logs as private data.')
            print('Runtime packages and external files need separate copies.')
            for warning in report['warnings']:
                print(warning)
    return 0


def main(argv=None):
    arguments = _parse(argv)  # exits with status 2 on a usage error
    usage.note(name=arguments.command)
    if arguments.command == 'verify-backup':
        from . import v1
        try:
            result = v1.verify_backup(arguments.directory, expect=arguments.expect, checkpoints=arguments.checkpoints)
            if not arguments.checkpoints or arguments.json:
                return _backup_report(result, arguments.json)
            _backup_report(result['backup'], False)
            items = result['output_checkpoints']
            print(_plural(len(items), 'published checkpoint') + ' across all run outputs.')
            for item in items:
                print(f"Run {item['run']} · step {item['step']} · {item['bytes']} bytes · {item['identity']}")
            print('A verified file alone does not establish that the run can resume.')
            return 0
        except v1.Error as exc:
            print(str(exc), file=sys.stderr)
            return 1
    if arguments.command == 'recover-project' and arguments.source_only:
        from . import v1
        try:
            report = v1.recover_project(arguments.archive, arguments.destination, expect=arguments.expect,
                                        source_only=True)
        except v1.Error as exc:
            print(str(exc), file=sys.stderr)
            return 1
        if arguments.json:
            _json(report)
        else:
            position = f"on branch {report['branch']}" if report['branch'] is not None else 'with detached HEAD'
            print(f"Recovered source at {report['revision']} {position}. Open {report['manifest']}.")
            print('Runs and products remain in the backup. No database was opened.')
            print('Use refresh-map with --branches to include this checkout in your research library.')
            for warning in report['warnings']:
                print(warning)
        return 0
    if arguments.command == 'restore-study':
        from . import v1
        try:
            result = v1.restore_study(arguments.map, arguments.study, arguments.bundle, arguments.destination,
                                      keep_branches=arguments.keep_branches, expect=arguments.expect)
        except v1.Error as exc:
            print(str(exc), file=sys.stderr)
            return 1
        if arguments.json:
            _json(result)
        else:
            print(f"Restored source at {result['revision']}. Open {result['manifest']} in the project picker.")
            if arguments.expect is not None:
                print(f"Verified bundle SHA-256 {result['bundle_sha256']}.")
            if arguments.keep_branches:
                print(f"Kept local branches and tags. Current branch is {result['branch']}.")
            print('Runs, weights, data outside Git and environment connections remain separate.')
        return 0
    if arguments.command == 'map-backups':
        from . import folder as project_folder, research_collection
        try:
            result = research_collection.map_backups(arguments.map, arguments.backup, check=arguments.check,
                                                     checkpoints=arguments.checkpoints)
        except (ValueError, OSError, RecursionError, project_folder.Unsafe) as exc:
            print(f'Cannot record project backups. {exc}', file=sys.stderr)
            return 1
        if arguments.json:
            _json(result)
        else:
            action = 'would change' if arguments.check else 'changed'
            print(f"Matched {_plural(result['matched'], 'distinct backup')}. "
                  f"Study entries {action} · {len(result['updated'])}.")
            for digest in result['unmatched']:
                print('No matching project and revision for', digest)
        return 3 if arguments.check and result['updated'] else 0
    if arguments.command == 'review-study':
        from . import v1
        try:
            result = v1.review_study(arguments.map, arguments.project, arguments.revision, exclude=arguments.exclude)
        except v1.Error as exc:
            print(exc, file=sys.stderr)
            return 1
        if arguments.json:
            _json(result)
        elif result['status'] == 'no-exclusion':
            print('No exclusion found in this library. Scientific validity remains unchecked.')
        else:
            if result['distance']:
                print('An inventory leads to an excluded revision. Check which inputs the analysis used.')
            record = result['exclusion']
            print('Excluded from conclusions', record['project'], record['revision'])
            print(record['reason'])
        return 3 if arguments.exclude is None and result['exclusion'] else 0
    if arguments.command == 'refresh-map':
        from . import folder as project_folder, research_collection, snapshot
        try:
            result = research_collection.refresh(arguments.map, arguments.roots, check=arguments.check,
                                                 branches=arguments.branches, revisions=arguments.revision,
                                                 with_branch_names=arguments.with_branch_names)
        except (ValueError, OSError, RecursionError, project_folder.Unsafe, snapshot.SnapshotError) as exc:
            print(f'Cannot refresh research map. {exc}', file=sys.stderr)
            return 1
        if arguments.json:
            _json(result)
        else:
            change = 'missing' if arguments.check else 'added'
            print(f"Checked {result['projects']} projects in {result['repositories']} repositories. "
                  f"{len(result['added'])} {change}.")
            for name in result['added']:
                print('  ' + name)
            if result['linked']:
                print(f"Analysis links to update: {len(result['linked'])}" if arguments.check else
                      f"Updated links for {len(result['linked'])} analyses.")
            if result.get('updated'):
                print(f"Studies with updated branches or settings: {len(result['updated'])}")
        return 3 if arguments.check and (result['added'] or result['linked'] or result.get('updated')) else 0
    if arguments.command == 'map-results':
        from . import v1
        try:
            result = v1.map_results(arguments.map, arguments.products, check=arguments.check,
                                    match_inputs=arguments.match_inputs, include_runs=arguments.include_runs,
                                    source_links=arguments.source_links)
        except v1.Error as exc:
            print(str(exc), file=sys.stderr)
            return 1
        if arguments.json:
            _json(result)
        else:
            action = 'would change' if arguments.check else 'changed'
            print(f"Verified {result['inventories']} distinct inventories. Study entries {action} · {len(result['updated'])}.")
            print(f"Output records · {result['matched']} matched, {result['unmapped']} without a matching revision, "
                  f"{result['unpinned']} scratch or adopted. Inventories can overlap.")
            if result.get('source_links'):
                print(f"Declared evaluation links · {result['source_links']}. Check the transformation separately.")
            if report := result.get('input_matches'):
                print(f"Committed files · {report['matched']} of {report['files']} matched, "
                      f"{report['ambiguous']} with multiple runs. Equal bytes alone cannot establish use.")
                for item in report['matches']:
                    print(f"{item['sha256']} · {item['copies']} file(s)")
                    for row in item['runs']:
                        print(f"  {row['run']} · {row['reference']} {row['subject']}".rstrip())
        return 3 if arguments.check and result['updated'] else 0
    if arguments.command == 'audit-benchmark':
        return _audit_benchmark(arguments)
    if arguments.command in ('verify-products', 'select-products', 'restore-products'):
        return _saved_products(arguments)
    if arguments.command == 'compare-products':
        return _compare_products(arguments)
    if arguments.command == 'compare-saved-cases':
        return _compare_saved_cases(arguments)
    if arguments.command in ('compare-saved-seeds', 'compare-saved-switches', 'compare-saved-conditions'):
        if arguments.expect_inventory and len(arguments.expect_inventory) != 1:
            print('Give --expect-inventory once.', file=sys.stderr)
            return 1
        pin = arguments.expect_inventory[0] if arguments.expect_inventory else None
        if arguments.command == 'compare-saved-seeds':
            return _compare_saved_seeds(arguments, pin)
        if arguments.command == 'compare-saved-switches':
            return _compare_saved_switches(arguments, pin)
        return _compare_saved_conditions(arguments, pin)
    if arguments.command == 'compare-saved-weights':
        return _compare_saved_weights(arguments)
    if arguments.command == 'gpu-status':
        return _gpu_status(arguments)
    if arguments.command == 'doctor':
        from . import doctor
        needs_folder = arguments.interpreter is not None or arguments.benchmark is not None or arguments.check_run_paths
        if ((needs_folder and arguments.folder is None)
                or (arguments.environment is not None and arguments.interpreter is None)):
            print('Use tu doctor PROJECT [--check-run-paths] [--benchmark NAME] [--interpreter PYTHON [--environment NAME]].',
                  file=sys.stderr)
            return 2
        report = doctor.diagnose(arguments.folder, environment=arguments.environment, interpreter=arguments.interpreter,
                                 benchmark=arguments.benchmark, check_run_paths=arguments.check_run_paths)
        if arguments.json:
            _json(report)
        else:
            for row in report['checks']:
                print({True: 'OK', False: 'FAIL', None: 'SKIP'}[row['ok']], row['check'], '·', row['detail'])
                if 'action' in row:
                    print('  ' + row['action'])
        return 0 if report['ok'] else 1
    if arguments.command == 'decision-proposal':
        return _decision_proposal(arguments)
    if arguments.command in ('script', 'trial'):
        try:
            _script_options(arguments)
            if arguments.from_preview is not None:
                arguments.saved_preview = _read_script_preview(arguments.from_preview)
        except UsageError as exc:
            print(str(exc), file=sys.stderr)
            return 2
    if arguments.command == 'script' and arguments.preview:
        if arguments.database_url is not None:
            print('Preview without --database-url; a declaration does not open a database.', file=sys.stderr)
            return 2
        if arguments.sources_from == arguments.study == '-':
            print('Read only one preview input from standard input.', file=sys.stderr)
            return 2
        try:
            return _script(arguments, None)
        except UsageError as exc:
            print(str(exc), file=sys.stderr)
            return 2
    if arguments.command == 'case-context':
        from . import case_context
        return case_context.run(arguments)
    if arguments.command == 'resume' and arguments.require_final_match:
        if (not arguments.include_final or arguments.summary or arguments.build or arguments.yes or arguments.env
                or arguments.connect is not None or arguments.followup is not None or arguments.view):
            print('Use --require-final-match with --include-final for inspection only.', file=sys.stderr)
            return 2
    if arguments.command == 'resume' and arguments.summary:
        if arguments.include_final or not _receipt_only(arguments):
            print('Use --summary alone or with --json. It lists all panels without checking them. '
                  'Drop --summary to preview with --include-final.', file=sys.stderr)
            return 2
        return _receipt_summary(arguments)
    if arguments.command == 'case-followup':
        from . import v1
        fields = (arguments.outcome, arguments.evidence, arguments.limitation, arguments.next_experiment)
        if arguments.from_study is not None:
            if any(value is not None for value in (*fields, arguments.comparison)):
                print('Use --from-study without author text or --comparison.', file=sys.stderr)
                return 2
            try:
                text = _read_receipt(arguments.receipt).decode('utf-8')
                print(v1.followup_from_study(arguments.folder, text, arguments.from_study, check=arguments.check), end='')
            except (UsageError, UnicodeError, v1.Error) as exc:
                print(str(exc), file=sys.stderr)
                return 1
            return 0
        if arguments.check is not None or None in fields:
            print('Choose --from-study NAME.md with optional --check or provide all four author fields.', file=sys.stderr)
            return 2
    if arguments.command == 'saved-case':
        if arguments.receipt_only and (arguments.check is None or arguments.text or arguments.history
                                       or arguments.against_plan or arguments.view or arguments.offset is not None
                                       or arguments.followup is not None):
            print('Use --receipt-only with --check for one study, optionally with --from-plan.', file=sys.stderr)
            return 2
        if arguments.check is None:
            return _read_decision(arguments)
        if arguments.protocol:
            print('Read the committed protocol separately from checking local evidence.', file=sys.stderr)
            return 2
    if arguments.command == 'compare-saved-evidence':
        from . import saved_comparison, saved_comparison_refusal, snapshot

        selected = dict(metric=arguments.metric, baseline_benchmark=arguments.baseline_benchmark,
                        baseline_subject=arguments.baseline_subject, candidate_benchmark=arguments.candidate_benchmark,
                        candidate_subject=arguments.candidate_subject)
        pinned = arguments.from_review_note
        if arguments.coverage and pinned is None and (arguments.check_review is not None
                                                      or arguments.metrics is not None
                                                      or arguments.save_review is not None):
            print('Use --coverage with one --metric and --revision; do not save or recheck it as a report.',
                  file=sys.stderr)
            return 2
        if arguments.check_review is not None or pinned is not None:
            if any(value is not None for value in (*selected.values(), arguments.metrics, arguments.save_review)):
                option = '--from-review-note' if pinned is not None else '--check-review'
                print(f'Use {option} without manual selectors or --save-review.', file=sys.stderr)
                return 2
        elif arguments.metrics is not None:
            if any(value is None for key, value in selected.items() if key != 'metric') or arguments.save_review:
                print('With --metrics, specify both benchmarks and subjects without --save-review.', file=sys.stderr)
                return 2
        elif any(value is None for value in selected.values()):
            print('With --revision, specify both benchmarks and subjects and the metric.', file=sys.stderr)
            return 2
        try:
            if arguments.check_review is not None:
                result = saved_comparison.check_review(arguments.folder, arguments.check_review)
            elif pinned is not None:
                options = {'coverage': True} if arguments.coverage else {}
                result = saved_comparison.check_review_note(arguments.folder, *pinned, **options)
            elif arguments.metrics is not None:
                del selected['metric']
                result = saved_comparison.compare_many(arguments.folder, revision=arguments.revision,
                                                       metrics=arguments.metrics, **selected)
            elif arguments.coverage:
                result = saved_comparison.compare_coverage(arguments.folder, revision=arguments.revision, **selected)
            else:
                result = saved_comparison.compare(arguments.folder, revision=arguments.revision, **selected)
                if arguments.save_review is not None:
                    _write_comparison(arguments.save_review, result, label='saved evidence comparison')
        except (ValueError, OSError, snapshot.SnapshotError, UsageError) as exc:
            if pinned is not None:
                message = saved_comparison_refusal.refusal(exc)
                if arguments.json or arguments.compact:
                    _json(message)
                reason = message['error']
                print(f"Committed review refused ({reason['code']}). Next action: {reason['next_action']}.",
                      file=sys.stderr)
                return 1
            if arguments.coverage:
                _json(saved_comparison_refusal.refusal(exc))
                return 1
            if arguments.json or arguments.compact:
                original = exc.__context__ if isinstance(exc, UsageError) else None
                _json(saved_comparison_refusal.refusal(original if isinstance(original, OSError) else exc))
            print(str(exc), file=sys.stderr)
            return 1
        if pinned is not None:
            _pinned_report_json(result, compact=arguments.compact)
        elif arguments.compact:
            _compact_json(result)
        else:
            _json(result)
        return 0
    if arguments.command == 'export':
        return _export(arguments)
    if arguments.command == 'preview-export':
        from . import snapshot, v1
        try:
            result = v1.preview(arguments.folder, current_only=arguments.snapshot)
        except (ValueError, OSError, snapshot.SnapshotError) as exc:
            print(str(exc), file=sys.stderr)
            return 1
        if arguments.json:
            _json(result)
        else:
            print(result['inventory'])
        return 0
    if arguments.command == 'experiment-notes':
        from . import v1
        try:
            result = v1.read_experiment_notes(arguments.folder)
        except v1.Error as exc:
            print(str(exc), file=sys.stderr)
            return 1
        if arguments.json:
            _json(result)
            return 0
        print('Experiment notes · author reports unchecked · Git', result['commit'])
        if not result['notes']:
            print('No committed experiment reports found for this project.')
            if not result['omitted'] and arguments.folder.isprintable():
                import re
                import shlex
                revision = result['commit']
                if re.fullmatch(r'(?:[0-9a-f]{40}|[0-9a-f]{64})', revision):
                    command = shlex.join(['tu', 'decision-proposal', 'list', '--revision', revision,
                                          '--', arguments.folder])
                    if _stdout_exact(command):
                        print('If the author shared proposals, list them separately at this same Git commit:')
                        print(command)
        for note in result['notes']:
            print(note['path'], '·', ', '.join(note['targets']))
            if 'study' in note:
                _decision_summary(arguments.folder, dict(path=os.path.basename(note['path']), study=note['study']),
                                  listed_commit=result['commit'])
            else:
                print(note.get('text', note.get('problem')))
        if result['omitted']:
            print(result['omitted'], 'additional notes omitted. Review them in Git.')
        return 0
    if arguments.command in ('experiment', 'sources', 'capture'):
        from . import v1
        try:
            if arguments.command == 'experiment':
                return _print_experiment(arguments, v1.experiment(arguments.code_root, arguments.label))
            if arguments.command == 'capture':
                return _script(arguments, None)
            _json(v1.sources(arguments.code_root, arguments.argv))
            return 0
        except UsageError as exc:
            print(str(exc), file=sys.stderr)
            return 2
        except v1.Error as exc:
            print(str(exc), file=sys.stderr)
            return 1
    if arguments.command == 'check':
        return _check(arguments)
    if arguments.command == 'note':
        return _note(arguments)
    if arguments.command in ('home', 'new'):
        from .local import SettingsError

        try:
            return _home(arguments) if arguments.command == 'home' else _new(arguments)
        except (UsageError, SettingsError) as exc:
            print(str(exc), file=sys.stderr)
            return 2
    return _database_command(arguments)


if __name__ == '__main__':
    sys.exit(usage.command(main))
