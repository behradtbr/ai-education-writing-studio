"""Real local-browser workflow against a running studio (and actual configured model).
Creates one labeled UI-test reference and one generated English/formal draft.
"""
import json
import os
import re
from pathlib import Path
from playwright.sync_api import sync_playwright, expect

ROOT=Path(__file__).resolve().parents[1]
base=os.environ.get('STUDIO_TEST_URL','http://127.0.0.1:8112')
report={'mode':'live model; no mocked generation','viewports':[]}
with sync_playwright() as p:
    browser=p.chromium.launch()
    page=browser.new_page(viewport={'width':1440,'height':1000})
    errors=[]
    page.on('pageerror',lambda e:errors.append(str(e)))
    page.goto(base)
    page.get_by_text('مدل آماده نوشتن است',exact=True).wait_for(timeout=20000)
    for width in (1440,390,320):
        page.set_viewport_size({'width':width,'height':950})
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
        assert page.locator('h1').count()==1
        report['viewports'].append({'width':width,'overflow':False})
        if width in (1440,390):page.screenshot(path=str(ROOT/f'docs/evidence/studio-{width}.png'),full_page=True)
    page.set_viewport_size({'width':1440,'height':1000})
    page.goto(base)
    page.keyboard.press('Tab')
    assert page.locator(':focus').inner_text()=='رفتن به محتوای اصلی'
    page.keyboard.press('Enter')
    assert page.evaluate('document.activeElement.id')=='main'
    page.get_by_label('عنوان منبع',exact=True).fill('نمونه آزمون رابط — منبع واقعی نیست')
    page.get_by_label('متن مرجع',exact=True).fill('This is a labeled UI acceptance fixture, not a factual publication. <script>window.bad=true</script> '+('Use trusted sources and inspect citations. '*4))
    page.get_by_role('button',name='افزودن به منابع').click()
    page.get_by_text('منبع افزوده و انتخاب شد.',exact=True).wait_for()
    assert page.evaluate('window.bad') is None
    page.get_by_label('موضوع یا پرسش شما').fill('How RAG works and why retrieval does not guarantee a correct answer')
    page.get_by_label('نوع مطلب').select_option('news')
    page.get_by_role('button',name='دیدن شواهد').click()
    page.locator('#notice').filter(has_text='برای خبر').wait_for()
    page.get_by_label('نوع مطلب').select_option('explainer')
    page.get_by_label('زبان خروجی').select_option('en')
    page.get_by_role('radio',name='رسمی',exact=True).check()
    for checkbox in page.locator('[name=reference]').all():
        checkbox.set_checked(checkbox.get_attribute('value')=='seed-01-how-rag-works')
    page.get_by_role('button',name='دیدن شواهد').click()
    page.locator('#evidence details').first.wait_for()
    page.get_by_role('button',name='ساخت پیش‌نویس').click()
    page.get_by_text('پیش‌نویس آماده شد. متن و شواهد را بازبینی کنید.',exact=True).wait_for(timeout=310000)
    generated=page.get_by_label('متن پیش‌نویس Markdown').input_value()
    assert '[S' in generated
    page.get_by_label('متن پیش‌نویس Markdown').fill(generated+'\n\nEditorial review pending [S1].')
    page.get_by_role('button',name='ذخیره ویرایش').click()
    page.get_by_text('ویرایش ذخیره شد؛ خروجی‌ها به‌روز شدند.',exact=True).wait_for()
    with page.expect_download() as download:
        page.get_by_role('link',name='خروجی Word').click()
    assert download.value.failure() is None
    page.screenshot(path=str(ROOT/'docs/evidence/studio-generated.png'),full_page=True)
    page.reload()
    page.locator('#draft-list button').first.wait_for()
    page.locator('#draft-list button').first.click()
    expect(page.get_by_label('متن پیش‌نویس Markdown')).to_have_value(re.compile('Editorial review pending',re.S))
    page.set_viewport_size({'width':640,'height':950})
    page.evaluate('document.documentElement.style.fontSize="200%"')
    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
    assert not errors,errors
    report.update(keyboard='passed',source_add_and_xss_text='passed',news_missing_date='passed',
        live_generation='passed',edit_save='passed',word_download='passed',reload_persistence='passed',
        text_resize_200_percent='passed',javascript_errors=errors)
    browser.close()
(ROOT/'docs/evidence/studio-browser.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps(report,indent=2))
