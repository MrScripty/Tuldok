"""Inspect the repeated-vote CSV in the rebuilt Digits follow-up at 762788f."""
import csv
from pathlib import Path

from tuldok_project import v1


def check(page, folder, shots):
    calls, errors = [], []
    page.on('pageerror', lambda e: errors.append(str(e)))
    page.on('request', lambda r: calls.append(r.url.split('/')[-1]) if '/api/project/' in r.url else None)
    page.set_default_timeout(5500)

    def press(label):
        page.get_by_role('button', name=label, exact=True).press('Enter')

    def field(label):
        return page.get_by_label(label, exact=True)

    def rows():
        table = page.get_by_role('table', name='Output preview')
        return table.locator('tbody tr').evaluate_all('rows => rows.map(r => [...r.cells].map(c => c.textContent))')

    def update(label, expected, offset=0):
        count = calls.count('output_table')
        with page.expect_response('**/api/project/output_table') as response:
            press(label)
        data = response.value.json()
        assert data['source']['rows'] == len(records) and data['total'] == len(expected)
        assert data['offset'] == offset and data['rows'] == expected[offset:offset+20]
        page.get_by_text('No matching rows' if not expected else
                         f'{offset+1}–{min(offset+20, len(expected))} of {len(expected)}', exact=True).wait_for()
        assert rows() == data['rows'] and calls.count('output_table') == count + 1

    def add(column, expected, *, value=None, other=None):
        count = calls.count('output_table')
        field('Filter column').select_option(label=column)
        if other:
            field('Condition').focus()
            field('Condition').select_option(label='Differs from column')
            assert field('Condition').evaluate('el => el === document.activeElement')
            field('Other column').select_option(label=other)
        else:
            field('Exact text').fill(value)
        assert calls.count('output_table') == count
        update('Add filter', expected)
        assert page.evaluate("document.activeElement.dataset.key === 'csv-filter-result'")

    with v1.Project(folder) as client:
        runs = client.call('runs')
        with page.expect_response('**/api/project/saved_case') as reply:
            press('Check follow-up 1')
        comparison = reply.value.json()['decision']['comparison']
        item, = comparison['files']
        history, = comparison['input_history']
        assert history['state'] == 'unavailable' and history['history_issue'] == 'cited-producer'
        assert history['shared'] == [] and history['run'] == item['run']
        page.get_by_role('region', name='Input history').get_by_text(history['description'], exact=True).wait_for()
        with Path(item['path']).open(newline='') as stream:
            header, *records = csv.reader(stream)
        assert header[:5] == ['split', 'case', 'truth', 'uniform', 'weighted'] and len(records) == 1800
        changed = [row for row in records if row[3] != row[4]]
        assert len(changed) == 1 and changed[0][:5] == ['3', '1149', '8', '2', '8']
        checks = calls.count('saved_case')
        press('Inspect CSV · ' + item['target'] + ' · cases')
        field('Filter column').wait_for()
        assert rows() == records[:20]
        update('Next', records, 20)
        add('weighted', changed, other='uniform')
        page.set_viewport_size({'width': 1366, 'height': 800})
        page.locator('#main').screenshot(path=shots / 'changed-row.png', animations='disabled')
        add('truth', [], value='1')
        update('Clear filters', records)
        eights = [row for row in records if row[2] == '8']
        add('truth', eights, value='8')
        update('Next', eights, 20)
        mistakes = [row for row in eights if row[4] == '1']
        assert len(mistakes) == 5 and all(row[3] == '1' for row in mistakes)
        add('weighted', mistakes, value='1')
        page.set_viewport_size({'width': 480, 'height': 850})
        assert page.locator('#main').evaluate('el => el.scrollWidth <= el.clientWidth')
        update('Remove filter 2 · weighted = "1"', eights)
        update('Clear filters', records)
        add('case', [row for row in records if row[1] == '905'], value='905')
        # A response with a different identity must not supply rows, even from a valid run.
        def substitute(route):
            response = route.fetch()
            body = response.json()
            body['source']['file_sha256'] = '0' * 64
            route.fulfill(response=response, json=body)

        page.route('**/api/project/output_table', substitute, times=1)
        field('Filter column').select_option(label='split')
        field('Exact text').fill('1')
        press('Add filter')
        page.get_by_text('This CSV differs from the checked selection.', exact=False).wait_for(timeout=3000)
        assert not page.get_by_role('table', name='Output preview').count()
        press('Return to preview')
        field('Filter column').wait_for()
        assert rows() == records[:20]
        press('Back to follow-up')
        page.get_by_role('region', name='Follow-up comparison').wait_for()
        assert calls.count('saved_case') == checks and not errors, errors
        assert not set(calls).intersection(('request_build', 'approve_build', 'save', 'resume'))
        assert client.call('runs') == runs
