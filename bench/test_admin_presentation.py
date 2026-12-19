"""Render admin fixtures in a real browser; no live API or external network."""
from pathlib import Path

import pytest
from playwright.sync_api import sync_playwright


LONG_SECTION = ('TERMS AND CONDITIONS: Published fees and qualifying conditions. ' * 12) + 'Final condition: applicable GST remains payable.'
STAMP = '2026-12-19T09:22:08+00:00'


@pytest.fixture(scope='module')
def browser():
    with sync_playwright() as p:
        b=p.chromium.launch()
        yield b
        b.close()


@pytest.fixture
def admin(browser):
    state={'indexed_documents':567,'link_only_pdfs':733,'last_successful_update':STAMP,
           'last_checked':STAMP,'scanned_documents':226,'manual_refresh_enabled':False,
           'refresh':{'enabled':False,'active':False,'status':'not_yet_run'},
           'failures':[{'url':'https://test.invalid/refused','http_status':403,'fetch_error':'Fixture refusal retained'}]}
    conflicts={'families':[],'subject_conflicts':[{'subject':'debit_card.replacement','preferred_url':'https://test.invalid/source',
                'members':[{'url':'https://test.invalid/source','unit':'INR','value':'200','title':'Fixture schedule',
                            'section':LONG_SECTION,'effective_date':'2026-10-01','last_checked':STAMP}]}]}
    html=Path('web/admin.html').read_text(encoding='utf-8').replace('</body>',
         '<script type="module">import * as m from "/web/admin.js";window.adminModule=m;window.stopAdmin=m.startAdmin(()=>"fixture",()=>{});</script></body>')
    context=browser.new_context();page=context.new_page();requests=[]
    def route(r):
        if not r.request.url.startswith('http://pramaan.test/'):
            r.abort();return
        requests.append((r.request.method,r.request.url))
        if r.request.url.endswith('/web/admin.js'):
            r.fulfill(content_type='text/javascript',body=Path('web/admin.js').read_text(encoding='utf-8'))
        elif r.request.url.endswith('/v1/crawl/status'):
            r.fulfill(json=state)
        elif r.request.url.endswith('/v1/conflicts'):
            r.fulfill(json=conflicts)
        else:r.fulfill(content_type='text/html',body=html)
    page.route('**/*',route);page.goto('http://pramaan.test/admin')
    page.get_by_role('button',name='Manual refresh disabled').wait_for()
    yield page,requests
    context.close()


def test_long_section_is_marked_and_expand_preserves_every_condition(admin):
    page,_=admin;details=page.locator('.queue details').first
    assert not details.evaluate('(node)=>node.open')
    assert 'truncated — expand full section' in details.locator('summary').inner_text()
    assert details.locator('div').text_content()==LONG_SECTION
    details.locator('summary').click()
    assert details.locator('div').is_visible()
    assert 'Final condition: applicable GST remains payable.' in details.inner_text()


def test_subject_label_keeps_exact_stored_key_on_hover(admin):
    page,_=admin;heading=page.get_by_role('heading',name='Debit card replacement charge')
    assert heading.get_attribute('title')=='debit_card.replacement'


def test_dates_readable_and_exact_timestamp_available(admin):
    page,_=admin
    check=page.locator('td.date').last
    assert check.inner_text()=='19 Dec 2026'
    assert check.get_attribute('title')==STAMP
    assert '19 Dec 2026' in page.locator('.state dd').nth(2).inner_text()
    assert page.locator('.state dd').nth(2).get_attribute('title')==STAMP


def test_pause_and_manual_disable_explicit_and_failure_still_visible(admin):
    page,requests=admin
    assert 'Scheduled refresh paused' in page.locator('[role=status]').inner_text()
    button=page.get_by_role('button',name='Manual refresh disabled')
    assert button.is_disabled()
    assert 'Intentionally off' in button.get_attribute('title')
    assert '403' in page.locator('.fails').inner_text()
    assert 'Fixture refusal retained' in page.locator('.fails').inner_text()
    assert all(method=='GET' for method,_ in requests)


def test_unknown_dates_and_subjects_are_not_invented(admin):
    page,_=admin
    assert page.evaluate('adminModule.readableDate(null)')==''
    assert page.evaluate('adminModule.readableDate("not-a-date")')=='not-a-date'
    assert page.evaluate('adminModule.subjectLabel("unregistered.subject")')=='unregistered.subject'
