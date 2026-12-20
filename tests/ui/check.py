"""Exercise the complete static guide in Chromium, including keyboard and clipboard."""

import json
import re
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


def check_poster_motion(page):
    # Seek beyond several full cycles, then verify each layer still moves.
    assert page.evaluate("""() => {
        const loops = document.querySelector('#home').getAnimations({subtree:true})
          .filter(a => a.effect.getTiming().iterations === Infinity);
        if (loops.length !== 3 || loops.some(a => a.playState !== 'running')) return false;
        const sample = ms => {
          for (const a of loops) a.currentTime = ms;
          return loops.map(a => getComputedStyle(a.effect.target, a.effect.pseudoElement).transform);
        };
        const before = sample(620000), after = sample(621000);
        return before.every((value, i) => value !== after[i]);
    }""")


def check_foreground(page):
    # Contrasting backdrops should only change pixels outside the elephant.
    box = page.locator(".cover-art").bounding_box()

    def sample(x, y):
        return page.screenshot(
            clip={
                "x": box["x"] + box["width"] * x,
                "y": box["y"] + box["height"] * y,
                "width": box["width"] * 0.09,
                "height": box["height"] * 0.07,
            }
        )

    samples = []
    for color in ("black", "white"):
        style = page.add_style_tag(content=".engraving {background:" + color + "}")
        samples.append((sample(0.49, 0.25), sample(0.69, 0.31), sample(0.02, 0.02)))
        style.evaluate("el=>el.remove()")
    assert samples[0][:2] == samples[1][:2], "Background bled through the elephant"
    assert samples[0][2] != samples[1][2], "The cutout lost its transparent sky"


def check_ground(page):
    # A continuous foreground hides the distant scenery from the feet down.
    art = page.locator(".cover-art").bounding_box()
    y = art["y"] + art["height"] * 0.93
    clip = {
        "x": art["x"] + art["width"] * 0.2,
        "y": y,
        "width": art["width"] * 0.65,
        "height": page.viewport_size["height"] - y,
    }
    samples = []
    for color in ("black", "white"):
        style = page.add_style_tag(content=".poster::before {background:" + color + "}")
        samples.append(page.screenshot(clip=clip, animations="disabled"))
        style.evaluate("el=>el.remove()")
    assert samples[0] == samples[1], ("Gap under the elephant", page.viewport_size)


