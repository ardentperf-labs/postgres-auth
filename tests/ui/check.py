"""Exercise the complete static guide in Chromium, including keyboard and clipboard."""

from pathlib import Path

from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
INDEX = (HERE.parents[1] / "docs/index.html").as_uri()


def audit(page):
    findings = page.evaluate("""async () => (await axe.run()).violations.map(v =>
        [v.id, v.nodes.map(n=>[n.target,n.failureSummary])])""")
    assert not findings, findings


def check_width(page):
    assert page.evaluate("document.documentElement.scrollWidth<=innerWidth"), (
        page.viewport_size
    )
    assert page.evaluate("""[...document.querySelectorAll('dialog[open],dialog[open] .panel, details[open],pre')]
            .every(e=>!e.clientWidth || e.scrollWidth<=e.clientWidth+1)"""), page.url


def check_mobile_scroll(browser):
    page = browser.new_page(
        is_mobile=True, has_touch=True, viewport={"width": 390, "height": 720}
    )
    page.goto(INDEX)
    page.evaluate("document.fonts.ready")
    page.evaluate(
        "window.matrixScroller=document.querySelector('.table'); matrixScroller.scrollIntoView()"
    )
    cdp = page.context.new_cdp_session(page)

    def swipe(x, y, dx, dy):
        for i in range(13):
            cdp.send(
                "Input.dispatchTouchEvent",
                {
                    "type": "touchStart" if i == 0 else "touchMove",
                    "touchPoints": [{"x": x + i * dx, "y": y + i * dy}],
                },
            )
            page.wait_for_timeout(18)
        page.wait_for_timeout(130)
        cdp.send("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []})
        page.wait_for_timeout(100)

    swipe(345, 360, -21, 0)
    offset = page.evaluate("matrixScroller.scrollLeft")
    assert offset > 150, offset
    for height in (805, 720, 770):
        before = page.evaluate("scrollY")
        swipe(180, 520, 0, -25)
        page.set_viewport_size({"width": 390, "height": height})
        page.wait_for_timeout(120)
        assert page.evaluate("scrollY") > before + 150
        assert page.evaluate("matrixScroller===document.querySelector('.table')")
        assert page.evaluate("matrixScroller.scrollLeft") == offset
        assert page.evaluate(
            "Math.abs(matrixScroller.querySelector('thead').getBoundingClientRect().top)<2"
        )
    page.evaluate("matrixScroller.scrollLeft=matrixScroller.scrollWidth")
    offset = page.evaluate("matrixScroller.scrollLeft")
    assert page.evaluate(
        "matrixScroller.querySelector('th:nth-child(5)').getBoundingClientRect().left>=matrixScroller.getBoundingClientRect().left"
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
    assert page.evaluate("matrixScroller.scrollLeft") == offset
    page.close()


def check(browser):
    check_mobile_scroll(browser)
    page = browser.new_page(
        permissions=["clipboard-read", "clipboard-write"], color_scheme="light"
    )
    page.set_default_timeout(4000)
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.goto(INDEX)
    page.evaluate("document.fonts.ready")
    page.add_script_tag(path=str(HERE / "node_modules/axe-core/axe.min.js"))
    cases = page.evaluate("data.cases")
    total = page.evaluate("Object.keys(data.groups).length")
    assert page.locator("tbody tr").count() == len(cases)
    assert page.locator("nav [aria-current]").get_attribute("href") == "#matrix"
    assert page.locator("th").all_text_contents() == [
        "Language",
        "Pool / driver",
        "Method",
        "Setup",
        "Access",
        "Pooled",
        "Direct",
    ]
    assert page.evaluate("Array.from(document.images).every(i=>i.naturalWidth>0)")
    audit(page)
    page.emulate_media(color_scheme="dark")
    page.wait_for_selector("html.dark")
    page.select_option("#theme", "light")
    page.reload()
    assert page.locator("#theme").input_value() == "light"
    page.select_option("#theme", "dark")
    page.add_script_tag(path=str(HERE / "node_modules/axe-core/axe.min.js"))
    audit(page)
    page.keyboard.press("/")
    page.keyboard.type("HikariCP")
    assert (
        page.locator("tbody tr").count() > 1
        and "HikariCP" in page.locator("tbody").inner_text()
    )
    page.fill("#search", "unmatched search")
    page.click("#list .reset")
    assert page.locator("tbody tr").count() == len(cases)
    for mode, col in [("results", 6), ("direct", 7)]:
        page.select_option("#connection", mode)
        for outcome, status in [("fails", "warn"), ("works", "fresh")]:
            page.click(f'button[data-outcome="{outcome}"]')
            expected = page.evaluate(
                "([mode,fresh])=>Object.values(data[mode]).filter(s=>(s==='fresh')===fresh).length",
                [mode, status == "fresh"],
            )
            assert page.locator("tbody tr").count() == expected > 0
            assert page.locator(f"td:nth-child({col}) .{status}").count() == expected
    page.click("#clear")
    page.check("#different")
    assert (
        page.locator("tbody tr").count()
        == page.evaluate(
            "data.cases.filter(c=>data.results[c.id]!==data.direct[c.id]).length"
        )
        > 0
    )
    page.click("#clear")
    for kind in ("libpq", "standalone", "native", "independent", "runtime"):
        page.select_option("#client", kind)
        assert (
            page.locator("tbody tr").count()
            == page.evaluate(
                """kind=>data.cases.filter(c=>{
            const k=data.clients[c.group].kind
            return kind==='independent'?k!=='libpq':k===kind
        }).length""",
                kind,
            )
            > 0
        )
    page.click("#clear")
    page.fill("#search", "OpenBao")
    assert page.locator("#scope").is_visible()
    page.click("#clear")
    page.select_option("#language", "Java")
    page.select_option("#method", "password")
    page.select_option("#access", "url")
    assert page.locator("tbody tr").count() == 2
    assert page.locator("tbody .warn").count() == 4
    page.select_option("#access", "nocode")
    assert page.locator("tbody tr").count() == 4
    page.click("#clear")
    assert page.locator("tbody tr").count() == len(cases)
    audit(page)
    for width in (1440, 1200, 1051, 1024, 920, 768, 701, 390, 320):
        page.set_viewport_size({"width": width, "height": 850})
        page.wait_for_timeout(100)
        check_width(page)
    audit(page)
    for i, case in enumerate(cases):
        page.click(f'a[href="#case/{case["id"]}"]')
        page.wait_for_selector("dialog[open]")
        expected = case.get("url", case["code"])
        assert page.locator("details[open] code").last.text_content() == expected
        assert page.locator("details[open] .pair .state").count() == 2
        if "env" in case:
            assert (
                page.locator("details[open] code").first.text_content() == case["env"]
            )
        check_width(page)
        page.locator("details[open] button.copy").last.click()
        page.wait_for_selector('button.copy:text("Copied!")')
        assert page.evaluate("navigator.clipboard.readText()") == expected
        if i == 0:
            page.click("details[open] .source-toggle")
            source = page.locator("details[open] code").last
            assert (
                source.text_content()
                == (HERE.parent / case["file"]).read_text().rstrip()
            )
            page.locator("details[open] button.copy").last.click()
            page.wait_for_function(
                "() => document.querySelectorAll('details[open] .copy')[1].textContent.includes('Copied!')"
            )
            assert (
                page.evaluate("navigator.clipboard.readText()") == source.text_content()
            )
            audit(page)
        page.keyboard.press("Escape")
        page.wait_for_selector("dialog", state="hidden")
        assert page.evaluate("document.activeElement.hash") == "#case/" + case["id"]
    page.click('nav a[href="#examples"]')
    page.wait_for_selector(".card")
    assert page.locator(".card").count() == total
    check_width(page)
    audit(page)
    page.click('nav a[href="#testing"]')
    page.wait_for_selector("#testing h1")
    check_width(page)
    audit(page)
    page.goto(INDEX + "#guide/pgx-trust")
    page.wait_for_selector("dialog[open]")
    assert page.locator("details[open] summary .warn").count() == 2
    assert "TLS verification failed" in page.locator("details[open]").inner_text()
    assert not errors, errors
    print(
        f"Checked {total} guides, {len(cases)} cases, clipboard, filters, theme, mobile touch scrolling, responsive layout and axe."
    )


with sync_playwright() as p:
    check(p.chromium.launch())
