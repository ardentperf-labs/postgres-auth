"""Exercise the complete static guide in Chromium, including keyboard and clipboard."""

import json
import re
import subprocess
import sys
from textwrap import indent
from urllib.parse import parse_qs, urlsplit
import xml.etree.ElementTree as ET

from local_site import DOCS, HERE, INDEX, local_site
from playwright.sync_api import sync_playwright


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
    pq_sizes = json.loads((HERE.parent / "pq_lengths/results.json").read_text())["results"]
    assert len(pq_sizes) == 99 and sizes.keys().isdisjoint(pq_sizes)
    sizes.update(pq_sizes)
    for part in ("driver", "managed", "hooks", "bindings", "odbc", "nested"):
        path = HERE.parent / "input_lengths" / (part + ".json")
        added = json.loads(path.read_text())["results"]
        assert added and sizes.keys().isdisjoint(added)
        sizes.update(added)
    selected = json.loads(
        subprocess.check_output(
            [sys.executable, HERE.parent / "build.py", "--selection"], text=True
        )
    )
    reviewed = {
        r["id"]: r
        for r in selected
        if r["placement"] in ("matrix", "support", "initial")
    }
    matrix_ids = {k for k, r in reviewed.items() if r["placement"] == "matrix"}
    fixed = {k for k, r in reviewed.items() if r["placement"] == "support"}
    provider_ids = {k for k in matrix_ids if reviewed[k]["action"] != "reference"}
    callback_ids = {k for k in matrix_ids if reviewed[k]["apiCode"] == "supply"}
    # Verify actual outcomes against raw reports, independently of the selection.
    expected = dict(results)
    additions = json.loads((HERE.parent / "native-results.json").read_text())["cases"]
    for path in (HERE.parent / "extensions").glob("*/results.json"):
        additions.extend(json.loads(path.read_text())["cases"])
    for row in additions:
        assert row["id"] not in expected, row["id"]
        expected[row["id"]] = row["result"]
        if "sizes" in row:
            sizes[row["id"]] = row["sizes"]
    sys.path.insert(0, str(HERE.parent))
    import discovery_matrix
    import reference_matrix
    import wrapper_matrix
    from process_env import matrix as environment_matrix
    import expanded_matrix
    import implicit_matrix
    import jvm_matrix
    version = json.loads((HERE.parent / "results.json").read_text())["postgres"]
    for row in [*reference_matrix.load(version), *discovery_matrix.load(version), *wrapper_matrix.load(version), *implicit_matrix.load(version), *environment_matrix.load(version)]:
        assert row["id"] not in expected
        expected[row["id"]] = row["result"]
    for key, _, _, result, _ in expanded_matrix.evidence(version):
        assert key not in expected and key in matrix_ids, key
        expected[key] = result
    direct_checks = {}
    for trial in jvm_matrix.load(version):
        key = trial["id"]
        assert key not in expected and key in reviewed, key
        expected[key] = trial["result"]
        if trial["action"] == "direct":
            direct_checks[trial["group"], trial["connection"], trial["method"]] = key
        if trial["method"] == "password":
            group_mode = trial["group"] + "-" + trial["connection"]
            sizes[key] = jvm_matrix.report(version)["sizes"][group_mode]
    assert len([k for k in matrix_ids if k.startswith("jvm-")]) == 20
    assert len([k for k in fixed if k.startswith("jvm-")]) == 10
    rotations = {key: value for key, value in expected.items() if value != "initial"}
    ids, evidence, links, titles, listed = {}, {}, [], set(), set()
    cited = set()
    directory = INDEX + "drivers/"
    tabs = ("guide", "providers", "helpers", "drivers", "matrix", "about")
    navigation = [INDEX + path + "/" for path in tabs]
    license_url = "https://creativecommons.org/licenses/by/4.0/"
    image = "assets/elephant-engraving.webp"
    assert (DOCS / image).is_file()
    manifest = "guide/spire-pgpass.yaml.txt"
    notices = {
        INDEX + path.relative_to(DOCS).as_posix() for path in DOCS.rglob("*LICENSE.txt")
    }
    flagged, short_limits = set(), set()
    rotation_labels = {}
    callback_labels, directory_labels = {}, {}
    live = json.loads((HERE.parent / "live/results.json").read_text())["results"]
    trials = {r["id"]: r for r in selected}
    api_coverage, matrix_coverage = {}, {}
    additional = set()
    cell_outcomes = {}
    pool_names = {(r["group"], r["poolConfig"]) for r in reviewed.values() if "poolConfig" in r}
    wrapper_names = {r["poolConfig"] for r in reviewed.values() if "framework" in r}
    for case_id in matrix_ids:
        r = reviewed[case_id]
        cell = ((r["group"], r["poolConfig"]) if "poolConfig" in r else r["group"], r["connection"], r["controls"] == "Application code", r["method"])
        cell_outcomes.setdefault(cell, set()).add(expected[case_id] == "fresh")
    successful_inputs = {cell for cell, states in cell_outcomes.items() if True in states}
    summarized = set()
    measured = set()
    for url in urls:
        page.goto(url)
        assert page.locator("link[rel=canonical]").get_attribute("href") == url
        assert page.locator('meta[property="og:url"]').get_attribute("content") == url
        assert (
            page.locator('meta[property="og:image"]').get_attribute("content")
            == INDEX + image
        )
        assert (
            page.locator("link[rel=license]").evaluate("el => el.href") == license_url
        )
        assert page.locator("meta[name=description]").get_attribute("content")
        badge = page.locator("a.site-license")
        if url == INDEX:
            assert badge.count() == 0
        else:
            assert badge.is_visible() and badge.inner_text() == "CC BY 4.0"
            assert badge.evaluate("a => a.href") == INDEX + "about/#license"
            assert badge.locator("img").evaluate_all(
                "imgs => imgs.length === 2 && imgs.every(i => i.naturalWidth > 0)"
            )
        assert page.locator("h1").count() == 1
        assert page.title() not in titles
        titles.add(page.title())
        anchors = page.locator("[id]").evaluate_all("els=>els.map(e=>e.id)")
        assert len(anchors) == len(set(anchors)), url
        ids[url] = set(anchors)
        for link in page.locator("a").evaluate_all(
            "els => els.map(a => new URL(a.getAttribute('href'), document.baseURI).href)"
        ):
            if link in notices or link == INDEX + manifest:
                assert (DOCS / link.removeprefix(INDEX)).read_text().strip()
            elif link.startswith(INDEX):
                links.append((url, link))
            elif link.startswith(
                "https://github.com/ardentperf-labs/postgres-auth/blob/main/tests/"
            ):
                path, _, line = link.split("/main/tests/")[1].partition("#L")
                source = HERE.parent / path.partition("#")[0]
                assert source.is_file(), link
                if line:
                    assert int(line.split("-")[0]) <= len(
                        source.read_text().splitlines()
                    )
        if url != INDEX:
            article = page.locator("main > .article.client-guide")
            if url == INDEX + "guide/":
                assert article.locator('#spiffe a[href$=".yaml.txt"]').evaluate("a => a.href") == INDEX + manifest
                config, env, script = article.locator("#spiffe pre code").all_text_contents()
                example = (DOCS / manifest).read_text()
                assert indent(config, " " * 4) in example
                assert indent(env, " " * 6) in example
                assert indent(script, " " * 10) in example
                assert article.locator("h1 + a.provider-logos + .contents").count() == 1
                logos = article.locator(".provider-logos")
                assert logos.evaluate("a => a.href") == INDEX + "providers/"
                marks = logos.locator("img")
                names = marks.evaluate_all("imgs => imgs.map(i => i.alt)")
                assert names and names == sorted(set(names), key=str.casefold)
                assert marks.evaluate_all("imgs => imgs.every(i => i.naturalWidth && i.title === i.alt)")
                viewport = page.viewport_size
                for width in (320, 375, 430, 1280):
                    page.set_viewport_size({"width": width, "height": 800})
                    check_width(page)
                    assert logos.bounding_box()["height"] <= 190
                    assert logos.bounding_box()["y"] + logos.bounding_box()["height"] <= article.locator(".contents").bounding_box()["y"]
                page.set_viewport_size(viewport)
            elif url == INDEX + "providers/":
                assert article.locator(
                    "h1 + p:not(.lead) + p + #local-retrieval + p ~ [role=region] > #lifetimes"
                ).count() == 1
            else:
                assert article.locator("h1 ~ p.lead").count() == 1
            assert page.locator("header .site-feedback > a.site-license:last-child").is_visible()
            for region in ("header nav", "footer"):
                anchors = page.locator(f"{region} a")
                assert anchors.all_text_contents() == [tab.title() for tab in tabs]
                assert anchors.evaluate_all("els=>els.map(a=>a.href)") == navigation
            assert page.locator('header nav a[aria-current="page"]').evaluate(
                "a => location.href.startsWith(a.href)"
            )
        headings = page.locator(
            "main h2, main h3[id]" if url == INDEX + "guide/" else "main h2"
        ).evaluate_all(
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
            headings = page.locator(".driver-page h2").evaluate_all("els => els.map(e => e.id)")
            assert "interfaces" in headings and "rotation" not in headings
            assert page.inner_text("#interfaces") == "API test coverage"
            assert headings.index("interfaces") < headings.index("escaping")
            if "runtime-limits" in headings:
                assert headings.index("runtime-limits") + 1 == headings.index("interfaces")
            tables = page.locator(".api-table").evaluate_all(
                "els => els.map(el => el.getAttribute('aria-label'))"
            )
            assert page.locator(".api-table th:last-child").all_text_contents() == ["Rotates"] * len(tables)
            for link, labels in page.locator(".api-table tbody tr").evaluate_all(
                "rows => rows.map(r => [r.querySelector('a').href, r.querySelector('.tested-credentials').textContent])"
            ):
                params = parse_qs(urlsplit(link).query)
                route = tuple(params[k][0] for k in ("driver", "category", "channel"))
                assert route[0] == url.rstrip("/").split("/")[-1] and route not in api_coverage
                api_coverage[route] = set(labels.split(", "))
            if "Implicit input" in tables:
                assert tables[0] == "Implicit input", url
            driver_id = url.rstrip("/").split("/")[-1]
            assert page.locator(".driver-page .row a").evaluate_all(
                "links => links.map(a => a.href)"
            ) == [directory, INDEX + "matrix/?driver=" + driver_id]
            assert page.locator(".app-providers .callback-list").count() == 1
            assert page.locator(".api-docs").get_attribute("href").startswith("https://")
            symbols = page.locator(".callback-list h3 svg title").evaluate_all(
                "els => els.map(el => el.textContent)"
            )
            assert len(symbols) == len(set(symbols)) == page.locator(".callback-list h3").count()
            callback_labels[url] = set(symbols)
            assert not page.locator('a[href*="/tests/reload/Replace"], a[href*="/Handoff.java"]').count()
            assert not page.locator('[data-kind="live"][data-connection="pooled"]:not([data-group="lisp"], #live-pgx-pooled-password)').count()
            if driver_id.endswith(("-pgjdbc", "-npgsql")) or driver_id in {
                "common-lisp-cl-postgres", "dart-postgres", "c-psqlodbc", "pascal-zeoslib",
                "perl-dbd-pg", "php-pg-connect", "javascript-psqlodbc"
            }:
                warning = page.locator("#idle-connections.pool-warning")
                assert "Frequent password changes can limit application scalability." in warning.inner_text()
                assert warning.locator('a[href$="/guide/#preserving-pooling"]').count() == 1
            if driver_id.endswith("-pgjdbc"):
                assert page.locator(".driver-note ~ #idle-connections").count() == 1
                assert not page.locator("#idle-connections ~ .driver-note").count()
                dbcp = page.locator(".driver-note").filter(has_text="Commons DBCP")
                assert "idle connections can accumulate" in dbcp.inner_text()
                assert "one overall limit" in dbcp.inner_text()
                assert dbcp.locator('a[href$="/guide/#preserving-pooling"]').inner_text() == "rate of new connections"
            if url.endswith(("/java-pgjdbc/", "/common-lisp-cl-postgres/")):
                warning = page.locator("#idle-connections.pool-warning")
                assert warning.evaluate(
                    "e=>!!(e.compareDocumentPosition(document.querySelector('#interfaces')) & 4)"
                )
                checkout = "checkout-c3p0" if url.endswith("/java-pgjdbc/") else "provider-lisp"
                for field in ("username", "password"):
                    assert warning.locator(f'a[href$="#{checkout}-{field}"]').count() == 1
            table = page.locator("h1 + .lead + .capabilities table")
            assert table.locator("th[scope=colgroup]").all_text_contents() == [
                "Settings only",
                "Application code",
            ]
            assert (
                table.locator("thead tr:last-child th").all_text_contents()
                == ["Username", "Password", "Certificate", "Server CA"] * 2
            )
            summaries = table.locator("tbody tr").evaluate_all(
                """rows => rows.map(row => [row.dataset.group, row.dataset.connection, row.cells[0].title,
                [...row.querySelectorAll("td")].map(td => [td.textContent, td.querySelector('a')?.href])])"""
            )
            assert (
                summaries
                and not page.locator("#observations table, .rotation-routes").count()
            )
            if any(row[1] == "direct" for row in summaries):
                assert summaries[0][2] == "Direct"
            rotation_labels[url] = {"Reload": set(), "Restart": set()}
            for group, connection, name, marks in summaries:
                assert len(marks) == 8
                for i, (mark, link) in enumerate(marks):
                    field = ("username", "password", "cert", "trust")[i % 4]
                    pool_key = (group, name) if (group, name) in pool_names else group
                    cell = (pool_key, connection, i >= 4, field)
                    assert cell not in summarized
                    summarized.add(cell)
                    states = cell_outcomes.get(cell)
                    if not states:
                        assert mark == "—" and not link, cell
                        continue
                    assert mark == ("●" if len(states) > 1 else "✓" if True in states else "✕"), cell
                    assert link and link.split("?")[0] == INDEX + "matrix/", (cell, link)
                    filters = {
                        "driver": [driver_id],
                        "mode": [re.sub("[^a-z0-9]+", "-", name.lower()).rstrip("-")],
                        "rotation": [{"cert": "certificate", "trust": "server-ca"}.get(field, field)],
                    }
                    if i < 4:
                        filters["category"] = ["connection-configuration"]
                    else:
                        filters["q"] = ["application-code"]
                    assert parse_qs(urlsplit(link).query) == filters, (cell, link)
            page.set_viewport_size({"width": 320, "height": 720})
            assert table.evaluate(
                """t => t.getBoundingClientRect().right <= innerWidth &&
                [...t.querySelectorAll("th,td")].every(c=>c.scrollWidth <= c.clientWidth + 1)"""
            ), url
            page.set_viewport_size({"width": 1280, "height": 800})
            examples = page.locator(".additional-tests [data-proof]").evaluate_all(
                """cells => cells.map(c => [
                    c.dataset.group, c.dataset.connection, c.dataset.field, c.dataset.kind,
                    c.dataset.proof, c.querySelector("a").href, c.querySelector("code").textContent
                ])"""
            )
            for group, connection, field, kind, proof, href, command in examples:
                route = (group, connection, field)
                assert route not in additional, route
                additional.add(route)
                if kind == "live":
                    assert proof == "live-" + "-".join(route)
                    assert live[proof.removeprefix("live-")]["PostgreSQL"] == "fresh"
                    assert command == "docker buildx bake live"
                else:
                    trial = trials[proof]
                    assert (
                        trial["group"],
                        trial["connection"],
                        trial["method"],
                    ) == route
                    assert (
                        kind == trial["placement"] == "reload"
                        and expected[proof] == "fresh"
                    )
                    assert command == trial["replay"] and href.endswith(
                        "/tests/" + trial["file"]
                    )
            for group, connection, name, _ in summaries:
                if name in wrapper_names:
                    continue
                pool_key = (group, name) if (group, name) in pool_names else group
                for field in ("username", "password", "cert", "trust"):
                    if (pool_key, connection, False, field) not in successful_inputs:
                        rotation_labels[url]["Reload"].add(field)
                        if (
                            connection != "direct"
                            and (pool_key, connection, True, field) not in successful_inputs
                            and (pool_key, connection, field) not in additional
                        ):
                            rotation_labels[url]["Restart"].add(field)
                    if (group, name) in pool_names:
                        continue
                    if any(
                        (group, connection, app, field) in successful_inputs
                        for app in (True, False)
                    ):
                        continue
                    if (group, connection, field) in direct_checks:
                        proof = direct_checks[group, connection, field]
                        assert expected[proof] == "fresh" and page.locator(f".input-checks #{proof}").count()
                        continue
                    if (group, connection, field) == ("pgzig", "direct", "cert"):
                        assert page.locator('#runtime-limits-cert a[href$="fixed/README.md#zig-pgzig-6655fd9"]').count()
                        continue
                    if (group, connection, field) not in additional:
                        assert page.locator(f"#runtime-limits-{field}").count(), (
                            url,
                            connection,
                            field,
                        )
            assert "omission" not in ids[url]
            assert "First-login failures" not in page.locator("article").text_content()
            assert {
                "rotation",
                "lengths",
                "interfaces",
                "escaping",
                "app-credentials",
                "direct-inputs",
            } <= ids[url]
            assert not page.locator("#observations, .app-config, .app-field").count()
            if "runtime-limits" in ids[url]:
                assert page.inner_text("#runtime-limits") == "API limitations"
                assert not page.locator(".runtime h3, .runtime ul, .runtime small").count()
                assert page.locator(".runtime > p").evaluate_all(
                    """items => items.length && items.every(i =>
                        i.id.startsWith("runtime-limits-") && i.firstElementChild.matches("strong") &&
                        i.querySelector('a[href*="#"]') && i.querySelector('a[href*="README.md"]'))"""
                )
            assert not page.locator('[id^="rotation-failed-"]').count()
            if url.endswith("/go-pgx/"):
                assert "runtime-limits" not in ids[url]
            if url.endswith("/zig-pg-zig/"):
                assert "pg.Pool" in page.inner_text("#runtime-limits-cert")
                assert page.locator(
                    '#runtime-limits-cert a[href$="README.md#zig-pgzig-6655fd9"]'
                ).count()
                assert not page.locator("#rotation-failed-cert").count()
            if url.endswith("/swift-postgresnio/"):
                assert table.evaluate("""table => {
                    const root = document.documentElement.classList
                    const untested = table.querySelector("span.untested")
                    const tested = table.querySelector("a.works")
                    const original = root.contains("dark")
                    const matches = [false, true].every(dark => {
                        root.toggle("dark", dark)
                        const gray = getComputedStyle(untested)
                        const green = getComputedStyle(tested)
                        return gray.font === green.font && gray.color !== green.color &&
                            gray.color === getComputedStyle(document.querySelector("figcaption .untested")).color &&
                            green.color === getComputedStyle(document.querySelector("figcaption .works")).color
                    })
                    root.toggle("dark", original)
                    return matches
                }""")
                assert page.locator("#runtime-limits-trust").count()
                assert not page.locator("#rotation-failed-trust").count()
            if url.endswith("/java-pgjdbc/"):
                assert (
                    "setAlternateUsernameAllowed(true)"
                    in reviewed["checkout-tomcat-username"]["setting"]
                )
            if url.endswith("/ruby-ruby-pg/"):
                assert "App kept the startup value" in page.text_content("#rails-erb")
                assert page.locator('#rails-erb a[href$="#rails-passfile"]').count()
                assert not page.locator("#rotation-failed-username").count()
            formatting = page.locator("#escaping + p").inner_text()
            if "password file" in formatting:
                assert r"a:b\c" in formatting and r"a\:b\\c" in formatting, url
                assert ("failed at first login" in formatting) == (
                    url.split("/")[-2]
                    in ("python-asyncpg", "rust-sqlx", "crystal-crystal-pg")
                ), url
            assert "live-reload" not in ids[url], url
            if driver_id == "go-pgx":
                note = page.inner_text(".driver-note")
                assert "5.13.0" in note and "5.0.0–5.12.0" in note and "BeforeConnect" in note
            if driver_id == "java-pgjdbc":
                assert "leave the username and password out of the JDBC URL" in page.inner_text(".driver-note")
            if driver_id == "d-postgresql-native":
                assert "fromEnvironment()" in page.inner_text(".lead")
            assert not page.locator(".limit-group a").count(), url
            limits = page.locator(".sizes [data-measurement]").evaluate_all(
                """labels=>labels.map(label=>[label.dataset.measurement,
                   label.closest('.limit-group').querySelector('strong').textContent,
                   label.closest('.limit-group').textContent])"""
            )
            assert limits
            limited_rows = set()
            for key, text, group in limits:
                assert key not in measured and expected.get(key) != "initial", key
                measured.add(key)
                values = sizes[key]
                maximum = max(int(k) for k, v in values.items() if v == "accepted")
                assert not {"file", "environment"} & set(values.values())
                failure = values.get(str(maximum + 1))
                hard = failure in ("authentication", "line-too-long", "client-crash")
                if failure == "line-too-long":
                    assert "Service file reader rejected" in group and maximum in (1012, 65526)
                if failure == "client-crash":
                    assert "Client crashed at 1,013" in group and maximum == 1012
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
                assert "precedence" in ids[url], url
            if "precedence" in ids[url]:
                assert page.inner_text("#precedence") == "Credential precedence", url
            for link in page.locator(".rule-links a").evaluate_all(
                "els=>els.map(a=>a.hash.slice(1))"
            ):
                assert link in expected and (link in ids[url] or link in matrix_ids), (url, link)
                cited.add(link)
            details = page.locator(".observation").evaluate_all("""els=>els.map(d=>[
                d.id, d.querySelector(".state")?.textContent, d.querySelector("pre").textContent,
                !!d.closest(".input-checks"), !!d.closest("#observations"),
                d.closest(".rule-tests")?.closest("section")?.className,
                d.querySelector("summary .length-flag")?.textContent, d.querySelector(".replay code").textContent
            ])""")
            for (
                key,
                verdict,
                settings,
                supporting,
                in_results,
                rule,
                badge,
                replay,
            ) in details:
                assert (
                    settings == reviewed[key]["setting"]
                    and replay == reviewed[key]["replay"]
                ), key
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
                    else (
                        "Automatic rotation"
                        if expected[key] == "fresh"
                        else "Restart/reload required"
                    )
                ), key
        if url == INDEX + "guide/":
            assert page.locator("h1").inner_text() == "Rotate Postgres credentials"
            assert page.locator("article > h2").all_text_contents() == [
                "How credentials reach your app",
                "Configuring an existing application",
                "Writing Applications that Support Credential Rotation",
            ]
            assert "Npgsql" not in page.locator("article").inner_text()
            assert page.locator("article h3[id]").all_text_contents() == [
                "Passing credentials by value versus reference",
                "Credential rotation and application restarts",
                "Preserving connection pooling",
                "Step 1 · Identify the driver",
                "Step 2 · Identify the available connection settings",
                "Step 3 · Test for automatic rotation",
                "Step 4 · Plan for scheduled restarts",
                "Configuration examples for existing applications",
                "Building for one credential provider",
                "Building for multiple credential providers",
                "Periodically refreshing credentials",
                "Exposing database connection settings",
                "Driver APIs for credential rotation",
                "Testing credential rotation",
                "Anti-pattern: Writing your own pool replacement code",
            ]
            assert page.locator(
                "#overview ~ .architecture + .guide-paths + h3#setup ~ h3#decision"
                " ~ #live-reload ~ .rotation-flow + #preserving-pooling + p + #shared-pools + #existing-apps"
            ).count()
            assert page.locator('#shared-pools a[href="https://ardentperf.com/happiness-hints/"]').count() == 1
            assert "new connections per minute" in page.locator("#shared-pools").inner_text()
            assert page.locator("#existing-apps ~ p + dl#controls ~ #compatibility").count() == 1
            paths = page.get_by_role("navigation", name="Which situation applies to you?")
            assert paths.locator("a").evaluate_all("links => links.map(a => a.hash)") == [
                "#existing-apps", "#one-provider", "#multiple-providers"
            ]
            assert not page.locator(".driver-list").count()
            assert page.locator(
                "#examples ~ details:not([open]) > summary"
            ).all_text_contents() == [
                "Java application with OpenBao or Vault",
                "Go application with a SPIRE sidecar",
            ]
            viewport = page.viewport_size
            for width in (390, 1024):
                page.set_viewport_size({"width": width, "height": 800})
                outcomes = page.locator(".rotation-flow svg:visible > g.answer:last-child")
                assert outcomes.evaluate("""group => [...group.querySelectorAll('rect')].map(box => {
                    const labels = []
                    for (let line = box.nextElementSibling; line?.tagName === 'text'; line = line.nextElementSibling) {
                        if (line.getComputedTextLength() > box.width.baseVal.value - 8) throw Error(line.textContent)
                        labels.push(line.textContent)
                    }
                    return labels.join(' ')
                })""") == ["Driver automatic rotation", "App live reload", "App restart"]
                for link, level in zip(paths.get_by_role("link").all(), ("h2", "h3", "h3"), strict=True):
                    link.click()
                    assert page.locator(f"article > {level}:target").count() == 1
                targets = page.locator(".architecture a:visible")
                assert targets.evaluate_all(
                    "els => els.map(a => new URL(a.getAttribute('href'), document.baseURI).href)"
                ) == [INDEX + "providers/", INDEX + "helpers/", directory]
                for target in targets.all():
                    target.focus()
                    assert target.evaluate("a => document.activeElement === a")
                    target.click(trial=True)
            page.set_viewport_size(viewport)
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
            assert (
                page.locator("a[rel=license]").evaluate("el => el.href") == license_url
            )
            assert (
                set(
                    page.locator("#license ~ p a").evaluate_all(
                        "els => els.map(a => a.href)"
                    )
                )
                == notices | {
                    license_url,
                    INDEX,
                    "https://github.com/ardentperf-labs/postgres-auth/blob/main/LICENSE",
                }
            )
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
                "infisical",
                "vault",
                "pod-certificate",
                "smallstep",
                "pam",
            } <= ids[url]
        if url == INDEX + "providers/":
            assert page.locator("h1").inner_text() == "Credential providers"
            providers = page.locator('table[aria-labelledby="providers"]')
            assert providers.locator("thead th").all_inner_texts() == [
                "Provider",
                "Credential lifetime",
                "Local credential retrieval",
                "Username after rotation",
                "How expiration is enforced",
            ]
            assert providers.locator("tbody tr").evaluate_all(
                """rows => rows.every(row => row.cells.length === 5 &&
                    row.cells[0].querySelector("a:first-child > img:first-child")?.naturalWidth &&
                    row.cells[4].textContent.trim() &&
                    (row.cells[2].textContent === '—' || row.cells[2].querySelector(
                        'a[href^="https://"], a[href^="../helpers/#"]')))"""
            )
            viewport = page.viewport_size
            for width in (320, 375, 430, 1280):
                page.set_viewport_size({"width": width, "height": 800})
                check_width(page)
                assert providers.locator("tbody td").evaluate_all(
                    "cells => cells.every(cell => cell.scrollWidth <= cell.clientWidth + 1)"
                )
            page.set_viewport_size(viewport)
            names = providers.locator("tbody th > a:first-child").all_inner_texts()
            assert len(names) == providers.locator("tbody tr").count()
            assert names == sorted(names, key=str.casefold)
            assert providers.get_by_text("Dynamic roles", exact=True).count() == 2
            assert providers.get_by_text("Alternating users", exact=True).is_visible()
            assert {
                "akeyless",
                "aws-private-ca",
                "cert-manager",
                "cnpg",
                "cnpg-password",
                "delinea",
                "freeipa",
                "google-ca",
                "keycloak",
                "openbao-pki",
                "planetscale",
                "pod-certificate",
                "smallstep",
                "supabase",
                "vault-pki",
            } <= ids[url]
            notes = page.locator(".provider-notes-list > li").evaluate_all(
                "items => items.map(item => '#' + item.id)"
            )
            references = providers.locator('a[href^="#"]').evaluate_all(
                "links => links.map(a => [a.hash, a.textContent])"
            )
            assert notes == list(dict.fromkeys(target for target, _ in references))
            for target, marker in references:
                assert marker == f"[{notes.index(target) + 1}]"
            assert providers.locator('a[href="#spiffe-note"]').count() == 2
            assert providers.locator('a[href$="#jwt-svid"]').count() == 1
            assert (
                page.locator(
                    '#spiffe-note a[href*="commitfest.postgresql.org"]'
                ).count()
                == 1
            )
        if url == directory:
            assert page.locator(".rotation-filters").is_hidden()
            directory_labels = {
                driver: set(symbols)
                for driver, symbols in page.locator(".driver-list li").evaluate_all(
                    """items=>items.map(li=>[li.firstElementChild.href,
                    [...li.querySelectorAll('.callback-badges:last-child svg')].map(el=>el.getAttribute('aria-label'))])"""
                )
            }
            initial_labels = visible_labels(page)
            assert page.locator(".driver-list [data-rotations]").evaluate_all(
                """links => links.every(a => a.href === a.closest("li").firstElementChild.href &&
                    a.tabIndex === 0 && !a.parentElement.querySelector("[data-rotations] ~ .length-flag") &&
                    (a.textContent !== "Restart" || !a.nextElementSibling?.matches("[data-rotations]")))"""
            )
            assert page.locator(".driver-directory > p > span[class$='-flag']").evaluate_all(
                "els => new Set(els.map(e => getComputedStyle(e).backgroundColor)).size === 3"
            )
            for width in (320, 1280):
                page.set_viewport_size({"width": width, "height": 800})
                check_width(page)
                assert page.locator(".callback-key svg").count() == 5
                assert page.locator(".callback-key span").evaluate_all(
                    """items => items.every(item => {
                        const box = item.getBoundingClientRect()
                        const key = item.parentElement.getBoundingClientRect()
                        return box.left >= key.left && box.right <= key.right
                    })"""
                )
                assert page.locator(".callback-badges svg").evaluate_all(
                    """icons => icons.length && icons.every(icon => {
                        const box = icon.getBoundingClientRect()
                        const path = icon.querySelector("path")
                        return box.width === 18 && box.height === 18 &&
                            path.getTotalLength() > 0 && getComputedStyle(path).stroke !== "none"
                    })"""
                )
            assert (
                "Rails"
                in page.locator(
                    '.driver-list li > a:first-child[href$="/ruby-ruby-pg/"]'
                ).inner_text()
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
                page.locator('[data-outcome="fails"]').text_content().rsplit(" ", 1)[0]
                == "Restart/reload required"
            )
            assert page.locator("th").all_text_contents() == [
                "Auto",
                "Rotating",
                "Driver",
                "Pool config",
                "Input channel",
                "Input source",
                "Input type",
                "API category",
            ]
            for driver, category, channel, field in page.locator("tr.summary").evaluate_all(
                """rows => rows.map(row => {
                    const d = row.dataset
                    return [d.driver, d.category, row.querySelector(".channel").textContent,
                            d.rotation]
                })"""
            ):
                tested_fields = matrix_coverage.setdefault((driver, category, channel), set())
                tested_fields.add({"certificate": "Client cert", "server-ca": "Server CA"}.get(field, field.title()))
            # Verify the static summary first, then all evidence links from JSON.
            assert page.locator("tbody tr.summary").count() > 0
            assert sum(int(n.split()[0]) for n in page.locator(".test-count").all_text_contents()) == len(matrix_ids)
            details = browser.new_page()
            local_site(details)
            details.goto(url)
            details.wait_for_selector('tbody[data-ready="true"]')
            # Expand every group without forcing a table layout after each click.
            details.locator(".table table").evaluate("""table => {
                table.style.display = "none"
                for (const button of table.querySelectorAll(".summary button")) button.click()
            }""")
            rows = details.locator("tbody tr").evaluate_all("""els=>{
                let parent
                const output = []
                for (const r of els) {
                    if (r.matches(".summary")) { parent = r; continue }
                    const a = r.querySelector(".result")
                    const d = parent.dataset
                    output.push([a.dataset.case, r.querySelector(".permalink").href, a.textContent,
                        a.getAttribute("aria-label"), r.querySelector(".test-links a").href,
                        parent.querySelector(".language").href, d.delivery, d.connection, d.category, d.input,
                        parent.querySelector(".setup span").textContent, r.querySelector("code").textContent,
                        r.querySelector("time").textContent])
                }
                return output
            }""")
            ids[url].update(matrix_ids)
            payload = json.loads((DOCS / "matrix/tests.json").read_text())
            variations = details.locator(".test-detail").evaluate_all(
                "rows => Object.fromEntries(rows.map(r => [r.id, r.querySelector('.variation').textContent]))"
            )
            for test in payload["tests"]:
                key = test["id"]
                assert variations[key] == (test["qualifier"] or "—"), key
                assert key in matrix_ids and key not in evidence
                assert test["setting"] == reviewed[key]["setting"] and test["explanation"]
                assert test["result"] == expected[key]
                if key in provider_ids:
                    assert test["client"] == reviewed[key]["clientFile"]
                for field in ("source", "report", "client", "definition"):
                    if test.get(field):
                        assert (HERE.parent / test[field].split("#")[0]).is_file(), test[field]
                evidence[key] = url + "#" + key
            details.close()
    assert api_coverage == matrix_coverage
    assert listed == {
        url for url in urls if url.startswith(directory) and url != directory
    }
    assert summarized == {
        ((r["group"], r["poolConfig"]) if "poolConfig" in r else r["group"], r["connection"], app, field)
        for r in selected
        for app in (True, False)
        for field in ("username", "password", "cert", "trust")
    }
    assert initial_labels == expected_labels(rotation_labels, {"password", "cert", "trust"})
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
    assert directory_labels == callback_labels
    assert callback_labels[directory + "javascript-node-postgres/"] == {"Credential callback", "Credential cache refresh", "Connection factory"}
    assert callback_labels[directory + "go-pgx/"] == {"Credential callback", "Credential cache refresh"}
    assert callback_labels[directory + "go-lib-pq/"] == {"Connection factory"}
    assert callback_labels[directory + "csharp-npgsql/"] == {"Credential callback", "Runtime credential update", "Connection pool checkout arguments"}
    assert callback_labels[directory + "rust-sqlx/"] == {"Runtime credential update"}
    assert callback_labels[directory + "java-pgjdbc/"] == {"Credential callback", "Connection factory", "Runtime credential update", "Connection pool checkout arguments"}
    assert set(evidence) == reviewed.keys(), set(evidence) ^ reviewed.keys()
    assert len(rows) == len(matrix_ids) and {r[0] for r in rows} == matrix_ids
    assert {
        "attempt-nav-cert",
        "attempt-pgd-cert",
        "pooled-net-pass-user",
        "provider-net-username",
        "pooled-async-startup-user",
        "pooled-net-fixed",
        "pooled-node-fixed",
        "native-bb8-password",
        "psy-native-service-dsn-pooled",
        "psy-native-service-kwargs-pooled",
    } <= fixed
    assert {
        "attempt-nio-username",
        "attempt-pgzig-password",
        "provider-pgjl-cert",
        "environment-pgd-username",
    }.isdisjoint(matrix_ids)
    assert {
        "provider-lisp-password",
        "provider-lisp-username",
        "checkout-tomcat-username",
        "pooled-hikari-update",
        "update-async-trust",
        "update-perl-username",
        "update-perl-trust",
    } <= provider_ids - callback_ids
    assert {
        "provider-psy-kwargs-trust",
        "provider-psy-conninfo-trust",
        "pooled-hikari-provider",
        "periodic-net-password",
        "provider-nio-cert",
    } <= callback_ids
    assert reviewed["pooled-pgx-trust-refresh"]["apiCode"] == "refresh"
    assert reviewed["provider-tao-password"]["apiCode"] == "factory"
    assert {
        "go-pool-service-username",
        "go-opendb-service-username",
        "go-parsed-service-username",
        "pooled-pgd-service-user",
        "jdbc-native-pgpool-service-user",
    } <= matrix_ids
    assert all(
        rotations[key] == "fresh"
        for key in ("provider-lisp-username", "provider-lisp-password")
    )
    assert {
        "go-direct-jwt",
        "direct-crystal-pass",
        "pooled-crystal-pass",
        "go-parsed-jwt",
        "go-parsed-service-username",
        "pooled-net-pass",
        "direct-swift-service-user",
        "pooled-diesel-service-user",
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
        input_type,
        credential_source, replay, date,
    ) in rows:
        assert credential_source == reviewed[key]["credentialSource"], key
        assert (inputs != "connection-configuration") == (key in provider_ids)
        assert (inputs == "credential-callback") == (key in callback_ids)
        assert input_type == re.sub(r"[^a-z0-9]+","-",reviewed[key]["input"].lower()).strip("-")
        assert href == INDEX + "matrix/?driver=" + driver.rstrip("/").split("/")[-1] + "#" + key
        assert source.endswith("/tests/" + reviewed[key]["file"])
        assert replay == reviewed[key]["replay"] and date == reviewed[key]["date"]
        assert mode in ("direct", "pooled") and delivery in ("reference", "value")
        assert (mode, delivery) == (
            reviewed[key]["connection"],
            reviewed[key]["delivery"],
        ), key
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
    check_rotation_filters(browser, rotation_labels, short_limits)
    print(
        f"Crawled {len(urls)} pages and verified {len(rows)} results and all local links."
    )
    return len(rows), len(provider_ids), len(callback_ids)


