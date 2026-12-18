"""Inspect the two committed validation outputs named by the third independent Digits delivery."""
import json
import subprocess
import sys

from tuldok_project import v1


def check(page, folder, shots):
    calls, errors = [], []
    page.set_default_timeout(12000)
    page.on('pageerror', lambda e: errors.append(str(e)))
    page.on('request', lambda req: calls.append((req.url.rsplit('/', 1)[-1], req.post_data_json))
            if '/api/project/' in req.url else None)
    receipt = folder.parent / 'study.json'
    cli = [sys.executable, '-B', '-m', 'tuldok_project', 'resume', folder, receipt, '--table', 'neighbors', 'cases',
           '--compare', 'baseline', 'cases', 'case', 'truth', 'neighbors', 'centroid', '--outcome', 'regressed', '--json']
    expected = json.loads(subprocess.check_output(cli))
    table = expected['table']
    assert table['summary']['matched'] == 360 and table['counts']['improved'] == 18
    assert table['rows'] == [['1279', '8', '8', '1', 'regressed'], ['1409', '8', '8', '1', 'regressed']]
    selected, baseline = (table[side]['run'] for side in ('source', 'baseline'))

    def button(name):
        return page.get_by_role('button', name=name, exact=True)

    def choose(label, value):
        page.get_by_label(label, exact=True).select_option(label=value)

    def requests(name):
        return [args for method, args in calls if method == name]

    def select_report(path):
        with page.expect_file_chooser() as chooser:
            button('Choose file').press('Enter')
        chooser.value.set_files(path)

    def compare_predictions():
        for label, name in [('Case ID', 'case'), ('Reference', 'truth'), ('Selected prediction', 'neighbors'),
                            ('Baseline prediction', 'centroid')]:
            choose(label, name)
        button('Compare predictions').press('Enter')
        button('Improved · 18').wait_for()
        with page.expect_response('**/api/project/output_table') as paired:
            button('Regressed · 2').press('Enter')
        assert paired.value.json() == table
        rows = page.get_by_role('table', name='Paired predictions').locator('tbody tr')
        page.get_by_text('1–2 of 2', exact=True).wait_for()
        assert rows.evaluate_all('(rows)=>rows.map(tr=>[...tr.cells].map(td=>td.innerText))') == table['rows']
        return rows

    with v1.Project(folder) as client:
        before = client.call('runs')
        page.get_by_role('link', name='Train', exact=True).press('Enter')
        button('Choose file').wait_for()
        calls.clear()
        select_report(receipt)
        assert not requests('resume')
        with page.expect_response('**/api/project/resume') as reply:
            button('Check validation').press('Enter')
        result = reply.value.json()
        assert result['files'] == expected['files'] and result['coverage']['final'] == 'omitted'
        report = page.get_by_role('region', name='Local receipt check')
        report.get_by_text('Validation matched', exact=True).wait_for()
        report.locator('summary').filter(has_text='Inspect 2 files').press('Enter')
        assert selected in report.inner_text() and baseline in report.inner_text()
        assert not requests('output_table')
        buttons = report.get_by_role('button').all_text_contents()
        print('Report actions', buttons, flush=True)
        assert set(buttons) == {'Inspect CSV · steps/neighbors · cases', 'Inspect CSV · steps/baseline · cases',
                                'Choose columns'}
        original = report.inner_text()
        with page.expect_response('**/api/project/output_table') as preview:
            button('Inspect CSV · steps/neighbors · cases').press('Enter')
        assert preview.value.json()['source']['run'] == selected
        button('Compare classification predictions').press('Enter')
        options = page.get_by_label('Baseline output', exact=True).locator('option').all_text_contents()
        control = 'steps/baseline · cases · ' + baseline[:8]
        assert options == ['Choose…', 'Same output', control], options
        choose('Baseline output', control)
        rows = compare_predictions()
        page.screenshot(path=shots / 'receipt-predictions.png', animations='disabled')
        page.set_viewport_size({'width': 480, 'height': 852})
        assert page.locator('#main').evaluate('e => e.scrollWidth <= e.clientWidth')
        assert rows.evaluate_all('(rows)=>rows.map(tr=>[...tr.cells].map(td=>td.innerText))') == table['rows']
        page.set_viewport_size({'width': 1366, 'height': 768})
        button('Back to receipt').press('Enter')
        report.get_by_text('Final omitted', exact=True).wait_for()
        assert report.inner_text() == original
        reads = requests('output_table')
        assert [r['run'] for r in reads] == [selected, baseline, selected, selected], reads
        assert all(r['compare']['run'] == baseline for r in reads[2:])
        assert len(requests('resume')) == 1 and not requests('products')
        # Begin a fresh check and open the control first, as in the independent review.
        with page.expect_response('**/api/project/resume'):
            button('Check validation').press('Enter')
        report.get_by_text('Validation matched', exact=True).wait_for()
        button('Inspect CSV · steps/baseline · cases').press('Enter')
        page.get_by_role('table', name='Output preview').wait_for()
        button('Back to receipt').press('Enter')
        button('Inspect CSV · steps/neighbors · cases').press('Enter')
        button('Compare classification predictions').press('Enter')
        choose('Baseline output', control)
        compare_predictions()
        button('Back to receipt').press('Enter')
        report.get_by_text('Final omitted', exact=True).wait_for()
        repeat = requests('output_table')[len(reads):]
        assert [r['run'] for r in repeat] == [baseline, selected, selected, selected], repeat
        assert all(r['compare']['run'] == baseline for r in repeat[2:])
        assert len(requests('resume')) == 2 and not requests('products')
        # A complete authorized replay must not add the frozen file to the validation comparison.
        with page.expect_response('**/api/project/resume') as full:
            button('Check validation and final').press('Enter')
        assert full.value.json()['coverage']['final'] == 'matched'
        report.get_by_text('Final matched', exact=True).wait_for()
        assert report.get_by_role('button').all_text_contents() == buttons
        button('Inspect CSV · steps/neighbors · cases').press('Enter')
        button('Compare classification predictions').press('Enter')
        assert page.get_by_label('Baseline output', exact=True).locator('option').all_text_contents() == options
        # A new scope needs its own columns. Switching away and back within it can reuse them.
        choose('Baseline output', control)
        page.get_by_label('Case ID', exact=True).wait_for()
        choose('Baseline output', 'Same output')
        choose('Baseline output', control)
        page.get_by_label('Case ID', exact=True).wait_for()
        button('Back to receipt').press('Enter')
        report.get_by_text('Final matched', exact=True).wait_for()
        assert len(requests('resume')) == 3 and len(requests('output_table')) == 10 and not requests('products')

        # Simulate a preview from a different file at the same run and output.
        def different_preview(route):
            response = route.fetch()
            data = response.json()
            data['source']['file_sha256'] = '0' * 64
            route.fulfill(response=response, json=data)

        with page.expect_response('**/api/project/resume'):
            button('Check validation').press('Enter')
        report.get_by_text('Validation matched', exact=True).wait_for()
        mismatch = page.get_by_text('This CSV differs from the checked selection.', exact=False)
        page.route('**/api/project/output_table', different_preview, times=1)
        button('Inspect CSV · steps/baseline · cases').press('Enter')
        mismatch.wait_for(timeout=3000)
        assert not page.get_by_role('table', name='Output preview').count()
        button('Back to receipt').press('Enter')
        button('Inspect CSV · steps/neighbors · cases').press('Enter')
        button('Compare classification predictions').press('Enter')
        page.route('**/api/project/output_table', different_preview, times=1)
        choose('Baseline output', control)
        mismatch.wait_for()
        assert not page.get_by_label('Case ID', exact=True).count()
        choose('Baseline output', 'Same output')
        with page.expect_response('**/api/project/output_table') as fresh:
            choose('Baseline output', control)
        assert fresh.value.json()['source'] == table['baseline']
        page.get_by_label('Case ID', exact=True).wait_for()
        button('Back to receipt').press('Enter')
        assert len(requests('output_table')) == 14 and not requests('products')

        # Start directly from the report. Both roles are explicit and the initial choice is empty.
        with page.expect_response('**/api/project/resume'):
            button('Check validation').press('Enter')
        report.get_by_text('Validation matched', exact=True).wait_for()
        pair = report.get_by_role('group', name='Compare validation predictions')
        start = len(requests('output_table'))
        changed_output = 'steps/neighbors · cases · ' + selected[:8]
        for label in ('Changed output', 'Baseline output'):
            field = pair.get_by_label(label, exact=True)
            assert field.locator('option').all_text_contents() == ['Choose…', control, changed_output]
            assert not field.input_value()
        assert button('Choose columns').is_disabled()
        choose('Changed output', changed_output)
        assert button('Choose columns').is_disabled()
        choose('Baseline output', control)
        page.set_viewport_size({'width': 480, 'height': 852})
        assert page.locator('#main').evaluate('e => e.scrollWidth <= e.clientWidth')
        page.set_viewport_size({'width': 1366, 'height': 768})
        pair.scroll_into_view_if_needed()
        page.screenshot(path=shots / 'receipt-direction.png', animations='disabled')
        assert len(requests('output_table')) == start
        button('Choose columns').press('Enter')
        page.get_by_label('Case ID', exact=True).wait_for()
        compare_predictions()
        button('Back to receipt').press('Enter')
        report.get_by_text('Final omitted', exact=True).wait_for()
        assert [r['run'] for r in requests('output_table')[start:]] == [selected, baseline, selected, selected]
        assert pair.get_by_label('Changed output').evaluate('s => s.selectedOptions[0].text') == changed_output
        choose('Changed output', control)
        choose('Baseline output', changed_output)
        button('Choose columns').press('Enter')
        for label, name in [('Case ID', 'case'), ('Reference', 'truth'), ('Selected prediction', 'centroid'),
                            ('Baseline prediction', 'neighbors')]:
            choose(label, name)
        with page.expect_response('**/api/project/output_table') as reversed_pair:
            button('Compare predictions').press('Enter')
        reverse = reversed_pair.value.json()
        assert reverse['source']['run'] == baseline and reverse['baseline']['run'] == selected
        assert reverse['counts']['improved'] == 2 and reverse['counts']['regressed'] == 18

        # Both files are allowed, but the requested roles must also match.
        def swapped(route):
            response = route.fetch()
            data = response.json()
            data['source'], data['baseline'] = data['baseline'], data['source']
            route.fulfill(response=response, json=data)

        page.route('**/api/project/output_table', swapped, times=1)
        button('Improved · 2').press('Enter')
        mismatch.wait_for()
        assert not page.get_by_role('table', name='Paired predictions').count()
        button('Back to receipt').press('Enter')
        assert len(requests('resume')) == 5 and not requests('products')
        before_damage = len(requests('output_table'))

        # Altering the original file hash breaks the author's validation trial citation.
        changed = json.loads(receipt.read_text())
        changed['runs']['steps/neighbors']['files']['cases'] = '0' * 64
        select_report(dict(name='damaged.json', mimeType='application/json', buffer=json.dumps(changed).encode()))
        with page.expect_response('**/api/project/resume') as invalid:
            button('Check validation').press('Enter')
        assert invalid.value.status == 400 and invalid.value.json()['code'] == 'invalid'
        report.get_by_text('Check the original validation trial citations', exact=False).wait_for()
        assert not report.get_by_role('button').count()
        # A separately generated receipt without trial citations can report the mismatch itself.
        changed = client.evidence(result['validation'])
        changed['runs']['steps/neighbors']['files']['cases'] = '0' * 64
        select_report(dict(name='different.json', mimeType='application/json', buffer=json.dumps(changed).encode()))
        with page.expect_response('**/api/project/resume') as different:
            button('Check validation').press('Enter')
        assert different.value.json()['state'] == 'different'
        report.get_by_text('Validation different', exact=True).wait_for()
        assert not report.get_by_role('button').count()
        assert len(requests('output_table')) == before_damage

        # Opening the same file directly from its run still allows exploratory controls.
        page.locator(f'button.row.run[data-run="{selected}"]').click()
        button('Inspect CSV · cases').press('Enter')
        other = page.get_by_label('Baseline output', exact=True)
        other.wait_for()
        assert len(other.locator('option').all_text_contents()) > len(options)
        assert not button('Back to receipt').count()
        assert before == client.call('runs')
    assert not set(name for name, _ in calls).intersection(('request_build', 'approve_build', 'save'))
    assert not errors, errors
