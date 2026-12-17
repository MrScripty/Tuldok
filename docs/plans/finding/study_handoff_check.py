"""Exercise a signed-in author on the voting delivery or the saved control study."""
from tuldok_project import v1


def check(page, folder, shots, voting_note):
    errors, reviews, drafts = [], [], []
    page.set_default_timeout(8500)
    page.on('pageerror', lambda error: errors.append(str(error)))

    def observe(request):
        if request.url.endswith('/api/project/output_table') and request.post_data_json.get('review'):
            reviews.append(request.post_data_json)
        if request.url.endswith('/api/project/handoff'):
            drafts.append(request.post_data_json)

    def button(name):
        return page.get_by_role('button', name=name, exact=True)

    def field(name):
        return page.get_by_label(name, exact=True)

    page.on('request', observe)
    initial = {p: p.read_bytes() for p in (folder / 'notes').glob('*.md')}
    saved = folder / 'notes/validation-case.md'
    controlled = saved.exists() and 'tuldok-controls-v1' in saved.read_text()
    with v1.Project(folder) as client:
        runs = client.call('runs')
        original = client.resume((saved if controlled else voting_note).read_text(), report=True)
        assert original['state'] == 'matched'
        source, baseline = (original['table'][k] for k in ('source', 'baseline'))
        columns = original['table']['summary']['columns']
        study = original['study']
        name = 'check-controls.md' if controlled else source['reference'].split('/')[1] + '.md'
        page.locator('.ov-row').first.wait_for()
        page.get_by_role('link', name='Train', exact=True).press('Enter')
        if controlled:
            with page.expect_file_chooser() as picker:
                button('Choose file').press('Enter')
            picker.value.set_files(saved)
            button('Check validation').press('Enter')
            button('Regressed · 2').press('Enter')
        else:
            page.locator(f'button.row.run[data-run="{source["run"]}"]').press('Enter')
            button('Inspect CSV · cases').press('Enter')
            field('Baseline output').select_option(label='steps/neighbors · cases · ' + baseline['run'][:8])
            for label, key in [('Case ID', 'key'), ('Reference', 'truth'),
                               ('Selected prediction', 'prediction'), ('Baseline prediction', 'baseline')]:
                field(label).select_option(columns[key])
            button('Compare predictions').press('Enter')
            page.get_by_role('table', name='Paired predictions').wait_for()
            with page.expect_response('**/api/project/output_table') as later:
                button('Next').press('Enter')
            assert later.value.json()['offset'] > 0
            field('Selected prediction').select_option('majority')  # unapplied edit
        page.get_by_role('table', name='Paired predictions').wait_for()
        assert not reviews and not drafts
        def review_response(reply):
            return reply.url.endswith('/api/project/output_table') and reply.request.post_data_json.get('review')

        prepare = button('Prepare validation study')

        def different_pair(route):
            assert route.request.post_data_json.get('review')
            response = route.fetch()
            data = response.json()
            data['baseline']['file_sha256'] = '0' * 64
            route.fulfill(response=response, json=data)

        prepare.wait_for()
        page.route('**/api/project/output_table', different_pair, times=1)
        prepare.press('Enter')
        page.get_by_text('The reviewed predictions differ', exact=False).wait_for()
        assert not field('Study filename').count() and not drafts and len(reviews) == 1
        with page.expect_response(review_response) as response:
            prepare.press('Enter')
        compare = dict(run=baseline['run'], output='cases', **columns)
        options = dict(include=original['validation'], controls=study['view']['controls'],
                       outcome='regressed') if controlled else {}
        checked = client.table(source['run'], 'cases', compare=compare, review=True, **options)
        assert response.value.json() == checked and len(reviews) == 2 and not drafts
        if controlled:
            assert checked['total'] == 2
            for item in checked['controls']:
                page.get_by_text(item['description'], exact=True).wait_for()
        note = field('Study filename')
        note.wait_for()
        if controlled:
            assert 'study_filename' not in checked and not note.input_value()
        else:
            assert note.input_value() == checked['study_filename'] == name
            assert 'study_filename' not in checked['review']
        labels = dict(question='Research question', outcome='What happened', evidence='Evidence',
                      limitation='Limitation', next_experiment='Next experiment')
        prose = {k: study[k] for k in labels}
        for key, label in labels.items():
            field(label).fill(prose[key])
        variables = ['DATA'] if controlled else []
        expected = client.handoff(review=checked['review'], note=name, study=prose, variables=variables)
        if not controlled:
            assert expected == voting_note.read_text()
        preview, download = field('Markdown preview'), button('Download study')
        submit = button('Preview validation study')
        note.fill('../bad.md')
        submit.press('Enter')
        page.get_by_text('Use one lowercase .md filename', exact=False).first.wait_for()
        assert not preview.count() and not download.count()
        note.fill(name)
        page.set_viewport_size({'width': 480, 'height': 852})
        assert page.locator('#main').evaluate('e => e.scrollWidth <= e.clientWidth')
        page.set_viewport_size({'width': 1366, 'height': 850})
        panel = page.get_by_role('region', name='Validation study draft')
        panel.evaluate("e => e.scrollIntoView({block:'start'})")
        page.screenshot(path=shots / 'study-draft.png', animations='disabled')
        held = []
        pattern = '**/api/project/handoff'
        page.route(pattern, lambda route: held.append((route, route.fetch())), times=1)
        submit.press('Enter')
        for _ in range(100):
            if held:
                break
            page.wait_for_timeout(50)
        (route, reply), = held
        assert reply.json()['markdown'] == expected
        field('Limitation').fill('Changed while checking')
        with page.expect_response(pattern):
            route.fulfill(response=reply)
        assert not preview.count() and not download.count()
        field('Limitation').fill(prose['limitation'])
        submit.press('Enter')
        preview.wait_for()
        assert preview.input_value() == expected
        assert drafts[-1]['review'] == checked['review'] and drafts[-1]['study'] == prose
        assert len(drafts) == 3 and len(reviews) == 2
        with page.expect_download() as file:
            download.press('Enter')
        assert file.value.suggested_filename == name
        file.value.save_as(shots / name)
        assert (shots / name).read_bytes() == expected.encode()
        replay = client.resume(expected, report=True)
        assert replay['coverage']['final'] == 'undeclared' and replay['state'] == 'matched'
        assert replay['study']['prerequisites'] == study['prerequisites']
        assert replay['table'] == original['table']
        note.fill('another.md')
        assert not preview.count() and not download.count()
        if controlled:
            field('Selected prediction').select_option('majority')
            button('Compare predictions').press('Enter')
            page.get_by_text('New comparison', exact=False).first.wait_for()
            assert not note.count()
            with page.expect_response(review_response) as other:
                prepare.press('Enter')
            assert 'controls' not in other.value.json()['review']['view']
            assert not field('Limitation').input_value()
        # The old editor must be gone even before the new session finishes reading.
        if not controlled:
            held.clear()
            page.route(pattern, lambda route: held.append((route, route.fetch())), times=1)
            with page.expect_request(pattern):
                submit.press('Enter')
            for _ in range(100):
                if held:
                    break
                page.wait_for_timeout(50)
        assert not page.evaluate("""() => {
            window.dispatchEvent(new CustomEvent('tuldok-session'));
            return !!document.querySelector('.study-editor');
        }""")
        if not controlled:
            (route, reply), = held
            with page.expect_response(pattern):
                route.fulfill(response=reply)
        page.get_by_role('table', name='Paired predictions').wait_for(state='detached')
        assert not note.count() and not preview.count()
        assert client.call('runs') == runs and not errors, errors
        assert initial == {p: p.read_bytes() for p in (folder / 'notes').glob('*.md')}