def visible_labels(page):
    return page.locator(".driver-list [data-rotations]:visible").evaluate_all(
        "links => links.map(a => [a.href, a.textContent]).sort()"
    )


def expected_labels(rows, selected):
    expected = []
    for url, labels in rows.items():
        if labels["Restart"] & selected:
            expected.append([url, "Restart"])
        elif labels["Reload"] & selected:
            expected.append([url, "Reload"])
    return sorted(expected)


def check_rotation_filters(browser, rows, short_limits):
    page = browser.new_page()
    local_site(page)
    page.goto(INDEX + "drivers/")
    controls = page.locator(".rotation-filters input")
    fields = ["username", "password", "cert", "trust"]
    assert controls.evaluate_all("els => els.map(e => e.value)") == fields
    assert controls.evaluate_all("els => els.map(e => e.checked)") == [False, True, True, True]
    assert visible_labels(page) == expected_labels(rows, set(fields[1:]))
    for width in (320, 390, 768, 1280):
        page.set_viewport_size({"width": width, "height": 800})
        check_width(page)
    audit(page)
    for mask in range(16):
        selected = {field for i, field in enumerate(fields) if mask & (1 << i)}
        for i, field in enumerate(fields):
            controls.nth(i).set_checked(field in selected)
        assert visible_labels(page) == expected_labels(rows, selected), selected
        assert set(page.locator(".driver-list .length-flag:visible").evaluate_all(
            "links => links.map(a => a.href)"
        )) == short_limits

    for i in (1, 3):
        controls.nth(i).uncheck()
    page.goto(INDEX + "drivers/go-pgx/")
    page.goto(INDEX + "drivers/")
    assert controls.evaluate_all("els => els.map(e => e.checked)") == [True, False, True, False]
    assert visible_labels(page) == expected_labels(rows, {"username", "cert"})
    for i in (0, 2):
        controls.nth(i).uncheck()
    page.reload()
    assert not page.locator(".rotation-filters :checked").count()
    assert not visible_labels(page)

    page.add_init_script("Object.defineProperty(window, 'localStorage', {get() { throw Error('blocked') }})")
    page.goto(INDEX + "drivers/")
    assert visible_labels(page) == expected_labels(rows, set(fields[1:]))
    controls.first.check()
    assert visible_labels(page) == expected_labels(rows, set(fields))
    page.close()


