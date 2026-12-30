"""Adversarial publication fixtures. Exercise selection separately from the probes."""

import contextlib
import io
import tempfile
import unittest
from pathlib import Path

from coverage_report import coverage
from observations import receipt, verify_run
from publication import check_claim, select
from runtime_limits import rotation_routes
from verify_site import Page, read_report, verify


def fixture(case_id, **changes):
    row = {
        "id": case_id,
        "group": "tomcat",
        "method": "password",
        "connection": "pooled",
        "delivery": "value",
        "controls": "Application code",
        "interface": "getConnection",
        "setting": "pool.setAlternateUsernameAllowed(true)",
        "provider": True,
        "extension": "java",
        "mechanism": "callback",
        "source": "Example",
        "file": "extensions/java/check.py",
        "result": "fresh",
    }
    row.update(changes)
    return row


class PublicationTests(unittest.TestCase):
    def test_pguser_requires_a_measured_pooled_username_route(self):
        from process_env.matrix import load
        import json
        version = json.loads(Path(__file__).with_name("results.json").read_text())["postgres"]
        row = next(load(version))
        check_claim(row)
        for change in (
            dict(connection="direct"), dict(method="password"), dict(group="node"),
            dict(delivery="reference"), dict(source="PGPASSFILE"), dict(call="Open"),
        ):
            with self.subTest(change=change), self.assertRaises(AssertionError):
                check_claim(dict(row, **change))

    def test_rotation_routes_require_matching_mode_and_field(self):
        cases = {
            f: fixture(f, method=f, placement="matrix", action="callback")
            for f in ("username", "password", "cert", "trust")
        }
        self.assertEqual(len(rotation_routes(cases, [], {})), 4)
        cases["trust"]["result"] = "untrusted"
        cases["direct"] = dict(
            cases["trust"], id="direct", connection="direct", result="fresh"
        )
        with self.assertRaisesRegex(AssertionError, "'tomcat', 'pooled', 'trust'"):
            rotation_routes(cases, [], {"live-tomcat-pooled-trust": "replacement.java"})
        del cases["direct"]
        limit = {"group": "tomcat", "kind": "limit", "id": "trust", "field": "trust"}
        self.assertEqual(rotation_routes(cases, [limit], {})[-1]["kind"], "limit")

    def test_missing_stale_duplicate_or_changed_evidence(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "results.json"
            with self.assertRaisesRegex(AssertionError, "Missing .*results.json"):
                read_report(path, "native")
            path.write_text('{"fingerprint":"old"}')
            with self.assertRaisesRegex(AssertionError, "Stale .*results.json"):
                read_report(path, "native", "current")
            path.write_text('{"sample":1,"sample":2}')
            with self.assertRaisesRegex(AssertionError, "Duplicate sample"):
                read_report(path, "native")
        trial = fixture("checkout-tomcat-password", mechanism="checkout")
        measured = receipt([trial])
        for cases in (
            [],
            [trial, trial],
            [dict(trial, result="rejected")],
            [trial, fixture("extra")],
        ):
            with self.assertRaisesRegex(
                AssertionError, "checkout-tomcat-password|extra"
            ):
                verify_run({"cases": cases, "measurements": measured}, "test")
        with self.assertRaisesRegex(
            AssertionError, "Duplicate checkout-tomcat-password"
        ):
            select([trial, dict(trial, extension="other")], {})

    def test_unknown_or_repeated_setup_does_not_publish(self):
        settings = {
            "id": "pooled-tomcat-pass",
            "group": "tomcat",
            "method": "password",
            "connection": "pooled",
            "delivery": "reference",
            "file": "java/Rotation.java",
            "controls": "String",
            "interface": "JDBC URL",
            "setting": "user=app",
            "source": "PGPASSFILE",
            "result": "fresh",
        }
        rows = [settings, dict(settings, id="pooled-tomcat-pass-repeat")]
        select(rows, {"tomcat": "getConnection"})
        self.assertEqual([r["placement"] for r in rows], ["matrix", "review"])
        warnings = io.StringIO()
        with contextlib.redirect_stderr(warnings):
            coverage(rows, {"tomcat": ["Java", "Tomcat", "11"]}, [], verbose=False)
        for message in (
            "No published application example",
            "Awaiting review",
            "Possible duplicate",
        ):
            self.assertIn(message, warnings.getvalue())

    def test_unreviewed_controls_and_empty_group_are_reported(self):
        cases = [
            fixture("pooled-tomcat-other-" + result, provider=False, result=result)
            for result in ("initial", "rejected")
        ]
        for case in cases:
            del case["extension"]
        select(cases, {"tomcat": "getConnection"})
        warnings = io.StringIO()
        with contextlib.redirect_stderr(warnings):
            coverage(
                cases,
                {"tomcat": ["Java", "Tomcat", "11"], "other": []},
                [],
                verbose=False,
            )
        self.assertIn("other has no measurements", warnings.getvalue())
        for case in cases:
            self.assertEqual(case["placement"], "review")
            self.assertIn(case["id"], warnings.getvalue())

    def test_odbc_requires_the_measured_binding_and_mode(self):
        for group, call in (("r-odbc", "pool::dbPool"), ("node-odbc", "odbc.pool")):
            row = fixture(
                f"{group}-pooled-service",
                group=group,
                suite="odbc",
                method="username",
                call=call,
                provider=False,
                controls="DSN + env",
                delivery="reference",
            )
            del row["extension"]
            select([row], {group: "ODBC"})
            self.assertEqual((row["placement"], row["call"]), ("matrix", call))
            for change in (
                {"group": "odbc"},
                {"connection": "direct"},
                {"method": "password"},
            ):
                with self.assertRaisesRegex(AssertionError, "Unsupported claim"):
                    check_claim(dict(row, **change))

    def test_call_and_intervention_survive_display_label_changes(self):
        rows = []
        for route in ("direct", "parsed"):
            row = fixture(
                f"go-{route}-service-username",
                group="pgx",
                suite="go",
                method="username",
                connection="direct",
                source="Same display label",
                delivery="reference",
                provider=False,
                controls="String + env",
            )
            del row["extension"]
            rows.append(row)
        rows.append(fixture("provider-tomcat-password", source="Startup settings"))
        select(rows, {"pgx": "Go"})
        self.assertEqual(
            [r["call"] for r in rows[:2]], ["pgx.Connect", "pgx.ConnectConfig"]
        )
        self.assertEqual(
            [r["action"] for r in rows], ["reference", "reference", "callback"]
        )

    def test_distinct_updates_callbacks_and_trust(self):
        rows = [
            fixture("checkout-tomcat-password", mechanism="checkout"),
            fixture("provider-tomcat-password"),
            fixture(
                "provider-bb8-trust",
                group="bb8",
                method="trust",
                extension="rust",
                oldRoot="untrusted",
            ),
        ]
        select(rows, {})
        self.assertEqual(
            [r["action"] for r in rows], ["checkout", "callback", "callback"]
        )
        for field, value in (
            ("oldRoot", "fresh"),
            ("result", "stale"),
            ("result", "timeout"),
        ):
            with self.assertRaisesRegex(AssertionError, "provider-bb8-trust"):
                check_claim(dict(rows[-1], **{field: value}))
        for bad in (
            dict(rows[0], setting="getConnection()"),
            dict(rows[0], managedHandoff=True),
        ):
            with self.assertRaisesRegex(AssertionError, "checkout-tomcat-password"):
                check_claim(bad)

    def test_changed_identity_or_mode_requires_a_new_review(self):
        original = fixture(
            "pooled-hikari-provider-user",
            group="hikari",
            method="username",
            catalogAction="callback",
        )
        del original["extension"]
        copied = dict(original, id="pooled-hikari-other-user")
        select([original, copied], {"hikari": "getConnection"})
        self.assertEqual(
            [original["placement"], copied["placement"]], ["matrix", "review"]
        )
        with self.assertRaisesRegex(
            AssertionError, "pooled-hikari-provider-user supplies username"
        ):
            select([dict(original, method="trust")], {"hikari": "getConnection"})
        unreviewed = fixture("provider-tomcat-password", extension="other")
        select([unreviewed], {"tomcat": "getConnection"})
        self.assertEqual(unreviewed["placement"], "review")
        with self.assertRaisesRegex(AssertionError, "provider-nio-cert"):
            select(
                [
                    fixture(
                        "provider-nio-cert",
                        group="nio",
                        method="cert",
                        extension="fixed",
                        connection="direct",
                    )
                ],
                {"nio": "PostgresConnection.connect"},
            )

    def test_controls_cannot_be_promoted(self):
        for r in (
            fixture(
                "attempt-nav-cert",
                group="nav",
                extension="fixed",
                method="cert",
                attempt=True,
                provider=False,
                delivery="reference",
                result="stale",
            ),
            fixture(
                "provider-net-username",
                group="net",
                extension="dotnet",
                method="username",
                result="oldUser",
            ),
            fixture("rails-erb", group="ar", extension="web", result="rejected"),
        ):
            select([r], {r["group"]: "startup"})
            with self.assertRaisesRegex(AssertionError, "Unsupported claim"):
                check_claim(dict(r, placement="matrix", action="callback"))
        with self.assertRaisesRegex(AssertionError, "provider-tomcat-password"):
            select([fixture("provider-tomcat-password", result="initial")], {})
        inherited = fixture(
            "go-direct-environment",
            group="pgx",
            connection="direct",
            suite="go",
            provider=False,
            result="rejected",
        )
        del inherited["extension"]
        select([inherited], {"pgx": "pgx.Connect"})
        self.assertEqual(inherited["placement"], "support")

    def test_bad_proof_or_verdict_fails(self):
        driver = Page(
            "/drivers/a/",
            '<a id="case" href="#case" class="app-field" data-outcome="fresh"></a><span id="other"></span>',
        )
        selected = {"case": {"placement": "matrix", "result": "fresh"}}
        for target, result in (
            ("other", "Automatic rotation"),
            ("case", "Restart/reload required"),
        ):
            matrix = Page(
                "/matrix/",
                f'<a href="../drivers/a/#{target}" data-case="case" aria-label="{result}"></a>',
            )
            with self.assertRaisesRegex(AssertionError, "proof link case"):
                verify({matrix.route: matrix, driver.route: driver}, selected)


if __name__ == "__main__":
    unittest.main()