def check_mobile_scroll(browser):
    page = browser.new_page(
        is_mobile=True, has_touch=True, viewport={"width": 390, "height": 720}
    )
    page.goto(INDEX)
    page.evaluate("document.fonts.ready")
    page.touchscreen.tap(3, 3)
    page.wait_for_selector(".table table")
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
        "matrixScroller.querySelector('th:nth-child(6)').getBoundingClientRect().left>=matrixScroller.getBoundingClientRect().left"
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
    assert (
        page.locator("#home").is_visible() and not page.locator(".library").is_visible()
    )
    assert not page.locator("header").is_visible()
    assert not page.locator("footer").is_visible()
    audit(page)
    # The sky behind the animal must stay out of the foreground illustration.
    assert page.evaluate("""() => {
        const art = document.querySelector('.cover-art')
        return art.naturalWidth === 1536 && getComputedStyle(art).mixBlendMode === "normal"
    }""")
    check_poster_motion(page)
    page.emulate_media(color_scheme="dark", reduced_motion="reduce")
    page.wait_for_selector("html.dark")
    assert page.evaluate("""() => [...document.querySelectorAll('.cover-art,.elephant')].every(img => {
        const style = getComputedStyle(img)
        return style.mixBlendMode === 'normal' && style.filter.includes('#ink') && !style.filter.includes('invert')
    })""")
    assert page.evaluate(
        "document.querySelector('#home').getAnimations({subtree:true}).length === 0"
    )
    audit(page)
    check_foreground(page)
    page.emulate_media(color_scheme="light", reduced_motion="no-preference")
    assert page.locator("#home a").count() == 1
    assert (
        page.locator(".billing").get_attribute("alt")
        == "Cloud IAM · Vault · OpenBao · SPIFFE"
    )
    assert page.get_by_role(
        "link", name=re.compile("Open the compatibility matrix")
    ).is_visible()
    assert page.locator("#home").inner_text().strip() == ""
    for width, height in (
        (320, 568),
        (390, 844),
        (430, 932),
        (512, 820),
        (555, 740),
        (768, 1024),
        (850, 850),
        (900, 750),
        (1151, 740),
        (1280, 800),
        (1440, 900),
        (1680, 740),
        (844, 390),
    ):
        page.set_viewport_size({"width": width, "height": height})
        check_width(page)
        check_ground(page)
        assert page.evaluate("""() => {
            const rect=s=>document.querySelector(s).getBoundingClientRect()
            const h=rect('#welcome img'),image=rect('.cover-art'),bill=rect('.billing')
            const spots = [[1,1],[innerWidth-1,innerHeight-1],[1,innerHeight-1],
              [innerWidth-1,1],...[h,image,bill].map(r=>[r.x+r.width/2,r.y+r.height/2])]
            return document.documentElement.scrollHeight===innerHeight &&
              [h,image,bill].every(r=>r.width>0 && r.top>=0 && r.bottom<=innerHeight) &&
              (h.right<=image.left+1 || h.bottom<=image.top) && image.bottom<=bill.top &&
              spots.every(([x,y])=>document.elementFromPoint(x,y).matches('a.poster[href="#matrix"]'))
        }"""), (width, height)
    page.set_viewport_size({"width": 1280, "height": 850})
    for x, y in [(1, 1), (1279, 849), (250, 333), (892, 343), (641, 778)]:
        page.mouse.click(x, y)
        page.wait_for_selector(".table table")
        page.click("a.brand")
        page.wait_for_selector("#home")
    for lang in ("Rust", "Go", "Java", "JavaScript", "TypeScript", "Python"):
        page.goto(INDEX + "#language/" + lang)
        page.wait_for_function(
            "l=>document.querySelector('#language').value===l", arg=lang
        )
        rows = page.locator(".table .language").all_text_contents()
        assert rows and all(row == lang for row in rows)
        page.click("a.brand")
        page.wait_for_selector("#home")
    page.keyboard.press("Tab")
    assert page.evaluate("document.activeElement.matches('a.poster')")
    page.keyboard.press("Enter")
    page.wait_for_selector(".table table")
    cases = page.evaluate("matrixCases")
    definitions = (HERE.parent / "cases.json").read_text().splitlines()
    all_cases = page.evaluate("data.cases")
    by_id = {case["id"]: case for case in all_cases}
    results = page.evaluate("data.results")
    assert set(results) == set(by_id)
    assert len(cases) == sum(c["method"] != "token" for c in all_cases)
    assert len(cases) == page.locator(".table tbody tr").count()
    assert page.locator(".table th").all_text_contents() == [
        "Language",
        "Client",
        "Connection",
        "Setup",
        "Access",
        "Rotating",
        "Result",
    ]
    assert page.evaluate("""() => [...document.querySelectorAll('.table tbody tr')].every((row,i,rows)=>{
        const lookup = tr => byId.get(tr.querySelector('a').hash.split('/')[1])
        const c = lookup(row), prev = i && lookup(rows[i-1])
        const sort = ['language','driver','connection','pool','method']
        const diff = i && sort.map(key=>compareBy[key](prev,c)).find(Boolean)
        return !(diff>0) && row.cells.length===7 && row.cells[1].querySelector('a').innerText===data.clients[c.group].driver &&
          row.cells[2].innerText.startsWith(connections[c.connection]) &&
          (c.connection==='direct'||row.cells[2].innerText.includes(data.groups[c.group][1])) &&
          row.cells[6].querySelectorAll('.state').length===1 &&
          row.cells[6].querySelector('.state').classList.contains(worksFor(c)?'fresh':'warn')
    })""")
    for case in all_cases:
        start, end = map(int, re.findall(r"#L(\d+)-L(\d+)", case["definition"])[0])
        assert (
            json.loads("\n".join(definitions[start - 1 : end]).rstrip(","))["id"]
            == case["id"]
        )
        assert (HERE.parent / case["file"]).is_file()
        assert case["id"].startswith(case["connection"] + "-")
        if case.get("jwt"):
            jwt = by_id[case["jwt"]]
            assert jwt["connection"] == case["connection"] and jwt["method"] == "token"
            assert results[jwt["id"]] == results[case["id"]]
        for cert, axes in case.get("combined", {}).items():
            assert by_id[cert]["connection"] == case["connection"]
            assert set(axes) == {"cert", "password", "username"}
            assert all(isinstance(result, str) for result in axes.values())
    assert page.evaluate(
        """[...document.querySelectorAll('a[href^="#case/"]')].every(a=>byId.has(a.hash.split('/')[1]))"""
    )
    assert page.locator("nav [aria-current]").get_attribute("href") == "#matrix"
    assert page.evaluate("Array.from(document.images).every(i=>i.naturalWidth>0)")
    page.emulate_media(color_scheme="dark")
    page.wait_for_selector("html.dark")
    page.select_option("#theme", "light")
    page.reload()
    assert page.locator("#theme").input_value() == "light"
    page.select_option("#theme", "system")
    page.wait_for_selector("html.dark")
    page.emulate_media(color_scheme="light")
    page.wait_for_selector("html:not(.dark)")
    page.add_script_tag(path=str(HERE / "node_modules/axe-core/axe.min.js"))
    assert page.locator("#sort").input_value() == "language"
    for key in ["connection", "driver", "access", "method", "language"]:
        page.select_option("#sort", key)
        assert page.evaluate(
            """key => document.querySelector('.table th[aria-sort=ascending]').innerText===columns[key]""",
            key,
        )
    rows = page.locator(".table tbody tr")
    for key in ("connection", "method"):
        for value in {c[key] for c in cases}:
            page.select_option("#" + key, value)
            assert rows.count() == sum(c[key] == value for c in cases)
        page.select_option("#" + key, "")
    page.select_option("#language", "Java")
    page.select_option("#connection", "pooled")
    java_pools = {"hikari", "dbcp", "c3p0", "tomcat"}
    assert rows.count() == sum(c["group"] in java_pools for c in cases)
    assert {
        c["group"]
        for c in cases
        if c.get("snippet") == "jdbc-plugin" and c["connection"] == "pooled"
    } == java_pools
    assert results["direct-jdbc-plugin"] == "fresh"
    assert by_id["direct-jdbc-plugin-user"]["dynamic"] == "rejected"
    for key in [
        "pooled-hikari-provider-user",
        "pooled-hikari-update-user",
        "direct-jdbc-login-user",
    ]:
        assert by_id[key]["dynamic"] == "fresh"
    assert page.locator("#dynamic-count").text_content() == str(
        sum("dynamic" in c for c in cases)
    )
    # Npgsql has fixed usernames in the matrix. Verify the separate replacement
    # experiments cover the remaining languages with both issuers.
    languages = page.evaluate("data.groups")
    in_place = {languages[c["group"]][0] for c in cases if c.get("dynamic")}
    for measurements in page.evaluate("Object.values(data.handoff.replacement)"):
        assert set(measurements.values()) == {"fresh"}
        assert {v[0] for v in languages.values()} <= in_place | set(measurements)
    assert "handoff.py#L" in page.locator("#replacement-source").get_attribute("href")
    assert page.evaluate(
        """[...document.querySelectorAll('.table tbody tr')].every(row=>row.cells[1].textContent.includes('pgJDBC'))"""
    )
    page.select_option("#connection", "direct")
    assert rows.count() == sum(c["group"] == "jdbc" for c in cases)
    page.select_option("#language", "Fortran")
    assert rows.count() > 0
    page.select_option("#connection", "pooled")
    assert not rows.count()
    page.click("#list .reset")
    for status in ("works", "fails"):
        page.click(f'[data-outcome="{status}"]')
        assert rows.count() == sum(
            (results[c["id"]] == "fresh") == (status == "works") for c in cases
        )
    page.click("#clear")
    for key, value in [("client", "independent"), ("access", "nocode")]:
        page.select_option("#" + key, value)
        assert 0 < rows.count() < len(cases)
    assert page.locator(".table .dependency").evaluate_all(
        "items=>items.every(i=>i.textContent.includes('No libpq'))"
    )
    page.click("#clear")
    page.keyboard.press("/")
    assert page.evaluate("document.activeElement.id==='search'")
    for term in (
        "spiffe",
        "vault",
        "AWS IAM",
        "golang",
        "no libpq",
        "libpq",
        "pgxpool",
    ):
        page.fill("#search", term)
        assert 0 < rows.count() < len(cases), term
    page.fill("#search", "pgxpool")
    page.select_option("#method", "trust")
    audit(page)
    for width in (320, 375, 430, 700, 768, 1024, 1280, 1536):
        page.set_viewport_size({"width": width, "height": 820})
        check_width(page)
        assert page.evaluate(
            """[...document.querySelectorAll('#filters select')].every(s=>s.getBoundingClientRect().right<=innerWidth)"""
        )
    page.click("#clear")
    page.set_viewport_size({"width": 390, "height": 800})
    # Inspect all generated guides, including links to secondary JWT cases.
    page.set_default_timeout(20000)
    for offset in range(0, len(all_cases), 50):
        page.evaluate(
            """ids=>{
          for (const id of ids) {
            const c=byId.get(id)
            show(c)
            const d=document.querySelector('details[open]')
            const check=(ok,field)=>{if(!ok) throw Error(id+' '+field)}
            check(d.querySelector('a.definition').href===repo+c.definition,'definition')
            check(d.querySelector('.replay code').textContent==='bash tests/docker.sh '+id,'command')
            check(d.querySelectorAll('summary .state').length===1,'result')
            check(d.querySelector('summary .state').classList.contains(worksFor(c)?'fresh':'warn'),'badge')
            check([...d.querySelectorAll('a[href^="#case/"]')].every(a=>byId.has(a.hash.split('/')[1])),'link')
            check([...document.querySelectorAll('details')].every(e=>e.querySelector('.replay code').textContent.includes(' '+c.connection+'-')),'mixed modes')
            if(c.dynamic) check(d.innerText.includes('Dynamic login · '+statuses[c.dynamic]),'dynamic pair')
            if(c.jwt) check(d.querySelector('.jwt-test a').href===repo+byId.get(c.jwt).definition,'JWT link')
            if(c.combined) check(d.querySelectorAll('.combined tbody tr').length===3*Object.keys(c.combined).length,'combined')
            check([...d.querySelectorAll('p,summary')].every(e=>!e.textContent.includes('undefined')),'text')
          }
          dialog.close()
        }""",
            [c["id"] for c in all_cases[offset : offset + 50]],
        )
    for key in [
        "pooled-pgx-pass",
        "direct-jdbc-pass",
        "direct-async-dynamic-together",
        "pooled-async-fixed",
        "direct-nio-trust",
        "pooled-pgzig-trust",
        "pooled-node-token",
        "pooled-hikari-provider-user",
        "direct-jdbc-plugin-user",
    ]:
        page.goto(INDEX + "#case/" + key)
        page.wait_for_selector("dialog[open]")
        selected = page.locator("details[open]")
        check_width(page)
        replay = selected.locator(".replay").first
        replay.locator(".copy").click()
        assert (
            page.evaluate("navigator.clipboard.readText()")
            == "bash tests/docker.sh " + key
        )
        if key == "pooled-pgx-pass":
            selected.locator(".combined-toggle").click()
            assert selected.locator(".combined").is_visible()
            assert (
                selected.locator(".combined tbody tr").first.locator("td").count() == 1
            )
            selected.locator(".source-toggle").click()
            check_width(page)
            audit(page)
        block = selected.locator("pre code").first
        selected.locator(".row .copy").first.click()
        assert page.evaluate("navigator.clipboard.readText()") == block.text_content()
        page.keyboard.press("Escape")
        page.wait_for_selector("dialog", state="hidden")
    for path in ["testing", "clients", "psql", "lengths", "roles", "jdbc"]:
        page.goto(INDEX + "#" + path)
        page.wait_for_selector("#" + path)
        check_width(page)
        if path in ("testing", "clients"):
            audit(page)
    assert not re.search(r"\bwe\b", page.locator("body").text_content(), re.IGNORECASE)
    assert not errors, errors
    print(
        f"Verified {len(cases)} matrix rows and {len(all_cases)} linked definitions, filters, clipboard, touch scrolling, themes and axe."
    )
    browser.close()


with sync_playwright() as p:
    check(p.chromium.launch())
