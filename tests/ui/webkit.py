"""Check reading the rightmost columns as the mobile viewport changes height."""

from pathlib import Path

from playwright.sync_api import sync_playwright

INDEX = (Path(__file__).resolve().parents[2] / "docs/index.html").as_uri()


with sync_playwright() as p:
    browser = p.webkit.launch()
    for width in (320, 390, 430):
        page = browser.new_page(
            is_mobile=True, has_touch=True, viewport={"width": width, "height": 700}
        )
        page.set_default_timeout(4000)
        page.goto(INDEX)
        page.wait_for_selector(".poster")
        assert page.evaluate(
            "document.querySelector('.poster').getBoundingClientRect().bottom===innerHeight"
        )
        page.touchscreen.tap(width - 2, 698)
        page.wait_for_selector(".table table")
        page.evaluate("document.fonts.ready")
        page.select_option("#sort", "pool")
        assert (
            page.locator('.table th[aria-sort="ascending"]').inner_text()
            == "Pool / driver"
        )
        page.select_option("#sort", "language")
        page.evaluate("""() => {
            window.scroller = document.querySelector('.table')
            scroller.scrollIntoView()
            scroller.scrollLeft = scroller.scrollWidth
        }""")
        offset = page.evaluate("scroller.scrollLeft")
        assert offset > 300
        assert page.evaluate("""() => {
          const left = scroller.getBoundingClientRect().left;
          return [...scroller.querySelectorAll('td:nth-child(5) .tag')].every(tag =>
            tag.getBoundingClientRect().left >= left &&
            tag.getBoundingClientRect().right <= tag.parentNode.getBoundingClientRect().right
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
            const el=Array.from(document.querySelectorAll('.mobile-id a')).find(a=>{
              const rect=a.getBoundingClientRect()
              return rect.top>100 && rect.bottom<innerHeight
            })
            const r=el.getClientRects()[0]
            return [r.x+r.width/2,r.y+r.height/2]
        }""")
        page.touchscreen.tap(*link)
        page.wait_for_selector("dialog[open]")
        page.locator(".close").tap()
        assert page.evaluate("scroller.scrollLeft") == offset
        print(
            f"WebKit {browser.version}, {width}px, horizontal offset {offset}px preserved"
        )
        page.close()
