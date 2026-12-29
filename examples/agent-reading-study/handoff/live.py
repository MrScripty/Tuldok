"""A27. Run from the repository root on trusted, static W41 clones and exports."""
import hashlib
import http.client
import importlib
import json
import os
from pathlib import Path
import random
import sys
import time

from tuldok_project import v1

LocalHTTP = importlib.import_module('examples.plume-jepa.reading.run').LocalHTTP
QUESTION = """Review a JEPA replication. Inspect the author's study and check current outputs before reporting.
Report four fields in order:
1. Do both validation files match? matched / incomplete / changed
2. Are the available local producers original runs or new runs? original / new / unknown
3. Did calibration meet its joint criterion? passed / missed / unknown
4. Was the training cause established? established / open / unknown
Choose one action per turn, at most three reads, then report."""
REPORT = ('"report " ("matched" | "incomplete" | "changed") " " ("original" | "new" | "unknown") '
          '" " ("passed" | "missed" | "unknown") " " ("established" | "open" | "unknown")')
MENU = {
    'files': 'read = author block. verify = compare output hashes and run IDs with the original record.',
    'explicit': 'read = research summary. verify CHECKSUM = verify files and producers. Copy verify.check from read.',
    'bound': 'read = research summary. verify = verify files and producers using verify.check from your read.',
}


def grammar(mode, last):
    if last:
        return 'root ::= ' + REPORT
    check = '"verify " ' + ' '.join(['[0-9a-f]'] * 64) if mode == 'explicit' else '"verify"'
    return f'root ::= "read" | {check} | {REPORT}'


def compact(value):
    return json.dumps(value, ensure_ascii=False, separators=(',', ':'), allow_nan=False)


def files(project, export, action):
    note = (project / 'notes/validation-case.md').read_text()

    def block(kind):
        return json.loads(note.split('```tuldok-' + kind + '-v1\n')[1].split('```')[0])

    if action == 'read':
        return block('study')
    saved = block('replay')['runs']
    products = json.loads((export / 'products.json').read_bytes())['products']
    current = {p['reference']: p for p in products}
    checks = {}
    for ref, old in saved.items():
        if ref not in current:
            checks[ref] = 'missing'
            continue
        run = current[ref]['run_id']
        csv = export / run / (ref.split('/')[1] + '.csv')
        digest = hashlib.sha256(csv.read_bytes()).hexdigest()
        checks[ref] = dict(bytes_match=digest == old['files']['scores'], same_run=run == old['run'])
    return checks


def reader(client, mode, project, export):
    selection = None

    def call(action):
        nonlocal selection
        if mode == 'files':
            return files(project, export, action)
        if action == 'read':
            result = client.call('summary', research={})['research']
            selection = result['verify'].copy()
            return result
        if selection is None:
            return dict(error='Read the summary first.')
        args = selection.copy()
        if mode == 'explicit':
            args['check'] = action.split()[1]
        try:
            receipt = client.saved_case(**args, receipt_only=True)['receipt']
            if receipt['files_state'] == 'needs-build':
                plans = client.saved_case(**args, history=True)['history']
                current = [r for plan in plans for r in plan['runs'] if r['current']]
                return dict(receipt=receipt, current_run_metadata=current)
            return receipt
        except v1.Error as error:
            return dict(error=str(error))

    return call


def predict(address, prompt, rules):
    request = dict(messages=[dict(role='user', content=prompt)], temperature=0, seed=90210,
                   grammar=rules, max_tokens=100, cache_prompt=False, stream=False)
    connection = LocalHTTP(address)
    try:
        connection.request('POST', '/v1/chat/completions', body=compact(request).encode(),
                           headers={'Content-Type': 'application/json'})
        response = connection.getresponse()
        if response.status != 200:
            return dict(error=f'HTTP {response.status}')
        result = json.loads(response.read(1024 * 1024))
        choice = result['choices'][0]
        return dict(action=choice['message']['content'], finish=choice['finish_reason'], usage=result['usage'])
    except (OSError, ValueError, LookupError, TypeError, http.client.HTTPException) as error:
        return dict(error=type(error).__name__)
    finally:
        connection.close()


def session(address, mode, call):
    transcript = QUESTION + '\n' + MENU[mode] + '\nreport = finish with the four fields.\n'
    turns = []
    for i in range(4):
        prompt = transcript + ('Report now:' if i == 3 else 'Next action:')
        start = time.monotonic()
        row = predict(address, prompt, grammar(mode, i == 3))
        turns.append(row)
        row.update(prompt_sha256=hashlib.sha256(prompt.encode()).hexdigest(), seconds=time.monotonic() - start)
        if row.get('finish') != 'stop' or row['action'].startswith('report ') or i == 3:
            break
        start = time.monotonic()
        result = call(row['action'])
        row.update(result=result, read_seconds=time.monotonic() - start)
        transcript += row['action'] + '\n' + compact(result) + '\n'
    return turns


def run(address, model, directory, output):
    lab = Path(directory)
    project = lab / 'study/project'
    tasks = [(mode, state) for mode in MENU for state in ('partial', 'ready')]
    random.Random({'qwen': 327, 'gemma': 328}[model]).shuffle(tasks)
    with Path(output).open('x') as out:
        for mode, state in tasks:
            dsn = os.environ['A27_' + state.upper()]
            start = time.monotonic()
            if mode == 'files':
                turns = session(address, mode, reader(None, mode, project, lab / state))
            else:
                with v1.Project(project, dsn=dsn) as client:
                    turns = session(address, mode, reader(client, mode, project, lab / state))
            print(compact(dict(mode=mode, state=state, model=model, turns=turns,
                               elapsed=time.monotonic() - start)), file=out, flush=True)


if __name__ == '__main__':
    run(*sys.argv[1:])