def recipient(page, folder, shots, download):
    """Reopen the actual author download with a separate local product store."""
    page.set_default_timeout(10000)
    errors = []
    page.on('pageerror', lambda error: errors.append(str(error)))
    with v1.Project(folder) as client:
        runs = client.call('runs')
        expected = client.resume(download.read_text(), report=True)
        assert expected['coverage']['final'] == 'undeclared'
        assert download.read_bytes() == (folder / 'notes' / download.name).read_bytes()
        page.locator('.ov-row').first.wait_for()
        page.get_by_role('link', name='Train', exact=True).press('Enter')
        with page.expect_file_chooser() as picker:
            page.get_by_role('button', name='Choose file').press('Enter')
        picker.value.set_files(download)
        with page.expect_response('**/api/project/resume') as reply:
            page.get_by_role('button', name='Check validation', exact=True).press('Enter')
        answer = reply.value.json()
        assert answer['state'] == expected['state'] and answer['study'] == expected['study']
        assert answer['files'] == expected['files'] and answer['coverage'] == expected['coverage']
        evidence = page.get_by_role('region', name='Validation study comparison')
        evidence.get_by_text(expected['study']['question'], exact=True).wait_for()
        if runs['runs']:
            assert answer['state'] == 'matched' and answer['plan']['counts']['build'] == 0
            assert all(f['producer'] == 'different-run' for f in answer['files'])
            assert answer['table'] == expected['table']
            evidence.get_by_role('button', name='Regressed · 1').press('Enter')
            page.get_by_text('1–1 of 1', exact=True).wait_for()
            assert page.get_by_role('table', name='Paired predictions').locator('tbody td').all_inner_texts() == [
                '1242', '1', '1', '2', 'regressed']
        else:
            assert answer['state'] == 'needs-build' and answer['plan']['counts']['build'] == 2
            page.get_by_role('button', name='Review validation rebuild').wait_for()
            assert not evidence.get_by_label('Exact case ID').count()
        assert client.call('runs') == runs and not errors, errors
