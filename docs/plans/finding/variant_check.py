"""Branch a real validation diagnostic from a matched note in a private digit clone."""
import json
import subprocess
import sys

QUESTION = 'Do both misses share a training neighbor?'
REF = 'steps/check-1279'


def check(page, folder, shots, keep=False, reference=REF):
    from tuldok_project import v1
    note = folder / 'notes/validation-case.md'
    text = note.read_text()
    page.set_default_timeout(20000)

    def press(label):
        page.get_by_role('button', name=label, exact=True).press('Enter')

    def fill(label, value):
        page.get_by_label(label, exact=True).fill(value)

    with v1.Project(folder) as project:
        opened = project.open_case_note(text)
        command = [*opened['command'][:-1], '1279']
        args = dict(question=QUESTION, command=command)
        preview = project.case_variant(text, reference, **args)
        cli = subprocess.check_output([sys.executable, '-B', '-m', 'tuldok_project', 'case-variant',
                                       folder, note, reference, '--question', QUESTION, '--argv', json.dumps(command)])
        assert json.loads(cli) == preview
        assert preview['changes'] == [dict(index=6, before='1095', after='1279')]

        def state():
            return [project.call(op) for op in ('status', 'definitions', 'runs', 'build_requests')]

        before = state()
        assert not before[0]['unsaved']
        page.get_by_role('link', name='Train', exact=True).click()
        with page.expect_file_chooser() as chooser:
            press('Open report')
        chooser.value.set_files(note)
        page.get_by_role('button', name='Check validation', exact=True).press('Enter')
        press('Propose a variant')
        fill('New step ID', reference.split('/')[1])
        fill('Question and prediction', QUESTION)
        assert page.get_by_label('Argument 6', exact=True).input_value() == '1095'
        if not keep:
            # A reply for a superseded edit cannot make Keep available.
            held = []
            pattern = '**/api/project/draft_case_variant'

            def hold(route):
                held.append((route, route.fetch()))

            page.route(pattern, hold)
            fill('Argument 6', '1409')
            press('Review variant')
            for _ in range(150):
                if held:
                    break
                page.wait_for_timeout(100)
            (route, reply), = held
            fill('Argument 6', '1279')
            route.fulfill(response=reply)
            page.unroute(pattern, hold)
            page.wait_for_function('new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)))')
            assert not page.get_by_role('button', name='Keep new step').count()
        fill('Argument 6', '1279')
        with page.expect_response('**/api/project/draft_case_variant') as response:
            press('Review variant')
        assert response.value.json() == preview
        page.get_by_text('Review ' + reference, exact=True).wait_for()
        for origin in ('parent', 'control'):
            assert preview[origin]['run'][:8] in page.locator('.case-variant').inner_text()
        detail = page.get_by_text('Exact definition and inherited inputs', exact=True)
        detail.press('Enter')
        assert page.locator('.case-variant details pre').text_content() == preview['text']
        detail.press('Enter')
        assert page.locator('#main').evaluate('e=>e.scrollWidth <= e.clientWidth')
        page.get_by_role('button', name='Keep new step').scroll_into_view_if_needed()
        page.screenshot(path=shots / 'variant-review.png')
        if not keep:
            fill('Argument 6', '1409')
            assert not page.get_by_role('button', name='Keep new step').count()
            press('Review variant')
            page.get_by_text('Argument 6   "1095" → "1409"', exact=True).wait_for()
            press('Discard proposal')
            assert project.open_case_note(text) == opened
            assert before == state()
            assert page.get_by_role('table', name='Paired predictions').locator('tbody td').all_inner_texts() == opened['page']['rows'][0]
            return
        press('Keep new step')
        page.get_by_text('1 definition unsaved', exact=True).first.wait_for()
        assert project.call('definition', reference=reference)['text'] == preview['text']
        path = folder / (reference + '.json')
        assert not path.exists()
        page.locator('.unsaved').get_by_role('button', name='Save', exact=True).press('Enter')
        page.locator('.unsaved').wait_for(state='detached')
        assert path.read_text() == preview['text']
        assert before[2:] == state()[2:]