def audit(page):
    page.add_script_tag(path=str(HERE / "node_modules/axe-core/axe.min.js"))
    findings = page.evaluate("""async () => (await axe.run()).violations.map(v =>
        [v.id, v.nodes.map(n=>[n.target,n.failureSummary])])""")
    assert not findings, findings


def check_width(page):
    assert page.evaluate(
        "document.documentElement.scrollWidth<=innerWidth"
    ), page.viewport_size
    assert page.evaluate(
        """[...document.querySelectorAll('article.driver-page, details[open],pre')]
            .every(e=>!e.clientWidth || e.scrollWidth<=e.clientWidth+1)"""
    ), page.url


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
    page.wait_for_selector('tbody[data-ready="true"]')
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
        "matrixScroller.querySelector('th:nth-child(7)').getBoundingClientRect().left>=matrixScroller.getBoundingClientRect().left"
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

    page.evaluate("matrixScroller.scrollLeft = 0")
    detail = page.locator(".test-detail").first
    detail.locator(".result").tap()
    panel = detail.locator(".test-info")
    assert panel.is_visible()
    assert panel.bounding_box()["width"] > page.viewport_size["width"]
    left = panel.bounding_box()["x"]
    swipe(345, 360, -21, 0)
    moved = page.evaluate("matrixScroller.scrollLeft")
    assert moved > 150
    assert abs(left - panel.bounding_box()["x"] - moved) < 1
    page.evaluate("matrixScroller.scrollLeft = matrixScroller.scrollWidth")
    page.touchscreen.tap(*link)
    assert not page.locator(".test-detail").count()
    page.evaluate("document.fonts.ready")
    page.wait_for_function(
        "pos => document.querySelector('.table').scrollLeft===pos[0] && Math.abs(scrollY-pos[1])<3",
        arg=[offset, top],
    )

    page.goto(INDEX + "providers/")
    page.evaluate("document.fonts.ready")
    providers = page.get_by_role("region", name="Scrollable credential providers")
    providers.evaluate("el => { el.scrollIntoView(); window.scrollBy(0, 400) }")
    page.wait_for_function(
        "Math.abs(document.querySelector('#lifetimes thead').getBoundingClientRect().top) < 2"
    )
    check_width(page)
    swipe(345, 360, -21, 0)
    assert providers.evaluate("""el => {
        const heading = el.querySelector('thead th:nth-child(3)').getBoundingClientRect();
        const cell = el.querySelector('tbody td:nth-child(3)').getBoundingClientRect();
        return Math.abs(heading.top) < 2 && Math.abs(heading.left - cell.left) < 2;
    }""")
    offset = providers.evaluate("el => el.scrollLeft")
    assert offset > 150, offset
    swipe(45, 360, 21, 0)
    assert providers.evaluate("el => el.scrollLeft") < offset - 150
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


