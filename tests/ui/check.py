"""Exercise the complete static guide in Chromium, including keyboard and clipboard."""

import json
import re
import sys
import xml.etree.ElementTree as ET

from local_site import DOCS, HERE, INDEX, local_site
from playwright.sync_api import sync_playwright

sys.path.insert(0, str(HERE.parent))
import inventory
import languages
from catalog import definitions


def check_static_pages(browser):
    """Crawl the published site without running any site JavaScript."""
    page = browser.new_page(java_script_enabled=False)
    local_site(page)
    urls = [loc.text for loc in ET.parse(DOCS / "sitemap.xml").iterfind(".//{*}loc")]
    assert set(urls) == {
        INDEX + f.relative_to(DOCS).as_posix().removesuffix("index.html")
        for f in DOCS.rglob("index.html")
        if f != DOCS / "testing/index.html"
    }
    page.goto(INDEX + "testing/")
    page.wait_for_url(INDEX + "about/")
    results = json.loads((HERE.parent / "results.json").read_text())["results"]
    sizes = json.loads((HERE.parent / "length-results.json").read_text())["results"]
    catalog = [c for c in definitions() if inventory.native(c)]
    expected = {c["id"]: results[c["id"]] for c in catalog}
    additions = json.loads((HERE.parent / "native-results.json").read_text())["cases"]
    for path in (HERE.parent / "extensions").glob("*/results.json"):
        additions.extend(json.loads(path.read_text())["cases"])
    provider_ids = {c["id"] for c in additions if c.get("provider") or c.get("attempt")}
    callback_ids = {
        c["id"]
        for c in additions
        if c.get("provider")
        and c["source"] not in ("Application checkout", "Application update")
    }
    sizes.update({c["id"]: c["sizes"] for c in additions if "sizes" in c})
    expected.update({c["id"]: c["result"] for c in additions})
    rotations = {key: value for key, value in expected.items() if value != "initial"}
    # Check the actual startup settings independently of the rendered source label.
    inherited_users = {
        c["id"]
        for c in catalog
        if c["method"] == "username"
        and c["runner"] in languages.commands
        and "PGUSER" in languages.settings(c, 5432)
    }
    fixed = {
        c["id"]
        for c in catalog
        if c["connection"] == "direct"
        and inventory.describe(c, "postgresql://localhost/postgres")["delivery"]
        == "value"
    }
    fixed.update(inherited_users)
    # Rails resolves the URL username and the ERB password before checkout.
    fixed.update({"rails-url", "rails-erb"})
    fixed.update(
        c["id"]
        for c in additions
        if (c["connection"] == "direct" and c["delivery"] == "value")
        or (c["id"].startswith("go-") and c["id"].endswith("-environment"))
    )
    fixed &= rotations.keys()
    matrix_ids = rotations.keys() - fixed
    ids, evidence, links, titles, listed = {}, {}, [], set(), set()
    cited = set()
    directory = INDEX + "drivers/"
    tabs = ("guide", "providers", "helpers", "drivers", "matrix", "about")
    navigation = [INDEX + path + "/" for path in tabs]
    license_url = INDEX + "LICENSE.txt"
    notices = {
        INDEX + path.relative_to(DOCS).as_posix() for path in DOCS.rglob("*LICENSE.txt")
    }
    flagged, short_limits = set(), set()
    measured = set()
    for url in urls:
        page.goto(url)
        assert page.locator("link[rel=canonical]").get_attribute("href") == url
        assert page.locator("link[rel=license]").evaluate("el => el.href") == license_url
        assert page.locator("meta[name=description]").get_attribute("content")
        assert page.locator("h1").count() == 1
        assert page.title() not in titles
        titles.add(page.title())
        anchors = page.locator("[id]").evaluate_all("els=>els.map(e=>e.id)")
        assert len(anchors) == len(set(anchors)), url
        ids[url] = set(anchors)
        for link in page.locator("a").evaluate_all("els=>els.map(a=>a.href)"):
            if link in notices:
                assert (DOCS / link.removeprefix(INDEX)).read_text().strip()
            elif link.startswith(INDEX):
                links.append((url, link))
            elif link.startswith(
                "https://github.com/ardentperf-labs/postgres-auth/blob/main/tests/"
            ):
                path, _, line = link.split("/main/tests/")[1].partition("#L")
                source = HERE.parent / path
                assert source.is_file(), link
                if line:
                    assert int(line.split("-")[0]) <= len(
                        source.read_text().splitlines()
                    )
        if url != INDEX:
            assert (
                page.locator("main > .article.client-guide > h1 + p.lead").count() == 1
            )
            for region in ("header nav", "footer"):
                labels = [tab.title() for tab in tabs]
                targets = navigation.copy()
                if region == "footer":
                    labels.append("License")
                    targets.append(INDEX + "about/#license")
                anchors = page.locator(f"{region} a")
                assert anchors.all_text_contents() == labels
                assert anchors.evaluate_all("els=>els.map(a=>a.href)") == targets
            assert page.locator('header nav a[aria-current="page"]').evaluate(
                "a => location.href.startsWith(a.href)"
            )
        headings = page.locator("main h2").evaluate_all(
            "titles => titles.map(h => ['#' + h.id, h.textContent])"
        )
        if headings:
            contents = page.get_by_role("navigation", name="On this page")
            assert contents.is_visible(), url
            entries = contents.locator("li a").evaluate_all(
                "links => links.map(a => [a.hash, a.textContent])"
            )
            assert entries == headings, url
        if url.startswith(directory) and url != directory:
            assert "omission" not in ids[url]
            assert "First-login failures" not in page.locator("article").text_content()
            assert {
                "rotation",
                "lengths",
                "interfaces",
                "escaping",
                "app-credentials",
            } <= ids[url]
            provider_fields = page.locator(".app-field").evaluate_all(
                "els=>els.map(el=>[el.id,el.dataset.outcome])"
            )
            for key, result in provider_fields:
                assert (
                    key in provider_ids
                    and key not in evidence
                    and expected[key] == result
                )
                evidence[key] = url + "#" + key
            pool_modes = page.locator(".observation").evaluate_all(
                "els=>new Set(els.map(el=>el.dataset.mode).filter(m=>m!=='direct')).size"
            )
            assert page.locator(".app-pool").count() == pool_modes, url
            context = page.locator("#app-credentials + p").inner_text()
            assert (
                "your code" in context and "pool opens a new connection" in context
            ), url
            assert ("Only direct connections" in context) == (pool_modes == 0), url
            formatting = page.locator("#escaping + p").inner_text()
            if "password file" in formatting:
                assert r"a:b\c" in formatting and r"a\:b\\c" in formatting, url
                assert ("failed at first login" in formatting) == (
                    url.split("/")[-2]
                    in ("python-asyncpg", "rust-sqlx", "crystal-crystal-pg")
                ), url
            reload = "live-reload" in ids[url]
            if reload:
                assert (
                    page.locator(".reload ~ .app-providers #app-credentials").count()
                    == 1
                ), url
                assert page.locator(".sizes ~ .reload #live-reload").count() == 1, url
                assert page.locator('.reload a[href*="/blob/main/tests/"]').count(), url
                assert "Approach to test" not in page.locator(".reload").inner_text()
                references = page.locator('.reload a[href^="#"]').evaluate_all(
                    "links => links.map(a => a.hash.slice(1))"
                )
                assert any(
                    key in rotations and rotations[key] != "fresh" for key in references
                ), url
            name = url.split("/")[-2]
            if name in (
                "csharp-npgsql",
                "java-pgjdbc",
                "go-pgx",
                "python-asyncpg",
                "rust-sqlx",
                "d-postgresql-native",
                "common-lisp-cl-postgres",
                "swift-postgresnio",
                "lua-pgmoon",
                "zig-pg-zig",
            ):
                assert reload, name
            if name in ("c-libpq", "python-psycopg"):
                assert not reload, name
            limits = page.locator(".sizes [data-measurement]").evaluate_all(
                """links=>links.map(a=>[a.dataset.measurement,
                   a.closest('.limit-group').querySelector('strong').textContent,
                   a.closest('.limit-group').textContent])"""
            )
            assert limits
            limited_rows = set()
            for key, text, group in limits:
                assert key not in measured and expected.get(key) != "initial", key
                measured.add(key)
                values = sizes[key]
                maximum = max(int(k) for k, v in values.items() if v == "accepted")
                assert not {"file", "environment"} & set(values.values())
                hard = values.get(str(maximum + 1)) == "authentication"
                bound = "" if hard else "≥ "
                assert text == f"{bound}{maximum:,} bytes", (key, text)
                if maximum < 1024 * 1024 and hard:
                    short_limits.add(url + "#lengths")
                    limited_rows.add(key)
                elif maximum < 1024 * 1024:
                    assert "timed out" in group

            if url.split("/")[-2] in (
                "go-pgx",
                "go-lib-pq",
                "java-pgjdbc",
                "python-psycopg",
                "ruby-ruby-pg",
            ):
                assert (
                    page.locator("#precedence").inner_text() == "Credential precedence"
                )
            for link in page.locator(".rule-links a").evaluate_all(
                "els=>els.map(a=>a.hash.slice(1))"
            ):
                assert link in expected and link in ids[url], (url, link)
                cited.add(link)
            details = page.locator(".observation").evaluate_all("""els=>els.map(d=>[
                d.id, d.querySelector(".state")?.textContent, d.querySelector("pre").textContent,
                !!d.closest(".input-checks"), !!d.closest("#observations"),
                d.closest(".rule-tests")?.closest("section")?.className,
                d.querySelector("summary .length-flag")?.textContent
            ])""")
            for key, verdict, settings, supporting, in_results, rule, badge in details:
                assert key not in evidence and settings.strip(), key
                assert supporting == (key in fixed) and in_results == (
                    key in matrix_ids
                ), key
                assert badge == (
                    "Below 1 MiB" if in_results and key in limited_rows else None
                ), key
                if expected[key] == "initial":
                    assert key in cited
                    assert rule == (
                        "escaping" if key.endswith("-escaped") else "precedence"
                    )
                else:
                    assert rule is None
                evidence[key] = url + "#" + key
                assert verdict == (
                    None
                    if expected[key] == "initial" or supporting
                    else "Automatic rotation"
                    if expected[key] == "fresh"
                    else "Restart/reload required"
                ), key
        if url == INDEX + "guide/":
            assert page.locator("h1").inner_text() == "Rotate Postgres credentials"
            assert page.locator("article > h2").all_text_contents() == [
                "How credentials reach your app",
                "Credential values vs. file references",
                "Automatic rotation, reload or restart?",
                "App settings for credential files",
                "Java and Go examples",
            ]
            assert page.locator(
                "#decision ~ .rotation-flow ~ #live-reload ~ #controls"
            ).count()
            assert not page.locator(".driver-list").count()
            assert page.locator(
                "#examples ~ details:not([open]) > summary"
            ).all_text_contents() == [
                "Java with OpenBao or Vault",
                "Go with SPIFFE Helper",
            ]
            assert (
                page.get_by_text("Find a driver", exact=True).evaluate("a=>a.href")
                == directory
            )
        if url == INDEX + "about/":
            assert page.title() == "About | Postgres Auth"
            assert page.locator("h1").inner_text() == "About"
            assert page.locator("#about > h2").all_text_contents() == [
                "Project origins",
                "Scope and limitations",
                "Reproducing the tests",
                "Testing automatic credential rotation",
                "Testing app-supplied credentials",
                "Testing live reload",
                "Testing password length limits",
                "License",
            ]
            assert page.locator("a[rel=license]").evaluate("el => el.href") == license_url
            assert set(page.locator("#license ~ p a").evaluate_all(
                "els => els.map(a => a.href)"
            )) == notices
            assert (
                page.locator(
                    '#origins + p:has(a[href*="/message-id/flat/"]) ~ #limitations'
                ).count()
                == 1
            )
            assert page.locator('#reconnect ~ p a[href$="#pam"]').count() == 1
        if url == INDEX + "helpers/":
            assert page.locator("h1").inner_text() == "Credential helpers"
            assert page.locator("#projects, #examples, #delivery").count() == 3
            assert not page.locator("#lifetimes").count()
            projects = page.locator('table[aria-labelledby="projects"] tbody')
            names = projects.locator("th > a:first-child").all_inner_texts()
            assert len(names) == projects.locator("tr").count()
            assert names == sorted(names, key=str.casefold)
            assert {
                "spiffe",
                "cert-manager",
                "csi",
                "certmonger",
                "cnpg",
                "gce",
                "pod-certificate",
                "smallstep",
                "pam",
            } <= ids[url]
        if url == INDEX + "providers/":
            assert page.locator("h1").inner_text() == "Credential providers"
            providers = page.locator('table[aria-labelledby="providers"]')
            names = providers.locator("tbody th > a:first-child").all_inner_texts()
            assert len(names) == providers.locator("tbody tr").count()
            assert names == sorted(names, key=str.casefold)
            assert providers.get_by_text("Dynamic roles", exact=True).count() == 2
            assert providers.get_by_text("Alternating users", exact=True).is_visible()
            assert {
                "aws-private-ca",
                "cnpg",
                "cert-manager",
                "freeipa",
                "google-ca",
                "pod-certificate",
                "openbao-pki",
                "smallstep",
                "vault-pki",
            } <= ids[url]
            assert providers.locator('a[href="#spiffe-note"]').count() == 2
            assert providers.locator('a[href$="#jwt-svid"]').count() == 1
            assert (
                page.locator(
                    '#spiffe-note a[href*="commitfest.postgresql.org"]'
                ).count()
                == 1
            )
        if url == directory:
            assert (
                "Rails"
                in page.locator('.driver-list a[href$="/ruby-ruby-pg/"]').inner_text()
            )
            listed = set(
                page.locator(".driver-list li > a:first-child").evaluate_all(
                    "els=>els.map(a=>a.href)"
                )
            )
            flagged = set(
                page.locator(".driver-list .length-flag").evaluate_all(
                    "els=>els.map(a=>a.href)"
                )
            )
        if url == INDEX + "matrix/":
            assert page.locator("h1").inner_text() == "Compatibility matrix"
            assert (
                page.locator("#packing").evaluate("a => a.href")
                == INDEX + "about/#methodology"
            )
            assert (
                page.locator('[data-outcome="fails"]').text_content().strip()
                == "Restart/reload required"
            )
            assert page.locator("th").all_text_contents() == [
                "Auto",
                "Rotating",
                "Driver",
                "Mode",
                "Interface",
                "Delivery",
                "Source",
            ]
            rows = page.locator("tbody tr").evaluate_all("""els=>els.map(r=>{
                const a = r.querySelector('.result')
                return [a.dataset.case, a.href, a.textContent, a.getAttribute('aria-label'),
                    r.querySelector('.setup a').href, r.querySelector('.language').href,
                    r.dataset.delivery, r.dataset.connection, r.dataset.controls, r.hasAttribute("data-callback")]
            })""")
    assert listed == {
        url for url in urls if url.startswith(directory) and url != directory
    }
    assert flagged == short_limits
    # Show every distinct input, even when a different path accepts more.
    assert measured == {key for key in sizes if results.get(key) != "initial"}
    for mode in ("direct", "pooled"):
        for suffix in (
            "pgzig-startup",
            "erl-password",
            "crystal-pass",
            "crystal-login",
            "dart-startup",
            "dart-login",
        ):
            assert sizes[f"{mode}-{suffix}"]["1048576"] == "accepted"
    assert rotations["direct-crystal-pass"] == "fresh"
    assert rotations["pooled-crystal-pass"] == "rejected"
    assert rotations["provider-tao-password"] == "fresh"
    assert rotations["rails-url"] == "oldUser" and rotations["rails-erb"] == "rejected"
    assert {"rails-url", "rails-erb"} <= fixed & cited
    assert sizes["rails-passfile"]["1048576"] == "accepted"
    assert sizes["provider-tao-password"]["1048576"] == "accepted"
    assert set(evidence) == (expected.keys() - fixed) | (fixed & (cited | measured))
    assert len(rows) == len(matrix_ids) and {r[0] for r in rows} == matrix_ids
    assert inherited_users <= fixed & cited
    assert {
        "go-direct-jwt",
        "direct-crystal-pass",
        "pooled-crystal-pass",
        "go-parsed-jwt",
        "go-parsed-service-username",
        "pooled-net-pass-user",
        "pooled-amp-pass",
        "pooled-amp-service-user",
        "provider-tao-password",
        "provider-tao-username",
    } <= matrix_ids
    assert {
        "jdbc-native-value",
        "go-direct-environment",
        "go-pool-environment",
        "go-pq-environment",
        "go-sql-environment",
        "go-opendb-environment",
        "psy-native-service-dsn-direct",
        "direct-net-pass-user",
        "direct-amp-pass-user",
        "pooled-amp-pass-user",
    } <= fixed & cited
    for (
        key,
        href,
        mark,
        label,
        source,
        driver,
        delivery,
        mode,
        inputs,
        callback,
    ) in rows:
        assert (inputs == "application-code") == (key in provider_ids)
        assert callback == (key in callback_ids)
        assert href == source == evidence[key] == driver + "#" + key
        assert mode in ("direct", "pooled") and delivery in ("reference", "value")
        assert mode != "direct" or delivery == "reference"
        automatic = rotations[key] == "fresh"
        assert mark == ("✅" if automatic else "❌")
        assert label.startswith(
            "Automatic rotation" if automatic else "Restart/reload required"
        )
    for url, link in links:
        path, _, anchor = link.partition("#")
        target = path.split("?")[0]
        assert target in ids and (not anchor or anchor in ids[target]), (url, link)
    page.close()
    print(
        f"Crawled {len(urls)} pages and verified {len(rows)} results and all local links."
    )
    return len(rows), len(provider_ids), len(callback_ids)


