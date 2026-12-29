"""Check reading the rightmost columns as the mobile viewport changes height."""

from local_site import INDEX, local_site
from playwright.sync_api import sync_playwright

with sync_playwright() as p:
    browser = p.webkit.launch()
    for width in (320, 390, 430):
        page = browser.new_page(
            is_mobile=True, has_touch=True, viewport={"width": width, "height": 700}
        )
        local_site(page)
        page.goto(INDEX)
        page.wait_for_selector(".poster")
        assert page.evaluate(
            "document.querySelector('.poster').getBoundingClientRect().bottom===innerHeight"
        )
        page.touchscreen.tap(width - 2, 698)
        page.locator("nav").get_by_role("link", name="Matrix").click()
        page.wait_for_selector('tbody[data-ready="true"]')
        page.evaluate("document.fonts.ready")
        page.select_option("#sort", "rotation")
        page.select_option("#sort", "driver")
        assert page.locator('.table th[aria-sort="ascending"]').inner_text() == "Driver"
        page.evaluate("""() => {
            window.scroller = document.querySelector('.table')
            scroller.scrollIntoView()
            scroller.scrollLeft = scroller.scrollWidth
        }""")
        offset = page.evaluate("scroller.scrollLeft")
        assert offset > 180
        assert page.evaluate("""() => {
          const left = scroller.getBoundingClientRect().left;
          return [...scroller.querySelectorAll('tr:not([hidden]) td:nth-child(8)')].every(tag =>
            tag.getBoundingClientRect().left >= left &&
            tag.getBoundingClientRect().right <= scroller.getBoundingClientRect().right + 1
          );
        }""")
        for height in (800, 710, 750):
            old = page.evaluate("scrollY")
            page.evaluate("scrollBy(0,300)")
            page.set_viewport_size({"width": width, "height": height})
            page.wait_for_function(
                "Math.abs(document.querySelector('thead').getBoundingClientRect().top) < 2"
            )
            assert page.evaluate("scrollY") > old + 250
            assert (
                page.evaluate("document.querySelector('.table').scrollLeft") == offset
            )
            assert page.evaluate(
                "Math.abs(document.querySelector('thead').getBoundingClientRect().top)<2"
            )
        link = page.evaluate("""() => {
            const el=Array.from(document.querySelectorAll('tbody td:last-child')).find(a=>{
              const rect=a.getBoundingClientRect()
              return rect.top>100 && rect.bottom<innerHeight/2
            })
            const r=el.getBoundingClientRect()
            return [r.x+r.width/2,r.y+r.height/2]
        }""")
        top = page.evaluate("scrollY")
        page.touchscreen.tap(*link)
        page.wait_for_selector(".test-detail")
        assert page.locator(".test-detail .test-command").first.is_visible()
        page.touchscreen.tap(*link)
        assert not page.locator(".test-detail").count()
        page.evaluate("document.fonts.ready")
        page.wait_for_function(
            "pos => document.querySelector('.table').scrollLeft===pos[0] && Math.abs(scrollY-pos[1])<3",
            arg=[offset, top],
        )
        print(
            f"WebKit {browser.version}, {width}px, horizontal offset {offset}px preserved"
        )
        page.close()