def check_test_links(page):
    page.goto(INDEX + "drivers/go-pgx/#interfaces")
    page.locator(".api-table").get_by_text("pgx.Connect()", exact=True).click()
    page.wait_for_selector("#channel-filter")
    rows = page.locator("tr.summary:visible")
    assert set(rows.locator(".channel").all_text_contents()) == {"func: pgx.Connect()"}
    assert set(rows.evaluate_all("rs => rs.map(r => r.dataset.input)")) == {
        "connection-string-url", "connection-string-key-value"
    }
    page.click("#channel-filter")
    assert page.input_value("#driver") == "go-pgx" and "channel=" not in page.url
    page.go_back()
    page.locator('.api-table tr:has-text("$PGPASSFILE")').get_by_text("pgxpool", exact=True).click()
    page.wait_for_selector("#channel-filter")
    assert page.input_value("#mode") == "pgxpool"
    assert set(rows.locator(".channel").all_text_contents()) == {"env: $PGPASSFILE"}
    page.click("#clear")
    assert "channel=" not in page.url and not page.is_visible("#channel-filter")

    page.goto(INDEX + "drivers/go-pgx/#go-sql-jwt")
    page.wait_for_selector(".test-detail.linked-test")
    page.click("#go-sql-jwt .result")
    assert "65,506 bytes" in page.inner_text(".test-info:not([hidden])")
    assert page.locator('.test-info:not([hidden]) a[href$="/drivers/go-pgx/#lengths"]').count() == 1
    page.goto(INDEX + "drivers/go-pgx/#precedence")
    page.click('.rule-links a[href="#go-sql-environment"]')
    page.wait_for_selector(".input-checks[open] #go-sql-environment[open] pre")
    check_width(page)
    page.click('.rule-links a[href="#go-direct-override"]')
    page.wait_for_selector("#go-direct-override[open]")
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

    page.goto(INDEX + "drivers/swift-postgresnio/#attempt-nio-username")
    page.wait_for_selector(
        ".input-checks[open] #pooled-nio-startup-user[open] #attempt-nio-username"
    )
    check_width(page)
    page.goto(INDEX + "drivers/julia-postgres-jl/#provider-pgjl-cert")
    page.wait_for_selector("#pooled-pgjl-cert.linked-test")
    page.click("#pooled-pgjl-cert .result")
    assert page.locator(".test-info:not([hidden]) a").last.get_attribute("href").endswith("/extensions/other/check.py")
    check_width(page)

    page.goto(INDEX + "drivers/ruby-ruby-pg/#rails-trust")
    page.wait_for_selector(".test-detail.linked-test")
    page.click("#rails-trust .result")
    assert "sslrootcert: root.crt" in page.inner_text(".test-info:not([hidden]) pre")
    assert page.inner_text("#rails-trust code") == 'CASES="web" docker buildx bake extensions'
    page.goto(INDEX + "drivers/ruby-ruby-pg/#precedence")
    page.click('.rule-links a[href="#rails-erb"]')
    page.wait_for_selector(".input-checks[open] #rails-erb[open] pre")
    check_width(page)

    page.goto(INDEX + "drivers/python-psycopg/")
    page.click('.rule-links a[href="#psy-native-service-dsn-direct"]')
    page.wait_for_selector(".input-checks[open] #psy-native-service-dsn-direct[open]")
    page.reload()
    page.wait_for_selector("#psy-native-service-dsn-direct[open] pre")
    check_width(page)
    page.set_viewport_size({"width": 1100, "height": 800})
    page.goto(INDEX + "drivers/java-pgjdbc/")
    page.click('.capabilities tr:has(th[title="PGPoolingDataSource"]) a.mixed')
    page.wait_for_selector('tbody[data-ready="true"]')
    assert page.input_value("#mode") == "pgpoolingdatasource"
    assert page.input_value("#rotation") == "password"