def audit(page):
    page.add_script_tag(path=str(HERE / "node_modules/axe-core/axe.min.js"))
    findings = page.evaluate("""async () => (await axe.run()).violations.map(v =>
        [v.id, v.nodes.map(n=>[n.target,n.failureSummary])])""")
    assert not findings, findings


def check_width(page):
    assert page.evaluate("document.documentElement.scrollWidth<=innerWidth"), (
        page.viewport_size
    )
    assert page.evaluate("""[...document.querySelectorAll('article.driver-page, details[open],pre')]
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
    page.locator("nav").get_by_role("link", name="Matrix").click()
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
    page.wait_for_selector("article.driver-page")
    assert "/drivers/" in page.url
    page.go_back()
    page.wait_for_selector(".table")
    page.evaluate("document.fonts.ready")
    page.wait_for_function(
        "pos => document.querySelector('.table').scrollLeft===pos[0] && Math.abs(scrollY-pos[1])<3",
        arg=[offset, top],
    )
    page.close()


def check_contents(page):
    page.set_viewport_size({"width": 1280, "height": 900})
    page.goto(INDEX + "testing/?from=bookmark#reconnect")
    page.wait_for_url(INDEX + "about/?from=bookmark#reconnect")
    assert page.locator("#reconnect:target").is_visible()
    page.goto(INDEX + "about/")
    page.evaluate("document.fonts.ready")
    contents = page.get_by_role("navigation", name="On this page")
    assert contents.evaluate("""nav => nav.getBoundingClientRect().left >
        document.querySelector('h1').getBoundingClientRect().right""")
    # The last two links can land at the same scroll position.
    for target in ("origins", "limitations", "dependencies", "lengths", "license"):
        link = contents.locator(f'a[href="#{target}"]')
        link.press("Enter")
        page.wait_for_url(INDEX + "about/#" + target)
        contents.locator(f'a[href="#{target}"][aria-current="location"]').wait_for()
        if target == "dependencies":
            page.locator("#dependencies ~ .replay .copy").first.click()
            assert (
                page.evaluate("navigator.clipboard.readText()")
                == "docker buildx bake smoke"
            )
    page.locator("#methodology").evaluate("h => h.scrollIntoView()")
    contents.locator('a[href="#methodology"][aria-current="location"]').wait_for()
    assert contents.bounding_box()["y"] >= 0


def check_pool_modes(page):
    page.set_viewport_size({"width": 320, "height": 720})
    picker = ".mode-picker select"
    visible = page.locator("#observations .observation:visible")
    page.goto(INDEX + "drivers/go-pgx/")
    page.select_option(picker, "database-sql")
    assert page.url.endswith("?mode=database-sql#rotation")
    page.reload()
    assert page.input_value(picker) == "database-sql"
    assert visible.count() == 10
    assert visible.evaluate_all("els=>els.every(e=>e.dataset.mode==='database-sql')")
    assert page.inner_text("#go-sql-jwt .state") == "Automatic rotation"
    assert page.inner_text("#go-opendb-jwt .state") == "Restart/reload required"
    page.evaluate("document.fonts.ready")
    for width in (1280, 320):
        page.set_viewport_size({"width": width, "height": 720})
        for key in ("go-sql-jwt", "go-opendb-jwt"):
            assert page.locator(f"#{key} summary").evaluate("""row => {
                const flag = row.querySelector('.length-flag').getBoundingClientRect()
                const state = row.querySelector('.state').getBoundingClientRect()
                const right = row.getBoundingClientRect().right - parseFloat(getComputedStyle(row).paddingRight)
                return Math.abs(state.right - right) < 1 && Math.abs(flag.top - state.top) < 1
                    && flag.right < state.left && state.left - flag.right <= 10
            }"""), (key, width)
    page.click("#go-sql-jwt .length-flag")
    assert "65,506 bytes" in page.inner_text("#go-sql-jwt .record")
    page.click('#go-sql-jwt a[href="#lengths"]')
    page.wait_for_selector("#lengths:target")
    assert page.input_value(picker) == "database-sql"
    page.click('.rule-links a[href="#go-sql-environment"]')
    page.wait_for_selector(".input-checks[open] #go-sql-environment[open] pre")
    assert page.input_value(picker) == "database-sql"
    check_width(page)
    page.click('.rule-links a[href="#go-direct-override"]')
    page.wait_for_selector("#go-direct-override[open]")
    assert page.input_value(picker) == "database-sql"
    assert page.locator(".rule-tests .observation:visible").count() == 1
    page.click('.rule-links a[href="#go-opendb-override"]')
    page.wait_for_selector("#go-opendb-override[open] pre")
    assert not page.is_visible("#go-direct-override")
    for driver, case in (
        ("crystal-crystal-pg", "crystal-pass"),
        ("python-asyncpg", "async-passfile"),
        ("rust-sqlx", "sqlx-pass"),
    ):
        page.goto(INDEX + "drivers/" + driver + "/#escaping")
        for mode in ("direct", "pooled"):
            key = f"{mode}-{case}-escaped"
            page.click(f'.escaping a[href="#{key}"]')
            page.wait_for_selector(f"#{key}[open] pre")
            assert r"a\:b\\c" in page.inner_text(f"#{key} pre")
            check_width(page)

    page.goto(INDEX + "drivers/ruby-ruby-pg/#rails-trust")
    page.wait_for_selector("#rails-trust[open] pre")
    assert "sslrootcert: root.crt" in page.inner_text("#rails-trust pre")
    assert (
        page.inner_text("#rails-trust .replay code")
        == 'CASES="web" docker buildx bake extensions'
    )
    page.click('.rule-links a[href="#rails-erb"]')
    page.wait_for_selector(".input-checks[open] #rails-erb[open] pre")
    check_width(page)

    page.goto(INDEX + "drivers/python-psycopg/")
    page.select_option(picker, "sqlalchemy-asyncadaptedqueuepool")
    assert visible.count() == 5
    check_width(page)
    page.click('.rule-links a[href="#psy-native-service-dsn-direct"]')
    page.wait_for_selector(".input-checks[open] #psy-native-service-dsn-direct[open]")
    assert page.input_value(picker) == "sqlalchemy-asyncadaptedqueuepool"
    page.reload()
    page.wait_for_selector("#psy-native-service-dsn-direct[open] pre")
    check_width(page)
    page.set_viewport_size({"width": 1100, "height": 800})
    page.goto(INDEX + "drivers/java-pgjdbc/")
    page.click('.mode-picker button[value="pgpoolingdatasource"]')
    assert visible.count() == 5
    assert (
        page.inner_text("#jdbc-native-pgpool-fields-path .state")
        == "Automatic rotation"
    )
    assert (
        page.inner_text("#jdbc-native-pgpool-path .state") == "Restart/reload required"
    )
    page.click('.mode-picker button[value=""]')
    page.click("#direct-jdbc-cert summary")
    count = visible.count()
    page.click('.trial-links a[href="#pooled-hikari-cert"]')
    page.wait_for_selector("#pooled-hikari-cert[open]")
    assert not page.is_visible("#direct-jdbc-cert")
    assert visible.count() == count
    assert (
        page.locator("details:target .trial-links [aria-current=true]").inner_text()
        == "HikariCP"
    )
    assert "pooled-hikari-cert" in page.inner_text("details:target .replay")


def check(browser):
    count, app_count, callback_count = check_static_pages(browser)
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
    assert page.locator(".cover-art").evaluate("""img => {
        const style = getComputedStyle(img)
        return style.mixBlendMode === 'normal' && style.filter.includes('#ink') && !style.filter.includes('invert')
    }""")
    assert page.evaluate(
        "document.querySelector('#home').getAnimations({subtree:true}).length === 0"
    )
    audit(page)
    check_foreground(page)
    page.emulate_media(color_scheme="light", reduced_motion="no-preference")
    assert page.locator("#home a").count() == 1
    assert (
        page.locator(".billing").get_attribute("alt")
        == "Cloud IAM · OpenBao · Vault · SPIFFE"
    )
    assert page.get_by_role(
        "link", name=re.compile("Open the setup guide")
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
              spots.every(([x,y])=>document.elementFromPoint(x,y).matches('a.poster[href="./guide/"]'))
        }"""), (width, height)
    page.set_viewport_size({"width": 1280, "height": 850})
    for x, y in [(1, 1), (1279, 849), (250, 333), (892, 343), (641, 778)]:
        page.mouse.click(x, y)
        page.get_by_role("heading", name="Rotate Postgres credentials").wait_for()
        page.click("a.brand")
        page.wait_for_selector("#home")
    page.click(".poster")
    page.get_by_role("main").get_by_role("link", name="Compatibility matrix").click()
    page.wait_for_selector(".table table")
    rows = page.locator(".table tbody tr:visible")
    assert rows.count() == count
    audit(page)
    page.select_option("#theme", "dark")
    page.wait_for_selector("html.dark")
    audit(page)
    page.select_option("#theme", "system")
    for width in (320, 390, 768, 1280):
        page.set_viewport_size({"width": width, "height": 800})
        check_width(page)
        assert page.evaluate("""() => {
            const table = document.querySelector('.table')
            return table.querySelector('th:nth-child(4)').getBoundingClientRect().right <=
                table.getBoundingClientRect().right + 1
        }"""), width
    page.keyboard.press("/")
    assert page.locator("#search:focus").count()
    page.fill("#search", "does-not-exist")
    assert not rows.count() and page.locator("#empty").is_visible()
    page.click("#empty button")
    assert rows.count() == count
    for name in ("mode", "rotation", "interface", "delivery", "source", "driver"):
        page.select_option("#sort", name)
        assert page.locator("th[aria-sort]").inner_text().lower().startswith(name[:4])
    assert not page.locator("#credentials, .table td:nth-child(4) small").count()
    assert page.locator("#filters option:checked").all_text_contents() == [
        "All drivers",
        "All modes",
        "All rotations",
        "All interfaces",
        "All app inputs",
        "All delivery",
    ]
    assert page.locator("#interface option").nth(1).inner_text() == "Callbacks only"
    for name in ("driver", "mode", "rotation", "interface", "controls", "delivery"):
        selected = (
            page.locator("#" + name + " option")
            .nth(2 if name in ("interface", "controls") else 1)
            .get_attribute("value")
        )
        page.select_option("#" + name, selected)
        assert 0 < rows.count() < count
        assert rows.evaluate_all(
            "(rs,key)=>rs.every(r=>r.dataset[key]===document.getElementById(key).value)",
            name,
        )
        page.click("#clear")
    assert page.evaluate("""() => {
        const names = new Set([...document.querySelectorAll("tbody tr")].map(r => r.dataset.mode))
        const options = [...document.querySelector("#mode").options].filter(o=>o.value && o.value!=="pooled")
        return options.length===names.size && options.every(o=>names.has(o.value))
    }""")
    page.select_option("#controls", "settings")
    assert rows.count() == count - app_count
    assert rows.evaluate_all("rs=>rs.every(r=>r.dataset.controls!=='application-code')")
    page.click("#clear")
    page.select_option("#interface", "callbacks")
    assert page.url == INDEX + "matrix/?interface=callbacks"
    page.reload()
    assert rows.count() == callback_count and 0 < callback_count < app_count
    assert rows.evaluate_all(
        "rs=>rs.every(r=>r.dataset.controls==='application-code' && r.hasAttribute('data-callback'))"
    )
    page.select_option("#controls", "application-code")
    assert rows.count() == callback_count
    page.click("#clear")
    page.select_option("#mode", "pooled")
    assert rows.evaluate_all("rs=>rs.every(r=>r.dataset.connection==='pooled')")
    page.fill("#search", "Rails")
    assert set(
        rows.locator(".result").evaluate_all("els => els.map(a => a.dataset.case)")
    ) == {"rails-passfile", "rails-service", "rails-cert", "rails-trust"}
    assert rows.evaluate_all(
        "rs=>rs.every(r=>r.dataset.mode==='active-record' && r.dataset.delivery==='reference' && !r.classList.contains('unsupported'))"
    )
    page.fill("#search", "")
    page.select_option("#mode", "active-record")
    assert rows.count() == 10
    page.select_option("#controls", "application-code")
    page.reload()
    assert rows.count() == 3 and rows.evaluate_all(
        "rs=>rs.every(r=>r.dataset.mode==='active-record' && r.dataset.controls==='application-code')"
    )
    assert "Direct Credential Provider" in rows.first.inner_text()
    assert (
        page.locator('[data-case="provider-ar-cert"]')
        .locator("xpath=../..")
        .get_attribute("data-delivery")
        == "reference"
    )
    rows.first.locator(".result").click()
    page.wait_for_selector(".app-field:target")
    assert page.locator(".app-field:target").get_attribute("data-outcome") == "fresh"
    page.click(".app-providers a[href*=matrix]")
    assert rows.count() == 6 and page.input_value("#controls") == "application-code"
    page.select_option("#driver", "")
    assert rows.count() == app_count
    page.select_option("#mode", "npgsql")
    assert rows.count() == 9
    assert rows.evaluate_all("rs=>rs.every(r=>r.dataset.delivery==='value')")
    page.select_option("#rotation", "username")
    assert rows.count() == 3 and rows.evaluate_all(
        "rs=>rs.every(r=>r.classList.contains('unsupported'))"
    )
    page.click("#clear")
    assert rows.count() == count
    page.select_option("#driver", "go-pgx")
    page.select_option("#delivery", "reference")
    page.fill("#search", "spiffe")
    page.click('[data-outcome="fails"]')
    page.select_option("#sort", "source")
    filtered = page.url
    expected = rows.all_text_contents()
    assert expected and rows.evaluate_all(
        "rs=>rs.every(r=>r.classList.contains('unsupported'))"
    )
    page.click("[data-share]")
    assert page.evaluate("navigator.clipboard.readText()") == filtered
    page.reload()
    assert (
        rows.all_text_contents() == expected and page.input_value("#sort") == "source"
    )
    target = rows.first.locator(".setup a").evaluate("a=>a.href")
    rows.first.locator(".result").click()
    page.wait_for_url(target)
    detail = page.locator("details:target[open]")
    assert detail.locator(".state").inner_text() == "Restart/reload required"
    detail.locator(".copy").click()
    assert (
        page.evaluate("navigator.clipboard.readText()")
        == 'CASES="go" docker buildx bake native'
    )
    page.go_back()
    assert page.url == filtered and rows.all_text_contents() == expected
    rows.first.locator("td:nth-child(4)").click()
    page.wait_for_url(target)
    page.click(".back")
    assert page.url == INDEX + "matrix/?driver=go-pgx"
    assert rows.count() > len(expected)
    rows.first.locator(".language").click()
    assert page.url == INDEX + "drivers/go-pgx/"
    page.click(".sizes .length-replay summary")
    page.locator(".sizes .length-replay .copy").first.click()
    assert "pooled-pgx-pass" in page.evaluate("navigator.clipboard.readText()")
    page.click('.contents a[href="#precedence"]')
    page.click('.rule-links a[href="#go-direct-override"]')
    page.wait_for_selector("details:target[open] pre")
    assert "PGPASSWORD" in page.locator("details:target[open] pre").inner_text()
    check_contents(page)
    check_pool_modes(page)
    page.set_viewport_size({"width": 320, "height": 800})
    page.goto(INDEX + "guide/")
    page.get_by_role("navigation", name="On this page").get_by_role(
        "link", name="Java and Go examples"
    ).click()
    page.wait_for_selector("#examples:target")
    examples = page.locator(".guide-example")
    for example in examples.all():
        summary = example.locator("summary")
        assert not example.locator("pre").first.is_visible()
        summary.click()
        assert example.locator("pre").first.is_visible()
        check_width(page)
        summary.click()
    page.click('a[href="#roles"]')
    page.wait_for_selector("details[open] > #roles")
    for path in (
        "guide/",
        "guide/#spiffe",
        "guide/#jwt-svid",
        "providers/",
        "helpers/",
        "drivers/",
        "about/",
        "drivers/go-pgx/#go-direct-cert",
        "drivers/go-lib-pq/#precedence",
        "drivers/java-pgjdbc/#jdbc-native-blank",
        "drivers/java-pgjdbc/#live-reload",
        "drivers/csharp-npgsql/#live-reload",
        "drivers/python-pg8000/#live-reload",
        "drivers/python-psycopg/#lengths",
        "drivers/ruby-ruby-pg/#provider-ar-password",
        "drivers/csharp-npgsql/#provider-net-username",
        "drivers/java-pgjdbc/#provider-agroal-cert",
        "drivers/swift-postgresnio/#attempt-nio-username",
    ):
        page.goto(INDEX + path)
        page.evaluate("document.fonts.ready")
        if "#" in path:
            assert page.locator(":target").is_visible()
        for width in (320, 390, 768, 1100, 1280):
            page.set_viewport_size({"width": width, "height": 800})
            check_width(page)
        audit(page)
    assert not errors, errors
    print("Verified filters, sharing, clipboard, touch scrolling, themes and axe.")
    browser.close()


with sync_playwright() as p:
    check(p.chromium.launch())
