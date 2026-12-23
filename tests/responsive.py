"""Check the same session through phone, tablet and desktop breakpoints."""
import os
import sys
from playwright.sync_api import sync_playwright

with sync_playwright() as pw:
    browser = pw.chromium.launch(executable_path=os.getenv('CHROME', '/usr/bin/chromium'), args=["--no-sandbox"])
    page = browser.new_page()
    errors = []
    page.on("pageerror", lambda e: errors.append(e))
    page.goto(sys.argv[1] if len(sys.argv)>1 else "http://127.0.0.1:3000/", wait_until="domcontentloaded")
    page.wait_for_selector(".kpi")
    for width in [320,390,768,960,1181,1440,1920]:
        page.set_viewport_size({"width":width,"height":850})
        page.wait_for_timeout(120)
        assert page.locator(".menu").is_visible() == (width<=1180)
        if width<=1180:
            page.click(".menu")
            assert page.locator(".side .item").first.is_visible()
            page.click(".menu")
        for view in [2,4,5,6,7,9,10,11,12,1]:
            page.evaluate("n=>go(n)",view)
            page.wait_for_timeout(45)
            overflow=page.evaluate("""()=>[...document.querySelectorAll('body,.head,.card,.grid,.metrics,.stack,.wide,footer')].filter(e=>e.scrollWidth>e.clientWidth+2).map(e=>e.className||'body')""")
            assert not overflow,(width,view,overflow)
        print(width,"OK")
    assert not errors,errors
    browser.close()
