"""Exercise the complete static guide in Chromium, including keyboard and clipboard."""

import json
import re
import xml.etree.ElementTree as ET

from local_site import DOCS, HERE, INDEX, local_site
from playwright.sync_api import sync_playwright


def check_static_pages(browser):
    """Crawl local HTML with page scripts disabled, including every case page."""
    page = browser.new_page(java_script_enabled=False)
    local_site(page)
    urls = [loc.text for loc in ET.parse(DOCS / "sitemap.xml").iterfind(".//{*}loc")]
    assert set(urls) == {
        INDEX + f.relative_to(DOCS).as_posix().removesuffix("index.html")
        for f in DOCS.rglob("index.html")
    }
    defs = (HERE.parent / "cases.json").read_text()
    cases = []
    for setup in json.loads(defs):
        variants = setup.pop("cases")
        cases.extend(setup | case for case in variants)
    results = json.loads((HERE.parent / "results.json").read_text())["results"]
    lengths = json.loads((HERE.parent / "length-results.json").read_text())["results"]
    assert set(lengths) == {c["id"] for c in cases if c["method"] == "password"}
    setups = {c["id"]: c["name"] for c in cases}
    labels = {}
    boundaries = {}
    for key, obs in lengths.items():
        largest = max(int(n) for n, result in obs.items() if result == "accepted")
        failures = [int(n) for n, result in obs.items() if result != "accepted"]
        boundaries[key] = [largest] + ([min(failures)] if failures else [])
        labels[key] = (
            f"{largest:,} bytes max"
            if str(largest + 1) in obs
            else f"≥ {largest:,} bytes"
        )
    extra = json.loads((HERE.parent / "handoff-results.json").read_text())
    results.update(extra["username"])
    results.update(next(iter(extra["dynamic"].values())))
    found = set()
    ids = {}
    titles = set()
    links = []
    assert not any("/languages/" in url or "/drivers/" in url for url in urls)
    for url in urls:
        page.goto(url)
        assert page.locator("link[rel=canonical]").get_attribute("href") == url
        assert page.locator("meta[name=description]").get_attribute("content")
        assert page.locator("h1").count() == 1
        prose = page.evaluate("""() => {
            const body=document.body.cloneNode(true)
            body.querySelectorAll("code, pre, script, template").forEach(el=>el.remove())
            return [document.title,document.querySelector('meta[name="description"]').content,body.textContent].join(" ")
        }""")
        assert not re.search(r"\bPostgreSQL\b(?!-)", prose), url
        assert not re.search(r"\bfixed\b", prose, re.IGNORECASE), url
        assert page.title() not in titles
        titles.add(page.title())
        ids[url] = page.locator("[id]").evaluate_all("els=>els.map(el=>el.id)")
        assert len(ids[url]) == len(set(ids[url])), url
        links.extend(page.locator("a").evaluate_all("els=>els.map(el=>el.href)"))
        if url == INDEX + "matrix/":
            assert not page.locator("dialog").count()
            listed = page.locator(".setup a").evaluate_all(
                "els=>els.map(a=>[a.dataset.case, a.textContent])"
            )
            assert dict(listed) == setups
            targets = page.locator(".setup a").evaluate_all("els=>els.map(a=>a.href)")
            shown = page.locator(".setup .login-size").evaluate_all(
                "els=>els.map(e=>[e.parentNode.querySelector('a').dataset.case,e.textContent])"
            )
            assert dict(shown) == {k: "First login · " + v for k, v in labels.items()}
            assert len(targets) == len(set(targets))
            assert set(targets) == {url for url in urls if "/c/" in url}
            assert page.locator(".table tbody tr").count() == len(cases)
        if url == INDEX + "guide/":
            assert page.locator("#dynamic-count").text_content() == str(
                sum("dynamicExpect" in c for c in cases)
            )
            assert "handoff.py#L" in page.locator("#replacement-source").get_attribute(
                "href"
            )
        if "/c/" not in url:
            continue
        cards = page.locator(".reproduce").evaluate_all("""els=>els.map(el=>{
          const card=el.closest('.case')
          return [el.dataset.test,el.querySelector('.replay code').textContent,
            el.querySelector('.definition').href,el.querySelector('.proof-links a:nth-child(2)').href,
            card.querySelector('.state').classList.contains('fresh'),
            card.querySelector('.observed').textContent.includes('Dynamic login · ')]
        })""")
        assert len(cards) == 1 and url == INDEX + "c/" + cards[0][0] + "/"
        key = cards[0][0]
        assert page.locator("h1").text_content() == setups[key]
        section = page.locator("#length")
        assert section.count() == int(key in lengths)
        if key in lengths:
            assert (
                section.locator("code").text_content()
                == "bash tests/docker.sh --lengths " + key
            )
            assert (
                labels[key]
                in page.locator('.observed a[href="#length"]').text_content()
            )
            for n in boundaries[key]:
                assert f"{n:,} bytes" in section.text_content()
        assert page.locator(".case pre code").count() > 0
        for key, command, definition, source, works, dynamic in cards:
            assert command == "bash tests/docker.sh " + key
            assert key not in found and key in results
            found.add(key)
            start, end = map(
                int, re.search(r"cases.json#L(\d+)-L(\d+)", definition).groups()
            )
            setup = json.loads(
                "\n".join(defs.splitlines()[start - 1 : end]).rstrip(",")
            )
            case = next(c for c in setup["cases"] if c["id"] == key)
            assert works == (results[key] == "fresh")
            assert dynamic == ("dynamicExpect" in case)
            assert (HERE.parent / source.split("/tests/")[1].split("#")[0]).is_file()
    assert found == set(results) == {c["id"] for c in cases}
    for link in links:
        if link.startswith(INDEX):
            path, _, anchor = link.partition("#")
            path = path.split("?")[0]
            assert path in ids and (not anchor or anchor in ids[path]), link
    assert set(urls) <= set(links)
    page.close()
    print(f"Checked {len(urls)} static HTML pages and {len(found)} test definitions.")
    return cases, results


