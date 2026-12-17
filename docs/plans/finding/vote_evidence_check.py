"""Inspect two independent studies in the signed-in rebuilt Digits delivery."""
import base64
import hashlib
from pathlib import Path

from tuldok_project import v1


def check(page, folder, shots):
    calls, errors = [], []
    page.on('pageerror', lambda error: errors.append(str(error)))
    page.on('request', lambda r: calls.append(r.url.rsplit('/', 1)[-1]) if '/api/project/' in r.url else None)
    page.set_default_timeout(10000)

    def button(label):
        return page.get_by_role('button', name=label, exact=True)

    def rows(table):
        return table.locator('tbody tr').evaluate_all('(rs) => rs.map(r => [...r.cells].map(c => c.textContent))')

    with v1.Project(folder) as client:
        before = client.call('runs')
        notes = v1.read_experiment_notes(folder)
        entries = [n for n in notes['notes'] if n.get('study')]
        assert len(entries) == 2
        entry, = [n for n in entries if n['study']['view']['output'] == 'votes']
        report = client.resume(entry['text'], report=True)
        assert report['state'] == 'matched' and report['coverage']['final'] == 'undeclared'
        assert len(report['files']) == 5 and report['plan']['counts']['build'] == 0
        figure, = [f for f in report['files'] if f.get('figure')]
        run, output = figure['run'], figure['name']
        expected = client.figure(run, output, sha256=figure['sha256'])
        table = report['table']
        source = table['source']
        detail = client.table(source['run'], 'neighbors')
        assert len(detail['rows']) == 15 and len(table['rows']) == 3
        assert [r[:4] for r in table['rows']] == [['1279', '8', '1', '1'], ['1409', '8', '1', '1'],
                                                  ['1242', '1', '1', '2']]
        page.locator('.ov-row').first.wait_for()
        page.get_by_role('link', name='Train', exact=True).press('Enter')
        with page.expect_response('**/api/project/experiment_notes') as reply:
            button('Open report').press('Enter')
        assert reply.value.json() == notes
        panel = page.get_by_role('region', name='Experiment notes')
        other, = [n for n in entries if n != entry]
        choice = button(other['study']['question'])
        choice.press('Enter')
        assert panel.locator('h3').inner_text() == other['study']['question']
        stale_check = button('Check validation study and show rows').element_handle()
        button('Back to reports').press('Enter')
        assert choice.evaluate('el => el === document.activeElement')
        assert not button('Check validation study and show rows').count()
        page.set_viewport_size({'width': 480, 'height': 852})
        assert page.locator('#main').evaluate('e => e.scrollWidth <= e.clientWidth')
        panel.screenshot(path=shots / 'report-list.png', animations='disabled')
        button(entry['study']['question']).press('Enter')
        assert panel.locator('h3').inner_text() == entry['study']['question']
        assert panel.locator('h3').evaluate('el => el === document.activeElement')
        stale_check.evaluate('button => button.click()')
        assert button('Check validation study and show rows').count() == 1
        assert 'resume' not in calls and calls.count('experiment_notes') == 1
        assert button('Choose file').is_visible()
        page.set_viewport_size({'width': 1280, 'height': 960})
        with page.expect_response('**/api/project/resume') as checked:
            button('Check validation study and show rows').press('Enter')
        assert checked.value.request.post_data_json == dict(receipt=entry['text'], report=True, include_final=False)
        result = checked.value.json()
        assert result['table'] == table and result['files'] == report['files']
        saved = page.get_by_role('region', name='Saved CSV view')
        saved.wait_for()
        assert rows(saved.get_by_role('table')) == table['rows']
        saved.evaluate("e => e.scrollIntoView({block:'center'})")
        page.screenshot(path=shots / 'vote-margins.png', animations='disabled')
        assert 'output_figure' not in calls
        show, hide = button('Show figure · examples'), button('Hide figure · examples')
        pattern = '**/api/project/output_figure'
        with page.expect_response(pattern) as opened:
            show.press('Enter')
        assert opened.value.request.post_data_json == dict(run=run, output=output, sha256=figure['sha256'])
        assert opened.value.json() == expected
        image = page.get_by_role('img', name=expected['title'])
        image.wait_for()
        image.evaluate('img => img.decode()')
        assert image.evaluate('img => [img.naturalWidth, img.naturalHeight]') == [1140, 792]
        assert image.get_attribute('src') == 'data:image/svg+xml;base64,' + expected['svg_base64']
        assert not page.locator('.step-figure svg, .step-figure object, .step-figure iframe').count()
        page.set_viewport_size({'width': 1280, 'height': 1100})
        page.locator('.step-figure').first.evaluate("e => e.scrollIntoView({block:'center'})")
        page.screenshot(path=shots / 'figure.png', animations='disabled')
        # Compare intrinsic pixels independently of fractional screenshot positions.
        raw = Path(figure['path']).read_bytes()
        assert hashlib.sha256(raw).hexdigest() == '86ddc2b917205d5504c89f829d7ad3c06bdde5cd97a1a003bdba79bf0285f74c'
        assert image.evaluate("""async (image, reference) => {
            const original = new Image();
            original.src = 'data:image/svg+xml;base64,' + reference;
            await original.decode();
            const pixels = img => {
                const canvas = document.createElement('canvas');
                canvas.width = img.naturalWidth;
                canvas.height = img.naturalHeight;
                const ctx = canvas.getContext('2d');
                ctx.drawImage(img, 0, 0);
                return ctx.getImageData(0, 0, canvas.width, canvas.height).data;
            };
            const a = pixels(image), b = pixels(original);
            return a.length === b.length && a.every((v, i) => v === b[i]);
        }""", base64.b64encode(raw).decode('ascii'))
        hide.press('Enter')
        image.wait_for(state='detached')
        show.press('Enter')
        image.wait_for()
        assert calls.count('output_figure') == 1
        with page.expect_response('**/api/project/output_table') as inspected:
            button('Inspect CSV · ' + source['reference'] + ' · neighbors').press('Enter')
        assert inspected.value.json() == detail
        examples = page.get_by_role('table', name='Output preview')
        examples.wait_for()
        assert rows(examples) == detail['rows']
        page.set_viewport_size({'width': 480, 'height': 852})
        assert page.locator('#main').evaluate('e => e.scrollWidth <= e.clientWidth')
        button('Back to study').press('Enter')
        saved.wait_for()
        assert rows(saved.get_by_role('table')) == table['rows']
        assert calls.count('resume') == 1 and calls.count('experiment_notes') == 1
        image.wait_for()
        assert image.evaluate('img => img.clientWidth < img.naturalWidth')
        button('Actual size').press('Enter')
        assert image.evaluate('img => img.clientWidth === img.naturalWidth')
        assert page.locator('#main').evaluate('e => e.scrollWidth <= e.clientWidth')
        button('Fit to width').press('Enter')
        assert calls.count('output_figure') == 1
        # Two checked studies share one previous selection. Keep both the image and the page.
        previous = button('Previous check · ' + entry['study']['question'])
        first_check = page.get_by_text('Last study check ·', exact=False)
        first_time = first_check.get_attribute('datetime', timeout=2000)
        direct = button('Open report · ' + other['study']['question'])
        direct.focus()
        page.keyboard.press('Tab')
        assert page.get_by_label('Changed output', exact=True).evaluate('el => el === document.activeElement')
        page.keyboard.press('Shift+Tab')
        assert direct.evaluate('el => el === document.activeElement')
        direct.press('Enter')
        panel.get_by_text(other['study']['outcome'], exact=True).wait_for()
        assert not panel.locator('summary').count()
        assert panel.locator('h3').inner_text() == other['study']['question']
        assert panel.locator('h3').evaluate('el => el === document.activeElement')
        assert calls.count('resume') == calls.count('experiment_notes') == 1
        assert calls.count('output_figure') == calls.count('output_table') == 1
        assert page.locator('#main').evaluate('e => e.scrollWidth <= e.clientWidth')
        assert not image.is_visible() and not saved.is_visible()
        page.set_viewport_size({'width': 1280, 'height': 960})
        panel.screenshot(path=shots / 'direct-report.png', animations='disabled')
        button('Close report').press('Enter')
        image.wait_for()
        assert direct.evaluate('el => el === document.activeElement')
        direct.press('Enter')
        page.set_viewport_size({'width': 480, 'height': 852})
        button('Check validation study and show rows').press('Enter')
        button('Next rows').press('Enter')
        second_page = saved.get_by_text('21–40 of 360 rows', exact=True)
        second_page.wait_for()
        previous.press('Enter')
        image.wait_for()
        assert rows(saved.get_by_role('table')) == table['rows']
        assert first_time and first_check.get_attribute('datetime') == first_time
        assert page.locator('#main').evaluate('e => e.scrollWidth <= e.clientWidth')
        next_study = button('Previous check · ' + other['study']['question'])
        next_study.press('Enter')
        second_page.wait_for()
        assert not image.count()
        previous.press('Enter')
        image.wait_for()
        assert calls.count('resume') == 3 and calls.count('experiment_notes') == 1
        assert calls.count('output_figure') == calls.count('output_table') == 1
        # Reject a report whose displayed digest differs from the captured bytes.
        def change_pin(route):
            args = route.request.post_data_json
            route.fulfill(response=route.fetch(post_data=dict(args, sha256='0' * 64)))

        page.route(pattern, change_pin, times=1)
        button('Check figure again').press('Enter')
        page.get_by_text('This figure differs from', exact=False).first.wait_for()
        assert not image.count()
        button('Check figure again').press('Enter')
        image.wait_for()
        assert calls.count('output_figure') == 3
        # A disappeared study must not open a different report or reuse a detached link.
        stale = direct.element_handle()
        button('Open report').press('Enter')
        empty = dict(notes, notes=[])
        page.route('**/api/project/experiment_notes', lambda route: route.fulfill(json=empty), times=1)
        button('Refresh notes').press('Enter')
        panel.get_by_text('No committed experiment reports found.', exact=False).wait_for()
        assert not direct.count()
        stale.evaluate('link => link.click()')
        assert not panel.locator('h3').count() and button('Choose file').is_visible()
        button('Refresh notes').press('Enter')
        direct.wait_for()
        button('Open report').press('Enter')
        assert calls.count('resume') == 3 and calls.count('experiment_notes') == 3
        # Returning from an unfinished recheck cannot preserve that request in history.
        pending = []
        page.route('**/api/project/resume', lambda route: pending.append(route), times=1)
        with page.expect_request('**/api/project/resume'):
            button('Check study again').press('Enter')
        next_study.press('Enter')
        second_page.wait_for()
        with page.expect_response('**/api/project/resume'):
            pending.pop().continue_()
        assert second_page.is_visible() and not previous.count()
        page.set_viewport_size({'width': 1366, 'height': 768})
        page.get_by_role('link', name='Map', exact=True).press('Enter')
        image.wait_for(state='detached')
        page.get_by_role('link', name='Train', exact=True).press('Enter')
        page.locator(f'button.row.run[data-run="{run}"]').press('Enter')
        drawer = page.locator('#aside')
        drawer.get_by_role('button', name='Show figure · examples').wait_for()
        assert calls.count('output_figure') == 3
        held = []
        page.route(pattern, lambda route: held.append(route), times=1)
        with page.expect_request(pattern):
            drawer.get_by_role('button', name='Show figure · examples').press('Enter')
        route, = held
        assert route.request.post_data_json == dict(run=run, output=output)
        response = route.fetch()
        assert response.json() == expected
        page.evaluate("window.dispatchEvent(new CustomEvent('tuldok-session'))")
        with page.expect_response(pattern):
            route.fulfill(response=response)
        drawer.get_by_role('button', name='Show figure · examples').wait_for()
        assert not image.count() and not first_check.count()
        assert not page.get_by_role('button', name='Previous check', exact=False).count()
        with page.expect_response(pattern):
            drawer.get_by_role('button', name='Show figure · examples').press('Enter')
        image.wait_for()
        assert calls.count('output_figure') == 5
        assert not set(calls).intersection(('request_build', 'approve_build', 'save'))
        assert client.call('runs') == before and not errors, errors
