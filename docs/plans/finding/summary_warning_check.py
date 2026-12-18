"""Check the retained Lab profile's pending summaries separately from its receipt match."""
import subprocess

from overview_replay_check import check as check_receipt


def check(page, folder, shots):
    status = subprocess.check_output(['tu', 'status', folder], text=True)
    pending = [line.split()[-1] for line in status.splitlines() if 'results unsaved' in line]
    assert len(pending) == 6 and 'equal-duration' in pending and 'results changed on disk' not in status
    page.locator('#needs-btn:enabled').press('Enter')
    panel = page.locator('#needs-panel')
    panel.get_by_text('6 unsaved benchmark summaries', exact=False).first.wait_for()
    assert 'equal-duration' in panel.inner_text()
    assert 'result file changed' not in panel.inner_text() and 'result files changed' not in panel.inner_text()
    assert 'Results differ from their files' not in panel.inner_text()
    page.keyboard.press('Escape')
    check_receipt(page, folder, shots)
    assert subprocess.check_output(['tu', 'status', folder], text=True) == status