def audit(page):
    page.add_script_tag(path=str(HERE / "node_modules/axe-core/axe.min.js"))
    findings = page.evaluate("""async () => (await axe.run()).violations.map(v =>
        [v.id, v.nodes.map(n=>[n.target,n.failureSummary])])""")
    assert not findings, findings


def check_width(page):
    assert page.evaluate("document.documentElement.scrollWidth<=innerWidth"), (
        page.viewport_size
    )
    assert page.evaluate("""[...document.querySelectorAll('article.case, details[open],pre')]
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
    local_site(page)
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
            const el=Array.from(document.querySelectorAll('.setup a')).find(a=>{
              const rect=a.getBoundingClientRect()
              return rect.top>100 && rect.bottom<innerHeight
            })
            const r=el.getClientRects()[0]
            return [r.x+r.width/2,r.y+r.height/2]
        }""")
    top = page.evaluate("scrollY")
    page.touchscreen.tap(*link)
    page.wait_for_selector("article.case")
    assert "/c/" in page.url
    page.go_back()
    page.wait_for_selector(".table")
    page.evaluate("document.fonts.ready")
    page.wait_for_function(
        "pos => document.querySelector('.table').scrollLeft===pos[0] && Math.abs(scrollY-pos[1])<3",
        arg=[offset, top],
    )
    page.close()


