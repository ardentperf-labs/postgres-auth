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


def check(browser):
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
    assert page.locator(".card").count() == total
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
    assert page.locator(".card").count() == 1
    page.fill("#search", "unmatched search")
    page.click("#list .reset")
    assert page.locator(".card").count() == total
    page.fill("#search", "OpenBao")
    assert page.locator("#scope").is_visible()
    page.click("#clear")
    page.select_option("#language", "Java")
    page.select_option("#method", "password")
    page.select_option("#access", "url")
    assert page.locator(".card").count() == 2
    assert page.locator(".card .warn").count() == 2
    page.select_option("#access", "nocode")
    page.click('nav a[href="#matrix"]')
    page.wait_for_selector("tbody")
    assert page.locator("tbody tr").count() == 4
    page.click("#clear")
    assert page.locator("tbody tr").count() == len(cases)
    audit(page)
    for width in (1440, 1024, 768, 390, 320):
        page.set_viewport_size(dict(width=width, height=850))
        page.wait_for_timeout(100)
        check_width(page)
    audit(page)
    for i, case in enumerate(cases):
        page.click(f'a[href="#case/{case["id"]}"]')
        page.wait_for_selector("dialog[open]")
        expected = case.get("url", case["code"])
        assert page.locator("details[open] code").text_content() == expected
        check_width(page)
        page.click("details[open] button.copy")
        page.wait_for_selector('button.copy:text("Copied!")')
        assert page.evaluate("navigator.clipboard.readText()") == expected
        if i == 0:
            audit(page)
        page.keyboard.press("Escape")
        page.wait_for_selector("dialog", state="hidden")
        assert page.evaluate("document.activeElement.hash") == "#case/" + case["id"]
    page.click('nav a[href="#examples"]')
    page.wait_for_selector(".card")
    check_width(page)
    audit(page)
    page.click('nav a[href="#testing"]')
    page.wait_for_selector("#testing h1")
    check_width(page)
    audit(page)
    page.goto(INDEX + "#guide/pgx-trust")
    page.wait_for_selector("dialog[open]")
    assert "Trust failed" in page.locator("details[open] summary").inner_text()
    assert not errors, errors
    print(
        f"Checked {total} guides, {len(cases)} cases, clipboard, filters, theme, responsive layout and axe."
    )


with sync_playwright() as p:
    check(p.chromium.launch())