def check(browser):
    count, app_count, callback_count = check_static_pages(browser)
    check_mobile_scroll(browser)
    # Hold the single background request open while interacting with summaries.
    delayed = browser.new_page()
    local_site(delayed)
    pending = []
    delayed.route("**/matrix/tests.json*", pending.append)
    delayed.goto(INDEX + "matrix/")
    delayed.wait_for_selector(".tools:not([hidden])")
    delayed.select_option("#driver", "java-pgjdbc")
    delayed.select_option("#sort", "rotation")
    assert delayed.locator("tbody tr").evaluate_all("rs=>rs.length && rs.every(r=>r.dataset.driver==='java-pgjdbc')")
    delayed.locator("tr.summary.mixed button").first.click()
    delayed.fill("#search", "lookup-managed-simple-direct-pass-env")
    assert len(pending) == 1 and delayed.locator("#matrix-status").is_visible()
    pending[0].fulfill(path=DOCS / "matrix/tests.json")
    delayed.wait_for_selector("#lookup-managed-simple-direct-pass-env")
    assert delayed.locator("tr.summary").count() == 1 and len(pending) == 1
    delayed.close()
    offline = browser.new_page()
    local_site(offline)
    offline.route("**/matrix/tests.json*", lambda route: route.abort())
    offline.goto(INDEX + "matrix/")
    offline.wait_for_selector("#matrix-status:not([hidden])")
    assert offline.locator("tbody tr.summary a.language").first.is_visible()
    assert offline.locator("#driver").is_enabled()
    offline.select_option("#driver", "go-pgx")
    assert offline.locator("tbody tr.summary").evaluate_all("rs=>rs.length && rs.every(r=>r.dataset.driver==='go-pgx')")
    offline.close()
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
    page.get_by_role("navigation", name="Primary").get_by_role("link", name="Matrix").click()
    page.wait_for_selector('tbody[data-ready="true"]')
    rows = page.locator(".table tbody tr.summary:visible")

    def test_count():
        return sum(int(n.split()[0]) for n in rows.locator(".test-count").all_text_contents())

    group_count = rows.count()
    assert 0 < group_count < count
    assert rows.evaluate_all("rs=>rs.every(r=>r.querySelector('button[aria-expanded=false]'))")
    assert rows.count() == int(page.locator('[data-outcome="all"] span').inner_text())
    modes = page.locator("#mode option").all_text_contents()
    assert all(") (" not in label for label in modes)
    for framework in ("Entity Framework Core", "Npgsql.FSharp"):
        for config in ("implicit pooling", "explicit data source"):
            assert f"Npgsql ({config} · {framework})" in modes
    assert test_count() == count
    assert page.locator('[data-outcome="mixed"]').evaluate(
        "button => getComputedStyle(button, '::before').backgroundColor"
    ) == "rgb(226, 161, 27)"
    mixed = int(page.locator('[data-outcome="mixed"] span').inner_text())
    page.click('[data-outcome="mixed"]')
    assert rows.count() == mixed > 0
    assert page.url == INDEX + "matrix/?result=mixed"
    page.select_option("#driver", "java-pgjdbc")
    page.fill("#search", "PGPASSFILE")
    first = page.locator(".summary.mixed").first
    button = first.locator("button")
    button.focus()
    page.keyboard.press("Enter")
    assert button.get_attribute("aria-expanded") == "true"
    children = page.locator("tbody tr:not(.summary)")
    assert children.count() == int(first.locator(".test-count").inner_text().split()[0])
    assert set(children.locator(".result").all_text_contents()) == {"✅", "❌"}
    assert children.evaluate_all("rs=>rs.every(r=>r.cells.length===2 && r.cells[1].colSpan===7)")
    toggle = children.first.locator(".test-links .show-details")
    toggle.hover()
    assert children.first.locator(".test-info").is_hidden()
    toggle.click()
    assert children.first.locator(".test-info pre").first.is_visible()
    assert toggle.get_attribute("aria-expanded") == "true"
    children.nth(1).locator(".show-details").press("Enter")
    assert children.locator(".test-info:visible").count() == 2
    toggle.click()
    assert children.first.locator(".test-info").is_hidden()
    assert children.nth(1).locator(".test-info").is_visible()
    assert not children.locator(".test-position, .collapse-group").count()
    assert children.locator(".test-line > a.permalink:last-child[aria-label] svg").count() == children.count()
    button.focus()
    page.keyboard.press("Enter")
    assert not children.count() and button.get_attribute("aria-expanded") == "false"
    assert button.evaluate("el => el === document.activeElement")
    page.keyboard.press("Enter")
    assert children.count() > 1
    first.locator("td:nth-child(5)").click()
    assert not children.count()
    page.click("#clear")
    # Audit the shared row template in both themes on a real filtered view.
    # Full-table axe traversal consumes several GB per browser process.
    page.select_option("#driver", "java-pgjdbc")
    assert 0 < rows.count() < group_count
    rows.first.locator("button").click()
    audit(page)
    page.select_option("#theme", "dark")
    page.wait_for_selector("html.dark")
    audit(page)
    page.select_option("#theme", "system")
    page.click("#clear")
    assert rows.count() == group_count and test_count() == count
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
    assert rows.count() == group_count and test_count() == count
    for name, title in {"mode":"Pool config","rotation":"Rotating","category":"API category","input":"Input type","channel":"Input channel","source":"Input source","driver":"Driver"}.items():
        page.select_option("#sort", name)
        assert page.locator("th[aria-sort]").text_content() == title
    assert not page.locator("#credentials, .table td:nth-child(4) small").count()
    assert page.locator("#filters option:checked").all_text_contents() == [
        "All rotations",
        "All drivers",
        "All pool modes",
        "All credential sources",
        "All input types",
        "All API categories",
    ]
    assert page.locator("#category option").nth(1).inner_text() == "Connection configuration"
    assert not page.locator('#category option[value="application-code"]').count()
    source_count = page.locator("#delivery option").count()
    page.select_option("#rotation", "password")
    assert 1 < page.locator("#delivery option").count() < source_count
    assert page.locator("#delivery option").first.inner_text() == "All credential sources"
    assert not page.locator("#delivery option:disabled").count()
    assert page.locator("#delivery option").evaluate_all("""options => {
        const expected = new Set([""])
        for (const row of document.querySelectorAll("tbody tr.summary")) {
            expected.add(row.dataset.delivery)
            expected.add(row.dataset.source)
        }
        return options.length === expected.size && options.every(o => expected.has(o.value))
    }""")
    page.select_option("#rotation", "")
    assert page.locator("#delivery option").count() == source_count
    page.select_option("#delivery", "by-reference-password-file")
    assert rows.count() and rows.evaluate_all(
        "rs=>rs.every(r=>r.querySelector('.setup span').textContent==='By reference (password file)')"
    )
    assert page.locator("#rotation option").all_text_contents() == ["All rotations", "Password"]
    assert page.locator("#delivery option").count() == source_count
    page.click("#clear")
    for name in ("driver", "mode", "rotation", "category", "input", "delivery"):
        selected = (
            page.locator("#" + name + " option")
            .nth(1)
            .get_attribute("value")
        )
        page.select_option("#" + name, selected)
        assert 0 < rows.count() < group_count
        assert rows.evaluate_all(
            "(rs,key)=>rs.every(r=>r.dataset[key]===document.getElementById(key).value)",
            name,
        )
        page.click("#clear")
    assert page.evaluate("""() => {
        const names = new Set([...document.querySelectorAll("tbody tr")].map(r => r.dataset.mode))
        const options = [...document.querySelector("#mode").options].filter(o=>o.value)
        return options.length===names.size && options.every(o=>names.has(o.value))
    }""")
    for mode, connection in (("direct-exposed", "direct"), ("tomcat-jdbc-pool-next-jdbc", "pooled")):
        page.select_option("#mode", mode)
        assert rows.count() and rows.evaluate_all(
            "(rs, pair) => rs.every(r => r.dataset.mode === pair[0] && r.dataset.connection === pair[1])",
            [mode, connection],
        )
        page.click("#clear")
    page.select_option("#category", "connection-configuration")
    assert test_count() == count - app_count
    assert rows.evaluate_all("rs=>rs.every(r=>r.dataset.category==='connection-configuration')")
    page.click("#clear")
    page.select_option("#category", "credential-callback")
    assert page.url == INDEX + "matrix/?category=credential-callback"
    page.reload()
    page.wait_for_selector('tbody[data-ready="true"]')
    assert test_count() == callback_count and 0 < callback_count < app_count
    assert rows.evaluate_all(
        "rs=>rs.every(r=>r.dataset.category==='credential-callback')"
    )
    page.select_option("#category", "connection-configuration")
    page.select_option("#input", "implicit-input")
    page.select_option("#delivery", "reference")
    assert rows.count() and rows.evaluate_all("rs=>rs.every(r=>r.dataset.input==='implicit-input' && r.dataset.delivery==='reference' && r.dataset.category==='connection-configuration')")
    page.click("#clear")
    page.select_option("#mode", "active-record")
    assert rows.evaluate_all("rs=>rs.every(r=>r.dataset.connection==='pooled')")
    page.fill("#search", "Rails")
    rows.evaluate_all("rs => rs.forEach(r => r.querySelector('button').click())")
    assert set(
        children.locator(".result").evaluate_all("els => els.map(a => a.dataset.case)")
    ) == {"rails-passfile", "rails-service", "rails-cert", "rails-trust"}
    assert rows.evaluate_all(
        "rs=>rs.every(r=>r.dataset.mode==='active-record' && r.dataset.delivery==='reference' && !r.classList.contains('unsupported'))"
    )
    page.fill("#search", "")
    page.select_option("#mode", "active-record")
    assert test_count() == 12
    page.select_option("#category", "connection-factory")
    page.reload()
    page.wait_for_selector('tbody[data-ready="true"]')
    assert test_count() == 4 and rows.evaluate_all(
        "rs=>rs.every(r=>r.dataset.mode==='active-record' && r.dataset.category!=='connection-configuration')"
    )
    assert "Connection factory" in rows.first.inner_text()
    rows.evaluate_all("rs => rs.forEach(r => r.querySelector('button').click())")
    assert page.locator("#provider-ar-cert .result").text_content() == "✅"
    rows.first.locator(".language").click()
    page.click('.app-providers a[href*="q=application-code"]')
    page.wait_for_selector('tbody[data-ready="true"]')
    assert test_count() == 8 and page.input_value("#search") == "application-code"
    page.select_option("#driver", "")
    assert test_count() == app_count
    page.select_option("#mode", "npgsql-implicit-pooling")
    assert test_count() == 39
    page.select_option("#rotation", "username")
    assert test_count() == 12
    page.select_option("#rotation", "")
    page.select_option("#mode", "npgsql-explicit-data-source")
    # Four password cases and one PGUSER case each for C#, F# and Visual Basic.
    assert test_count() == 15
    assert rows.evaluate_all("rs=>rs.every(r=>r.dataset.delivery==='value')")
    page.select_option("#rotation", "username")
    assert test_count() == 3
    assert rows.evaluate_all("rs=>rs.every(r=>r.textContent.includes('PGUSER'))")
    assert page.locator('#rotation option[value=""]').count() == 1
    page.fill("#search", "no-such-input")
    assert not rows.count() and page.locator("#empty").is_visible()
    page.click("#clear")
    assert rows.count() == group_count and test_count() == count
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
    page.wait_for_selector('tbody[data-ready="true"]')
    assert (
        rows.all_text_contents() == expected and page.input_value("#sort") == "source"
    )
    rows.first.locator("button").click()
    target = children.first.locator(".permalink").evaluate("a=>a.href")
    children.first.locator(".permalink").click()
    page.wait_for_url(target)
    detail = page.locator(".test-detail.linked-test")
    assert detail.locator(".result").inner_text() == "❌"
    detail.locator(".copy").click()
    assert page.evaluate("navigator.clipboard.readText()") == 'CASES="go" docker buildx bake native'
    page.go_back()
    page.wait_for_selector('tbody[data-ready="true"]')
    assert page.url == filtered and rows.all_text_contents() == expected
    assert children.count()
    rows.first.locator(".language").click()
    page.click(".driver-page .row a:last-child")
    page.wait_for_selector('tbody[data-ready="true"]')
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
    check_test_links(page)
    page.set_viewport_size({"width": 320, "height": 800})
    page.goto(INDEX + "guide/")
    page.get_by_role("navigation", name="On this page").get_by_role(
        "link", name="Configuration examples for existing applications"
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
        "drivers/go-pgx/#app-credentials",
        "drivers/go-lib-pq/#precedence",
        "drivers/java-pgjdbc/#jdbc-native-blank",
        "drivers/go-pgx/#live-pgx-pooled-password",
        "drivers/go-lib-pq/#live-pq-direct-username",
        "drivers/python-pg8000/#interfaces",
        "drivers/python-psycopg/#lengths",
        "drivers/ruby-ruby-pg/#app-credentials",
        "drivers/csharp-npgsql/#app-credentials",
        "drivers/java-pgjdbc/#app-credentials",
        "drivers/swift-postgresnio/#app-credentials",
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