def check(browser):
    check_mobile_scroll(browser)
    page = browser.new_page(
        permissions=["clipboard-read", "clipboard-write"], color_scheme="light"
    )
    page.set_default_timeout(4000)
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    local_site(page)
    page.goto(INDEX)
    page.evaluate("document.fonts.ready")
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
              spots.every(([x,y])=>document.elementFromPoint(x,y).matches('a.poster[href="./matrix/"]'))
        }"""), (width, height)
    page.set_viewport_size({"width": 1280, "height": 850})
    for x, y in [(1, 1), (1279, 849), (250, 333), (892, 343), (641, 778)]:
        page.mouse.click(x, y)
        page.wait_for_selector(".table table")
        page.click("a.brand")
        page.wait_for_selector("#home")
    for lang in ("Rust", "Go", "Java", "JavaScript", "TypeScript", "Python"):
        page.goto(INDEX + "matrix/")
        page.locator(f'tr[data-language="{lang.lower()}"] .language').first.click()
        page.wait_for_url(INDEX + "matrix/?language=" + lang.lower())
        languages = page.locator(
            ".table tbody tr:not([hidden]) .language"
        ).all_text_contents()
        assert languages and all(item == lang for item in languages)
    page.goto(INDEX)
    page.keyboard.press("Tab")
    assert page.evaluate("document.activeElement.matches('a.poster')")
    page.keyboard.press("Enter")
    page.wait_for_selector(".table table")
    cases, results = check_static_pages(browser)
    rows = page.locator(".table tbody tr:not([hidden])")
    assert rows.count() == len(cases)
    assert page.locator(".table th").all_text_contents() == [
        "Result",
        "Rotating",
        "Language",
        "Driver",
        "Mode",
        "Setup",
        "Access",
    ]
    assert page.evaluate(
        """results=>[...document.querySelectorAll('.table tbody tr')].every(row=>{
        const pass=results[row.querySelector('.result').dataset.case] === 'fresh'
        return row.cells[0].textContent===(pass?'✅':'❌') &&
            row.classList.contains('unsupported')===!pass &&
            ['Certificate','Password','Username','Server CA'].includes(row.cells[1].textContent) &&
            row.querySelector('.result').href===row.querySelector('.setup a').href &&
            row.querySelector('.result').pathname.endsWith('/c/'+row.querySelector('.result').dataset.case+'/') &&
            row.cells[2].querySelector('a').search === '?language='+row.dataset.language &&
            (row.dataset.mode==='direct')===(row.cells[4].textContent==='Direct')
    })""",
        results,
    )
    assert page.locator("nav [aria-current]").get_attribute("href") == "../matrix/"
    assert page.evaluate("Array.from(document.images).every(i=>i.naturalWidth>0)")
    for scheme in ("dark", "light"):
        page.emulate_media(color_scheme=scheme)
        page.wait_for_selector("html.dark" if scheme == "dark" else "html:not(.dark)")
        assert page.evaluate("""() => {
            const bg=s=>getComputedStyle(document.querySelector(s)).backgroundColor;
            return bg('tr.unsupported')!==bg('tbody tr:not(.unsupported)')
        }""")
    page.select_option("#theme", "dark")
    page.reload()
    assert page.locator("#theme").input_value() == "dark"
    page.select_option("#theme", "system")
    page.wait_for_selector("html:not(.dark)")
    assert page.locator("#sort").input_value() == "language"
    for key in ["mode", "driver", "access", "rotation", "language"]:
        page.select_option("#sort", key)
        assert page.locator(".table th[aria-sort]").inner_text() == (
            "Rotating" if key == "rotation" else key.title()
        )
    for key, options in [
        ("mode", {"direct": "direct", "pooled": "pooled"}),
        (
            "rotation",
            {
                "certificate": "cert",
                "password": "password",
                "username": "username",
                "server-ca": "trust",
            },
        ),
    ]:
        for value, name in options.items():
            page.select_option("#" + key, value)
            assert rows.count() == sum(
                (c["id"].split("-")[0] if key == "mode" else c["method"]) == name
                for c in cases
            )
        page.select_option("#" + key, "")
    page.select_option("#language", "java")
    page.select_option("#mode", "pooled")
    java_pools = {"hikari", "dbcp", "c3p0", "tomcat"}
    assert rows.count() == sum(c["group"] in java_pools for c in cases)
    assert all(
        "pgJDBC" in s for s in rows.locator("td:nth-child(4)").all_text_contents()
    )
    page.select_option("#mode", "direct")
    assert rows.count() == sum(c["group"] == "jdbc" for c in cases)
    page.select_option("#language", "fortran")
    assert rows.count() > 0
    page.select_option("#mode", "pooled")
    assert not rows.count()
    page.reload()
    assert page.locator("#empty").is_visible()
    page.click("#empty .reset")
    for status in ("works", "fails"):
        page.click(f'[data-outcome="{status}"]')
        assert rows.count() == sum(
            (results[c["id"]] == "fresh") == (status == "works") for c in cases
        )
    page.click("#clear")
    levels = {"url": "URL only", "config": "Configuration", "code": "Code changes"}
    assert page.locator("#access option").all_text_contents() == [
        "All code access levels",
        *levels.values(),
    ]
    for value, label in levels.items():
        page.select_option("#access", value)
        assert rows.count() == sum(c["access"] == value for c in cases)
        assert set(rows.locator("td:last-child").all_text_contents()) == {label}
    page.click("#clear")
    for key, value in [("driver", "independent"), ("access", "config")]:
        page.select_option("#" + key, value)
        assert 0 < rows.count() < len(cases)
    assert rows.locator(".dependency").evaluate_all(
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
        "1048576",
    ):
        page.fill("#search", term)
        assert 0 < rows.count() < len(cases), term
    expected = page.locator(".table .login-size").evaluate_all(
        "els=>els.filter(e=>e.textContent.endsWith(' bytes max')).map(e=>e.previousElementSibling.dataset.case)"
    )
    page.goto(INDEX + "guide/#lengths")
    page.locator('a[href*="q=measured+maximum"]').click()
    rows.locator(".login-size").first.wait_for()
    shown = rows.locator(".setup a").evaluate_all("els=>els.map(a=>a.dataset.case)")
    assert expected and sorted(shown) == sorted(expected)
    page.fill("#search", "pgxpool")
    page.select_option("#rotation", "server-ca")
    audit(page)
    for width in (320, 375, 430, 700, 768, 1024, 1280, 1536):
        page.set_viewport_size({"width": width, "height": 820})
        check_width(page)
        assert page.evaluate(
            """[...document.querySelectorAll('#filters select')].every(s=>s.getBoundingClientRect().right<=innerWidth)"""
        )
    page.click("#clear")
    page.set_viewport_size({"width": 390, "height": 800})
    page.fill("#search", "C++")
    assert "q=C%2B%2B" in page.url
    page.reload()
    assert rows.count() and page.input_value("#search") == "C++"
    page.fill("#search", "HikariCP")
    for key, value in {
        "language": "java",
        "mode": "pooled",
        "rotation": "password",
        "driver": "pgjdbc",
        "access": "url",
        "sort": "driver",
    }.items():
        page.select_option("#" + key, value)
    page.click('[data-outcome="fails"]')
    assert rows.count()
    page.click(".result-bar [data-share]")
    filtered = page.url
    assert page.evaluate("navigator.clipboard.readText()") == filtered
    expected = rows.all_text_contents()
    page.goto(INDEX + "matrix/")
    page.goto(filtered)
    assert rows.all_text_contents() == expected
    assert page.input_value("#sort") == "driver"
    target = rows.first.locator(".setup a").evaluate("a=>a.href")
    rows.first.locator(".result").click()
    page.wait_for_url(target)
    assert page.locator("article.case").is_visible() and "?" not in target
    assert page.locator(".case .back").evaluate("a=>a.href") == filtered
    page.click(".case [data-share]")
    assert page.evaluate("navigator.clipboard.readText()") == target
    page.go_back()
    assert page.url == filtered and rows.all_text_contents() == expected
    page.go_forward()
    page.reload()
    assert page.url == target and page.locator(".state.warn").is_visible()
    page.go_back()
    assert page.url == filtered and rows.all_text_contents() == expected
    rows.first.locator("td:nth-child(4)").click()
    page.wait_for_url(target)
    page.click(".case .back")
    page.wait_for_url(filtered)
    assert rows.all_text_contents() == expected
    for key in [
        "pooled-pgx-pass",
        "direct-jdbc-pass",
        "direct-async-dynamic-together",
        "pooled-async-fixed",
        "direct-nio-trust",
        "pooled-pgzig-trust",
        "pooled-node-password",
        "pooled-hikari-provider-user",
        "direct-jdbc-plugin-user",
    ]:
        page.goto(INDEX + "c/" + key + "/")
        selected = page.locator("article.case")
        check_width(page)
        replay = selected.locator(".replay").first
        replay.locator(".copy").click()
        assert (
            page.evaluate("navigator.clipboard.readText()")
            == "bash tests/docker.sh " + key
        )
        if key == "pooled-pgx-pass":
            selected.locator("#length .copy").click()
            assert (
                page.evaluate("navigator.clipboard.readText()")
                == "bash tests/docker.sh --lengths " + key
            )
            selected.locator(".combined-toggle").click()
            assert selected.locator(".combined").is_visible()
            assert (
                selected.locator(".combined tbody tr").first.locator("td").count() == 1
            )
            selected.locator(".program summary").click()
            check_width(page)
            audit(page)
        block = selected.locator("pre code").first
        selected.locator(".row .copy").first.click()
        assert page.evaluate("navigator.clipboard.readText()") == block.text_content()
    for path in ["testing", "setup", "psql", "lengths", "roles", "jdbc"]:
        route = "testing/" if path in ("testing", "psql") else "guide/"
        page.goto(INDEX + route + "#" + path)
        page.wait_for_selector("#" + path)
        check_width(page)
        if path in ("testing", "setup"):
            audit(page)
    assert not re.search(r"\bwe\b", page.locator("body").text_content(), re.IGNORECASE)
    for path in [
        "c/pooled-pgx-trust/",
        "c/pooled-node-password/#length",
        "c/pooled-hikari-pass/#length",
    ]:
        page.goto(INDEX + path)
        if "#" in path:
            assert page.locator("#length:target").is_visible()
        for width in (320, 390, 768, 1280):
            page.set_viewport_size({"width": width, "height": 800})
            check_width(page)
        audit(page)
    assert not errors, errors
    print(
        f"Verified {len(cases)} matrix rows, filters, sharing, clipboard, touch scrolling, themes and axe."
    )
    browser.close()


with sync_playwright() as p:
    check(p.chromium.launch())
