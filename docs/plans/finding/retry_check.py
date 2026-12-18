"""Buildable fixture with an assessed scratch result, inspected from the private desktop."""
from tuldok_project import builds, plan, v1
from test_tuldok_project_assessment import policy

SCORE = 'benchmarks/score'


def prepare(fixture):
    fixture.edit(SCORE, lambda d: d.update(assessment=policy()))
    fixture.commit('Set the score rule.')
    with fixture.opened() as project:
        made = plan.review(project, [SCORE], working_files=True)
    assert builds.execute(fixture.folder, made, scratch=True, confirm=lambda _: True)['ok']


def check(page, fixture, shots):
    page.set_default_timeout(12000)
    drawer = page.locator('#aside')
    mode = drawer.get_by_role('checkbox', name='Run from the code')
    save = drawer.get_by_role('button', name='Save for approval')

    def switch(scratch, jobs):
        with page.expect_response('**/api/project/plan') as response:
            mode.press('Space')
        made = response.value.json()
        assert made.get('scratch', False) == scratch and made['counts']['build'] == jobs, made
        drawer.locator('.plan-lead').filter(has_text=f'{jobs} step').wait_for()
        assert mode.is_checked() == scratch
        assert mode.evaluate('e => document.activeElement === e')
        assert save.is_visible() == bool(jobs)
        return made

    with v1.Project(fixture.folder) as client:
        before = client.call('runs')
        page.evaluate("location.hash = '#train/plan%3Abenchmarks%2Fscore'")
        mode.wait_for()
        assert not mode.is_checked()
        switch(True, 0)
        switch(False, 3)
        fixture.write_code('score.py', (fixture.code / 'score.py').read_text() + '\n# Edited evaluator\n')
        made = switch(True, 1)
        assert made['review'] == client.plan(SCORE, scratch=True)['review']
        page.set_viewport_size(dict(width=1440, height=1650))
        drawer.locator('.plan-view').screenshot(path=shots / 'retry.png', animations='disabled')
        with page.expect_response('**/api/project/request_build') as reply:
            save.press('Enter')
        asked = reply.value.json()
        assert asked['scratch'] and asked['state'] == 'awaiting-approval', asked
        assert reply.value.request.post_data_json['review'] == made['review']
        assert [step['reference'] for step in asked['covers']['steps']] == [SCORE]
        assert before == client.call('runs')
