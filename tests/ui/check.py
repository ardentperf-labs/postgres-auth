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
    trust = page.evaluate("trustCases")
    assert len(trust) == 58 and len(cases) == 307
    assert page.locator("#method option").all_text_contents() == [
        "All rotations",
        "Certificate",
        "Password",
        "Username",
        "Server CA",
    ]
    groups = set(page.evaluate("Object.keys(data.groups)"))
    for axis in ("password", "username", "cert", "trust"):
        assert {c["group"] for c in cases if c["method"] == axis} == groups
    assert page.evaluate("data.combinedCount") == 258
    all_six = {
        c["group"]
        for c in cases
        for combo in c.get("combined", {}).values()
        if all(outcomes == ["fresh", "fresh"] for outcomes in combo.values())
    }
    assert len(all_six) == 40 and groups - all_six == {"net", "fs", "vb", "sqlx", "pq"}
    assert page.evaluate("""Array.from(document.querySelectorAll('#testing a[href^="#case/"]'))
      .every(a=>data.cases.some(c=>a.hash==='#case/'+c.id))""")
    assert page.locator(".table .token").count() == 0
    assert page.locator(".table .trust").count() == len(trust)
    total = page.evaluate("Object.keys(data.groups).length")
    assert page.locator(".table tbody tr").count() == len(cases)
    assert page.locator("nav [aria-current]").get_attribute("href") == "#matrix"
    assert page.locator(".table th").all_text_contents() == [
        "Language",
        "Pool / driver",
        "Setup",
        "Access",
        "Rotating",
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
        page.locator(".table tbody tr").count() > 1
        and "HikariCP" in page.locator(".table tbody").inner_text()
    )
    page.fill("#search", "unmatched search")
    page.click("#list .reset")
    assert page.locator(".table tbody tr").count() == len(cases)
    assert page.locator("#connection, #different").count() == 0
    assert page.locator("#sort").input_value() == "language"
    for key, col in [("language", 1), ("pool", 2), ("method", 5), ("access", 4)]:
        page.select_option("#sort", key)
        assert (
            page.locator(f".table th:nth-child({col})").get_attribute("aria-sort")
            == "ascending"
        )
        # Read the rendered cells independently of the sorting code.
        assert page.evaluate(
            """col => {
          const rows = Array.from(document.querySelectorAll('.table tbody tr'), row => [
            row.cells[0].innerText, row.cells[1].querySelector('a').textContent,
            '', row.cells[3].innerText, row.cells[4].querySelector('.tag').textContent
          ]);
          const compare = new Intl.Collator('en', {sensitivity:'base',numeric:true}).compare;
          return rows.every((row,i) => {
            if (!i) return true;
            for (const k of [col-1,0,1,4]) {
              const order = compare(rows[i-1][k],row[k]);
              if (order) return order < 0;
            }
            return true;
          });
        }""",
            col,
        )
    page.select_option("#language", "Rust")
    page.click("#clear")
    assert page.locator("#sort").input_value() == "access"
    page.select_option("#sort", "language")
    assert page.locator(".table .group-start").count() == len(groups) - 1
    for outcome, success in [("fails", False), ("works", True)]:
        button = page.locator(f'button[data-outcome="{outcome}"]')
        button.click()
        expected = page.evaluate(
            """success=>matrixCases.filter(c=>
          (data.results[c.id]==='fresh' && data.direct[c.id]==='fresh')===success
        ).map(c=>'#case/'+c.id)""",
            success,
        )
        assert int(button.locator("span").inner_text()) == len(expected) > 0
        actual = page.locator(".table tbody td:nth-child(2) a").evaluate_all(
            "links=>links.map(a=>a.hash)"
        )
        assert sorted(actual) == sorted(expected)
        assert ("#case/pgx-pass" in actual) != success
    page.click("#clear")
    for kind in ("libpq", "standalone", "native", "independent", "runtime"):
        page.select_option("#client", kind)
        assert (
            page.locator(".table tbody tr").count()
            == page.evaluate(
                """kind=>matrixCases.filter(c=>{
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
    for provider in ("AWS IAM", "Azure Entra", "Google Cloud SQL"):
        page.fill("#search", provider)
        assert page.locator("#scope a").last.get_attribute("href") == "#tokens"
        assert page.locator(".table tbody tr").count() > 0
    page.fill("#search", "Vault dynamic")
    assert page.locator(".table tbody tr").count() == 2
    page.click("#clear")
    page.select_option("#language", "Java")
    page.select_option("#method", "password")
    page.select_option("#access", "url")
    assert page.locator(".table tbody tr").count() == 4
    assert page.locator(".table tbody .warn").count() == 8
    page.select_option("#access", "nocode")
    assert page.locator(".table tbody tr").count() == 12
    page.click("#clear")
    assert page.locator(".table tbody tr").count() == len(cases)
    audit(page)
    for width in (1440, 1200, 1051, 1024, 920, 768, 701, 390, 320):
        page.set_viewport_size({"width": width, "height": 850})
        page.wait_for_timeout(100)
        check_width(page)
    audit(page)
    catalog = (HERE.parent / "cases.json").read_text().splitlines()
    all_cases = json.loads("\n".join(catalog))
    linked = set()
    page.select_option("#method", "trust")
    assert page.url.endswith("#matrix/trust")
    assert page.locator(".table tbody tr").count() == len(trust)
    assert page.locator(".table .trust").count() == len(trust)
    assert page.locator("#method").is_visible() and page.locator("#method").is_enabled()
    assert page.locator("#sort option[value='method']").evaluate("e=>!e.hidden")
    assert "verify" in page.locator("#scope").inner_text()
    assert page.locator("nav [aria-current]").get_attribute("href") == "#matrix"
    audit(page)
    page.click('button[data-outcome="fails"]')
    assert page.locator(".table tbody tr").count() == 11
    assert page.locator(".table td:nth-child(7) .fresh").count() == 1
    page.click('.table a[href="#case/dart-trust"]')
    page.wait_for_selector("dialog[open]")
    page.go_back()
    page.wait_for_selector("dialog", state="hidden")
    assert page.url.endswith("#matrix/trust")
    assert page.locator(".table tbody tr").count() == 11
    page.click("#clear")
    assert page.url.endswith("#matrix")
    for i, case in enumerate(cases):
        page.click(f'a[href="#case/{case["id"]}"]')
        page.wait_for_selector("dialog[open]")
        link = page.locator("details[open] .definition").first.get_attribute("href")
        linked.add(case["id"])
        if "jwt" in case:
            jwt = page.locator("details[open] .jwt-test")
            line = jwt.locator(".definition").get_attribute("href").split("#L")[1]
            a, b = map(int, line.split("-L"))
            assert (
                json.loads("\n".join(catalog[a - 1 : b]).rstrip(","))["id"]
                == case["jwt"]
            )
            assert (
                jwt.locator("code").text_content()
                == "bash tests/check.sh " + case["jwt"]
            )
            linked.add(case["jwt"])
        match = re.fullmatch(
            r"https://github.com/ardentperf-labs/postgres-auth/blob/[^/]+/tests/cases.json#L(\d+)-L(\d+)",
            link,
        )
        assert match, link
        start, end = map(int, match.groups())
        definition = json.loads("\n".join(catalog[start - 1 : end]).rstrip(","))
        assert definition["id"] == case["id"]
        path = case["file"]
        assert (HERE.parent / path).is_file()
        assert (
            page.locator("details[open] .proof-links a")
            .nth(1)
            .get_attribute("href")
            .endswith("/tests/" + path + case.get("sourceLines", ""))
        )
        assert (
            page.locator("details[open] .replay code").first.text_content()
            == "bash tests/check.sh " + case["id"]
        )
        expected = case.get("url", case["code"])
        assert page.locator("details[open] pre code").last.text_content() == expected
        assert page.locator("details[open] .pair .state").count() == 2
        if "combined" in case:
            panel = page.locator("details[open] .combined")
            page.locator("details[open] .combined-toggle").click()
            assert panel.is_visible()
            assert panel.locator("table").count() == len(case["combined"])
            assert panel.locator("tbody tr").count() == 3 * len(case["combined"])
            expected_rows = [
                v
                for measurements in case["combined"].values()
                for pair in measurements.values()
                for v in pair
            ]
            assert panel.locator("td").all_text_contents() == page.evaluate(
                "values=>values.map(v=>statuses[v])", expected_rows
            )
            assert (
                panel.locator(".replay code").text_content()
                == "bash tests/check.sh --combined " + case["id"]
            )
            if case["id"] == "pgx-pass":
                page.set_viewport_size({"width": 320, "height": 800})
                check_width(page)
                audit(page)
                panel.locator("button.copy").click()
                page.wait_for_selector(
                    'details[open] .combined button.copy:text("Copied!")'
                )
                assert (
                    page.evaluate("navigator.clipboard.readText()")
                    == "bash tests/check.sh --combined pgx-pass"
                )
            page.locator("details[open] .combined-toggle").click()
            assert not panel.is_visible()
        if "env" in case:
            assert (
                page.locator("details[open] pre code").first.text_content()
                == case["env"]
            )
        check_width(page)
        page.locator("details[open] button.copy").last.click()
        page.wait_for_selector('button.copy:text("Copied!")')
        assert page.evaluate("navigator.clipboard.readText()") == expected
        if i == 0:
            page.click("details[open] .replay button")
            page.wait_for_selector('details[open] .replay button:text("Copied!")')
            assert (
                page.evaluate("navigator.clipboard.readText()")
                == "bash tests/check.sh " + case["id"]
            )
            page.click("details[open] .source-toggle")
            source = page.locator("details[open] pre code").last
            assert (
                source.text_content()
                == (HERE.parent / case["file"]).read_text().rstrip()
            )
            page.locator("details[open] button.copy").last.click()
            page.wait_for_function(
                "() => document.querySelectorAll('details[open] .copy')[2].textContent.includes('Copied!')"
            )
            assert (
                page.evaluate("navigator.clipboard.readText()") == source.text_content()
            )
            audit(page)
        page.keyboard.press("Escape")
        page.wait_for_selector("dialog", state="hidden")
        assert page.evaluate("document.activeElement.hash") == "#case/" + case["id"]
    assert linked == {c["id"] for c in all_cases}
    assert page.locator(".table tbody tr").count() == len(cases)
    page.click('nav a[href="#clients"]')
    page.wait_for_selector("#clients h1")
    check_width(page)
    audit(page)
    assert page.evaluate("""Array.from(document.querySelectorAll('#clients a[href^="#case/"]'))
      .every(a=>data.cases.some(c=>a.hash==='#case/'+c.id))""")
    assert page.locator("#jwt-count").inner_text() == "93"
    page.click('a[href="#language/Java"]')
    page.wait_for_selector(".table .trust")
    assert page.locator("#language").input_value() == "Java"
    assert page.locator(".table tbody tr").count() == 32
    for group in ("hikari", "dbcp", "c3p0", "tomcat"):
        for suffix in ("cert", "trust", "pass", "service", "service-user"):
            assert (
                page.locator(f'tr:has(a[href="#case/{group}-{suffix}"]) .fresh').count()
                == 2
            )
        for suffix in ("static", "pass-user", "static-user"):
            assert (
                page.locator(f'tr:has(a[href="#case/{group}-{suffix}"]) .warn').count()
                == 2
            )
    page.click('nav a[href="#clients"]')
    page.wait_for_selector("#clients h1")
    for method, count in [
        ("trust", 58),
        ("username", 97),
        ("cert", 57),
        ("password", 95),
    ]:
        page.click(f'.matrix-link[href="#matrix/{method}"]')
        page.wait_for_function(
            "v=>document.querySelector('#method').value===v",
            arg=method,
        )
        assert page.locator(".table tbody tr").count() == count
        page.click("#clear")
        page.click('nav a[href="#clients"]')
        page.wait_for_selector("#clients h1")
    page.click('nav a[href="#examples"]')
    page.wait_for_selector(".card")
    assert page.locator(".card").count() == total
    assert page.locator(".card .tag.trust").count() == total
    page.select_option("#method", "trust")
    assert page.locator(".card .tag").count() == total
    assert page.evaluate("""[...document.querySelectorAll('.card')].every(card=>{
        const row = byId.get(card.hash.split('/')[1]);
        return row.method==='trust' && card.querySelector('p').innerText.includes(row.name);
    })""")
    page.locator(".card").first.click()
    page.wait_for_selector("dialog[open]")
    assert "Server CA" in page.locator("details[open] summary").inner_text()
    page.keyboard.press("Escape")
    page.click("#clear")
    check_width(page)
    audit(page)
    for width in (320, 375, 390, 700, 701, 740, 768, 900, 1081, 1151, 1440):
        page.set_viewport_size({"width": width, "height": 800})
        check_width(page)
        assert page.evaluate("""[...document.querySelectorAll('.top')].every(top=>{
          const title=top.querySelector('h2').getBoundingClientRect()
          return top.firstElementChild.getBoundingClientRect().right<=title.left &&
            title.right<=top.lastElementChild.getBoundingClientRect().left &&
            top.lastElementChild.getBoundingClientRect().width>=18
        })"""), width
    page.set_viewport_size({"width": 320, "height": 800})
    page.click('nav a[href="#testing"]')
    page.wait_for_selector("#testing h1")
    check_width(page)
    audit(page)
    page.goto(INDEX + "#matrix/trust")
    page.wait_for_function("document.querySelector('#method').value==='trust'")
    assert page.locator(".table tbody tr").count() == 58
    page.click('#scope a[href="#psql"]')
    page.wait_for_selector("#psql")
    assert page.locator("#psql code").inner_text() == r"\connect -"
    assert "handoff.py#L" in page.locator("#psql a").get_attribute("href")
    page.goto(INDEX + "#case/node-token")
    page.wait_for_selector("dialog[open]")
    assert "JWT-SVID" in page.locator("details[open]").inner_text()
    page.keyboard.press("Escape")
    page.goto(INDEX + "#guide/pgx-trust")
    page.wait_for_selector("dialog[open]")
    assert page.locator("details[open] summary .warn").count() == 2
    assert "TLS verification failed" in page.locator("details[open]").inner_text()
    assert not re.search(r"\bwe\b", page.locator("body").text_content(), re.IGNORECASE)
    assert not errors, errors
    print(
        f"Checked {total} guides, {len(linked)} linked tests, clipboard, filters, theme, mobile touch scrolling, responsive layout and axe."
    )


with sync_playwright() as p:
    check(p.chromium.launch())
